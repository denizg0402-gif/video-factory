"""The 'agent team': specialised AI reviewers that improve a script before it is rendered.

  Writer (main.py / long_video.py) -> Retention editor -> Fact checker -> Packager

Each agent gets one clear job. Every agent is optional: if it fails or returns something odd,
the pipeline keeps the previous version, so a bad answer can never break a video."""
import json
import os

EDITOR_RULES = (
    "You are the RETENTION EDITOR of 'Boardroom Tales', an animated business-story channel. Your only goal is "
    "that viewers keep watching. Improve the narration of each scene:\n"
    "- the first sentence of the video must hook within 2 seconds (surprising number, conflict or question);\n"
    "- every scene must add something new: a twist, a number, a consequence, a question;\n"
    "- short punchy sentences mixed with longer ones; concrete details; spoken, natural English;\n"
    "- keep (or add) the channel's dry, witty humor: small jokes that come from REAL facts (irony, absurd "
    "contrast, understatement). A viewer should smile at least every 15 seconds;\n"
    "- cut filler and cliches ('jaw-dropping', 'buckle up', 'let's dive in', 'game-changer', 'in today's video');\n"
    "- keep EVERY fact, number, name and date exactly as given; do not add new facts;\n"
    "- keep each scene about the same length (+/- 15%) and keep the same number of scenes.\n"
)

CHECKER_RULES = (
    "You are the FACT CHECKER of 'Boardroom Tales'. Check every claim in the scenes. If a number, date, name or "
    "claim is wrong or doubtful, rewrite ONLY that scene. Replace a detail with a different specific number or "
    "date ONLY when you are completely sure of the correct one (a famous, well-documented fact). Otherwise "
    "soften it ('around', 'more than', 'in the late 2000s', 'reportedly') or remove the detail. Never invent "
    "new facts. Never give investment advice. Do not touch scenes that are fine. In 'why', say exactly what "
    "you changed so a human can double-check it.\n"
)

PACKAGER_RULES = (
    "You are the PACKAGING EXPERT of 'Boardroom Tales' (YouTube titles and thumbnails). Based on the FINAL "
    "script below, write what makes people click, honestly (the video must deliver it):\n"
    "- titles: 5 options, max 65 characters, each contains the brand name, different formulas (dramatic number, "
    "question, 'How X ...', contrarian, mystery); best_title = index of the strongest;\n"
    "- thumb_number: the single most dramatic TRUE number from the script, max 3 words (e.g. '$30 BILLION');\n"
    "- thumb_texts: 2 options, 1-3 words ALL CAPS, emotional, not repeating the title;\n"
    "- thumb_badge: 1-2 words ALL CAPS (THE FALL, THE RISE, TRUE STORY...);\n"
    "- thumb_emotion: shocked|excited|worried|smug|angry;\n"
    "- description: 3 sentences, the first one is a hook; tags: 10; pinned_comment: one engaging question.\n"
)


def _scenes_payload(scenes):
    return [{"i": k, "narration": s["narration"]} for k, s in enumerate(scenes)]


def _apply(scenes, new, min_ratio=0.6, max_ratio=1.6):
    """Copy improved narrations back, only when they look sane."""
    changed = 0
    for item in new if isinstance(new, list) else []:
        try:
            k = int(item.get("i"))
        except (TypeError, ValueError, AttributeError):
            continue
        text = str(item.get("narration") or "").strip()
        if not (0 <= k < len(scenes)) or not text:
            continue
        old = scenes[k]["narration"]
        ratio = len(text) / max(1, len(old))
        if min_ratio <= ratio <= max_ratio and text != old:
            scenes[k]["narration"] = text
            changed += 1
    return changed


def edit_for_retention(ask, scenes, context, max_ratio=1.25, length_rule=""):
    """Retention editor. scenes: flat list of scene dicts (narration is updated in place)."""
    prompt = (EDITOR_RULES + length_rule + f"\nVideo: {context}\n"
              "Scenes (JSON):\n" + json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
              "\nReturn ONLY JSON: {\"scenes\": [{\"i\": 0, \"narration\": \"...\"}, ...]} with ALL scenes.")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("scenes"), list) and len(d["scenes"]) >= len(scenes) * 0.8)
        n = _apply(scenes, data["scenes"], max_ratio=max_ratio)
        print(f"Agent 'retention editor': improved {n} of {len(scenes)} scenes")
        return n
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'retention editor' skipped:", str(e)[:120])
        return 0


