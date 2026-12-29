"""The 'agent team': specialised AI reviewers that improve a script before it is rendered.

  Writer (main.py / long_video.py) -> Retention editor -> Fact checker -> Packager

Each agent gets one clear job. Every agent is optional: if it fails or returns something odd,
the pipeline keeps the previous version, so a bad answer can never break a video."""
import json
import re
import time
import os

import ear
import search_desk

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

TITLE_FRAMES = (
    "A title is a CONCRETE STORY PROMISE about one surprising thing in THIS story, never a vague label. "
    "Frames that beat the average on YouTube in 2026 (vidIQ study of 4M videos): 'How X turned A into B', "
    "'Inside X's ...', 'The ... nobody saw coming / nobody knows', 'How X did <surprising concrete thing>', "
    "a specific superlative ('The worst deal in toy history'), a time span ('In 18 months ...'), 'Why X banned "
    "/ refused / never ...'. The brand name sits EARLY and NATURALLY inside the sentence ('How LEGO ...', "
    "'Inside Nokia's ...', 'Why Crocs ...') - never glued in front of a phrase like 'Nike The ...'. "
    "Never end a title with a question mark (question titles do ~18 % worse); never vague words like Secret, "
    "Empire, Money Machine, Giant, Everything, Game-Changer, Redefine, Could; at most ONE number, with what it "
    "counts. Good: 'How LEGO Turned a Near-Bankruptcy Into a Toy Empire Comeback' is still too vague - better "
    "'How LEGO Was Saved by a Movie Nobody Wanted to Make'; 'Inside Nokia's Meeting That Laughed at the iPhone'.\n"
    "Two frames carried the business videos with 10 million views on the biggest 3D channel: '<Brand>'s $2 Billion Mistake' and 'The "
    "<thing> That <huge consequence>'. Use one of them when the research really holds the sum or the consequence.\n"
    "The strongest titles put two TRUE things side by side that do not seem to belong together, so the reader has "
    "to know how: 'Why Parents Paid $300 for a $35 Furby', 'The Record Label That Rejected the Beatles', 'Why "
    "Lamborghini Started With Tractors', 'Yahoo Said No to Buying Google for $1 Million'. Words a 13-year-old "
    "uses. Say the thing people KNOW (the toy, the app, the drink), not an unknown parent company. The title may "
    "sound impossible, but the video must prove every word of it.\n"
    "When the story explains an everyday thing instead of one brand, the thing takes the place of the brand, and the title asks what everybody "
    "has wondered for a second, as a statement: 'Why Movie Theaters Need You to Buy Popcorn', 'Why Airlines Sell More Tickets Than Seats', 'The Real Reason "
    "Shopping Carts Got So Big'.\n"
    "When the story is about something strange a person did, the title names the strange act and keeps the reason back: 'The Man Who Bought 12,000 "
    "Puddings', 'Why a Town Paid for Rat Tails', 'He Put Guards Around His Potatoes'.\n"
)

# An invented story, only to show the rhythm: one object, one want, one obstacle, dry jokes that come out of the
# events, a question, the everyday explanation, an ending that closes the circle. (Rehearsals of 22 Dec 2026: with
# rules alone the writer produced lists of facts.)
RHYTHM = (
    "THIS IS THE RHYTHM (an INVENTED story - copy its flow, never its facts or phrases):\n"
    "\"Nobody wanted the chair. Not the shops, not the critics, not even the man who paid for it. In 1968 a small "
    "furniture maker named Aldo Brandt built a chair with three legs, because the fourth one cost too much. Eleven "
    "shops sent it back. One of them added a drawing of a fourth leg. So Brandt did the only thing he could still "
    "afford: he gave the chairs to a school, for free. That should have been the end. But a chair with three legs "
    "does something a normal chair cannot. It never wobbles. The teachers noticed. Then a hospital asked for two "
    "hundred. So why did every shop miss it? You see, they had judged the chair in a quiet showroom, on a perfectly "
    "flat floor. The school had a real floor. By 1975 one school in four sat on a Brandt chair. The shops called "
    "again. This time, Brandt sent them the drawing.\"\n"
    "Notice: every sentence makes you want the next one, people do things, no sentence is a summary, no big words "
    "('phenomenon', 'iconic', 'frenzy', 'status symbol').\n")

PACKAGER_RULES = (
    "You are the PACKAGING EXPERT of 'Boardroom Tales' (YouTube titles and thumbnails). Based on the FINAL "
    "script below, write what makes people click, honestly (the video must deliver it):\n"
    "- titles: 5 options, 40-65 characters, each contains the brand name, each a different frame; "
    "best_title = index of the strongest. " + TITLE_FRAMES +
    "- thumb_number: the single most dramatic TRUE number from the script WITH what it counts, max 3 words "
    "(e.g. '$30 BILLION', '2.4M BOOKLETS' - never a bare '2.4M');\n"
    "- thumb_texts: 2 options, 1-3 words ALL CAPS naming a concrete thing of the story (an object, a deal, a "
    "mistake: 'A FREE BOOKLET', 'ONE TYPO', 'SOLD FOR $1'), not repeating the title; never adjectives like "
    "UNSTOPPABLE, LEGENDARY, SHOCKING;\n"
    "- thumb_badge: 1-2 words ALL CAPS (THE FALL, THE RISE, TRUE STORY...);\n"
    "- thumb_emotion: shocked|excited|worried|smug|angry;\n"
    "- description: 4 short sentences a friend would write. 1: the strangest true fact of the story, with the famous "
    "name in it (only this line shows before 'more', so it must make people curious). 2: what was at stake. "
    "3: what the viewer will understand at the end, without giving the ending away. 4: an easy question to answer "
    "in the comments. Plain words, no hype, no 'in this video'; tags: 10; pinned_comment: one engaging question.\n"
    "- every number in titles and thumbnail texts must appear in the script (or the verified fact sheet); never "
    "invent or round up a number; never put the channel name in a title.\n"
)


def _scenes_payload(scenes):
    return [{"i": k, "narration": s["narration"]} for k, s in enumerate(scenes)]


def _apply(scenes, new, min_ratio=0.6, max_ratio=1.6, add_words=0):
    """Copy improved narrations back, only when they look sane. add_words: a short line may also grow by
    this many words (a joke on a 12-word line doubles its length but is still fine)."""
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
        # fact fixes on very short lines may need more words; the length-tight editor keeps its own limit
        hi = max_ratio if (len(old) >= 90 or max_ratio < 1.5) else max(max_ratio, 140 / max(1, len(old)))
        grows_ok = ratio <= hi or (add_words and len(text.split()) <= len(old.split()) + add_words)
        if min_ratio <= ratio and grows_ok and len(text) < 600 and text != old:
            scenes[k]["narration"] = text
            changed += 1
    return changed


def shorten(ask, scenes, max_words):
    """Cuts the script to max_words in total (Shorts that are too long lose viewers before the end)."""
    total = sum(len(s["narration"].split()) for s in scenes)
    if total <= max_words:
        return 0
    prompt = (f"Shorten this YouTube Short script to AT MOST {max_words} words in total (now {total}). Keep the "
              "same number of scenes, the hook, every key number, the best jokes and the ending. Cut whole side "
              "details first, not little words: every line must stay a natural, grammatical sentence a narrator "
              "would say out loud - never telegraph style like 'Execs wanted flagship, crammed battery, ignited'. "
              "Keep the cause and effect clear. Do not add anything new.\nScenes (JSON):\n" +
              json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
              "\nReturn ONLY JSON: {\"scenes\": [{\"i\": 0, \"narration\": \"...\"}, ...]} with ALL scenes.")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("scenes"), list) and len(d["scenes"]) >= len(scenes) - 1)
        n = _apply(scenes, data.get("scenes"), 0.3, 1.0)
        new_total = sum(len(s["narration"].split()) for s in scenes)
        print(f"Agent 'editor': shortened {total} -> {new_total} words")
        return n
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Shortening skipped:", str(e)[:100])
        return 0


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


def fact_check(ask, scenes, context, verify, sheet=""):
    """Fact checker: rewrites only doubtful scenes. Returns list of notes for the human check list.
    With a verified fact sheet it checks the scenes against the sheet instead of its own memory."""
    rules = CHECKER_RULES if not sheet else (
        "You are the FACT CHECKER of 'Boardroom Tales'. The scenes must agree with the VERIFIED FACT SHEET below. "
        "Rewrite ONLY a scene that contradicts the sheet, uses a number without its context (when/where/what), "
        "uses a number with a DIFFERENT MEANING than on the sheet (the sheet says a park cost $3.5B, the scene "
        "calls the company a '$3.5B empire'), or states a specific detail that is not on the sheet, such as an "
        "invented event, reaction, quote or result (then soften or remove that detail). A SIZE COMPARISON the sheet "
        "does not make ('enough to fill every American mailbox', 'one for every family in the country', 'stacked "
        "to the moon') must be true by simple arithmetic; if you cannot show it is, remove it. Invented SCENE COLOUR "
        "counts too: a room, a sound, the weather, a clock, a mood, half-empty shelves, what someone stared at - "
        "if the sheet does not say it, rewrite the line to what the sheet does say (jokes and irony may stay, "
        "as long as they claim no new fact). Do not use "
        "your memory to change facts that are on the sheet. Keep jokes, tone and length.\n" + sheet)
    prompt = (rules + f"\nVideo: {context}\nClaims to double-check: {json.dumps(verify[:30])}\n"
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


# ---------------------------------------------------------------- topic scout (never repeat, pick the strongest story)
_STOP = {"the", "and", "how", "why", "what", "with", "from", "that", "this", "into", "their", "they", "was", "were",
         "story", "rise", "fall", "comeback", "company", "brand", "billion", "million", "almost", "became", "made",
         "lost", "built", "big", "mistake", "gamble", "rivalry", "numbers", "hidden", "machine", "future", "a", "of",
         "to", "in", "on", "for", "its", "it's", "an", "by", "vs", "versus", "who", "when"}


def _words(text):
    import re
    return {w for w in re.findall(r"[a-z0-9']+", str(text).lower()) if len(w) > 2 and w not in _STOP}


def used_digest(used, limit=6000):
    """The whole history (newest first) in a compact form for the prompt, so nothing repeats even after
    a year of daily videos."""
    out, total = [], 0
    for t in reversed([str(x) for x in used if x]):
        if total + len(t) + 2 > limit:
            break
        out.append(t)
        total += len(t) + 2
    return "; ".join(out) or "(none yet)"


def is_repeat(topic, brand, used, brand_window=45):
    """True when the story was told before (word overlap), or the same brand was used very recently."""
    tw = _words(topic) | _words(brand)
    b = str(brand or "").lower().strip()
    for k, old in enumerate(reversed([str(x) for x in used if x])):
        ow = _words(old)
        if tw and ow and len(tw & ow) / max(1, min(len(tw), len(ow))) >= 0.75:
            return True
        if b and len(b) > 2 and k < brand_window and b in old.lower():
            return True
    return False


def _yt_hint(recent):
    try:
        import yt_trends  # noqa: PLC0415
        return yt_trends.hint(recent)
    except Exception as e:  # noqa: BLE001
        print("YouTube trend hint skipped:", str(e)[:80])
        return ""


SCOUT_RULES = (
    "You are the STORY SCOUT of 'Boardroom Tales', an animated channel of true business and brand stories told "
    "with dry humor (like the top cartoon-story channels). Suggest 8 DIFFERENT candidate stories for the angle "
    "below. Great picks: a brand almost everyone knows, a surprising true twist, a clear villain or mistake, a "
    "dramatic number, a funny real detail, and facts that are well documented. Avoid anything in the used list "
    "(same story) and avoid the same brands as the most recent entries.\n"
    "The audience is in the US, UK, Canada and Australia: prefer brands and stories they know and care about "
    "(American and European companies, global brands).\n"
    "Each topic must be ONE specific moment, decision, bet or mistake that a viewer can picture - not a whole "
    "company history. Bad: 'The Rise of LEGO: From Carpentry to Empire', 'The History of Zoom'. Good: 'The Toy "
    "Company That Almost Died From Too Many Ideas', 'Why Blockbuster Laughed Netflix Out of the Room', 'The Typo "
    "That Named Google'.\n"
    "What the biggest 3D story channel shows (measured Dec 2026): its business videos with 10 to 13 million views are all a brand the "
    "whole world knows plus ONE mistake with a huge consequence (a contest that went wrong, a recall that cost billions); the strange "
    "true story behind a famous logo or a famous origin story that is not true got 4 to 5 million; a company that only one region "
    "knows, told as an 'empire', got 1 million. So look first for stakes: money, a whole company, a reputation lost or saved in one "
    "moment. Never pick a story that this channel or another one is known for only to repeat it.\n"
    "Only stories famous enough to be in Wikipedia (the company's article or the story's own article): never a "
    "small anecdote you are not sure really happened ('a wrong barcode', 'a wrong-turn road trip', 'a silly ad "
    "that sparked a boom'). Every candidate the researcher cannot confirm costs a day's quota. Put a year in "
    "the topic only when you are sure of it (a wrong year makes a true story fail the check).\n"
)
_GENERIC = re.compile(r"\b(rise of|'s rise|history of|story of|evolution of|journey|from .{3,40} to |the numbers|"
                      r"meteoric|explained|overview|global expansion|global giant|toy empire|to global)\b", re.I)


def scout_candidates(ask, used, angle, kind="Short", niche="business"):
    """Returns NEW candidate stories ranked best first: [{'topic', 'brand', 'hook'}]."""
    import trends
    recent = [str(u).split(" - ")[0] for u in used[-12:]]
    import comments
    import strategy
    prompt = (SCOUT_RULES + strategy.scout_hint(niche) + trends.hint(recent) + _yt_hint(recent) + comments.hint(recent) +
              f"Format: YouTube {kind}.\nAngle: {angle}\nUsed (newest first): {used_digest(used)}\n"
              "Score each candidate 1-10 on: fame (how many people know the brand), twist (how surprising), "
              "funny (real absurd detail), stakes (how much was lost or won), facts (how well documented, be strict).\n"
              "Return ONLY JSON: {\"candidates\": [{\"topic\": \"short story title\", \"brand\": \"...\", "
              "\"hook\": \"first sentence of the video\", \"fame\": 8, \"twist\": 7, \"funny\": 6, \"stakes\": 8, \"facts\": 9}]}")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("candidates"), list) and len(d["candidates"]) >= 3)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'story scout' skipped:", str(e)[:120])
        return []
    ranked = []
    for c in data.get("candidates", []):
        if not isinstance(c, dict) or not c.get("topic"):
            continue
        if is_repeat(c.get("topic"), c.get("brand"), used):
            continue
        try:
            facts = float(c.get("facts", 5) or 0)
            sc = (float(c.get("fame", 5)) * 1.2 + float(c.get("twist", 5)) + float(c.get("funny", 5)) * 0.8
                  + float(c.get("stakes", 5) or 5) * 0.8 + facts * 1.5)
        except (TypeError, ValueError):
            continue
        if facts < 6:
            continue  # shaky facts = risk of mistakes on screen
        if _GENERIC.search(str(c["topic"])):
            sc -= 6  # a whole-history topic makes a list, not a story
        ranked.append((sc, {"topic": str(c["topic"]), "brand": str(c.get("brand", "")),
                            "hook": str(c.get("hook", ""))}))
    ranked.sort(key=lambda x: -x[0])
    if ranked:
        print("Agent 'story scout':", "; ".join(f"{c['brand']} - {c['topic']} ({s:.0f})" for s, c in ranked[:4]))
    else:
        print("Agent 'story scout': no new candidate passed")
    return [c for _, c in ranked]


