"""GitHub Models: does the automation's own GitHub token open more free writers and readers? (almost no tokens)"""
import json
import os
import time

import requests

out = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "models": {}}
H = {"Authorization": f"Bearer {os.environ.get('GH_MODELS_TOKEN', '')}", "Accept": "application/vnd.github+json",
     "X-GitHub-Api-Version": "2022-11-28"}
Q = 'Answer with JSON only: {"line": "<one dry, witty sentence of 12 words about a company that sold umbrellas in a desert>"}'
try:
    r = requests.get("https://models.github.ai/catalog/models", headers=H, timeout=30)
    out["catalog_status"] = r.status_code
    out["catalog_text"] = [r.url, r.headers.get("content-type"), r.text[:400]]
    try:
        cat = r.json()
    except ValueError:
        cat = [{"id": i} for i in ("openai/gpt-4.1", "openai/gpt-5", "openai/gpt-5-mini", "deepseek/deepseek-v3-0324", "deepseek/deepseek-r1-0528",
                                   "meta/llama-3.3-70b-instruct", "mistral-ai/mistral-medium-2505", "xai/grok-3")]
    out["catalog"] = [(m.get("id"), m.get("rate_limit_tier"), (m.get("limits") or {})) for m in cat] or r.text[:300]
    for m in cat:
        i = m.get("id", "")
        if "text" not in (m.get("supported_output_modalities") or ["text"]) or any(x in i.lower() for x in ("embed", "vision", "phi-")):
            continue
        t = time.time()
        try:
            x = requests.post("https://models.github.ai/inference/chat/completions", headers=H, timeout=60,
                              json={"model": i, "messages": [{"role": "user", "content": Q}]})
            lim = {k: v for k, v in x.headers.items() if "ratelimit" in k.lower() or "retry" in k.lower()}
            txt = x.json()["choices"][0]["message"]["content"][:200] if x.ok else x.text[:260]
            out["models"][i] = {"status": x.status_code, "sec": round(time.time() - t, 1), "text": txt, "limits": lim}
        except Exception as e:  # noqa: BLE001
            out["models"][i] = {"status": 0, "text": str(e)[:200]}
except Exception as e:  # noqa: BLE001
    out["error"] = str(e)[:300]
json.dump(out, open("probe_result.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("done", out.get("catalog_status"), out.get("error"))
