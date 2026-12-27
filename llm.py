"""LLM layer: Groq (rotating models, daily limits) -> Gemini -> OpenRouter, JSON answers checked by the caller.

Every agent asks through `ask(prompt, check)`: the first provider whose JSON passes `check` wins. Simple jobs use
`ask_light`, which tries a smaller Groq model first, because every Groq model has its own daily token limit.
"""
import atexit
import json
import os
import re
import threading
import time

import requests

import agents


def parse_json(text):
    a, b = text.find("{"), text.rfind("}")
    raw = text[a:b + 1]
    try:
        return agents.plain_chars(json.loads(raw))
    except json.JSONDecodeError:
        return agents.plain_chars(json.loads(re.sub(r",\s*([}\]])", r"\1", raw)))


class RateLimited(RuntimeError):
    pass


def _retry_after(text):
    """Seconds from 'try again in 1h2m3.5s' / '7m12s' / '450ms' (Groq style). None if not given."""
    text = re.sub(r"[Pp]lease retry in ", "try again in ", text)   # Gemini says it like this
    if "PerDay" in text:
        return 7200.0
    mm = re.search(r"try again in ((?:\d+h)?(?:\d+m(?!s))?(?:[\d.]+(?:ms|s))?)", text)
    if not mm or not mm.group(1):
        return None
    s = mm.group(1)
    total = 0.0
    for val, unit in re.findall(r"([\d.]+)(h|ms|m|s)", s):
        total += float(val) * {"h": 3600, "m": 60, "s": 1, "ms": 0.001}[unit]
    return total


def check(r):
    if r.status_code == 429:
        wait = _retry_after(r.text)
        if wait is None:
            wait = 3600.0 if ("per day" in r.text or "(TPD)" in r.text or "(RPD)" in r.text) else 20.0
        raise RateLimited(wait, r.text[:200] + (" [daily limit]" if "PerDay" in r.text else ""))
    if not r.ok:
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    return r


def with_retry(fn, tries=3, max_wait=65):
    """Retries a request when the provider says 'rate limited, try again in Xs'. A wait longer than
    max_wait (daily limit) is not waited for: the caller switches to another model instead."""
    for k in range(tries):
        try:
            return fn()
        except RateLimited as e:
            if e.args[0] > max_wait or k == tries - 1:
                raise RuntimeError(f"429 rate limited (retry in {e.args[0]:.0f}s): {e.args[1]}") from None
            wait = e.args[0] + 1.5
            print(f"  rate limited, waiting {wait:.0f}s")
            time.sleep(wait)


_MODELS = {}


GROQ_PREF = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "moonshotai/kimi-k2-instruct", "openai/gpt-oss-20b",
             "llama-3.1-8b-instant"]
# simple jobs (translations, title checks) go to a smaller model first: every Groq model has its OWN daily
# token limit, so spreading the work keeps the big model free for writing
GROQ_LIGHT = ["openai/gpt-oss-20b", "qwen/qwen3-32b", "qwen/qwen3.8-27b"]


def _usage_report():
    use = _MODELS.get("usage")
    if use:
        print("LLM tokens this run:", ", ".join(f"{k.split('/')[-1]} {v}" for k, v in sorted(use.items())))


atexit.register(_usage_report)


def _model_size(model_id):
    """Billions of parameters read from a model id ('qwen3-32b' -> 32), 0 if unknown."""
    sizes = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)b(?![a-z])", model_id.lower())]
    return max(sizes) if sizes else 0


def groq_model(key):
    """Best Groq model that has not hit its daily limit in this run (each model has its own daily quota)."""
    if os.environ.get("GROQ_MODEL") and os.environ["GROQ_MODEL"] not in _MODELS.get("groq_dead", set()):
        return os.environ["GROQ_MODEL"]
    dead = _MODELS.setdefault("groq_dead", set())
    if "groq_ids" not in _MODELS:
        r = check(requests.get("https://api.groq.com/openai/v1/models",
                               headers={"Authorization": f"Bearer {key}"}, timeout=30))
        _MODELS["groq_ids"] = [m["id"] for m in r.json()["data"]]
    ids = _MODELS["groq_ids"]
    skip = ("whisper", "tts", "guard", "playai", "orpheus", "distil", "safeguard", "compound", "allam", "embed",
            "prompt", "vision", "audio")
    pref = (GROQ_LIGHT + GROQ_PREF) if _MODELS.get("tier") == "light" else GROQ_PREF
    chosen = next((p for p in pref if p in ids and p not in dead), None)
    if not chosen:  # Groq changes its models often: take the biggest general model that is left
        left = [i for i in ids if not any(x in i.lower() for x in skip) and i not in dead]
        chosen = max(left, key=_model_size, default=None)
    if not chosen:
        raise RuntimeError("all Groq models hit their daily limit")
    if _MODELS.get("groq") != chosen and _MODELS.get("tier") != "light":
        print("Groq model:", chosen)
        _MODELS["groq"] = chosen
    return chosen