WEB_RULES = (
    "You are the WEB FACT CHECKER of 'Boardroom Tales'. Use Google Search to check every number, date, name and "
    "claim in the scenes below against reliable sources (company reports, major news, encyclopedias). "
    "For each scene with a claim that is WRONG, rewrite only that scene with the correct fact. If a claim cannot "
    "be confirmed, soften it ('around', 'reportedly', 'more than') or remove it. Keep the jokes, the tone and the "
    "length. Never invent facts. Do not touch scenes that are fine.\n"
)
_GEMINI_CACHE = {}


def gemini_models(key, preferred=()):
    """Gemini model names that exist TODAY: the preferred ones that are still listed, then the newest
    'flash' models found. Google retires model names every few months; this keeps working when they do."""
    if "list" not in _GEMINI_CACHE:
        found = []
        try:
            import requests
            r = requests.get("https://generativelanguage.googleapis.com/v1beta/models", params={"pageSize": 200},
                             headers={"x-goog-api-key": key}, timeout=30)
            if r.ok:
                for m in r.json().get("models", []):
                    name = m.get("name", "").split("/")[-1]
                    if "generateContent" in (m.get("supportedGenerationMethods") or []) and "flash" in name \
                            and not any(x in name for x in ("image", "tts", "audio", "live", "thinking", "exp")):
                        found.append(name)
        except Exception as e:  # noqa: BLE001
            print("Gemini model list failed:", str(e)[:80])

        def ver(n):
            import re
            m = re.search(r"(\d+(?:\.\d+)?)", n)
            return (float(m.group(1)) if m else 0, "lite" not in n, "preview" not in n)
        _GEMINI_CACHE["list"] = sorted(set(found), key=ver, reverse=True)
    found = [f for f in _GEMINI_CACHE["list"] if not re.match(r"gemini-(?:1\.|2\.)", f)]  # retired families
    ranked = [p for p in preferred if p and (not found or p in found)]
    ranked += [f for f in found if f not in ranked]
    return (ranked or [p for p in preferred if p] or GEMINI_FALLBACK)[:5]


# Only a model named by hand comes first; otherwise the newest 'flash' models Google lists today. (The old
# 2.5/2.0 names are gone for new keys since 1 Dec 2026 and answered 429, which once switched Gemini off.)
WEB_MODELS = [os.environ.get("GEMINI_SEARCH_MODEL")]
GEMINI_FALLBACK = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-flash-latest"]  # if the model list fails
GROUND_STATE = {"off": False}  # Google Search grounding: paid keys only for Gemini 3 (seen 17 Dec 2026)


GROUND_LOG = []  # what the grounded (Google Search) calls answered, for the run log / probe
GEMINI_STATE = {"dead": False, "models": set()}  # free quotas are per model: a used-up model is skipped,
GEMINI_DEAD_AFTER = 3                             # the whole key only after 3 models are used up


def gemini_quota_gone(status, text, model=None):
    if status == 429 and ("exceeded your current quota" in text or "RESOURCE_EXHAUSTED" in text):
        GEMINI_STATE["models"].add(model or "?")
        if len(GEMINI_STATE["models"]) >= GEMINI_DEAD_AFTER or model is None:
            if not GEMINI_STATE["dead"]:
                print("Gemini: key is out of quota, skipping Gemini for the rest of this run")
            GEMINI_STATE["dead"] = True
        else:
            print(f"Gemini: {model} is used up today, trying the next model")
        return True
    return False


def grounded(prompt, temperature=0.2):
    """Gemini with Google Search grounding (free tier). Returns (text, sources, model) or (None, [], None).
    sources = [{'title', 'uri'}] of the pages Google found."""
    import requests
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        GROUND_LOG.append("no GEMINI_API_KEY")
        return None, [], None
    if GEMINI_STATE["dead"] or GROUND_STATE["off"]:
        return None, [], None
    for model in gemini_models(key, WEB_MODELS):
        if model in GEMINI_STATE["models"]:
            continue
        if GEMINI_STATE["dead"]:
            break
        for attempt in range(2):
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  headers={"x-goog-api-key": key}, timeout=90,
                                  json={"contents": [{"parts": [{"text": prompt}]}],
                                        "tools": [{"google_search": {}}],
                                        "generationConfig": {"temperature": temperature}})
            except Exception as e:  # noqa: BLE001
                GROUND_LOG.append(f"{model}: {str(e)[:120]}")
                break
            if r.status_code == 429 and ("exceeded your current quota" in r.text or "RESOURCE_EXHAUSTED" in r.text):
                # the SEARCH tool is refused (free keys get none on Gemini 3), not the model: plain Gemini still
                # works, so the model is NOT marked used up; grounding is simply off for the rest of the run
                GROUND_STATE["off"] = True
                GROUND_LOG.append(f"{model}: Google Search grounding refused (free key) - skipped this run")
                print("Gemini: Google Search grounding is not available on this key - the Wikipedia checks stay")
                return None, [], None
            if r.status_code in (429, 503) and attempt == 0:
                time.sleep(8)
                continue
            if not r.ok:
                detail = r.text[:200]
                try:  # which quota was hit (helps tell 'used up today' from 'not available on this key')
                    for d in r.json().get("error", {}).get("details", []):
                        for v in d.get("violations", []) or []:
                            detail = f"{v.get('quotaMetric', '')} {v.get('quotaId', '')} limit={v.get('quotaValue', '?')}"
                except ValueError:
                    pass
                GROUND_LOG.append(f"{model}: {r.status_code} {detail}")
                break
            try:
                cand = r.json()["candidates"][0]
            except (KeyError, IndexError, ValueError):
                GROUND_LOG.append(f"{model}: no candidates {r.text[:150]}")
                break
            text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
            if not text.strip():
                GROUND_LOG.append(f"{model}: empty answer ({cand.get('finishReason')})")
                break
            sources = []
            for c in (cand.get("groundingMetadata") or {}).get("groundingChunks") or []:
                web = c.get("web") or {}
                t = (web.get("title") or "").strip()
                if t and t not in [s["title"] for s in sources]:
                    sources.append({"title": t, "uri": web.get("uri", "")})
            GROUND_LOG.append(f"{model}: ok, {len(sources)} sources")
            return text, sources, model
    return None, [], None


def _json_in(text):
    import re
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    raw = m.group(0)
    try:
        return json.loads(raw)
    except ValueError:
        try:
            return json.loads(re.sub(r",\s*([}\]])", r"\1", raw))
        except ValueError:
            return None


RESEARCH_RULES = (
    "You are the RESEARCHER of 'Boardroom Tales'. Use Google Search. Decide if the story below is REAL and "
    "well documented by reliable sources (company reports, major news, encyclopedias). If it is real, collect "
    "the facts a scriptwriter needs, each with the exact numbers and dates the sources report. Every fact must be "
    "a complete sentence that keeps its context: WHEN, WHERE and of WHAT the number is (e.g. 'In its first year "
    "in North America the Genesis sold under 500,000 units', not 'The Genesis sold under 500,000 units'). Also collect 2-4 "
    "true details that are funny, ironic or surprising (the channel uses dry humor built on real facts). If the "
    "story as described is not real, mostly rumor, or the key numbers cannot be found, answer real=false.\n"
)


# ---------------------------------------------------------------- Wikipedia research (free, no key, no quota)
WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKI_HEADERS = {"User-Agent": "BoardroomTalesBot/1.0 (https://denizg0402-gif.github.io/boardroom-tales/)"}


def _wiki(params, tries=3):
    """Wikipedia API call; a busy answer (429/5xx) or a dropped connection is tried again after a pause,
    so one hiccup never turns a true story into 'not supported'."""
    import requests
    last = None
    for k in range(tries):
        try:
            r = requests.get(WIKI_API, params=dict(params, format="json", formatversion=2), headers=WIKI_HEADERS,
                             timeout=30)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"{r.status_code} busy")
            r.raise_for_status()
            return r.json()
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
            last = e
            transient = "busy" in str(e) or isinstance(e, (requests.ConnectionError, requests.Timeout))
            if not transient or k == tries - 1:
                raise
            time.sleep(2 + 3 * k)
    raise last


def _n_facts(kind):
    return "15-20" if "long" in str(kind).lower() else "8-12"


_FILLER = {"how", "why", "the", "a", "an", "and", "of", "to", "that", "with", "its", "it", "epic", "disaster",
           "unexpected", "secret", "untold", "story", "true", "incredible", "shocking", "insane", "crazy", "via",
           "darkest", "hour", "giant", "led", "brought", "back", "saved", "company", "near-death", "modern",
           "real", "gold", "mine", "behind", "every", "sauce", "made", "billions", "fortune", "overnight", "code",
           "move", "one", "big", "bet", "genius", "trick", "hidden", "behind", "inside", "rise", "fall"}


WIKI_HINT = {}  # topic -> its Wikipedia article (set for seed stories)


def exact_titles(topic, brand_words, most=2):
    """Wikipedia articles whose title is a run of words in the topic ('Samsung Galaxy Note 7' inside 'The 2016
    Samsung Galaxy Note 7 Battery Crisis'); search ranking sometimes buries them under 'Note 3 Neo'."""
    quoted = [q.strip() for q in re.findall(r"[‘“\"']([^‘’“”\"']{3,40})[’”\"']", str(topic))]
    toks = [t.strip("'‘’“”:,.!?\"()") for t in str(topic).replace("’s", "").replace("'s", "").split()]
    toks = [t for t in toks if t]
    cands = list(dict.fromkeys(quoted))  # a quoted name ('Red Bull Stratos', 'New Coke') is checked as is
    for n in range(6, 1, -1):
        for k in range(0, len(toks) - n + 1):
            run = " ".join(toks[k:k + n])
            if any(w in run.lower() for w in brand_words) and run not in cands:
                cands.append(run)
    if not cands:
        return []
    try:
        pages = _wiki({"action": "query", "titles": "|".join(cands[:50]), "redirects": 1}).get("query", {})
    except Exception:  # noqa: BLE001
        return []
    named = {q.lower() for q in quoted}
    found = [p["title"] for p in pages.get("pages", []) if not p.get("missing") and "title" in p
             and (any(w in p["title"].lower() for w in brand_words) or p["title"].lower() in named)
             and "(disambiguation)" not in p["title"]]
    found.sort(key=len, reverse=True)
    out = []
    for t in found:
        if t not in out:
            out.append(t)
    return out[:most]


def wiki_text(topic, brand, limit=10000):
    """Text of the Wikipedia articles that best match the story: the most relevant sections first
    (history, controversies, finances). Returns (text, sources)."""
    import re
    titles = []
    bw = [w for w in _words(brand)] or list(_words(topic))[:1]
    # the story's own article first ('Samsung Galaxy Note 7'), then the company's: searching the brand first
    # filled the list with 'Samsung', 'Samsung Electronics', 'Samsung Galaxy' and the story was 'not supported'
    core = " ".join(w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9'&.-]*", str(topic))
                    if w.lower().strip("'s") not in _FILLER)
    about_brand = not bw or any(w in _words(topic) for w in bw) or not (titles or WIKI_HINT.get(topic))
    # (query, fill the list up to, the brand must be in the TITLE): the story searches only take articles
    # named after the brand ('Google Ads'), never 'Cryptocurrency' or 'MC Hammer' that merely mention it
    plan = [(f"{brand} {core}", 2, True), (core, 2, True), (brand, 4, False)]
    if WIKI_HINT.get(topic):
        titles.append(WIKI_HINT[topic])  # a seed story knows its own article
    titles += [t for t in exact_titles(topic, bw) if t not in titles]  # 'Samsung Galaxy Note 7' when named
    for q, upto, strict in plan:
        if len(titles) >= upto:
            continue
        if not str(q).strip():
            continue
        if titles and not about_brand:
            continue  # 'Why Black Friday Is Called Black Friday' (brand: Walmart) got Walmart's revenue as facts
        try:
            hits = _wiki({"action": "query", "list": "search", "srsearch": q, "srlimit": 5})
        except Exception as e:  # noqa: BLE001
            print("Wikipedia search failed:", str(e)[:80])
            return "", []
        for h in hits.get("query", {}).get("search", []):
            t = h["title"]
            hay = re.sub(r"<[^>]+>", "", t + " " + h.get("snippet", "")).lower()
            whole = re.sub(r"[^a-z0-9]+", " ", str(brand).lower()).strip()
            if not strict and whole and whole not in re.sub(r"[^a-z0-9]+", " ", hay.replace("'", "")) \
                    and whole not in re.sub(r"[^a-z0-9]+", " ", hay):
                continue  # 22 Dec: 'CCA and B' brought in 'EOS CCA' and 'California College of the Arts'
            if t in titles or t.startswith("List of") or "(disambiguation)" in t:
                continue
            if any(x in t.lower() for x in ("(film)", "movie", "(video game)", "(album)", "(song)", "season",
                                            "(tv series)", "(novel)", "character")):
                continue  # films, games and songs about the brand crowd out the company's real history
            if bw and not any(w in (t.lower() if strict else hay) for w in bw):
                continue  # must be about this brand
            if len(titles) < upto:
                titles.append(t)
    keys = _words(topic) | _words(brand)
    intros, sections, sources = [], [], []
    for t in titles[:4]:
        try:
            pages = _wiki({"action": "query", "prop": "extracts", "explaintext": 1, "titles": t,
                           "redirects": 1}).get("query", {}).get("pages", [])
        except Exception:  # noqa: BLE001
            continue
        txt = (pages[0].get("extract") if pages else "") or ""
        if len(txt) < 500:
            continue
        title = pages[0].get("title", t)
        parts = re.split(r"\n(?==+ )", txt)
        intros.append(f"### Wikipedia: {title}\n{parts[0][:1800]}")
        skip = ("See also", "References", "External links", "Further reading", "Notes", "Bibliography",
                "In popular culture", "Gallery")
        for p in parts[1:]:
            head = p.strip("= \n").split("\n")[0]
            if head.startswith(skip) or len(p) < 200:
                continue
            score = len(_words(p[:4000]) & keys) * 3 + len(_words(head) & keys) * 5 + \
                (4 if any(w in head.lower() for w in ("history", "crisis", "bankrupt", "decline", "financ",
                                                      "controvers", "revival", "restructur", "litigation")) else 0)
            # the part viewers tell their friends about ('the NSA banned Furbies') used to be cut for length
            score += min(12, 2 * len(set(m.lower() for m in _ODD_FACT.findall(p))))
            sections.append((score, f"[{title}] {p[:3500]}"))
        sources.append({"title": f"Wikipedia: {title}", "uri": "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")})
    # the main article's intro first, then the sections that best match the story, from all articles
    out = intros[:1]
    total = sum(len(x) for x in out)
    for score, p in sorted(sections, key=lambda x: -x[0]):
        if total + len(p) > limit:
            continue
        out.append(p)
        total += len(p)
    return "\n\n".join(out)[:limit], sources