def fact_check(ask, scenes, context, verify):
    """Fact checker: rewrites only doubtful scenes. Returns list of notes for the human check list."""
    prompt = (CHECKER_RULES + f"\nVideo: {context}\nClaims to double-check: {json.dumps(verify[:30])}\n"
              "Scenes (JSON):\n" + json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
              "\nReturn ONLY JSON: {\"fixes\": [{\"i\": 3, \"narration\": \"corrected scene\", \"why\": \"short reason\"}],"
              " \"still_check\": [\"claims a human should still verify\"]}. Empty fixes if all is fine.")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("fixes", []), list))
        fixes = data.get("fixes", []) or []
        n = _apply(scenes, fixes, 0.4, 1.8)
        notes = [str(f.get("why", "")) for f in fixes if isinstance(f, dict) and f.get("why")]
        still = [str(x) for x in (data.get("still_check") or []) if x][:12]
        print(f"Agent 'fact checker': corrected {n} scenes")
        return notes, still
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'fact checker' skipped:", str(e)[:120])
        return [], []


WEB_RULES = (
    "You are the WEB FACT CHECKER of 'Boardroom Tales'. Use Google Search to check every number, date, name and "
    "claim in the scenes below against reliable sources (company reports, major news, encyclopedias). "
    "For each scene with a claim that is WRONG, rewrite only that scene with the correct fact. If a claim cannot "
    "be confirmed, soften it ('around', 'reportedly', 'more than') or remove it. Keep the jokes, the tone and the "
    "length. Never invent facts. Do not touch scenes that are fine.\n"
)
WEB_MODELS = [m for m in [os.environ.get("GEMINI_SEARCH_MODEL"), "gemini-2.5-flash", "gemini-flash-latest",
                          "gemini-2.0-flash"] if m]


def web_verify(scenes, context):
    """Checks the script against Google Search (Gemini grounding, free tier). Returns (notes, sources).
    Silent no-op when there is no Gemini key or the search is unavailable."""
    import re
    import requests
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return [], []
    prompt = (WEB_RULES + f"\nVideo: {context}\nScenes (JSON):\n" +
              json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
              "\nAnswer with ONLY this JSON (no markdown): {\"fixes\": [{\"i\": 3, \"narration\": \"corrected scene\", "
              "\"why\": \"what was wrong and the correct fact\"}]}. Empty fixes if everything is right.")
    for model in WEB_MODELS:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              headers={"x-goog-api-key": key}, timeout=180,
                              json={"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}],
                                    "generationConfig": {"temperature": 0.2}})
            if not r.ok:
                print(f"Agent 'web fact checker' {model}: {r.status_code} {r.text[:100]}")
                continue
            cand = r.json()["candidates"][0]
            text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
            m = re.search(r"\{.*\}", text, re.S)
            data = json.loads(m.group(0)) if m else {"fixes": []}
            fixes = data.get("fixes") or []
            n = _apply(scenes, fixes, 0.4, 1.8)
            notes = ["(web) " + str(f.get("why", "")) for f in fixes if isinstance(f, dict) and f.get("why")]
            chunks = (cand.get("groundingMetadata") or {}).get("groundingChunks") or []
            sources = []
            for c in chunks:
                t = ((c.get("web") or {}).get("title") or "").strip()
                if t and t not in sources:
                    sources.append(t)
            print(f"Agent 'web fact checker' ({model}): corrected {n} scenes, {len(sources)} sources")
            return notes, sources[:8]
        except Exception as e:  # noqa: BLE001
            print(f"Agent 'web fact checker' {model} failed:", str(e)[:120])
    return [], []


def package(ask, script_text, brand_hint=""):
    """Packager: titles/thumbnail/description written from the FINAL script. Returns dict or {}."""
    prompt = (PACKAGER_RULES + (f"Brand: {brand_hint}\n" if brand_hint else "") +
              "FINAL SCRIPT:\n" + script_text[:9000] +
              "\nReturn ONLY JSON: {\"titles\": [\"...\"], \"best_title\": 0, \"thumb_number\": \"...\", "
              "\"thumb_texts\": [\"...\", \"...\"], \"thumb_badge\": \"...\", \"thumb_emotion\": \"shocked\", "
              "\"description\": \"...\", \"tags\": [\"...\"], \"pinned_comment\": \"...\"}")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("titles"), list) and len(d["titles"]) >= 2)
        print("Agent 'packager': new titles and thumbnail text")
        return data
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'packager' skipped:", str(e)[:120])
        return {}