def post(url, limit, **kw):
    """requests.post that really ends after `limit` seconds. The timeout of requests only counts the silence between two pieces, and some
    services send a blank every few seconds while the model thinks: on 27 Dec 2026 single answers took 10 to 15 minutes."""
    box = []

    def go():
        try:
            box.append(requests.post(url, timeout=limit, **kw))
        except Exception as e:  # noqa: BLE001
            box.append(e)
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(limit)
    if not box:
        raise requests.Timeout(f"timed out after {limit} seconds")
    if isinstance(box[0], Exception):
        raise box[0]
    return box[0]


def openrouter_models():
    if os.environ.get("OPENROUTER_MODEL"):
        return [os.environ["OPENROUTER_MODEL"]]
    if "or" not in _MODELS:
        r = check(requests.get("https://openrouter.ai/api/v1/models", timeout=30))
        ids = [m["id"] for m in r.json()["data"] if m["id"].endswith(":free")]
        ranked = []
        for kw in ("llama-3.3-70b", "gpt-oss-120b", "deepseek", "qwen3", "gemma", "mistral", "llama"):
            ranked += [i for i in ids if kw in i and i not in ranked]
        ranked = (ranked or ids)[:3]
        print("OpenRouter models:", ranked)
        _MODELS["or"] = ranked
    return _MODELS["or"]


def call_groq(prompt):
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY missing")
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {key}"}
    last = None
    for _ in range(4):  # on a daily limit, move to the next Groq model (separate quota)
        model = groq_model(key)
        if _MODELS.get("tier") != "light" and not _MODELS.get("small_ok") and 0 < _model_size(model) < 60:
            # rehearsal of 22 Dec 2026: with the big model used up, the 20B one wrote the script and invented a
            # 'Sergeant Thomas'. Gemini and OpenRouter get their turn before a small model writes anything.
            raise RuntimeError(f"only small Groq models are left ({model}) - kept as the last resort")
        body = {"model": model, "temperature": 0.7,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}]}
        if "gpt-oss" in model:
            # fewer hidden tokens -> fewer rate limits; only the desk that hunts untruths may think longer
            body["reasoning_effort"] = "medium" if "SOURCE DESK" in prompt else "low"

        def go():
            r = requests.post(url, headers=headers, json=body, timeout=120)
            if r.status_code == 400:
                body.pop("response_format", None)
                body.pop("reasoning_effort", None)
                r = requests.post(url, headers=headers, json=body, timeout=120)
            if r.status_code == 413:  # prompt too big for this model's per-minute budget
                raise RateLimited(9999.0, r.text[:200])
            j = check(r).json()
            use = _MODELS.setdefault("usage", {})
            use[model] = use.get(model, 0) + int((j.get("usage") or {}).get("total_tokens") or 0)
            return j["choices"][0]["message"]["content"]
        try:
            return with_retry(go)
        except RuntimeError as e:
            last = e
            if "429" in str(e) and "retry in" in str(e):
                print(f"  Groq {model} hit its limit, trying the next Groq model")
                _MODELS["groq_dead"].add(model)
                continue
            raise
    raise RuntimeError(f"Groq failed: {last}")


GEMINI_MODELS = [m for m in [os.environ.get("GEMINI_MODEL")] if m]  # else the newest listed 'flash' models


def call_gemini(prompt):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing")
    last = None
    if agents.GEMINI_STATE["dead"]:
        raise RuntimeError("Gemini key is out of quota today")
    for model in agents.gemini_models(key, GEMINI_MODELS):
        if model in agents.GEMINI_STATE["models"]:
            continue
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key},
                json={"contents": [{"parts": [{"text": prompt}]}],
                      "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"}},
                timeout=150)  # Gemini 3 flash models took 27-35 s for ONE short sentence (17 Dec 2026)
            if agents.gemini_quota_gone(r.status_code, r.text, model):
                raise RuntimeError(f"{model} is out of quota today")
            return check(r).json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:  # noqa: BLE001  (503 busy / 404 retired / 429 quota -> next model)
            last = e
            print(f"  gemini {model}: {str(e)[:90]}")
            if isinstance(e, requests.Timeout):
                # a backup that keeps the run waiting 150 s a call would eat the time the video needs
                agents.GEMINI_STATE["slow"] = agents.GEMINI_STATE.get("slow", 0) + 1
                if agents.GEMINI_STATE["slow"] >= 3:
                    print("Gemini: too slow today, skipping it for the rest of this run")
                    agents.GEMINI_STATE["dead"] = True
            if agents.GEMINI_STATE["dead"]:
                break
    raise RuntimeError(f"all Gemini models failed: {last}")