_ODD_FACT = re.compile(r"\b(banned|rejected|refused|turned down|accident\w*|mistake\w*|by chance|rumou?r\w*|secret\w*|"
                       r"stolen|stole|lawsuit|sued|recall\w*|riot\w*|fired|prank|joke|hoax|illegal|smuggl\w*|"
                       r"world record|first ever|only one|nearly|almost|surpris\w*|unexpected\w*|ironic\w*)\b", re.I)
WIKI_RULES = (
    "You are the RESEARCHER of 'Boardroom Tales'. Below is source text from Wikipedia. Using ONLY this text "
    "(not your memory), decide if the story is supported by it, and collect the facts a scriptwriter needs, "
    "each with the exact numbers and dates written in the text. Every fact must be a complete sentence that "
    "keeps its context: WHEN, WHERE and of WHAT the number is (e.g. 'In its first year in North America the "
    "Genesis sold under 500,000 units', not 'The Genesis sold under 500,000 units'). Never merge facts about "
    "different products or years. Put the 3-4 STRANGEST facts first (a ban, a refusal, an accident, a rumour, a "
    "fight): they are the story, sales figures only support it. Also pick 2-4 true details from the text that "
    "are funny, ironic or surprising. If the text does not support the story, answer real=false and, if the "
    "text supports a different strong story about the same brand, put its short title (max 12 words) in "
    "better_story.\n"
)


def wiki_research(ask, topic, brand, kind="Short"):
    text, sources = wiki_text(topic, brand)
    if len(text) < 800:
        return None
    prompt = (WIKI_RULES + f"Story: {topic} (brand: {brand}). Video format: {kind}.\n\nSOURCE TEXT:\n{text}\n\n"
              "Return ONLY JSON: {\"real\": true, \"story\": \"one accurate sentence\", \"facts\": "
              f"[\"{_n_facts(kind)} short facts with numbers and years, copied faithfully from the text\"], "
              "\"funny\": [\"2-4 true details\"], \"better_story\": \"\"}")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("facts", []), list))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'researcher' (Wikipedia) failed:", str(e)[:100])
        return None
    facts = [str(x).strip() for x in (data.get("facts") or []) if str(x).strip()][:22]
    real = bool(data.get("real")) and len(facts) >= 7  # thin research = bland, vague video
    print(f"Agent 'researcher' (Wikipedia): {'SUPPORTED' if real else 'NOT SUPPORTED'} - {topic} "
          f"({len(facts)} facts from {', '.join(s['title'] for s in sources)})")
    return {"real": real, "story": str(data.get("story") or ""), "facts": facts,
            "funny": [str(x).strip() for x in (data.get("funny") or []) if str(x).strip()][:5],
            "sources": sources, "source_text": text, "better": str(data.get("better_story") or ""),
            "model": "wikipedia"}


DIG_RULES = (
    "You are the ARCHIVIST of 'Boardroom Tales'. A scriptwriter needs MANY true details for a 9-minute story, or the "
    "story becomes thin and repeats itself. From the text below (one part of the article) copy out up to 12 facts that "
    "belong to this story: who did what, when, where, why, what it cost, what people said or feared, what went wrong, "
    "small odd details a viewer would retell. Each fact is one complete sentence that makes sense on its own, with "
    "the names, numbers and dates exactly as in the text. Nothing from memory, nothing about other subjects. "
    "Skip lists of products, awards and share-price trivia.\n")


def article_text(pick, limit=60000):
    """The whole Wikipedia article of the story (without references and link lists), paragraph by paragraph."""
    title = str((pick or {}).get("wiki") or "").strip()
    if not title:
        for s in (pick or {}).get("sources") or []:
            m = re.match(r"Wikipedia: (.+)", str(s.get("title") if isinstance(s, dict) else s))
            if m:
                title = m.group(1)
                break
    if not title:
        return ""
    pages = _wiki({"action": "query", "prop": "extracts", "explaintext": 1, "titles": title,
                   "redirects": 1}).get("query", {}).get("pages", [])
    txt = (pages[0].get("extract") if pages else "") or ""
    out, skip = [], False
    for p in re.split(r"\n(?==+ )|\n{2,}", txt):
        m = re.match(r"=+ *(.*?) *=+", p.strip())
        if m:
            skip = m.group(1).startswith(("See also", "References", "External links", "Further reading", "Notes",
                                          "Bibliography", "Gallery", "Awards", "Filmography"))
        if not skip and len(p.strip()) > 60:
            out.append(re.sub(r"[ \t]+", " ", p.strip()))
    return "\n".join(out)[:limit]


def deepen(ask, pick, want=34, parts=4, size=8000):
    """Second research round for long videos: the whole article is read in parts, and every fact taken from it is
    checked by code against its part (numbers and most words must be there). 13 facts for 1,400 words made the
    writers pad and invent; with 30 the story carries itself. Returns the number of facts added."""
    if not pick:
        return 0
    try:
        text = article_text(pick)
    except Exception as e:  # noqa: BLE001
        print("Agent 'archivist': article not available:", str(e)[:80])
        return 0
    if len(text) < 2500:
        return 0
    keys = _words(pick.get("topic")) | _words(pick.get("brand")) | _words(" ".join(pick.get("facts") or []))
    chunks, cur = [], ""
    for p in text.split("\n"):
        if len(cur) + len(p) > size and cur:
            chunks.append(cur)
            cur = ""
        cur += p + "\n"
    chunks.append(cur)
    best = sorted(range(len(chunks)), key=lambda k: -len(_words(chunks[k]) & keys))[:parts]
    have = [_words(f) for f in pick.get("facts") or []]
    new = []
    for k in sorted(best):  # in the order of the article, so the facts stay in the order of the story
        try:
            data = ask(DIG_RULES + f"STORY: {pick.get('topic')} ({pick.get('brand')})\n\nTEXT:\n{chunks[k]}\n\n"
                       'Return ONLY JSON: {"facts": ["...", "..."]}', lambda d: isinstance(d.get("facts"), list))
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print("Agent 'archivist': one part skipped:", str(e)[:80])
            continue
        nums, words = _numbers(chunks[k]), _words(chunks[k])
        for f in data["facts"]:
            f = " ".join(str(f).split())
            w = _words(f)
            if not 6 <= len(f.split()) <= 45 or not _nums_ok(f, nums) or len(w & words) < 0.72 * len(w):
                continue
            if any(len(w & h) >= 0.7 * min(len(w), len(h)) for h in have if h):
                continue
            have.append(w)
            new.append(f)
    new = new[:max(0, want - len(pick.get("facts") or []))]
    pick["facts"] = list(pick.get("facts") or []) + new
    old = str(pick.get("source_text") or "")
    pick["source_text"] = old + "\n\n" + "\n".join(chunks[k] for k in sorted(best) if chunks[k][:200] not in old)
    print(f"Agent 'archivist': {len(new)} more facts from the whole article ({len(text)} characters), "
          f"{len(pick['facts'])} in all")
    return len(new)


def research_story(topic, brand, kind="Short", ask=None):
    """Research of one story BEFORE writing: Google Search (Gemini) when available, Wikipedia otherwise.
    Returns dict {'real', 'story', 'facts', 'funny', 'sources'} or None when no research was possible."""
    g = google_research(topic, brand, kind)
    if g is not None and g["real"]:
        if ask is not None:  # keep the Wikipedia text too: the finished script is checked against it
            w = wiki_text(topic, brand)
            g["source_text"], g["sources"] = w[0], g["sources"] + w[1]
        return g
    if ask is None:
        return g
    w = wiki_research(ask, topic, brand, kind)
    return w if w is not None else g


def google_research(topic, brand, kind="Short"):
    """Google-Search research of one story BEFORE writing. Returns dict
    {'real': bool, 'story', 'facts', 'funny', 'sources'} or None when search is not available."""
    prompt = (RESEARCH_RULES + f"Story: {topic} (brand: {brand}). Video format: {kind}.\n"
              "Answer with ONLY this JSON (no markdown): {\"real\": true, \"story\": \"one accurate sentence\", "
              f"\"facts\": [\"{_n_facts(kind)} short facts with numbers and years\"], "
              "\"funny\": [\"2-4 true funny details\"]}")
    text, sources, model = grounded(prompt)
    if text is None:
        return None
    data = _json_in(text) or {}
    facts = [str(x).strip() for x in (data.get("facts") or []) if str(x).strip()][:22]
    real = bool(data.get("real")) and len(facts) >= 7
    res = {"real": real, "story": str(data.get("story") or ""), "facts": facts,
           "funny": [str(x).strip() for x in (data.get("funny") or []) if str(x).strip()][:5],
           "sources": sources[:8], "model": model}
    print(f"Agent 'researcher' ({model}): {'REAL' if real else 'NOT CONFIRMED'} - {topic} "
          f"({len(facts)} facts, {len(sources)} sources)")
    return res


def wiki_of(sources):
    """'https://en.wikipedia.org/wiki/New_Coke' -> 'New Coke' (the first Wikipedia source), or ''."""
    for s in sources or []:
        m = re.search(r"wikipedia\.org/wiki/([^#?\s]+)", str(s))
        if m:
            import urllib.parse
            return urllib.parse.unquote(m.group(1)).replace("_", " ")
    return ""


def wiki_used(wiki, used):
    """True when this Wikipedia story page was the subject of an earlier video ('[wiki:...]' in history)."""
    w = str(wiki or "").strip().lower()
    return bool(w) and any(f"[wiki:{w}]" in str(u).lower() for u in used)


def choose_story(ask, used, angle, kind="Short", niche="business"):
    """Story scout + researcher: the best NEW candidate that Google Search confirms as real, with its
    verified fact sheet. Returns a pick dict (topic, brand, hook, facts, funny, sources, wiki) or None.
    niche: the shelf the channel strategist chose for today (strategy.py)."""
    # famous, documented stories first (each has its own Wikipedia article), then the AI scout's ideas
    import datetime
    import story_seeds
    for s in story_seeds.candidates(angle, used, is_repeat, datetime.date.today().toordinal(), limit=5,
                                    niche=niche, known_first=kind.startswith("Short")):
        if wiki_used(s["wiki"], used):
            continue
        WIKI_HINT[s["topic"]] = s["wiki"]
        r = research_story(s["topic"], s["brand"], kind, ask)
        if r is None:
            break
        if r["real"]:
            print(f"Agent 'story editor': a seed story ({niche}) - {s['brand']}: {s['topic']}")
            subject = famous_name({"brand": s["brand"], "wiki": s["wiki"], "topic": s["topic"]})
            if s["brand"].lower().split()[0] not in s["topic"].lower() and subject.lower() in s["topic"].lower():
                s = dict(s, brand=subject)  # the story is about Black Friday, so titles and tags are too
            return dict(topic=s["topic"], brand=s["brand"], facts=r["facts"], funny=r["funny"],
                        sources=r["sources"], story=r["story"], source_text=r.get("source_text", ""), verified=True,
                        wiki=s["wiki"], niche=niche, angles=list(s.get("angles") or []))
    cands = scout_candidates(ask, used, angle, kind, niche)
    betters = []
    # first the scout's own candidates (they fit the angle), then the researcher's suggested replacements -
    # never a generic 'rise of / from X to Y' history: that makes a dated list, not a story
    for c in cands[:4]:
        r = research_story(c["topic"], c["brand"], kind, ask)
        if r is None:                      # no research possible today: keep the scout's pick
            print("Agent 'researcher' unavailable:", GROUND_LOG[-1:] or "")
            return dict(c, facts=[], funny=[], sources=[], verified=False)
        if r["real"]:
            wk = wiki_of(r["sources"])
            if wk and wiki_used(wk, used) and not _words(wk) <= _words(c.get("brand", "")) | {"inc", "company"}:
                print(f"Agent 'story editor': '{c['topic'][:60]}' is the same story as an earlier video ({wk})")
                continue
            return dict(c, facts=r["facts"], funny=r["funny"], sources=r["sources"], story=r["story"],
                        source_text=r.get("source_text", ""), verified=True, wiki=wk, niche=niche)
        b = str(r.get("better") or "").strip()
        if (b and len(b) < 120 and not _GENERIC.search(b) and not is_repeat(b, c["brand"], used, brand_window=0)):
            betters.append((c, b))
        elif b:
            print(f"Agent 'researcher': suggested '{b[:70]}' skipped (a general history, not one story)")
    for c, b in betters[:2]:
        r2 = research_story(b, c["brand"], kind, ask)
        if r2 and r2["real"]:
            return dict(c, topic=b, facts=r2["facts"], funny=r2["funny"], sources=r2["sources"],
                        story=r2["story"], source_text=r2.get("source_text", ""), verified=True,
                        wiki=wiki_of(r2["sources"]), niche=niche)
    return None


_LEGAL = re.compile(r"\s*\([^)]*\)|\b(?:inc|llc|ltd|corporation|corp|company|co|limited|group)\b\.?", re.I)


def clean_key_points(chapters, pick):
    """The plan of a long video may only hold numbers from the research (22 Dec rehearsal: 'a 12 % spike in social
    mentions' was invented in the plan, before a single line was written). Returns how many points were dropped."""
    facts = " ".join((pick or {}).get("facts") or []) + " " + str((pick or {}).get("source_text", ""))
    known = _source_numbers(facts)
    if len(known) < 6:
        return 0
    n = 0
    for c in chapters:
        keep = [k for k in c.get("key_points") or [] if _nums_ok(k, known)]
        n += len(c.get("key_points") or []) - len(keep)
        if keep:
            c["key_points"] = keep
        elif c.get("key_points"):  # keep the subject, lose the number
            c["key_points"] = [re.sub(r"\$?\d[\d,.]*\s*(?:%|percent|million|billion|thousand)?", "", k).strip()
                               for k in c["key_points"][:1]]
    if n:
        print(f"Agent 'plan checker': {n} points with numbers that are not in the research were dropped")
    return n


