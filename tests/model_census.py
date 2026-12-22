"""Which free models can write today? Lists every model of the three providers, asks each writer candidate for a few
words (almost no tokens) and notes limits, speed and errors. Result: probe_result.json."""
import json
import os
import time

import requests

out = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "groq": {}, "gemini": {}, "openrouter": {}}
Q = 'Answer with JSON only: {"line": "<one dry, witty sentence of 12 words about a company that sold umbrellas in a desert>"}'


def note(e):
    return str(e)[:260]


key = os.environ.get("GROQ_API_KEY")
if key:
    H = {"Authorization": f"Bearer {key}"}
    try:
        ms = requests.get("https://api.groq.com/openai/v1/models", headers=H, timeout=30).json()["data"]
        out["groq_all"] = [m["id"] for m in ms]
        for m in ms:
            i = m["id"]
            if any(x in i.lower() for x in ("whisper", "tts", "guard", "orpheus", "compound", "allam", "playai")):
                continue
            t = time.time()
            r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=H, timeout=60,
                              json={"model": i, "messages": [{"role": "user", "content": Q}], "max_tokens": 300})
            h = {k: v for k, v in r.headers.items() if k.lower().startswith("x-ratelimit")}
            txt = r.json()["choices"][0]["message"]["content"][:200] if r.ok else r.text[:260]
            out["groq"][i] = {"status": r.status_code, "sec": round(time.time() - t, 1), "limits": h, "text": txt,
                              "context": m.get("context_window")}
    except Exception as e:  # noqa: BLE001
        out["groq_error"] = note(e)
key = os.environ.get("GEMINI_API_KEY")
if key:
    H = {"x-goog-api-key": key}
    try:
        ms = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers=H,
                          timeout=30).json().get("models", [])
        ids = [m["name"].split("/")[-1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
        out["gemini_all"] = ids
        for i in [x for x in ids if ("flash" in x or "gemma" in x or "pro" in x) and not any(
                y in x for y in ("image", "tts", "audio", "live", "robotics", "computer", "embedding", "nano", "veo"))][:16]:
            t = time.time()
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{i}:generateContent",
                                  headers=H, json={"contents": [{"parts": [{"text": Q}]}]}, timeout=60)
                txt = (r.json()["candidates"][0]["content"]["parts"][-1]["text"][:200] if r.ok else r.text[:260])
                out["gemini"][i] = {"status": r.status_code, "sec": round(time.time() - t, 1), "text": txt}
            except Exception as e:  # noqa: BLE001
                out["gemini"][i] = {"status": 0, "sec": round(time.time() - t, 1), "text": note(e)}
    except Exception as e:  # noqa: BLE001
        out["gemini_error"] = note(e)
key = os.environ.get("OPENROUTER_API_KEY")
if key:
    H = {"Authorization": f"Bearer {key}"}
    try:
        out["openrouter_key"] = {k: v for k, v in requests.get("https://openrouter.ai/api/v1/key", headers=H,
                                                                timeout=30).json().get("data", {}).items()
                                 if k in ("is_free_tier", "limit", "limit_remaining", "usage_daily", "rate_limit")}
        ms = requests.get("https://openrouter.ai/api/v1/models", timeout=30).json()["data"]
        free = [m for m in ms if m["id"].endswith(":free")]
        out["openrouter_all"] = [(m["id"], m.get("context_length")) for m in free]
        for m in free[:14]:
            t = time.time()
            try:
                r = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=H, timeout=60,
                                  json={"model": m["id"], "messages": [{"role": "user", "content": Q}], "max_tokens": 400})
                txt = str((r.json().get("choices") or [{}])[0].get("message", {}).get("content"))[:200] if r.ok else r.text[:200]
                out["openrouter"][m["id"]] = {"status": r.status_code, "sec": round(time.time() - t, 1), "text": txt}
            except Exception as e:  # noqa: BLE001
                out["openrouter"][m["id"]] = {"status": 0, "sec": round(time.time() - t, 1), "text": note(e)}
    except Exception as e:  # noqa: BLE001
        out["openrouter_error"] = note(e)
json.dump(out, open("probe_result.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("done")