def call_openrouter(prompt):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY missing")
    last = None
    for model in openrouter_models():
        try:
            r = post(
                "https://openrouter.ai/api/v1/chat/completions", 150,
                headers={"Authorization": f"Bearer {key}"},
                json={"model": model, "temperature": 0.7,
                      "messages": [{"role": "user", "content": prompt}]})
            return check(r).json()["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"  openrouter {model}: {str(e)[:90]}")
    raise RuntimeError(f"all OpenRouter models failed: {last}")


def call_small(prompt):
    """The small Groq models, for a day on which every bigger writer is used up."""
    if _MODELS.get("tier") == "light":
        raise RuntimeError("already tried")
    _MODELS["small_ok"] = True
    try:
        text = call_groq(prompt)
        _MODELS["small_used"] = _MODELS.get("small_used", 0) + 1
        return text
    finally:
        _MODELS["small_ok"] = False


RESERVE = "cloudflare:@cf/openai/gpt-oss-120b"      # a fourth free source with the key we already have for pictures (10,000 'neurons' a day)


def call_cloudflare(prompt):
    """The last reserve: a day on which Groq, Gemini and OpenRouter are all used up still gets its texts (26 Dec 2026)."""
    return call_id(RESERVE, prompt, temperature=0.7, timeout=200, max_tokens=8000)


def ask(prompt, check):
    """Asks the LLMs (Groq -> Gemini -> OpenRouter -> small Groq -> Cloudflare) until one returns JSON that passes `check`."""
    for _ in range(3):
        for fn in (call_groq, call_gemini, call_openrouter, call_small, call_cloudflare):
            try:
                data = parse_json(fn(prompt))
                if check(data):
                    return data
                print(fn.__name__, "returned unusable data")
            except Exception as e:  # noqa: BLE001
                print(fn.__name__, "failed:", e)
        time.sleep(15)
    raise SystemExit("All LLM providers failed")


def ask_judge(prompt, check, fallback=None):
    """For inspections: another model family than the writer's (Gemini) looks first, because a model rarely sees its
    own inventions. The normal order is the backup."""
    if os.environ.get("GEMINI_API_KEY"):
        try:
            data = parse_json(call_gemini(prompt))
            if check(data):
                return data
        except Exception as e:  # noqa: BLE001
            print("independent judge not available:", str(e)[:100])
    return (fallback or ask)(prompt, check)


def ask_light(prompt, check):
    """ask() for simple jobs: a smaller model first (see GROQ_LIGHT), the big ones as backup."""
    _MODELS["tier"] = "light"
    try:
        return ask(prompt, check)
    finally:
        _MODELS["tier"] = ""


# ---------------------------------------------------------------- one named model (the writers' room picks its people)
def call_id(mid, prompt, temperature=0.9, timeout=280, max_tokens=24000, effort="medium"):
    """Text answer of ONE model: 'gemini:gemini-3.8-flash', 'openrouter:z-ai/glm-5.3:free', 'groq:openai/gpt-oss-120b'.
    A short 'try again' is waited for; everything else raises, the room then asks somebody else."""
    maker, _, model = mid.partition(":")

    def go():
        if maker == "gemini":
            key = os.environ.get("GEMINI_API_KEY")
            if not key:
                raise RuntimeError("GEMINI_API_KEY missing")
            r = post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", timeout,
                              headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}})
            d = check(r).json()
            parts = (d.get("candidates") or [{}])[0].get("content", {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            used = int((d.get("usageMetadata") or {}).get("totalTokenCount") or 0)
        elif maker == "cloudflare":
            acc, key = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
            if not (acc and key):
                raise RuntimeError("cloudflare key missing")
            r = post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/v1/chat/completions", timeout, headers={"Authorization": f"Bearer {key}"},
                              json={"model": model, "temperature": temperature, "max_tokens": min(max_tokens, 12000), "messages": [{"role": "user", "content": prompt}]})
            d = check(r).json()
            if not d.get("choices"):
                raise RuntimeError(str(d.get("errors") or d.get("error") or d)[:200])
            text = d["choices"][0].get("message", {}).get("content") or ""
            used = int((d.get("usage") or {}).get("total_tokens") or 0)
        else:
            groq = maker == "groq"
            key = os.environ.get("GROQ_API_KEY" if groq else "OPENROUTER_API_KEY")
            if not key:
                raise RuntimeError(f"{maker} key missing")
            url = "https://api.groq.com/openai/v1/chat/completions" if groq else "https://openrouter.ai/api/v1/chat/completions"
            body = {"model": model, "temperature": temperature, "messages": [{"role": "user", "content": prompt}]}
            if groq and "gpt-oss" in model:
                body["reasoning_effort"] = effort
            if not groq:
                body.update(max_tokens=max_tokens, reasoning={"effort": effort})  # (thinking without end left an empty answer)
            r = post(url, timeout, headers={"Authorization": f"Bearer {key}"}, json=body)
            d = check(r).json()
            if d.get("error") or not d.get("choices"):
                raise RuntimeError(str(d.get("error") or d)[:200])
            text = d["choices"][0].get("message", {}).get("content") or ""
            used = int((d.get("usage") or {}).get("total_tokens") or 0)
        use = _MODELS.setdefault("usage", {})
        use[model] = use.get(model, 0) + used
        if not text.strip():
            raise RuntimeError("empty answer")
        return text
    return with_retry(go, tries=2, max_wait=45)