_FULLNAME = re.compile(r"\b([A-Z][a-z]{2,}(?: [A-Z]\.)?) ([A-Z][a-z]{3,})\b")
_NOT_FIRST = set("The This That When After Before Under During While With From And But For New Los San Las Saint Super "
                 "North South East West Great United Royal First Second World General National International American "
                 "British European Black White Red Blue Green Big Old Good Best In On At By As".split())


def introduce_people(scenes, source, name=""):
    """'Six publishers said no, so Potter printed it herself' - who is Potter? The first time a person comes up the
    narrator says the full name the research gives. Returns how many people were introduced."""
    import trends
    taken = {w.lower() for b in trends.BRANDS.values() for w in str(b).split()} | {
        w.lower() for w in re.findall(r"[A-Za-z]+", str(name))}
    count = {}
    for first, last in _FULLNAME.findall(str(source or "")):
        if first.split()[0] not in _NOT_FIRST and first.split()[0].lower() not in taken and last.lower() not in taken and last not in _NOT_FIRST:
            count.setdefault(last, {}).setdefault(first, 0)
            count[last][first] += 1
    n = 0
    for last, firsts in count.items():
        if len(firsts) != 1:  # two people with this surname: do not guess
            continue
        first, times = next(iter(firsts.items()))
        if times < 2:
            continue
        for s in scenes:
            nar = str(s.get("narration", ""))
            m = re.search(rf"\b{last}\b", nar)
            if not m:
                continue
            before = nar[:m.start()].rstrip().split()
            after = nar[m.end():].lstrip().split()
            alone = not before or not before[-1][:1].isupper() or before[-1][-1:] in ".!?,;:" or len(before) == 1 \
                and before[-1].lower() in ("so", "but", "then", "and", "when", "in")
            if alone and not (after and re.match(r"(?:Company|Co|Inc|Corp|and Co|Street|Avenue)\b", after[0])):
                s["narration"] = nar[:m.start()] + f"{first} {last}" + nar[m.end():]
                n += 1
                print(f"Introduced: {first} {last}")
            break
    return n


def famous_name(pick, brand=""):
    """What the viewer calls this story. 'CCA and B', 'Tiger Electronics' and 'Tyco' mean nothing to most people;
    'The Elf on the Shelf', 'Furby' and 'Tickle Me Elmo' do. A well-known company keeps its own name; otherwise
    the story's Wikipedia article is the name."""
    import rig
    import trends
    brand = " ".join(str(brand or (pick or {}).get("brand") or "").split())
    known = {str(b).lower() for b in trends.BRANDS.values()}
    said = str((pick or {}).get("topic") or "").lower().replace("\u2019", "'")
    title = " ".join(_LEGAL.sub("", str((pick or {}).get("wiki") or "")).split())
    if brand and title and said and brand.lower().split()[0] not in said and title.lower() in said:
        return title  # 'Why Black Friday Is Called Black Friday' is not a story about Walmart
    if brand and (brand.lower() in known or rig.brand_colors(brand)):
        return brand
    wiki = " ".join(_LEGAL.sub("", str((pick or {}).get("wiki") or "")).split())
    topic = str((pick or {}).get("topic") or "").lower()
    big = [w for w in re.findall(r"[a-z0-9][a-z0-9'-]*", wiki.lower()) if len(w) >= 3 and w not in _STOP]
    own = [w for w in re.findall(r"[a-z0-9][a-z0-9'-]*", brand.lower()) if len(w) >= 3 and w not in _STOP]
    if (not wiki or len(wiki) > 32 or len(wiki.split()) > 6 or not any(w in topic for w in big)
            or any(w in big for w in own)):
        return brand or wiki
    return wiki


def names_it(text, name):
    """True when the text really says the name (all its main words, whole words: 'self' is not 'elf')."""
    said = {re.sub(r"['’]s$", "", w) for w in re.findall(r"[a-z0-9&][a-z0-9&.'’-]*", str(text or "").lower())}
    said |= {w.strip(".'’") for w in said}
    said |= {w[:-1] for w in said if len(w) > 4 and w.endswith("s")}
    need = [w for w in re.findall(r"[a-z0-9&][a-z0-9&'-]*", str(name or "").lower())
            if w not in ("the", "a", "an", "of", "and", "on", "in", "me")]
    return bool(need) and all(w in said or (w.endswith("s") and w[:-1] in said) for w in need)


def _numbers(text):
    """All numbers in a text, also scaled (2.45 billion -> 2.45 and 2.45e9), for chart checks."""
    import re
    out = set()
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(trillion|billion|million|thousand|bn|m\b|b\b|k\b|%)?",
                         str(text).lower()):
        try:
            v = float(m.group(1).replace(",", ""))
        except ValueError:
            continue
        out.add(v)
        scale = {"trillion": 1e12, "billion": 1e9, "bn": 1e9, "b": 1e9, "million": 1e6, "m": 1e6,
                 "thousand": 1e3, "k": 1e3}.get(m.group(2) or "", 1)
        out.add(v * scale)
    return out


def _chart_key(ch):
    vals = []
    for p in ch.get("points") or []:
        try:
            vals.append(round(float(p[1]), 2))
        except (TypeError, ValueError, IndexError):
            vals.append(str(p))
    return (str(ch.get("type")), tuple(vals))


def drop_repeated_charts(scenes):
    """The same chart twice (the '$31B VALUATION' counter in chapter 1 and again in chapter 7) looks like a
    loop: only the first one stays. Returns how many were dropped."""
    seen, dropped = set(), 0
    for s in scenes:
        ch = s.get("chart")
        if not ch:
            continue
        key = _chart_key(ch)
        if key in seen:
            print(f"Chart dropped (shown before): {ch.get('title')}")
            s["chart"] = None
            dropped += 1
        seen.add(key)
    return dropped


def validate_charts(scenes, pick):
    """A chart is only shown when EVERY number on it is in the verified research, and only once. Charts with
    a number that cannot be found are dropped (the scene is drawn as a normal cartoon scene). Returns the count."""
    repeated = drop_repeated_charts(scenes)
    if not pick or not pick.get("facts"):
        return repeated
    known = _numbers(" ".join(pick["facts"]) + " " + str(pick.get("source_text", "")))
    mult = {"B": 1e9, "M": 1e6, "K": 1e3, "T": 1e12, "%": 1, "": 1}
    dropped = 0
    for s in scenes:
        ch = s.get("chart")
        if not ch:
            continue
        suf = str(ch.get("suffix", "")).strip().upper()[:1]
        ok = True
        for p in ch.get("points") or []:
            try:
                v = float(p[1])
            except (TypeError, ValueError, IndexError):
                ok = False
                break
            cands = {v, v * mult.get(suf, 1)}
            if not any(abs(c - k) <= max(0.015 * abs(k), 1e-9) for c in cands for k in known if k):
                ok = False
                break
        if not ok:
            print(f"Chart dropped (number not in the research): {ch.get('title')} {ch.get('points')}")
            s["chart"] = None
            dropped += 1
    return dropped + repeated


def check_counters(scenes):
    """The last look at one-number charts, after every rewrite: the number must be big enough to be a reveal
    and the narrator must say it in that very scene. (22 Dec 2026: a scene about a secret showed a giant '1' -
    'USA Today #1' - rolling up from 0.45.) Returns how many were dropped."""
    n = 0
    mult = {"B": 1e9, "M": 1e6, "K": 1e3, "T": 1e12}
    for s in scenes:
        ch = s.get("chart")
        if not ch or ch.get("type") != "counter":
            continue
        try:
            v = float(ch["points"][0][1])
        except (TypeError, ValueError, IndexError, KeyError):
            v = 0.0
        unit = (str(ch.get("prefix") or "") + str(ch.get("suffix") or "")).strip()
        said = _numbers(s.get("narration", ""))
        cands = {v, v * mult.get(str(ch.get("suffix") or "").strip().upper()[:1], 1)}
        spoken = any(abs(c - k) <= max(0.015 * abs(k), 1e-9) for c in cands for k in said if k)
        if (abs(v) < 20 and not unit) or not spoken:
            print(f"Counter dropped ({'too small' if spoken else 'never said in this scene'}): {ch.get('title')} "
                  f"{ch.get('points')}")
            s["chart"] = None
            n += 1
    return n


def _nums_ok(text, known):
    """True when every number in text (other than small counts like '3 mistakes') is a known number."""
    import re
    low = str(text).lower()
    for m in re.finditer(r"\$?(\d[\d,]*(?:\.\d+)?)\s*(trillion|billion|million|thousand|bn|b\b|m\b|k\b|%)?",
                         low):
        try:
            v = float(m.group(1).replace(",", ""))
        except ValueError:
            continue
        if v <= 12 and not m.group(2) and "." not in m.group(1):
            continue  # small whole counts ('3 mistakes'); a decimal like '0.88 seconds' is a claim and is checked
        scale = {"trillion": 1e12, "billion": 1e9, "bn": 1e9, "b": 1e9, "million": 1e6, "m": 1e6,
                 "thousand": 1e3, "k": 1e3}.get(m.group(2) or "", 1)
        cands = {v, v * scale}
        if scale == 1 and v.is_integer() and 1500 <= v <= 2100 and "." not in m.group(1) and m.group(2) != "%":
            if v % 10 == 0 and re.match(r"'?s\b", low[m.end(1):m.end(1) + 3]):
                if any(v <= k < v + 10 for k in known):  # 'the 1930s' with 1939 in the research
                    continue
                return False
            if v not in known:  # a YEAR must match exactly: 1941 is not 'about' 1946
                return False
            continue
        if not any(abs(c - k) <= max(0.015 * abs(k), 1e-9) for c in cands for k in known if k):
            return False
    return True


_WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
            "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
            "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "a hundred": 100,
            "one hundred": 100, "half a": 0.5, "a": 1}
_HARMLESS = {24.0, 365.0, 60.0, 100.0}  # '24 hours', '365 days', '60 seconds', '100 percent sure'


def _source_numbers(text):
    """Numbers in the research, also the spelled ones ('two million' -> 2e6, 'the 1930s' -> 1930)."""
    t = str(text or "").lower()
    extra = []
    for w, v in _WORDNUM.items():
        for m in re.finditer(r"\b" + w + r"\s+(trillion|billion|million|thousand)\b", t):
            extra.append(f"{v} {m.group(1)}")
    return _numbers(t + " " + " ".join(extra))


def _audit_view(sentence, known):
    """The sentence as the number audit sees it: ordinals ('20th century', '3rd store'), decades whose years
    are in the research ('the 1930s') and harmless everyday numbers are not claims to check."""
    s = re.sub(r"\b\d+(?:st|nd|rd|th)\b", " ", sentence)

    def decade(m):
        d = int(m.group(1)) * 10
        return " " if any(d <= k < d + 10 for k in known) else m.group(0)
    s = re.sub(r"\b(\d{3})0'?s\b", decade, s)
    for v in _HARMLESS:
        s = re.sub(r"\b" + str(int(v)) + r"\b(?!\s*(?:%|percent|million|billion|thousand|trillion))", " ", s)
    return s


def number_problems(scenes, source):
    """Sentences of the narration with a number or year that is NOT in the research. Returns
    [(scene index, sentence), ...]. Pure code, no AI: the last word on numbers is never a model's opinion."""
    known = _source_numbers(source)
    out = []
    for i, s in enumerate(scenes):
        for sent in ear.SENT.split(str(s.get("narration", "")).strip()):
            if sent and not _nums_ok(_audit_view(sent, known), known):
                out.append((i, sent))
    return out


NUMBER_FIX_RULES = (
    "You are the NUMBERS DESK of 'Boardroom Tales'. Each sentence below contains a number or year that is NOT "
    "in the source text. Rewrite ONLY that sentence so every number in it is exactly as in the source, or say "
    "it without a number ('millions of', 'within a few years') when the source has no such number. Never "
    "calculate new numbers. Keep the meaning, tone and length.\n"
    'Return ONLY JSON: {"fixes": [{"id": 0, "sentence": "the rewritten sentence"}]}\n'
)


def audit_numbers(ask, scenes, source, context=""):
    """EXTRA ACCURACY LAYER (runs last, after every writer): each number the narrator says must be in the
    research. Wrong sentences get one targeted rewrite by the numbers desk; a rewrite is accepted only if the
    code check passes; a sentence that is still wrong is removed (never the scene's only sentence).
    Returns (fixed, removed, unresolved)."""
    known = _source_numbers(source)
    if len(known) < 6:  # no real research to compare with (free writing): nothing to audit against
        print("Agent 'numbers desk': too little research text to audit numbers, skipped")
        return 0, 0, 0
    bad = number_problems(scenes, source)
    if not bad:
        print("Agent 'numbers desk': every number in the narration is in the research")
        return 0, 0, 0
    total_sents = sum(len(ear.SENT.split(str(s.get("narration", "")).strip())) for s in scenes)
    max_remove = max(2, int(total_sents * 0.15))  # more would tear the story apart: then flag, do not cut
    fixes = {}
    if ask is not None:
        listing = "\n".join(f"{k}. {sent}" for k, (_, sent) in enumerate(bad))
        try:
            data = ask(NUMBER_FIX_RULES + f"Video: {context}\nSOURCE TEXT:\n{str(source)[:9000]}\n\n"
                       f"SENTENCES:\n{listing}", lambda d: isinstance(d, dict) and isinstance(d.get("fixes"), list))
            for f in data.get("fixes") or []:
                k = int(f.get("id"))
                new = re.sub(r"\s+", " ", str(f.get("sentence") or "")).strip()
                old = bad[k][1]
                if (new and _nums_ok(_audit_view(new, known), known) and len(new) <= len(old) * 1.4 + 20
                        and new[-1:] in ".!?"):
                    fixes[k] = new
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print("Agent 'numbers desk' failed:", str(e)[:120])
    fixed = removed = unresolved = 0
    for k, (i, sent) in enumerate(bad):
        nar = scenes[i]["narration"]
        if k in fixes and sent in nar:
            scenes[i]["narration"] = nar.replace(sent, fixes[k], 1)
            fixed += 1
            print(f"Agent 'numbers desk': fixed '{sent[:70]}' -> '{fixes[k][:70]}'")
            continue
        parts = ear.SENT.split(nar.strip())
        if len(parts) > 1 and sent in parts and removed < max_remove:
            parts.remove(sent)
            scenes[i]["narration"] = " ".join(parts)
            removed += 1
            print(f"Agent 'numbers desk': removed (number not in the research): {sent[:90]}")
        else:
            unresolved += 1
            print(f"Agent 'numbers desk': could not verify (kept, flagged): {sent[:90]}")
    return fixed, removed, unresolved


