"""Tiny Gemini check (a few short requests, no video): which models this key may use on the free tier,
and what a refusal really says (per-minute, per-day, or 'limit 0' = not free on this key).
Run by hand from the Actions tab (Gemini probe). Prints only; changes nothing."""
import json
import os
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agents  # noqa: E402

KEY = os.environ.get("GEMINI_API_KEY", "")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


def why(r):
    out = []
    try:
        for d in r.json().get("error", {}).get("details", []):
            for v in d.get("violations", []) or []:
                out.append(f"{v.get('quotaId', '')} limit={v.get('quotaValue', '?')}")
            if d.get("retryDelay"):
                out.append("retry " + d["retryDelay"])
    except ValueError:
        pass
    return "; ".join(out) or r.text[:160].replace("\n", " ")


models = agents.gemini_models(KEY, [])
print("models listed:", models)
for m in models[:4]:
    for tools, label in (([], "plain"), ([{"google_search": {}}], "search")):
        body = {"contents": [{"parts": [{"text": "In one short sentence: what year was LEGO founded?"}]}]}
        if tools:
            body["tools"] = tools
        t0 = time.time()
        try:
            r = requests.post(URL.format(m), headers={"x-goog-api-key": KEY}, json=body, timeout=150)
            msg = "ok" if r.ok else f"{r.status_code} {why(r)}"
        except Exception as e:  # noqa: BLE001
            msg = "error " + str(e)[:120]
        msg += f" ({time.time() - t0:.0f}s)"
        print(json.dumps({"model": m, "call": label, "result": msg}))