# ---------------------------------------------------------------- English copy desk (LanguageTool)
LT_URL = os.environ.get("LANGUAGETOOL_URL", "https://api.languagetool.org/v2/check")
LT_SAFE = {"GRAMMAR", "TYPOS", "CONFUSED_WORDS", "COLLOCATIONS", "MISC", "PUNCTUATION", "CASING"}
LT_SKIP_RULES = {"WHITESPACE_RULE", "UPPERCASE_SENTENCE_START", "EN_QUOTES", "DASH_RULE", "COMMA_PARENTHESIS_WHITESPACE",
                 "EN_UNPAIRED_BRACKETS", "PUNCTUATION_PARAGRAPH_END", "MORFOLOGIK_RULE_EN_US"}


def language_check(scenes, protect="", post=None):
    """ENGLISH COPY DESK: the whole narration goes through LanguageTool (open-source grammar checker, free
    public API) in ONE request. Only safe fixes are applied: one clear suggestion, grammar / wrong-word /
    agreement / repeated-word rules, never a change to a name (capitalised words and words from the research
    are protected - brand names are not typos) or a number. The service being down never stops a video.
    Returns the number of fixes."""
    import requests  # noqa: PLC0415
    post = post or requests.post
    names = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'’-]+", str(protect or ""))}
    texts = [str(s.get("narration", "")) for s in scenes]
    spans, pos = [], 0
    for t in texts:
        spans.append((pos, pos + len(t)))
        pos += len(t) + 2
    full = "\n\n".join(texts)
    if not full.strip():
        return 0
    try:
        r = post(LT_URL, data={"text": full[:19000], "language": "en-US", "level": "default"}, timeout=40)
        if r.status_code != 200:
            print(f"Agent 'copy desk': LanguageTool answered {r.status_code}, skipped")
            return 0
        matches = r.json().get("matches") or []
    except Exception as e:  # noqa: BLE001
        print("Agent 'copy desk': LanguageTool unreachable, skipped:", str(e)[:80])
        return 0
    edits = {}
    for m in matches:
        rule = m.get("rule") or {}
        cat = ((rule.get("category") or {}).get("id") or "").upper()
        reps = [x.get("value") for x in (m.get("replacements") or []) if x.get("value") is not None]
        off, ln = int(m.get("offset", -1)), int(m.get("length", 0))
        if off < 0 or not ln or rule.get("id") in LT_SKIP_RULES or cat not in LT_SAFE or len(reps) != 1:
            continue
        wrong = full[off:off + ln]
        if any(c.isupper() for c in wrong) or wrong.lower() in names or re.search(r"\d", wrong + reps[0]):
            continue  # names, brands and numbers are never 'corrected'
        if cat == "TYPOS" and (len(wrong) < 4 or abs(len(reps[0]) - len(wrong)) > 2):
            continue
        for i, (a0, a1) in enumerate(spans):
            if a0 <= off and off + ln <= a1:
                edits.setdefault(i, []).append((off - a0, ln, reps[0], rule.get("id"), wrong))
    total = 0
    for i, lst in edits.items():
        t = texts[i]
        for off, ln, rep, rid, wrong in sorted(lst, reverse=True):
            t = t[:off] + rep + t[off + ln:]
            total += 1
            print(f"Agent 'copy desk': '{wrong}' -> '{rep}' ({rid})")
        scenes[i]["narration"] = re.sub(r"\s{2,}", " ", t).strip()
    if not total:
        print(f"Agent 'copy desk': the English is clean ({len(matches)} notes, none needed a fix)")
    return total


_QUOTE = re.compile(r"[\"“”]([^\"“”]{8,200})[\"“”]")


def _is_name(q):
    """“Blue Coral”, “Think Different”: a short Title-Case name or slogan in quotes, not something a person
    said (those are checked by the facts desk like any other claim)."""
    w = q.strip(" .,!?").split()
    return 0 < len(w) <= 4 and all(x[:1].isupper() or x[:1].isdigit() or x.lower() in ("of", "the", "and", "a")
                                   for x in w) and not q.rstrip().endswith(("?", "!", "."))


def drop_invented_quotes(scenes, source):
    """A quoted sentence is a claim that someone said exactly this. Quotes the research does not contain
    ('The board answered "We were just looking for a new lease."') are invented: that sentence is removed
    (never the scene's only sentence - then the quote marks go and it is reported). Returns the count."""
    src = re.sub(r"\s+", " ", str(source or "")).lower()
    norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()  # noqa: E731
    src_n = re.sub(r"\s+", " ", norm(src))
    n = 0
    for s in scenes:
        parts = re.split(r"(?:(?<=[.!?])|(?<=[.!?][\"”]))\s+", s["narration"])
        keep = []
        for sent in parts:
            bad = [q for q in _QUOTE.findall(sent) if norm(q) and norm(q) not in src_n and not _is_name(q)]
            if bad:
                n += 1
                print(f"Agent 'standards editor': invented quote removed: {sent[:80]}")
                continue
            keep.append(sent)
        if not keep:  # the whole scene was the quote: keep the words, lose the claim that someone said them
            keep = [re.sub(r"[\"“”]", "", s["narration"])]
        s["narration"] = " ".join(keep).strip()
    return n


def verified_text(text, known):
    """Drops every sentence of a description whose numbers are not in the research or the script (a sum
    worked out by the writer - 'a brick every 0.88 seconds' - is wrong more often than not). Keeps the
    order and the hashtags. Returns the text unchanged when nothing is left."""
    import re
    parts = ear.SENT.split(str(text or "").strip())
    keep = [s for s in parts if _nums_ok(s, known)]
    if len(keep) == len(parts):
        return text
    dropped = [s for s in parts if s not in keep]
    print(f"Agent 'standards editor': description sentences with unchecked numbers removed: {dropped[:2]}")
    return " ".join(keep) if keep else text


ACRONYMS = {"IPO", "CEO", "CFO", "COO", "USA", "US", "UK", "EU", "AI", "TV", "PC", "IBM", "AMD", "BMW", "HP", "GM",
            "LEGO", "NASA", "FBI", "SEC", "KFC", "IKEA", "NFL", "NBA", "FIFA", "NYSE", "MBA", "LLC", "VR", "EV", "AOL",
            "CNN", "BBC", "HBO", "MTV", "DVD", "SUV", "UPS", "AT", "T"}


def _calm_caps(t):
    """'36 BILLION BRICKS: LEGO'S SHOCKING TURNAROUND' -> '36 Billion Bricks: LEGO's Shocking Turnaround'."""
    import re
    letters = [c for c in t if c.isalpha()]
    if not letters or sum(c.isupper() for c in letters) / len(letters) < 0.6:
        return t

    def fix(m):
        w = m.group(0)
        if m.start() > 0 and t[m.start() - 1] in "'’":
            return w.lower()                     # LEGO'S -> LEGO's
        if w.upper() in ACRONYMS:
            return w.upper()
        return w[:1].upper() + w[1:].lower()
    return re.sub(r"[A-Za-z]+", fix, t)


_HYPE_TAIL = re.compile(r"(?:\s*[:\-\u2013\u2014|,]|(?<=[?!]))\s*(?:the\s+)?(?:shocking|unbelievable|insane|crazy|untold|real|hidden|"
                        r"surprising|incredible|wild)\s+(?:truth|story|reason|secret|twist)s?\s*[!?.]*$", re.I)
_HYPE_WORD = re.compile(r"\b(?:shocking|unbelievable|insane|mind[- ]blowing|jaw[- ]dropping)\s+", re.I)
# baity tails that promise a feeling instead of saying what happened (the YouTube "misleading" family)
_HYPE_PHRASE = re.compile(r"\s*[(\[]?(?:[-:\u2013\u2014|,]\s*)?(?:that\s+)?(?:(?:you|you'll|you\s+will)\s+(?:won[’']?t|will\s+not|never)\s+believe"
                          r"(?:\s+what\s+happened(?:\s+next)?)?|(?:will|would)\s+shock\s+you|nobody\s+talks\s+about"
                          r"|gone\s+wrong)[)\]]?\s*[!?.]*$", re.I)


def _dehype(title):
    """'Why Samsung Recalled the Note 7: The Shocking Truth' -> 'Why Samsung Recalled the Note 7'.
    Empty hype makes a title look like clickbait; the specific claim is what earns the click."""
    t = _HYPE_TAIL.sub("", str(title)).strip()
    t = _HYPE_PHRASE.sub("", t).strip()
    t2 = _HYPE_WORD.sub("", t).strip()
    t = t2[0].upper() + t2[1:] if len(t2) >= 15 else t
    return t if len(t) >= 15 else str(title)


def clean_package(pk, known_text):
    """Titles, description and thumbnail text may only contain numbers that are in the script or the research;
    shouting all-caps titles are calmed down. Works on a packager or outline dict in place."""
    import re
    if not isinstance(pk, dict):
        return pk
    known = _numbers(known_text)
    junk = {"best_title", "thumb_number", "thumb_texts", "thumb_badge", "thumb_emotion", "description", "tags",
            "pinned_comment", "titles"}
    titles = [str(t).strip() for t in (pk.get("titles") or []) if isinstance(t, str)]
    titles = [t for t in titles if len(t) >= 15 and " " in t and t.strip(":") not in junk]  # broken JSON leftovers
    if pk.get("titles") and not titles:
        pk["titles"] = []  # nothing usable: the writer's own title is kept
    if titles:
        good = [_dehype(_calm_caps(t)) for t in titles if _nums_ok(t, known)]
        if not good:
            good = ([_dehype(_calm_caps(t)) for t in titles if not re.search(r"\d", t)]
                    or [_dehype(_calm_caps(titles[0]))])
            print("Packaging: titles with unverified numbers removed")
        # phones cut titles after ~60 characters: titles that fit come first (keeping the packager's order)
        try:
            first = good[int(pk.get("best_title", 0))] if good == pk.get("titles") else good[0]
        except (TypeError, ValueError, IndexError):
            first = good[0]
        ordered = sorted(good, key=lambda t: (len(t) > 60, t != first))
        if ordered != pk.get("titles"):
            pk["titles"], pk["best_title"] = ordered, 0
    if pk.get("description"):
        sents = ear.SENT.split(str(pk["description"]))
        keep = [s for s in sents if _nums_ok(s, known)]
        if len(keep) < len(sents):
            print("Packaging: description sentences with unverified numbers removed")
        pk["description"] = " ".join(keep) or re.sub(r"\$?\d[\d,.]*\s*\w*", "", sents[0])
    if pk.get("thumb_number") and not _nums_ok(pk["thumb_number"], known):
        print(f"Packaging: thumbnail number '{pk['thumb_number']}' not verified, using a text instead")
        pk["thumb_number"] = ""
    if isinstance(pk.get("thumb_texts"), list):
        pk["thumb_texts"] = [str(x) for x in pk["thumb_texts"] if _nums_ok(x, known) and len(str(x).split()) <= 3]
    return pk


PRODUCER_RULES = (
    "You are the PRODUCER of 'Boardroom Tales', a channel of true business stories told as cartoons with dry, "
    "observational humor (the style of the top cartoon-story channels). Judge this {kind} script the way a "
    "demanding YouTube producer would, scoring 1-10:\n"
    "- hook: does the first line stop a viewer from scrolling (a surprising true claim or question)?\n"
    "- story: one clear thread with cause and effect and a twist, not a list of facts?\n"
    "- humor: real, observational jokes about what actually happened (irony, understatement)?\n"
    "- clarity: would a 12-year-old follow it? no jargon without a simple explanation?\n"
    "- pacing: every scene adds something new, no filler?\n"
    "- packaging: do the title and on-screen hook promise exactly what the script delivers, and make people curious?\n"
    "Then ALWAYS rewrite the {max_fix} weakest scenes to raise the scores (the hook first if it is not a 9; a dull "
    "scene gets one real, observational joke). Rules for rewrites: keep every fact "
    "and number exactly as it is and with the same meaning; never add a fact or number that is not in the script or "
    "the fact sheet; keep "
    "about the same length. You may also suggest a better title (max 65 characters, contains the brand).\n"
)


def producer_review(ask, scenes, title, hook_text, kind, sheet="", max_fix=3, max_ratio=1.25):
    """The producer scores the script and fixes the weakest scenes when the score is low.
    Returns (scores dict, better_title or '')."""
    known = _numbers(" ".join(s["narration"] for s in scenes) + " " + sheet)
    prompt = (PRODUCER_RULES.format(kind=kind, max_fix=max_fix) + sheet +
              f"\nTitle: {title}\nOn-screen hook: {hook_text}\nScenes (JSON):\n" +
              json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
              "\nReturn ONLY JSON: {\"scores\": {\"hook\": 7, \"story\": 7, \"humor\": 6, \"clarity\": 8, "
              "\"pacing\": 7, \"packaging\": 7}, \"weakest\": \"one sentence\", \"fixes\": [{\"i\": 0, "
              "\"narration\": \"...\", \"why\": \"...\"}], \"better_title\": \"\"}")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("scores"), dict))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'producer' skipped:", str(e)[:100])
        return {}, ""
    scores = {}
    for k, v in (data.get("scores") or {}).items():
        try:
            scores[k] = max(1.0, min(10.0, float(v)))
        except (TypeError, ValueError):
            pass
    overall = sum(scores.values()) / max(1, len(scores)) if scores else 10
    scores["overall"] = round(overall, 1)
    fixes, n = [], 0
    if overall < 8 or scores.get("hook", 10) < 8 or scores.get("humor", 10) < 7:
        got = [f for f in (data.get("fixes") or []) if isinstance(f, dict) and f.get("narration")]
        if not got:  # models often score but forget the rewrites: ask for them on their own
            got = _producer_rewrites(ask, scenes, str(data.get("weakest", "")), sheet, kind, max_fix, max_ratio)
        for f in got[:max_fix]:
            if _nums_ok(f.get("narration", ""), known):
                fixes.append(f)
            else:
                print("Agent 'producer': a rewrite added an unverified number, ignored")
        n = _apply(scenes, fixes, 0.6, max_ratio, add_words=10)
        if fixes and n < len(fixes):
            print(f"Agent 'producer': {len(fixes) - n} rewrites ignored (too long/short or unchanged)")
    better = str(data.get("better_title") or "").strip()
    if better and (len(better) > 70 or not _nums_ok(better, known)):
        better = ""
    print(f"Agent 'producer': scores {scores} - rewrote {n} scenes"
          + (f" | weakest: {str(data.get('weakest', ''))[:120]}" if data.get("weakest") else ""))
    return scores, better


def _producer_rewrites(ask, scenes, weakest, sheet, kind, max_fix, max_ratio):
    """A focused second request: only the rewrites of the weakest scenes."""
    limit = "about the same length or shorter" if max_ratio <= 1.15 else "at most a little longer"
    prompt = (f"You are the PRODUCER of 'Boardroom Tales' (true business stories as cartoons, dry observational "
              f"humor). The weakest part of this {kind} script: {weakest or 'the hook and the jokes'}\n"
              f"Rewrite the {max_fix} weakest scenes (always include scene 0 if the hook could be stronger). Make "
              "the hook a surprising true claim or question; give a flat scene one real joke about what actually "
              "happened (irony, understatement); turn lists into cause and effect. Keep every fact and number; add "
              f"no fact or number that is not in the script or fact sheet; {limit}.\n" + sheet +
              "\nScenes (JSON):\n" + json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
              "\nReturn ONLY JSON: {\"fixes\": [{\"i\": 0, \"narration\": \"...\"}]}")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("fixes"), list) and len(d["fixes"]) > 0)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'producer' rewrites skipped:", str(e)[:100])
        return []
    return [f for f in data["fixes"] if isinstance(f, dict) and f.get("narration")]


CLAIM_RULES = (
    "You are the STANDARDS EDITOR of 'Boardroom Tales', a channel of TRUE business stories. YouTube punishes "
    "misleading titles, and viewers leave when a title lies. Check every title, the on-screen text and the "
    "description against the FACT SHEET and the SCRIPT. A text is FALSE if it states or implies something they do "
    "not support (wrong company, wrong animal/object, an event that did not happen, a cause the facts do not show, "
    "an exaggeration like 'saved' or 'destroyed' that the facts do not back, or a NUMBER USED WITH ANOTHER MEANING: "
    "if the facts say a park cost $3.5B, a title calling the company a '$3.5B empire' is FALSE). Curiosity and "
    "drama are fine; untrue claims are not. For each title, name the fact that proves it; no proving fact = false.\n"
)


def _topic_words(topic):
    stop = _STOP | {"rise", "fall", "story", "move", "one", "small", "start", "giant", "turned", "true", "big"}
    return {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'&-]{2,}", str(topic)) if w.lower() not in stop}


def on_topic(text, topic):
    """True if a title / opening line is about the video's story (shares a key word with the topic)."""
    words = _topic_words(topic)
    return not words or bool(words & {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'&-]{2,}", str(text))})


def claim_check(ask, titles, description, screen_texts, sheet, script, topic=""):
    """Finds false or misleading titles / screen texts / description. Returns
    (good_titles, description, bad_screen_texts, safe_title)."""
    titles = [str(t) for t in titles if str(t).strip()]
    if not titles or not (sheet or script):
        return titles, description, [], ""
    prompt = (CLAIM_RULES + (f"THE VIDEO'S STORY: {topic}. A title about a side fact instead of this story "
                             "is MISLEADING too (false).\n" if topic else "") + "FACT SHEET:\n" + (sheet or "(none)")[:5000] + "\nSCRIPT:\n" + script[:5000] +
              "\nTITLES:\n" + "\n".join(f"{i}: {t}" for i, t in enumerate(titles)) +
              "\nON-SCREEN TEXTS: " + json.dumps([str(x) for x in screen_texts if x], ensure_ascii=False) +
              "\nDESCRIPTION: " + str(description) +
              "\nReturn ONLY JSON: {\"checks\": [{\"i\": 0, \"claim\": \"what the title says\", \"proof\": "
              "\"the fact that proves it, or NONE\", \"true\": false}], \"false_titles\": [0], "
              "\"false_screen_texts\": [\"...\"], "
              "\"description_ok\": true, \"fixed_description\": \"\", \"safe_title\": \"a true, curious "
              "title about THE VIDEO'S STORY, max 60 characters, contains the brand\", \"why\": \"...\"}")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("false_titles", []), list))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'standards editor' skipped:", str(e)[:100])
        return titles, description, [], ""
    bad = set()
    for i in data.get("false_titles") or []:
        try:
            bad.add(int(i))
        except (TypeError, ValueError):
            pass
    for c in data.get("checks") or []:
        try:
            if isinstance(c, dict) and (c.get("true") is False or str(c.get("proof", "")).strip().upper()
                                        in ("NONE", "", "N/A")):
                bad.add(int(c.get("i")))
        except (TypeError, ValueError):
            pass
    from studio import ad_words  # words that cost ad money never make it into a title
    good = [t for i, t in enumerate(titles) if i not in bad and on_topic(t, topic) and not ad_words(t)]
    known = _numbers(sheet + " " + script)
    safe = str(data.get("safe_title") or "").strip()
    if (len(safe) > 70 or len(safe) < 15 or not _nums_ok(safe, known) or not on_topic(safe, topic)
            or ad_words(safe)):
        safe = ""
    if data.get("description_ok") is False:
        fixed = str(data.get("fixed_description") or "").strip()
        if 40 <= len(fixed) <= 1000 and _nums_ok(fixed, known):
            description = fixed
    description = verified_text(description, known)
    bad_screen = [str(x) for x in data.get("false_screen_texts") or [] if str(x).strip()]
    if bad or bad_screen or data.get("description_ok") is False:
        print(f"Agent 'standards editor': {len(bad)} misleading titles removed, screen texts flagged {bad_screen}"
              f" | {str(data.get('why', ''))[:150]}")
    else:
        print("Agent 'standards editor': titles and description are truthful")
    return good, description, bad_screen, safe


_DATED = re.compile(r"^\W*(?:in|by|on|back in|since)?\s*(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?"
                    r"(?:1[89]\d\d|20\d\d)\b", re.I)


def is_timeline(scenes, documentary=False):
    """True when the script reads like a dated list ('1923: ... 1928: ...') instead of a story.
    A documentary chapter may name a year in most scenes; only lines that OPEN with dates count there."""
    if len(scenes) < 4:
        return False
    starts = with_year = 0
    for s in scenes:
        t = str(s.get("narration", ""))
        years = re.findall(r"\b(?:1[89]\d\d|20\d\d)\b", t)
        if _DATED.match(t) or len(years) >= 3:
            starts += 1
        if years:
            with_year += 1
    # a list either opens most lines with a date, or nearly every line carries one
    return starts / len(scenes) >= 0.4 or (not documentary and with_year / len(scenes) >= 0.6)


def story_shape(ask, scenes, sheet="", kind="Short", max_ratio=1.3):
    """Story editor: turns a dated list into one thread of cause and effect (only when it reads like a timeline).
    Returns the number of rewritten scenes."""
    documentary = "documentary" in kind
    if not is_timeline(scenes, documentary):
        return 0
    known = _numbers(" ".join(s["narration"] for s in scenes) + " " + sheet)
    prompt = ("You are the STORY EDITOR of 'Boardroom Tales' (true business stories as cartoons, dry humor). This "
              f"{kind} script reads like a dated timeline ('1923: ... 1928: ...'), and viewers swipe away from lists. "
              "Rewrite it as ONE story: a person or company wants something, something goes wrong or surprising, "
              "and each scene CAUSES the next ('so', 'but', 'which meant'). Keep at most one or two dates, only "
              "where they matter; open with the most surprising true moment, not with a year. Keep every fact and "
              "number with the same meaning, keep the jokes, keep the same number of scenes and about the same "
              "length. Add nothing that is not in the script or the fact sheet.\n" + sheet +
              "\nScenes (JSON):\n" + json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
              "\nReturn ONLY JSON: {\"scenes\": [{\"i\": 0, \"narration\": \"...\"}, ...]} with ALL scenes.")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("scenes"), list) and len(d["scenes"]) >= len(scenes) - 1)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'story editor' skipped:", str(e)[:100])
        return 0
    new = [f for f in data["scenes"] if isinstance(f, dict) and _nums_ok(str(f.get("narration", "")), known)]
    if len(new) < len(data["scenes"]):
        print(f"Agent 'story editor': {len(data['scenes']) - len(new)} scenes kept (new numbers)")
    n = _apply(scenes, new, 0.6, max_ratio)
    print(f"Agent 'story editor': the script read like a timeline - rewrote {n} scenes as a story"
          + ("" if not is_timeline(scenes, documentary) else " (still list-like)"))
    return n


COMEDY_RULES = (
    "You are the COMEDY WRITER of 'Boardroom Tales' - true business stories as cartoons, narrated deadpan, in "
    "the style of the top animated story channels. The humor is DRY and OBSERVATIONAL, built on the real facts: "
    "understatement, irony, a deadpan aside after a big moment, a callback to an earlier detail, the gap between "
    "what people said and what happened. Examples of the style (do not reuse them):\n"
    "- 'The board loved the plan. Mostly because nobody had read it.'\n"
    "- 'Sales grew 400 percent. From one customer to five.'\n"
    "- 'It was a bold strategy. It was also, technically, illegal.'\n"
    "No puns, no slapstick, no 'imagine if', no jokes about real people's looks, no mean jokes about victims. "
    "NEVER invent a person, a remark, a label, a document or a rumour for a joke ('the CFO called it organic "
    "overflow', 'the ledger labeled it inflation', 'the streets whispered' are lies, not jokes). "
    "A joke must never change or add a fact or a number. A comparison must be TRUE and make sense (1,140 a "
    "second is NOT 'more than the seconds in a lunch break'); if you are not sure, use irony instead of a "
    "comparison. No vague filler like 'you'll feel it in your bones' or 'buckle up'. Read the joke literally: "
    "if it means nothing ('who needs rent when you can eat your investors?'), cut it.\n"
)


def punch_up(ask, scenes, sheet="", jokes=2, max_ratio=1.3, chunk=16):
    """Comedy writer: adds a deadpan, fact-based joke to the flattest scenes (few per chunk of scenes).
    Returns the number of scenes changed."""
    total = 0
    for start in range(0, len(scenes), chunk):
        part = scenes[start:start + chunk]
        if len(part) < 3:
            continue
        known = _numbers(" ".join(s["narration"] for s in part) + " " + sheet)
        prompt = (COMEDY_RULES + f"Pick the {jokes} flattest scenes below (never the first scene of a Short's hook "
                  "if it already works) and rewrite each so it ends with or contains ONE such joke, about the same "
                  "length (a few words longer at most). Leave every other scene alone.\n" + sheet[:3000] +
                  "\nScenes (JSON):\n" + json.dumps(_scenes_payload(part), ensure_ascii=False) +
                  "\nReturn ONLY JSON: {\"fixes\": [{\"i\": 3, \"narration\": \"...\"}]}")
        before = [s["narration"] for s in part]
        got = 0
        for attempt in range(2):  # a second try when every joke was thrown out (new numbers, wrong length)
            try:
                data = ask(prompt, lambda d: isinstance(d.get("fixes"), list))
            except (Exception, SystemExit) as e:  # noqa: BLE001
                print("Agent 'comedy writer' skipped:", str(e)[:100])
                return total
            raw = [f for f in data["fixes"][:jokes] if isinstance(f, dict)]
            fixes = [f for f in raw if _nums_ok(str(f.get("narration", "")), known)]
            got = _apply(part, fixes, 0.8, max_ratio, add_words=14)
            if got or not raw:
                break
            print(f"Agent 'comedy writer': {len(raw)} jokes rejected ({len(raw) - len(fixes)} added a number, "
                  "the rest changed the line too much) - one more try")
            prompt += ("\nYOUR LAST JOKES WERE REJECTED: do not add any number, keep each line about as long as "
                       "the original plus at most 12 words, and keep its facts word for word.")
        total += got
        for s, old in zip(part, before):
            if s["narration"] != old:
                s["joke"] = True  # the renderer gives a punchline a deadpan beat
    print(f"Agent 'comedy writer': added jokes to {total} scenes")
    return total


def expand(ask, scenes, target_words, sheet=""):
    """Length editor: a chapter that came out too short gets more TRUE detail from the fact sheet (the
    'why' and 'how'), never filler and never new numbers. Returns the number of scenes changed."""
    n = 0
    for _round in range(2):  # dry run 15 Dec: one round took a Short only from 140 to 151 words (45 s)
        now = sum(len(s["narration"].split()) for s in scenes)
        if now >= target_words * 0.9 or not scenes:
            return n
        known = _numbers(" ".join(s["narration"] for s in scenes) + " " + sheet)
        need = target_words - now
        k = max(2, min(len(scenes), need // 12))
        prompt = ("You are the LENGTH EDITOR of 'Boardroom Tales' (true business stories as cartoons, dry humor). "
                  f"This script has {now} words but needs about {target_words}: ADD about {need} words in total - "
                  f"one or two more sentences in at least {k} scenes (return only those scenes, each one complete). "
                  "Lengthen by explaining WHY and HOW things happened (the business logic, what people expected, "
                  "what it meant), using only facts from the script and the fact sheet. No filler, no repetition, "
                  "no new numbers or names. Keep the tone, the jokes and the order; the last scene still ends on "
                  "the reveal.\n" + sheet[:3500] +
                  "\nScenes (JSON):\n" + json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
                  "\nReturn ONLY JSON: {\"scenes\": [{\"i\": 0, \"narration\": \"...\"}, ...]}")
        try:
            data = ask(prompt, lambda d: isinstance(d.get("scenes"), list) and len(d["scenes"]) > 0)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print("Agent 'length editor' skipped:", str(e)[:100])
            return n
        new = [f for f in data["scenes"] if isinstance(f, dict) and _nums_ok(str(f.get("narration", "")), known)]
        got = _apply(scenes, new, 1.0, 1.8)
        n += got
        print(f"Agent 'length editor': {now} -> {sum(len(s['narration'].split()) for s in scenes)} words")
        if not got:
            break
    return n


ANGLE_TAGS = {"THE COLLAPSE": ["business failure", "how a company failed"], "THE COMEBACK": ["comeback story",
                                                                                         "business turnaround"],
              "THE RIVALRY": ["business rivalry", "brand war"], "THE BIG MISTAKE": ["business mistakes",
                                                                                   "worst business decisions"],
              "THE GAMBLE": ["risky business decisions", "big bet"], "THE RISE": ["success story", "startup story"],
              "THE NUMBERS": ["business facts", "surprising numbers"],
              "THE HIDDEN MACHINE": ["how it works", "business model explained"],
              "WENT HILARIOUSLY WRONG": ["marketing fails", "business fails"],
              "THE ABSURD DETAIL": ["weird business facts", "business trivia"],
              "THE EVERYDAY QUESTION": ["why things are the way they are", "how it really works"],
              "THE STRANGE MOVE": ["true story", "strange but true"]}
_STOP = {"the", "a", "an", "of", "and", "how", "why", "what", "that", "this", "to", "in", "on", "for", "with", "its",
         "was", "is", "it", "from", "by", "at", "who", "when", "into", "almost", "nearly"}


def smart_tags(brand, topic, angle, given=(), limit=15):
    """Tags people really search for: the brand, brand + history/story, the story's key words, the angle's
    search phrases and the writer's own tags, without duplicates (YouTube uses tags mostly for misspellings
    and context, so precise beats many)."""
    brand = " ".join(str(brand or "").split())
    out = []
    real = set(re.findall(r"[a-z0-9'&.-]+", f"{brand} {topic} {' '.join(str(g) for g in given or [] if ' ' in str(g))}".lower()))

    def add(t):
        t = str(t).replace("#", "").replace(",", " ")
        if " " not in t.strip() and t.strip().lower() not in real:  # 'SecretFormula' -> 'Secret Formula', never
            t = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=\d)(?=[A-Za-z])", " ", t)  # 'PlayStation' -> 'Play Station'
        t = " ".join(t.split()).strip(" .-")
        if 2 <= len(t) <= 40 and t.lower() not in (x.lower() for x in out):
            out.append(t)
    if brand:
        for t in (brand, f"{brand} history", f"{brand} story", f"{brand} documentary"):
            add(t)
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9'&.-]+", str(topic or "")) if w.lower() not in _STOP]
    if len(words) >= 2:
        add(" ".join(words[:4]))
    for t in list(given or [])[:12]:
        add(t)
    key = str(angle or "").split(":")[0].strip().upper()
    for t in ANGLE_TAGS.get(key, []):
        add(t)
    for t in ("business stories", "animated business story", "Boardroom Tales"):
        add(t)
    return out[:limit]


# languages whose viewers also watch English videos and are worth more to advertisers. No Hindi, Indonesian or
# Turkish titles on purpose: they would pull the channel towards low-paying audiences.
# melodrama reads as AI filler and promises a film, not a true story
_PURPLE = re.compile(r"\b(destiny|ignit\w*|fate\b|fateful|little did|forever chang\w*|the world would never|"
                     r"history was made|legend was born|empire was born)", re.I)
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_BAD_OPENING = re.compile(r"^\W*(?:(?:on|in|by) (?:" + _MONTH + r"\s+\d{1,2}(?:st|nd|rd|th)?,?\s*\d{4}|\d{1,2}\s+"
                          + _MONTH + r",?\s*\d{4}|" + _MONTH + r",?\s+\d{4})\b|"
                          r"in (?:the (?:early |late |mid-)?)?\d{4}s?\b|back in \d{4}|welcome|today\b|"
                          r"have you ever|ever wondered|let'?s\b|in this video|once upon|hey\b|hi\b|so,|"
                          r"imagine a world|picture this|did you know)", re.I)


def _first_sentence(text):
    m = re.match(r"(.+?[.!?])(\s|$)", str(text).strip())
    return m.group(1) if m else str(text).strip()


def weak_opening(text):
    """Reasons why a first sentence loses viewers in the first seconds (empty list = fine)."""
    s = _first_sentence(text)
    reasons = []
    if _BAD_OPENING.match(s):
        reasons.append("slow start (a date, a greeting or 'did you know')")
    if len(s.split()) > 24:
        reasons.append(f"first sentence too long ({len(s.split())} words)")
    if not re.search(r"\d|\$|never|only|almost|nearly|biggest|worst|first|lost|banned|secret|billion|million", s,
                     re.I):
        reasons.append("no concrete stakes (a number, a loss, a secret, a 'never')")
    return reasons


def _repeats(a, b):
    """True when sentence a states the same fact as b (shares a number and two key words, or most words)."""
    na = set(re.findall(r"\d[\d.,]*\d|\d", a))
    nb = set(re.findall(r"\d[\d.,]*\d|\d", b))
    wa, wb = _words(a), _words(b)
    shared = len(wa & wb)
    return (bool(na & nb) and shared >= 2) or (bool(wa) and shared >= max(3, 0.6 * min(len(wa), len(wb))))


def verify_claim(ask, sentence, sheet, script=""):
    """One sentence, checked on its own against the facts - including what each number MEANS (a valuation is
    not 'the money needed to survive'). True only when the checker is sure it is supported."""
    prompt = ("You are a strict FACT CHECKER. Is EVERY claim in this sentence supported by the facts below, "
              "including what each number means (a valuation is not revenue, a cost is not a price, a total is not "
              "a yearly figure) and any cause or purpose the sentence states? Dramatic wording is fine; a new or "
              "changed fact is not, and neither is an invented scene detail: a person, an action, a sound, the "
              "weather or an object the facts do not mention ('the clerk slams the seal', 'rain hit the window').\nSENTENCE: " + sentence + "\nFACTS:\n" + (sheet or "")[:4000] +
              "\nSCRIPT CONTEXT: " + script[:1500] +
              "\nReturn ONLY JSON: {\"supported\": true, \"why\": \"...\"}")
    try:
        d = ask(prompt, lambda d: isinstance(d.get("supported"), bool))
    except (Exception, SystemExit):  # noqa: BLE001
        return False  # not sure -> not used
    if not d["supported"]:
        print("Agent 'hook doctor': rejected an opening -", str(d.get("why", ""))[:120])
    return d["supported"]


def hook_doctor(ask, scenes, sheet="", kind="video", topic=""):
    """Hook doctor: the first sentence decides if people stay. Writes several openings, keeps the best one
    if it is clearly better than the current one. Returns the new first sentence or ''."""
    if not scenes:
        return ""
    first = scenes[0]["narration"]
    s0 = _first_sentence(first)
    reasons = weak_opening(first)
    known = _numbers(" ".join(s["narration"] for s in scenes) + " " + sheet)
    prompt = ("You are the HOOK DOCTOR of 'Boardroom Tales' (true business stories as cartoons, dry humor). The "
              f"first sentence of this {kind} decides whether viewers stay. "
              + (f"The video's story: {topic}. The opening must be about THIS story, never a side fact.\n"
                 if topic else "") + f"Current first sentence: \"{s0}\"\n"
              + (f"Problems: {'; '.join(reasons)}.\n" if reasons else "") +
              "Write 4 alternative first sentences, each max 18 words, each using a different formula: (1) the "
              "most dramatic REAL moment, dropped in the middle of the action (a documented event, never an invented "
              "scene: no clerks, doors, ink or rain that the facts do not mention); (2) a paradox stated as a plain fact, "
              "no setup (the formula of the most-watched story Shorts: 'A company sold the ugliest shoe in America "
              "and made a billion dollars.'); (3) the stakes as a hard number; (4) a strange thing someone DID with the reason hidden (the hook of "
              "the most-watched cartoon story Shorts: '<who> did <strange, concrete thing>' - the why comes later). "
              "Statements stop the scroll better than questions. Only facts from the script or the fact "
              "sheet - never invent what a number means or why something happened; no greetings, no 'did you "
              "know', never open with a date. Then score the current sentence and "
              "each alternative 1-10 for 'would a scrolling viewer stop?'.\n" + sheet[:3000] +
              "\nScript start: " + " ".join(s["narration"] for s in scenes[:3])[:1200] +
              "\nReturn ONLY JSON: {\"current_score\": 6, \"options\": [{\"text\": \"...\", \"score\": 8}]}")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("options"), list) and len(d["options"]) > 0)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'hook doctor' skipped:", str(e)[:100])
        return ""
    try:
        cur = float(data.get("current_score") or 0)
    except (TypeError, ValueError):
        cur = 0.0
    ranked, why = [], {}
    for o in data["options"]:
        if not isinstance(o, dict):
            continue
        t = " ".join(str(o.get("text", "")).split()).strip('"')
        try:
            sc = float(o.get("score") or 0)
        except (TypeError, ValueError):
            continue
        bad = ("empty/long" if not t or len(t.split()) > 22 else "weak start" if _BAD_OPENING.match(t) else
               "melodrama" if _PURPLE.search(t) else "new number" if not _nums_ok(t, known) else
               "off topic" if not on_topic(t, topic) else "")
        if bad:
            why[bad] = why.get(bad, 0) + 1
            continue
        if t[-1] not in ".!?":
            t += "."
        if t.endswith("?"):
            sc -= 1.0  # top story Shorts open on a strange statement, not a question
        ranked.append((sc, t))
    ranked.sort(key=lambda x: -x[0])
    # the new opening must not say what the next lines say anyway ('plunged 30% to $0.79' ... 'sank 30%... $0.79')
    rest = [x for x in ear.SENT.split((first[len(s0):] + " " + " ".join(
        s["narration"] for s in scenes[1:3])).strip()) if x.strip()][:2]  # only the very next lines: a big
    # number may come back later in the story, but never right after the opening that just said it
    keep = [(sc, t) for sc, t in ranked if not any(_repeats(t, x) for x in rest)]
    if len(keep) < len(ranked):
        why["repeats the next line"] = len(ranked) - len(keep)
    ranked = keep
    best, best_score = "", -1.0
    for sc, t in ranked[:3]:  # the opening is the most-heard sentence: it is verified on its own
        if not (reasons or sc >= cur + 1.5):
            break
        if verify_claim(ask, t, sheet, " ".join(s["narration"] for s in scenes[:6])):
            best, best_score = t, sc
            break
    if best:
        scenes[0]["narration"] = (best + " " + first[len(s0):].strip()).strip()
        print(f"Agent 'hook doctor': new opening ({cur:.0f} -> {best_score:.0f}): {best}")
        return best
    print(f"Agent 'hook doctor': kept the opening ({cur:.0f}/10)" + (f" - options dropped: {why}" if why else ""))
    return ""


_EVENT = re.compile(r"\b(recall\w*|bankrupt\w*|acquir\w+|bought|sold|launch\w*|su(?:ed|es|ing)|banned|fired|"
                    r"resign\w*|merg\w+|collaps\w*|crash\w*|went public|IPO|shut\w*|clos(?:ed|es|ing)|"
                    r"announc\w+|bailout|scandal|fined|filed|rejected|turned down|record)\b", re.I)


def headlines(ask, scenes, sheet="", n=2, gap=6, skip=(0,)):
    """Headline writer: the biggest news moments of the story become spinning newspaper front pages.
    Sets scene['headline'] = {'text', 'date'} on up to n scenes (never next to each other). Returns the count."""
    cands = [i for i, s in enumerate(scenes) if i not in skip and not s.get("chart") and _EVENT.search(s["narration"])]
    picked = []
    for i in cands:
        if all(abs(i - j) >= gap for j in picked):
            picked.append(i)
    picked = picked[: n * 2]  # the model chooses the best of a few
    if not picked:
        return 0
    known = _numbers(" ".join(scenes[i]["narration"] for i in picked) + " " + sheet)
    prompt = ("You are the HEADLINE WRITER of 'Boardroom Tales' (true business stories as cartoons). For the "
              f"{min(n, len(picked))} biggest news moments below, write the front-page newspaper headline of that "
              "day: max 8 words, punchy, past or present tense like a real paper ('SAMSUNG RECALLS EVERY NOTE 7'). "
              "Only facts from the scene or the fact sheet; no new numbers. Give the date of the news (e.g. "
              "'September 2, 2016' or 'June 2000') only if the scene or the sheet says it, else ''.\n" + sheet[:2500] +
              "\nScenes:\n" + "\n".join(f"{i}: {scenes[i]['narration']}" for i in picked) +
              "\nReturn ONLY JSON: {\"headlines\": [{\"i\": 3, \"text\": \"...\", \"date\": \"...\"}]}")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("headlines"), list))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'headline writer' skipped:", str(e)[:100])
        return 0
    done, why = 0, []
    given = []
    for h in data["headlines"]:
        try:
            given.append(int(h.get("i")))
        except (TypeError, ValueError, AttributeError):
            pass
    # the model sometimes counts the listed scenes 0, 1, 2 instead of using their numbers
    recount = bool(given) and not any(g in picked for g in given) and all(0 <= g < len(picked) for g in given)
    for h in data["headlines"]:
        try:
            i = int(h.get("i"))
        except (TypeError, ValueError, AttributeError):
            why.append("no scene number")
            continue
        text = " ".join(str(h.get("text", "")).replace('"', "").split())
        date = " ".join(str(h.get("date", "")).split())[:30]
        if recount:
            i = picked[i]
        if i not in picked or not text or len(text.split()) > 9 or not _nums_ok(text, known) or done >= n:
            why.append(f"{i}: '{text[:40]}' " + ("not offered" if i not in picked else "too long" if len(
                text.split()) > 9 else "new number" if text and not _nums_ok(text, known) else "empty/extra"))
            continue
        if date and not _nums_ok(date, known):
            date = ""
        scenes[i]["headline"] = {"text": text, "date": date}
        done += 1
    print(f"Agent 'headline writer': {done} newspaper front pages" + (f" (rejected: {why[:3]})" if why and
                                                                       not done else ""))
    return done


# Titles in the languages of the most populous European countries (owner, 26 Dec 2026; Eurostat, 1 Jan 2026, million people: Germany 83.5,
# France 69.1, Italy 58.9, Spain 49.6, Poland 36.3, then Ukraine, Romania 19, the Netherlands 18, Portugal 11 - and with it Brazil).
# The United Kingdom and Ireland read the English title. Russian is left out: YouTube is blocked and pays nothing there.
LANGS = {"de": "German", "fr": "French", "it": "Italian", "es": "Spanish", "pl": "Polish", "uk": "Ukrainian", "ro": "Romanian", "nl": "Dutch",
         "pt": "Portuguese (Brazil)"}


def delocalize_numbers(text):
    """Most European languages write 100,000 as 100.000 / 100 000 and 15.50 as 15,50. Turns
    those back into English form so the number check compares like with like (it used to reject 3 of 4
    good translations)."""
    s = str(text or "")
    s = re.sub(r"(?<=\d)[\u00a0\u202f ](?=\d{3}\b)", "", s)            # 100 000 -> 100000
    s = re.sub(r"(?<=\d)\.(?=\d{3}(?:\D|$))", "", s)                   # 100.000 -> 100000
    s = re.sub(r"(?<=\d),(?=\d{1,2}(?:\D|$))", ".", s)                  # 15,50 -> 15.50
    s = re.sub(r"(\d)\s?(Mrd\.?|Milliarden?|mil millones|bilhões|bilhão|bilhoes|milliards?|miliard[aioyeów]*|mld\.?|мільярд\w*|млрд\.?|miljard\w*)", r"\1 billion", s, flags=re.I)
    s = re.sub(r"(\d)\s?(Mio\.?|Millionen|millones|milhões|milhão|millions?|milion[aeiyów]*|milioane|mln\.?|мільйон\w*|млн\.?|miljoen\w*)(?!\w)", r"\1 million", s, flags=re.I)
    s = re.sub(r"(\d)\s?(mil|mila|mille|mii|Tausend|tys\.?|тис\.?|тисяч\w*|tysi[aęą]c\w*|duizend)(?!\w)", r"\1 thousand", s, flags=re.I)
    return s


def _proofread(ask, title, description, out):
    """A second pair of eyes for the translations: 'Elf' became 'Elch' (a moose!) in German and Furby's owl a
    crow ('corvo') in Portuguese on 21-22 Dec 2026. A language the proofreader does not confirm is dropped:
    those viewers then simply see the English title."""
    prompt = (f"You are native proofreaders ({', '.join(LANGS[k] for k in out)}). Compare each "
              "translation with the English original. Fix wrong words (a wrong animal or object, a false friend), "
              "wrong gender or grammar, and translated names: brand, product and film names stay in English. Give "
              "the corrected text; ok=false only when you cannot repair it.\n"
              f"ENGLISH TITLE: {title}\nENGLISH DESCRIPTION: {description[:900]}\nTRANSLATIONS: "
              + json.dumps(out, ensure_ascii=False) +
              f"\nReturn ONLY JSON, one entry for each of {', '.join(out)}: " + "{\"" + next(iter(out)) + "\": {\"ok\": true, \"title\": \"...\", \"description\": \"...\"}, ...}")
    try:
        data = ask(prompt, lambda d: any(isinstance(d.get(k), dict) for k in out))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'translation proofreader' skipped:", str(e)[:100])
        return {}
    good, fixed = {}, 0
    for k, v in out.items():
        r = data.get(k)
        if not isinstance(r, dict) or r.get("ok") is not True or not str(r.get("title") or "").strip():
            print(f"Agent 'translation proofreader': {k} not confirmed, left out")
            continue
        new = {"title": str(r["title"]), "description": str(r.get("description") or v["description"])}
        fixed += new != v
        good[k] = new
    print(f"Agent 'translation proofreader': {len(good)} languages confirmed, {fixed} corrected")
    return good


def translate_meta(ask, title, description, keep=(), only=()):
    """Title + description in other languages: YouTube shows them to viewers who use those languages
    (the video stays English). Returns {lang: {"title", "description"}} or {} - never blocks a video.
    Asked in two groups: a long answer that breaks off then costs half of the languages, not all. only: just these languages."""
    title, description = str(title).strip(), str(description).strip()
    want = [k for k in LANGS if not only or k in only]
    if not title or not want:
        return {}
    size = 5 if len(want) <= 5 else (len(want) + 1) // 2
    out = {}
    for k in range(0, len(want), size):
        out.update(_translate(ask, title, description, keep, want[k:k + size]))
    print(f"Agent 'translator': titles in {len(out)} languages ({', '.join(out)})")
    return out


def _translate(ask, title, description, keep, want):
    names = [str(n) for n in dict.fromkeys(keep) if n and str(n).lower() in title.lower()]
    prompt = ("Translate this YouTube title and description of an English animated business-story video into: "
              + ", ".join(f"{k} = {LANGS[k]}" for k in want) + ". Keep brand names, numbers and the curiosity "
              "of the title; natural, catchy wording as a native YouTuber would write it, not word for word. "
              "Titles at most 90 characters. " + (f"Keep these names exactly as they are: {', '.join(names)}. "
                                                  if names else "") + "\nTITLE: " + title + "\nDESCRIPTION: " + description[:900] +
              f"\nReturn ONLY JSON, one entry for each of {', '.join(want)}: " + "{\"" + want[0] + "\": {\"title\": \"...\", \"description\": \"...\"}, ...}")
    try:
        data = ask(prompt, lambda d: sum(1 for k in want if isinstance(d.get(k), dict)) >= max(1, len(want) - 1))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'translator' skipped:", str(e)[:100])
        return {}
    known = _numbers(title + " " + description)
    first = {k: {"title": str(data[k].get("title", "")), "description": str(data[k].get("description", ""))}
             for k in want if isinstance(data.get(k), dict)}
    if not first:
        return {}
    data = _proofread(ask, title, description, first)
    out = {}
    for k in want:
        v = data.get(k)
        if not isinstance(v, dict):
            continue
        if any(n.lower() not in v["title"].lower() for n in names):
            print(f"Agent 'translator': {k} title lost the name {names}, left out")
            continue
        t = " ".join(str(v.get("title", "")).replace("<", "").replace(">", "").split())
        d = str(v.get("description", "")).replace("<", "").replace(">", "").strip()
        if not (5 <= len(t) <= 100) or not _nums_ok(delocalize_numbers(t), known) or t.lower() == title.lower():
            print(f"Agent 'translator': {k} title rejected: {t[:60]}")
            continue
        out[k] = {"title": t, "description": d[:3000] if _nums_ok(delocalize_numbers(d), known) else ""}
    return out


def fact_sheet(pick):
    """The verified facts as prompt text for the writer."""
    if not pick or not pick.get("facts"):
        return ""
    lines = "\n".join(f"- {f}" for f in pick["facts"])
    fun = "\n".join(f"- {f}" for f in pick.get("funny") or [])
    return ("VERIFIED FACT SHEET (from Google Search). Use ONLY these facts for every number, date, name and "
            "claim. Do not add facts that are not on this sheet:\n" + lines +
            (("\nTrue funny details you can use for jokes:\n" + fun) if fun else "") + "\n")


SOURCE_CHECK_RULES = (
    "You are the FACT CHECKER of 'Boardroom Tales'. Compare every number, date, name and claim in the scenes "
    "with the SOURCE TEXT below (ignore your memory). If a scene says something the text contradicts, rewrite "
    "that scene with the fact from the text. If a scene states a specific detail the text does not contain, "
    "soften it ('around', 'reportedly') or remove it. Invented remarks or labels ('the CFO called it ...', 'the "
    "ledger labeled it ...') are false even inside a joke: remove them. Keep the other jokes, tone and length. Do not touch scenes that "
    "are fine.\n"
)


def source_check(ask, scenes, source_text):
    """The finished script checked against the research text (Wikipedia). Returns notes."""
    if not source_text:
        return []
    prompt = (SOURCE_CHECK_RULES + "SOURCE TEXT:\n" + source_text[:9000] + "\n\nScenes (JSON):\n" +
              json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
              "\nReturn ONLY JSON: {\"fixes\": [{\"i\": 3, \"narration\": \"corrected scene\", "
              "\"why\": \"what was wrong and the correct fact\"}]}. Empty fixes if all is right.")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("fixes", []), list))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'source checker' skipped:", str(e)[:100])
        return []
    fixes = data.get("fixes") or []
    n = _apply(scenes, fixes, 0.4, 1.8)
    print(f"Agent 'source checker': corrected {n} scenes against the research text")
    return ["(source) " + str(f.get("why", "")) for f in fixes if isinstance(f, dict) and f.get("why")]


def web_verify(scenes, context, ask=None, pick=None):
    """Checks the finished script against Google Search, and against the research text when there is one.
    Returns (notes, sources titles)."""
    notes = []
    if ask:
        src = (pick or {}).get("source_text", "")
        for k in range(0, len(scenes), 10):  # small batches stay under the free per-minute token limits
            part = scenes[k:k + 10]
            notes += source_check(ask, part, src)
    prompt = (WEB_RULES + f"\nVideo: {context}\nScenes (JSON):\n" +
              json.dumps(_scenes_payload(scenes), ensure_ascii=False) +
              "\nAnswer with ONLY this JSON (no markdown): {\"fixes\": [{\"i\": 3, \"narration\": \"corrected scene\", "
              "\"why\": \"what was wrong and the correct fact\"}]}. Empty fixes if everything is right.")
    text, sources, model = grounded(prompt)
    if text is None:
        print("Agent 'web fact checker' unavailable:", GROUND_LOG[-1:] or "")
        return notes, []
    data = _json_in(text) or {"fixes": []}
    fixes = data.get("fixes") or []
    n = _apply(scenes, fixes, 0.4, 1.8)
    notes += ["(web) " + str(f.get("why", "")) for f in fixes if isinstance(f, dict) and f.get("why")]
    print(f"Agent 'web fact checker' ({model}): corrected {n} scenes, {len(sources)} sources")
    return notes, [s["title"] for s in sources][:8]


GENERIC_TITLE = re.compile(r"\b(secrets?|empire|money machine|giant|everything|game[- ]?changer|revolutioni[sz]ed|"
                           r"unstoppable|redefine[sd]?|could|the real|billion[- ]dollar (?:day|brand|idea)|"
                           r"changed the world|you won'?t believe)\b", re.I)
# office words a 13-year-old (or a tired viewer scrolling at night) has to translate: 'phenomenon', 'strategy'
ABSTRACT_TITLE = re.compile(r"\b(phenomenon|strategy|strategic|synergy|paradigm|initiative|leverag\w*|optimi[sz]\w*|"
                            r"cost[- ]cut(?:ting)?|consistency|methodology|framework|ecosystem|disruption|"
                            r"monetiz\w*|stakeholders?|implementation)\b", re.I)
STORY_FRAME = re.compile(r"\b(why|how|into|inside|nobody|no one|the day|that (?:saved|killed|broke|made)|banned|"
                         r"refused|never|worst|first|only|laughed|mistake|bet)\b", re.I)


# two things that do not belong together ('rejected ... bestseller', 'sold playing cards', '$35 toy ... $300')
CONTRAST = re.compile(r"\b(rejected|turned down|said no|refused|laughed|banned|gave away|for free|for \$1\b|lost|"
                      r"failed|almost|nearly|accident\w*|by mistake|wrong|worst|ugly|illegal|garage|broke|unwanted|"
                      r"nobody wanted|before (?:it|they)|used to|instead of|from .{3,30} to)\b", re.I)


def title_score(title, brand="", kind="long"):
    """Rough packaging score of a title (higher = better), from the 2026 title research: concrete story
    promises win, question-ending titles lose ~18 %, vague hype words and number lists read as generic."""
    t = str(title or "").strip()
    if not t:
        return -99
    s = 0
    if re.search(r"\bboardroom tales\b", t, re.I):
        s -= 5  # the channel's own name says nothing about the story
    if CONTRAST.search(t):
        s += 1
    if t.endswith("?"):
        s -= 2
    s -= min(3, len(GENERIC_TITLE.findall(t)) * 2)
    s -= min(2, len(ABSTRACT_TITLE.findall(t)))
    if STORY_FRAME.search(t):
        s += 1
    n = len(t)
    hi = 65 if kind == "long" else 55
    s += 1 if 30 <= n <= hi else (-2 if n > hi + 8 else 0)
    if len(re.findall(r"\d[\d,.]*", t)) > 1:
        s -= 1
    bs = [w for w in str(brand or "").split() if w.lower() not in ("the", "a", "an")]
    b = re.sub(r"['’]s?$", "", bs[0].lower()) if bs else ""
    if b:
        pos = t.lower().find(b)
        s += 1 if 0 <= pos <= 20 else (0 if pos > 20 else -1)
    return s


def fix_brand_glue(title, brand):
    """'Montgomery Ward The 2.4 Million Copy Blitz' -> 'Montgomery Ward: The 2.4 Million Copy Blitz'
    (a writer told to put the brand first sometimes just glues it in front of the real title)."""
    t, b = str(title or "").strip(), str(brand or "").strip()
    if b and t.lower().startswith(b.lower() + " "):
        rest = t[len(b) + 1:]
        if re.match(r"(The|How|Why|What|Inside|A|An|When|Who|This|One|From)\b", rest):
            return f"{t[:len(b)]}: {rest}"
    return t


def pick_title(titles, preferred=0, brand="", kind="long"):
    """Index of the title to use: the writer's choice unless another title scores clearly better (2+)."""
    titles = [str(t) for t in titles]
    if not titles:
        return 0
    preferred = preferred if 0 <= preferred < len(titles) else 0
    scores = [title_score(t, brand, kind) for t in titles]
    best = max(range(len(titles)), key=lambda i: (scores[i], i == preferred))
    if scores[best] >= scores[preferred] + 2:
        print(f"Title choice: '{titles[best]}' ({scores[best]}) over '{titles[preferred]}' ({scores[preferred]})")
        return best
    return preferred


SHORT_TITLE_RULE = (
    "- THIS IS A SHORT: every title follows the formulas of the most-watched story Shorts - 'Why ...', 'The ... "
    "That ...', 'How a ...', 'What ... Really ...' - naming a surprising object or outcome WITHOUT giving the "
    "answer, max 55 characters, at most one number (e.g. 'Why Crocs Gave Away 100,000 Free Shoes', 'The Ugly Shoe "
    "That Saved Crocs'). Never a list of numbers, never the ending.\n"
)


def plain_titles(titles):
    """Titles without the channel's own name (a writer glued 'Boardroom Tales' in front of all three titles on
    22 Dec 2026), without doubles."""
    from upload import strip_channel
    return list(dict.fromkeys(t for t in (strip_channel(t) for t in titles or []) if t))


def seed_title(pick, name="", kind="long"):
    """The hand-written headline of a seed story ('Yahoo Said No to Buying Google for $1 Million') is a title
    candidate too, when it is a sentence and not a label."""
    t = " ".join(str((pick or {}).get("topic") or "").split())
    if not 25 <= len(t) <= 70 or ":" in t or len(t.split()) < 5:
        return ""
    return t if not name or names_it(t, name) or names_it(t, (pick or {}).get("brand")) else ""


def _packaging_examples(name):
    try:
        import library
        return library.packaging_examples(name, seed=len(str(name)))
    except Exception:  # noqa: BLE001
        return ""


def package(ask, script_text, brand_hint="", sheet="", kind="long", searches=()):
    """Packager: titles/thumbnail/description written from the FINAL script. Returns dict or {}."""
    prompt = (PACKAGER_RULES + (SHORT_TITLE_RULE if kind == "short" else "")
              + (f"Brand: {brand_hint}\n" if brand_hint else "") + search_desk.prompt_line(searches) + _packaging_examples(brand_hint) + sheet +
              "FINAL SCRIPT:\n" + script_text[:9000] +
              "\nReturn ONLY JSON: {\"titles\": [\"...\"], \"best_title\": 0, \"thumb_number\": \"...\", "
              "\"thumb_texts\": [\"...\", \"...\"], \"thumb_badge\": \"...\", \"thumb_emotion\": \"shocked\", "
              "\"description\": \"...\", \"tags\": [\"...\"], \"pinned_comment\": \"...\"}")
    try:
        data = ask(prompt, lambda d: isinstance(d.get("titles"), list) and len(d["titles"]) >= 2)
        print("Agent 'packager': new titles and thumbnail text")
        data["titles"] = plain_titles(data["titles"])
        return data
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Agent 'packager' skipped:", str(e)[:120])
        return {}


_ODD = str.maketrans({"\u00a0": " ", "\u2007": " ", "\u2009": " ", "\u202f": " ", "\u200b": "",
                      "\u2010": "-", "\u2011": "-", "\u2012": "-"})


def plain_chars(x):
    """Odd spaces and hyphens the AI likes ('2.4\u202fmillion', 'Cost\u2011Cut') become plain ones: the caption
    and thumbnail fonts have no glyph for them (a box, or '2.4MILLION' once the thumbnail dropped it).
    Works on strings, lists and dicts."""
    if isinstance(x, str):
        return x.translate(_ODD)
    if isinstance(x, list):
        return [plain_chars(v) for v in x]
    if isinstance(x, dict):
        return {k: plain_chars(v) for k, v in x.items()}
    return x
