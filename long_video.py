"""Video Factory v4 - animated long video (9-10 min, 16:9, business & brand stories).

Cartoon AI images with camera motion (one image gives several 'camera angles'), animated charts,
stock footage only as a last resort, highlighted captions, chapter labels, opening title card,
stat pop-ups, music bed with gentle ducking, sound effects, two click-optimised thumbnails.
Output in output/: long.mp4, thumbnail_a.jpg, thumbnail_b.jpg, upload_info.txt
"""
import io
import json
import os
import random
import re
import shutil
import time
import zlib

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

import badge
import bank
import fx
import llm
import visuals
import rig
import room
import search_desk
import scene as scene_mod
import acting
import agents
import covers
import meeting
import props
import gates
import learn
import library
import objects
import story_seeds
import toyfilm
import strategy
from studio import Studio
from main import (ANGLES, BANNED_SLUG, BEAT_SEC, FALLBACK_QUERIES, GRADES, HIST, OUT, VOICE_RATE, WORK,
                  add_beat, add_headline, ask, ask_light, ass_time, clean_scene, clean_topic, final_desks,
                  history_entry, main_look, narrator_for, speakable, make_cast, norm_text, pick_background,
                  real_claim, recheck, run,
                  sources_line, voice_all, write_meta)

W, H = 1280, 720          # the picture is drawn at this size
OUT_W, OUT_H = 1920, 1080  # and delivered at this size
N_CHAPTERS = 8
SEG = 4.2  # seconds per shot: a new camera framing every ~4s keeps attention
FAST_SEG, FAST_FOR = 2.7, 40.0  # most viewers decide in the first 40 seconds: quicker cuts there
OPENER_SEC = 3.6  # the first shot stays wide while the opening words stand beside the character
THIN_STORY = 16  # fewer verified facts than this cannot carry a long video
CARD_SEC = 1.3  # full-screen chapter card between chapters
TARGET_WORDS = 1430  # about 8.5 minutes of narration at ~170 words a minute
# ---------------------------------------------------------------- LLM
def outline_prompt(used, angle, pick=None):
    name = agents.famous_name(pick) if pick else ""
    chosen = (f"Tell THIS story: {pick['topic']} (brand: {pick['brand']}). "
              + (f"Viewers know it as '{name}': use that name in the titles and say it in the first sentence.\n"
                 if name and name != pick["brand"] else "")
              + (f"In one sentence: {pick['story']}\n" if pick.get("verified") and pick.get("story")
                 else f"Possible cold open: {pick['hook']}\n")
              + agents.fact_sheet(pick) if pick else
              "Only tell a story that really happened and is well documented. If you are not sure it is real, "
              "pick a more famous story.\n")
    return (
        "You write scripts for 'Boardroom Tales', an animated YouTube channel telling business and brand "
        "stories as cartoon documentaries for a global English-speaking audience.\n"
        f"Story angle for this video: {angle}.\n"
        + chosen +
        "The story must NOT repeat any of these earlier videos (newest first): " + agents.used_digest(used) + "\n"
        "Prefer famous brands people instantly recognise, and stories with a dramatic number "
        "(money made or lost, stores, users) and a clear turning point.\n"
        "Plan a documentary-style video of 9-10 minutes with exactly 8 chapters. The story needs "
        "tension, a clear turning point and a payoff. Chapter 1 opens with a hook and promises what "
        "the viewer will understand by the end.\n"
        "Rules: use only well-known, verifiable facts. Never invent numbers, quotes or dates. "
        "Key points must be facts you are confident about. Tell stories; never give investment advice.\n"
        "Each chapter gets its OWN facts: no fact or number belongs to two chapters. Give the strangest facts "
        "(a ban, a refusal, an accident, a fight, a rumour) their own chapter; sales figures are background, never "
        "the subject of more than one chapter, and no chapter is only about market shares or sales. After the cold "
        "open the chapters run in the order things happened, and each one is about something somebody DOES (a dare, a "
        "refusal, a panic, a U-turn), never about a theme like 'What it means today' or 'Numbers that turned heads'. "
        "Key points come ONLY from the fact sheet: no number, reaction or result that is not on it. Chapter titles "
        "are short and curious (max 6 words).\n"
        "Chapter 1 is a COLD OPEN: start at the most dramatic moment OF THIS STORY (the topic above, never a "
        "side fact from the sheet), then promise the payoff. "
        "Every chapter ends with an open question that the next chapter answers (a re-hook every ~70 seconds). "
        "Chapters 3 and 6 end on a natural pause (good mid-roll ad spots).\n"
        "TITLES: write 5 options (40-65 characters). Each must contain the brand name and use a different "
        "frame. " + agents.TITLE_FRAMES +
        "Honest: the video must deliver on it. best_title = index (0-4) of the most clickable one.\n"
        "THUMBNAIL (most important for clicks):\n"
        "- thumb_number: the single most dramatic TRUE number of the story, very short, e.g. '$30 BILLION', "
        "'600 STORES CLOSED', '1 BAD DECISION'. Max 3 words. It must say WHAT is counted: '$36 BILLION' or "
        "'36 BILLION BRICKS', never a bare '36 BILLION'. Must be a real number from the story (on the verified fact sheet when there is one), never invented or rounded up.\n"
        "- thumb_texts: 2 options, each 1-3 words ALL CAPS naming a concrete thing of THIS story (an object, a "
        "deal, a mistake: 'A FREE BOOKLET', 'ONE TYPO', 'SOLD FOR $1'). The brand name may be used. Never "
        "adjectives or hype words like UNBELIEVABLE, SHOCKING, INSANE, UNSTOPPABLE, LEGENDARY. Do not just "
        "repeat the title.\n"
        "- thumb_badge: 1-2 words ALL CAPS label such as THE FALL, THE RISE, TRUE STORY.\n"
        "- thumb_prompt and thumb_prompt_b: two DIFFERENT sentences describing a dramatic cartoon BACKGROUND "
        "(no people) with one iconic prop of the story, e.g. 'a giant coffee cup on fire in a dark city', "
        "'a shattered smartphone on a stage under a spotlight', 'a mountain of cash collapsing'. Prop on the "
        "right half, dark simple left half. No text, no logos.\n"
        "- cast: the main cartoon character (an archetype like 'the founder' or 'the CEO', NOT a real person's "
        "likeness) and optionally a rival (for rivalry stories). Each look uses ONLY these options: hat one of "
        "none|fedora|cap|top|hardhat|beanie, gender male|female (the gender of the real person the story is "
        "about - a woman's story gets a woman), hair one of none|spiky|side|bun|short (men) or "
        "long|bob|ponytail|bun (women), mustache true/false, beard true/false, glasses true/false, suit_color and "
        "hat_color as hex like '#2f5fb3'. Fit the era and industry.\n"
        "- thumb_emotion: the main character's emotion on the thumbnail: shocked (bad news)|amazed (good news)|"
        "worried|smug|angry.\n"
        "pinned_comment = one engaging question for viewers.\n"
        "verify = every number and claim used in titles, description and thumbnail.\n"
        "Return ONLY JSON: {\"topic\": \"...\", \"brand\": \"brand name\", \"titles\": [\"5 titles\"], "
        "\"best_title\": 0, \"description\": \"3 sentences, first one is a hook\", \"tags\": [\"10 tags\"], "
        "\"thumb_number\": \"...\", \"thumb_texts\": [\"...\", \"...\"], \"thumb_badge\": \"...\", "
        "\"thumb_prompt\": \"...\", \"thumb_prompt_b\": \"...\", \"thumb_query\": \"...\", \"thumb_emotion\": \"amazed\", "
        "\"cast\": {\"main\": {\"hat\": \"fedora\", \"hair\": \"none\", \"mustache\": true, \"beard\": false, "
        "\"glasses\": false, \"suit_color\": \"#2f5fb3\", \"hat_color\": \"#4f6b3a\"}, \"rival\": null}, "
        "\"pinned_comment\": \"...\", \"verify\": [\"...\"], "
        "\"chapters\": [{\"title\": \"...\", \"key_points\": [\"4-5 short facts\"]}]}"
    )


STRUCTURE_LABEL = (r"^\s*(?:the\s+)?(?:payoff|pay-off|setup|set-up|climax|resolution|epilogue|prologue|aftermath|"
                   r"rise|fall|crash|turnaround|twist|turning\s+point|lessons?|new\s+era|act\s+\w+|part\s+\w+)"
                   r"\s*[-–—:|]\s+(?=\S)")
CLIFF_WORDS = 9


def clean_cliffhanger(text):
    """The on-screen re-hook question: one short question (max CLIFF_WORDS words, ends with '?'), never cut
    mid-sentence and never ad-unfriendly. Anything that cannot be made into that is dropped (no box)."""
    import studio as studio_mod  # noqa: PLC0415
    q = re.sub(r"\s+", " ", norm_text(text)).strip().strip('"\'').strip()
    q = re.sub(r"^(cliffhanger|question|teaser)\s*[:\-]\s*", "", q, flags=re.I)
    if "?" in q:
        q = q[:q.index("?") + 1]      # only the first question
    words = q.rstrip("?.!").split()
    if not words or len(words) > CLIFF_WORDS or not re.search(r"[A-Za-z]", q) or studio_mod.ad_words(q):
        return ""
    q = " ".join(words) + "?"
    return q[:1].upper() + q[1:]


def chapter_prompt(o, i, titles):
    last = len(o["chapters"]) - 1
    ch = o["chapters"][i]
    if i == 0:
        pos = ("This is the FIRST chapter: open with a gripping hook in the very first sentence, then "
               "promise what the viewer will understand by the end.")
    elif i == last:
        pos = ("This is the LAST chapter: finish with the main lesson, then ask viewers ONE specific question "
               "they can answer in a few words, best a choice they would make in the story (e.g. 'Would you have "
               "sold for a billion, or held on?'), never a vague 'what do you think?'. Then invite them to "
               "subscribe.")
    else:
        pos = ("Continue the story smoothly from the previous chapter and end with a short teaser line "
               "that makes the viewer want the next chapter.")
    # re-hooks that keep their promise: the teaser points at what the NEXT chapter really covers, and the
    # question the previous chapter left open is answered early in this one (an open loop that never
    # closes feels like clickbait and viewers leave)
    if i < last:
        nxt = o["chapters"][i + 1]
        pos += (f"\nThe NEXT chapter is '{nxt.get('title', '')}' and covers: "
                f"{json.dumps(nxt.get('key_points', [])[:3])}. The teaser line and the 'cliffhanger' question "
                "must point at THAT (without giving the answer away), never at something no chapter covers.")
    prev_q = str(o["chapters"][i - 1].get("cliffhanger") or "").strip() if i > 0 else ""
    if prev_q:
        pos += (f"\nThe narrator just asked: \"{prev_q}\". Answer it within the first two scenes by simply telling "
                "what happened - never by saying 'you asked' or 'the previous chapter'.")
    later = [f"{c.get('title', '')}: {'; '.join(map(str, c.get('key_points', [])[:2]))}" for c in o["chapters"][i + 1:]]
    if later:
        pos += ("\nSAVE FOR LATER CHAPTERS (do not tell, name or summarise any of this now): "
                + " | ".join(later)[:1500])
    told = o.get("_told") or []
    if told:
        pos += ("\nALREADY TOLD (the viewer has heard this; do not tell it again, not even in other words; an old "
                "number may come back once at most): " + " | ".join(told)[:3800])
    pos += ("\nThe viewer hears ONE flowing story and sees cartoons: never mention chapters, charts, counters, "
            "screens, 'the next chapter', 'stay tuned' or 'in this video'.")
    return (
        f"Video topic: {o['topic']}\nVideo title: {o['title']}\n"
        f"All chapters: {json.dumps(titles)}\n"
        f"Now write chapter {i + 1} of {last + 1}: {ch['title']}\n"
        f"Key points: {json.dumps(ch.get('key_points', []))}\n{pos}\n"
        + agents.fact_sheet(o.get("_pick")) +
        "Storytelling style: build scenes from REAL moments on the fact sheet (a date, a decision, a number), mix "
        "short punchy sentences with longer ones, show cause and effect, one surprising detail per scene. Never "
        "invent weather, dialogue, quotes, feelings of real people or specific moments that are not documented; "
        "describe places only in general terms (an office, a factory). Avoid filler and clichés such as "
        "'jaw-dropping', 'buckle up', 'let's dive in', 'in today's video', 'game-changer'.\n"
        "Voice of the channel (like the top cartoon-story channels): a calm, dry, witty narrator telling a crazy TRUE story to a friend. Every 2-3 sentences land a small joke that comes from a REAL fact: irony, an absurd contrast, understatement (e.g. \"This went about as well as you would expect.\"). Never bend a fact for a joke. Explain WHY things happened in simple words (the business trick behind it), so the viewer learns something and feels smart. Talk to the viewer as 'you' now and then. When the FACT SHEET has doubters (critics, investors, the press, rivals) let them doubt or laugh in what they REALLY said or did; when it has none, leave them out. When you explain a business mechanism, start with 'You see,' or 'Here's the trick:' and compare it with something everyday the viewer knows (a lemonade stand, a gym membership, a restaurant menu).\n"
        + agents.RHYTHM + library.sample(i, o.get("brand", "")) +
        "Tell what happened in the simple past tense. Introduce every person with full name and role the first time. "
        "Each sentence follows from the one before ('but', 'so', 'then'): somebody wants something, something gets in "
        "the way, and it gets worse or better - never a list of figures.\n"
        "Write the narration as exactly 4 scenes. Each scene narration is 60-76 words, conversational "
        "English meant to be spoken aloud, short punchy sentences, no stage directions. Use only the key "
        "points and other facts you are certain about. Never invent numbers or quotes.\n"
        "Each scene gets:\n"
        "- 'emotion' of the main character: neutral|happy|excited|amazed|shocked|worried|angry|sad|smug|thinking. "
        "It must FIT what the scene says: amazed = a GOOD surprise, shocked = a BAD surprise, worried = stress (the "
        "only ones that sweat); good news never gets worried/shocked (follow the story beats, vary it).\n"
        "- 'background': one sentence describing the PLACE only (no people), matching the era, e.g. 'a cramped "
        "1980s garage workshop full of circuit boards'. Keep the same place for scenes that happen there.\n"
        "- 'show_character': false only for scenes that should show just the place; 'rival': true when the "
        "rival should appear too" + (" (this story has a rival)" if o.get("cast", {}).get("rival") else "") + ".\n"
"- 'action': walk_in (character enters, good for a new place), walk_across, or stand.\n"
        "- 'prop': one object shown next to the character, from: money_bag, cash, coins, phone, laptop, coffee, "
        "shopping_bag, contract, trophy, briefcase, rocket, lightbulb, box, burger, sneaker, car, crown, bomb, "
        "or none.\n"
        "- 'effect' for big moments only: money_rain, confetti, sparkles, smoke (failure), fire (disaster), "
        "or none.\n"
        "- 'gag': whole-body cartoon reaction of the main character on the funniest or most dramatic beat: jump (joy, a win), fall_over (shock, a disaster), spin (sudden change of plan), shiver (fear), shrink (embarrassed, losing), or none. Use gags in about 1 of every 3 scenes.\n"
        "- 'extras': 0-3 background people (staff, customers, investors) when the place would be busy.\n"
        "- 'mood': light of the beat: day, warm, gold (success), night, crisis (trouble), cold (collapse). "
        "Use 3-5 different moods across the video.\n"
        "- 'sign_text': optional words on a sign in the place (store name, 'GRAND OPENING', 'CLOSED', 'SALE'), "
        "max 14 characters, or empty.\n"        "- 'search': 2-3 words naming a concrete filmable thing (backup), no brand names.\n"
        "- 'chart' (at most ONE scene in this chapter, when the chapter has well-known numbers): "
        "{\"type\": one of \"line\" (growth over years), \"bar\" (a few years compared), \"versus\" (companies "
        "compared, 2-5 names), \"donut\" (market share %), \"counter\" (one shocking number, 1 point), "
        "\"title\": \"short title\", "
        "\"prefix\": \"$ or empty\", \"suffix\": \"B, M, % or empty\", \"source\": \"where the numbers come from\", "
        "\"points\": [[\"label\", number], ...] (1 point for counter, 2-5 for versus/donut, 3-7 otherwise)}. Only numbers you are sure about. The narration of "
        "that scene should talk about those numbers.\n"
        "Also give 'fact_box': ONE surprising, true 'did you know' fact related to this chapter, max 12 words "
        "(shown on screen), and 'cliffhanger': a short open question (max 8 words) that the NEXT chapter "
        "answers, e.g. 'So why did they say no?'.\n"
        "Also give 'verify': the specific numbers, dates or claims from this chapter (including chart numbers).\n"
        "Return ONLY JSON: {\"scenes\": [{\"narration\": \"...\", \"emotion\": \"...\", \"background\": \"...\", "
        "\"show_character\": true, \"rival\": false, \"action\": \"stand\", \"prop\": \"none\", "
        "\"effect\": \"none\", \"gag\": \"none\", \"extras\": 0, \"mood\": \"day\", \"sign_text\": \"\", \"search\": \"...\", "
        "\"chart\": null}], \"fact_box\": \"...\", \"cliffhanger\": \"...\", \"verify\": [\"...\"]}"
    )


ANGLE_LABEL = re.compile(r"^\s*(?:" + "|".join(re.escape(a.split(":")[0]) for a in ANGLES) + r")\s*[:\-–—]\s*", re.I)


def ok_outline(d):
    ch = d.get("chapters")
    if not isinstance(ch, list) or len(ch) < 5 or not all(isinstance(c, dict) for c in ch):
        return False
    for k in ("topic", "brand", "description", "thumb_number", "thumb_badge", "thumb_prompt",
              "thumb_prompt_b", "thumb_query", "pinned_comment", "thumb_emotion"):
        d[k] = norm_text(d.get(k)).strip()
    # the writer sometimes copies the angle label into the topic ('THE COMEBACK: Airbnb's ...')
    d["topic"] = ANGLE_LABEL.sub("", d["topic"]).strip()
    titles = d.get("titles")
    if not isinstance(titles, list):
        titles = [d.get("title")]
    titles = [norm_text(t).strip() for t in titles if t and norm_text(t).strip()]
    if not titles or not d["topic"]:
        return False
    try:
        best = int(d.get("best_title", 0))
    except (TypeError, ValueError):
        best = 0
    best = best if 0 <= best < len(titles) else 0
    d["title"] = titles[best][:95]
    d["alt_titles"] = [t for i, t in enumerate(titles) if i != best]
    tt = d.get("thumb_texts")
    tt = [norm_text(x).strip() for x in (tt if isinstance(tt, list) else [tt]) if x]
    while len(tt) < 2:
        tt.append(tt[0] if tt else (d["brand"] or d["title"].split(":")[0])[:20])
    # empty hype words tell the viewer nothing: the brand name works better on a thumbnail
    tt = [x for x in tt if x.upper().strip("!?. ") not in HYPE] or [(d["brand"] or "TRUE STORY").upper()[:20]]
    while len(tt) < 2:
        tt.append(tt[0])
    d["thumb_texts"] = tt[:2]
    if len(d["thumb_number"].split()) > 4:
        d["thumb_number"] = ""
    for c in ch:
        title = norm_text(c.get("title")).strip()
        title = re.sub(r"^\s*chapter\s*\d+\s*[-–—:.]\s*", "", title, flags=re.I)  # the card already numbers it
        # writing jargon never reaches the screen or the description ('Cold open - The cancelled bookings')
        title = re.sub(r"^\s*(?:the\s+)?(?:cold\s+open|intro(?:duction)?|hook|teaser|outro|conclusion)\s*"
                       r"(?:[-–—:|.]\s*|$)", "", title, flags=re.I).strip()
        # story-structure labels in front of the real title ('Payoff – Lessons from the Comeback')
        title = re.sub(STRUCTURE_LABEL, "", title, flags=re.I).strip() or title
        kp = c.get("key_points", [])
        c["key_points"] = [norm_text(x) for x in kp] if isinstance(kp, list) else [norm_text(kp)]
        if not title and c["key_points"]:  # a chapter called only 'Cold open': name it after what happens
            title = " ".join(c["key_points"][0].split()[:6]).rstrip(".,;:")
        c["title"] = title or "The Story"
    tags = d.get("tags", [])
    d["tags"] = [norm_text(t) for t in tags] if isinstance(tags, list) else []
    cast = d.get("cast") if isinstance(d.get("cast"), dict) else {}
    d["cast"] = {"main": cast.get("main") if isinstance(cast.get("main"), dict) else {},
                 "rival": cast.get("rival") if isinstance(cast.get("rival"), dict) else None}
    v = d.get("verify", [])
    d["verify"] = [norm_text(x) for x in v if x] if isinstance(v, list) else []
    return True


def ok_chapter(d):
    sc = d.get("scenes")
    if not isinstance(sc, list):
        return False
    sc[:] = [s for s in sc if clean_scene(s)]
    if not 2 <= len(sc) <= 6:
        return False
    for s in sc:
        s["image_prompt"] = norm_text(s.get("image_prompt")).strip()
    v = d.get("verify", [])
    d["verify"] = [norm_text(x) for x in v if x] if isinstance(v, list) else []
    return True


# ---------------------------------------------------------------- Stock (backup when AI images run out)
def stock_photo(query):
    headers = {"Authorization": os.environ["PEXELS_API_KEY"]}
    r = requests.get("https://api.pexels.com/v1/search", headers=headers, timeout=30,
                     params={"query": query, "orientation": "landscape", "per_page": 15, "size": "large"})
    r.raise_for_status()
    photos = r.json().get("photos", [])
    if not photos:
        return None
    p = random.choice(photos[:8])
    resp = requests.get(p["src"]["large2x"], timeout=60)
    resp.raise_for_status()
    return resp.content


def download(url, path):
    with requests.get(url, stream=True, timeout=180) as resp:
        resp.raise_for_status()
        with open(path, "wb") as fh:
            for part in resp.iter_content(1 << 20):
                fh.write(part)


def scene_clips(query, n, used_ids, idx):
    if n <= 0:
        return []
    headers = {"Authorization": os.environ["PEXELS_API_KEY"]}
    query = norm_text(query).strip() or random.choice(FALLBACK_QUERIES)
    pool, backup = [], []
    for q in [query, query.split()[0], random.choice(FALLBACK_QUERIES)]:
        r = requests.get("https://api.pexels.com/videos/search", headers=headers, timeout=30,
                         params={"query": q, "orientation": "landscape", "per_page": 20, "size": "medium"})
        r.raise_for_status()
        have = {p["id"] for p in pool + backup}
        for v in r.json().get("videos", []):
            if v["id"] in used_ids or v["id"] in have or v["duration"] < 4:
                continue
            slug = (v.get("url") or "").lower()
            (backup if any(b in slug for b in BANNED_SLUG) else pool).append(v)
        if len(pool) >= n:
            break
    pool = pool or backup
    if not pool:
        raise SystemExit(f"No footage found for '{query}'")
    random.shuffle(pool)
    chosen = pool[:n]
    while len(chosen) < n:
        chosen.append(random.choice(chosen))
    res = []
    for j, v in enumerate(chosen):
        files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 960]
        if not files:
            files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4"]
        files.sort(key=lambda f: abs((f.get("width") or 0) - W))
        path = WORK / f"clip_{idx}_{j}.mp4"
        download(files[0]["link"], path)
        used_ids.add(v["id"])
        res.append((path, float(v["duration"])))
    return res


# ---------------------------------------------------------------- Segment rendering
def enc(out):
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", str(out)]


def clip_segment(clip, cdur, sub, out):
    start = random.uniform(0, cdur - sub - 0.1) if cdur > sub + 0.2 else 0
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps=30,"
          + random.choice(GRADES))
    cmd = ["ffmpeg", "-y"]
    if cdur < sub + 0.2:
        cmd += ["-stream_loop", "-1"]
    cmd += ["-ss", f"{start:.2f}", "-i", str(clip), "-t", f"{sub:.3f}", "-vf", vf, "-an"] + enc(out)
    run(cmd)


# ---------------------------------------------------------------- Captions (highlighted words + chapter label)
def clean_tok(t):
    return re.sub(r"[{}\\]", "", t)


def wrap(text, width):
    out, cur = [], ""
    for wd in text.split():
        if len(cur) + len(wd) + 1 > width and cur:
            out.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    if cur:
        out.append(cur)
    return "\\N".join(out)


def write_ass(words, chapters, path, opener="", skip=(), extras=(), pops=(), mute=()):
    """extras: [(start, end, 'Fact'|'Question', text)] on-screen boxes. pops: when objects are on screen (no
    number pop-up in the same place). mute: the sentence itself fills the screen (no second copy of it)."""
    busy = list(skip) + [(a - 1.6, b) for a, b in pops] + [(a, b) for a, b, kind, _ in extras if kind.startswith("Question")]
    cards = [a - CARD_SEC for a, _ in chapters[1:]]   # the chapter cards: no caption of the last words on them
    stats = [st for st in fx.find_stats(words, min_gap=7.0, start_after=4.0)
             if not re.fullmatch(r"(?:[A-Z]+ )?(1[89]|20)\d\d", st[1])  # a year alone says nothing, and stood on faces
             and not any(a - 0.5 <= st[0] <= b for a, b in busy)]  # no pop-ups on top of charts/questions
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1280\nPlayResY: 720\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,"
        "BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
        "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"Style: Default,{fx.sentence_font()[0]},78,&H00FFFFFF,&H000000FF,&H00000000,&H78000000,{fx.sentence_font()[1]},"
        "0,0,0,100,100,0,0,1,5,2,2,70,70,34,1\n"
        "Style: Chap,DejaVu Sans,30,&H00FFFFFF,&H000000FF,&H00A0561F,&H00000000,-1,0,0,0,100,100,1,0,3,10,0,7,40,40,34,1\n"
        f"Style: Open,{fx.big_font_name()},140,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,{fx.big_bold()},0,0,0,100,100,2,0,1,7,3,4,60,60,0,1\n"
        + fx.stat_style(1280, 720, 110, align=4) + "\n"
        "Style: Fact,DejaVu Sans,30,&H001E1E1E,&H000000FF,&H0040D4FF,&H00000000,-1,0,0,0,100,100,0,0,3,14,0,7,40,40,90,1\n"
        f"Style: Question,{fx.big_font_name()},66,&H00FFFFFF,&H000000FF,&H003040E0,&H00000000,{fx.big_bold()},0,0,0,100,100,1,0,3,18,0,4,50,50,0,1\n"
        f"Style: Sub,{fx.big_font_name()},44,&H00FFFFFF,&H000000FF,&H000000E6,&H00000000,{fx.big_bold()},0,0,0,100,100,1,0,3,14,0,9,40,40,40,1\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    chunks = fx.caption_chunks(words, 5)
    lines = []
    for ci, ch in enumerate(chunks):
        chunk_end = chunks[ci + 1][0][1] if ci + 1 < len(chunks) else ch[-1][2] + 0.25
        chunk_end = min(chunk_end, ch[-1][2] + 0.7)  # stays through short pauses: more time to read
        for k, w in enumerate(ch):
            start = w[1]
            end = ch[k + 1][1] if k + 1 < len(ch) else chunk_end
            if end <= start:
                end = start + 0.05
            if any(a - 0.05 <= start < b for a, b in mute):
                continue
            end = min([end] + [c for c in cards if start < c < end])
            parts = []
            for j, t in enumerate(ch):
                tok = clean_tok(str(t[0]).rstrip("—–"))  # a dash only marks the pause
                parts.append("{\\c&H00FFFF&}" + tok + "{\\c&HFFFFFF&}" if j == k else tok)
            lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{' '.join(parts)}")
    # (no 'CHAPTER 3 - ...' strip any more: the full-screen card just said it, and it covered signs and chart titles)
    if opener:
        # opening title card = the thumbnail promise, so the viewer knows they clicked the right video
        lines.append(f"Dialogue: 2,{ass_time(0.1)},{ass_time(3.0)},Open,,0,0,0,,"
                     "{\\fad(150,350)\\fscx75\\fscy75\\t(0,220,\\fscx104\\fscy104)\\t(220,400,\\fscx100\\fscy100)}"
                     + "\\N".join(clean_tok(x) for x in opener.upper().split("\\N")))
    for t0, t1, kind, text in extras:
        if kind == "Sub":
            body = ("{\\fad(150,250)\\fscx60\\fscy60\\t(0,180,\\fscx108\\fscy108)\\t(180,320,\\fscx100\\fscy100)}"
                    + clean_tok(text))
        elif kind == "Fact":
            body = "{\\fad(200,300)\\fs24\\c&H2050C0&}DID YOU KNOW?\\N{\\fs30\\c&H1E1E1E&}" + wrap(clean_tok(text), 30)
        else:
            on_chart = any(a - 0.2 <= t0 <= b for a, b in skip)
            # over a chart the question becomes a centred card (looks intended, never half-covers the bars)
            top = kind == "Question^"   # somebody stands where the box usually is: one line above the heads
            pos = "\\an5\\pos(450,566)\\fs46" if on_chart else ("\\an8\\pos(640,26)\\fs46" if top else "")
            body = ("{" + pos + "\\fad(150,200)\\fscx70\\fscy70\\t(0,200,\\fscx105\\fscy105)\\t(200,350,\\fscx100\\fscy100)}"
                    + wrap(clean_tok(text.upper()), 18 if not on_chart and not top else 60))
        lines.append(f"Dialogue: 3,{ass_time(t0)},{ass_time(t1)},{kind.rstrip('^')},,0,0,0,,{body}")
    for t0, t1, text in fx.stat_events(stats, dur=2.0):
        lines.append(f"Dialogue: 1,{ass_time(t0)},{ass_time(t1)},Stat,,0,0,0,,{text}")
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return stats


# ---------------------------------------------------------------- Thumbnails
def clean_caps(text):
    # '2.4\u202fMILLION' (a narrow no-break space) once came out as '2.4MILLION': every odd space or dash is
    # made plain first, then anything a thumbnail font may not have is dropped
    t = re.sub(r"[\s\u00a0\u2007\u202f\u2009]+", " ", str(text or "")).translate(DASHES).upper()
    return re.sub(r" {2,}", " ", re.sub(r"[^A-Z0-9 $%?!'&.,+-]", "", t)).strip()


DASHES = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
                        "\u2019": "'", "\u2018": "'"})


def fit_font(d, text, max_w, max_h, start=260):
    size = start
    while size > 40:
        f = ImageFont.truetype(fx.big_font_path(), size)
        l, t, r, b = d.textbbox((0, 0), text, font=f)
        if r - l <= max_w and b - t <= max_h:
            return f, (l, t, r, b)
        size -= 6
    f = ImageFont.truetype(fx.big_font_path(), 40)
    return f, d.textbbox((0, 0), text, font=f)


def draw_text(img, xy, text, f, fill, stroke=12, shadow=10, angle=0):
    """Text with thick outline + drop shadow, optionally tilted."""
    d0 = ImageDraw.Draw(img)
    l, t, r, b = d0.textbbox((0, 0), text, font=f, stroke_width=stroke)
    w, h = r - l + shadow + 20, b - t + shadow + 20
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((10 - l + shadow, 10 - t + shadow), text, font=f, fill=(0, 0, 0, 200), stroke_width=stroke,
           stroke_fill=(0, 0, 0, 200))
    d.text((10 - l, 10 - t), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))
    if angle:
        layer = layer.rotate(angle, resample=Image.BICUBIC, expand=True)
    img.paste(layer, xy, layer)
    return layer.size


def draw_arrow(img, tip, color):
    """Classic YouTube arrow pointing at the subject."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = tip
    k = 1.5
    shaft = [(x - 150 * k, y - 92 * k), (x - 55 * k, y - 30 * k), (x - 75 * k, y - 8 * k), (x - 170 * k, y - 70 * k)]
    head = [(x, y), (x - 100 * k, y - 5 * k), (x - 30 * k, y - 95 * k)]
    for poly in (shaft, head):
        d.polygon([(px + 6, py + 6) for px, py in poly], fill=(0, 0, 0, 160))
    d.polygon(shaft, fill=color, outline=(0, 0, 0), width=6)
    d.polygon(head, fill=color, outline=(0, 0, 0), width=6)
    img.alpha_composite(layer)


def badge_colors(hex_color):
    """(fill, text) for a brand-coloured badge: the brand colour, with black or white text that reads on it."""
    try:
        h = str(hex_color).lstrip("#")
        rgb = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, TypeError):
        return (225, 20, 30), (255, 255, 255)
    lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    if lum > 225:  # a white brand colour would vanish on the white outline: use dark grey
        rgb = (35, 35, 35)
        lum = 35
    return rgb, ((20, 20, 20) if lum > 150 else (255, 255, 255))


def make_thumb(bg, big, small, badge, accent, arrow, path, char=None, badge_fill=(225, 20, 30),
               badge_text=(255, 255, 255)):
    img = ImageOps.fit(bg, (W, H), Image.LANCZOS, centering=(0.65, 0.45))
    img = ImageEnhance.Brightness(img).enhance(1.12)
    img = ImageEnhance.Contrast(img).enhance(1.25)
    img = ImageEnhance.Color(img).enhance(1.45)
    img = ImageEnhance.Sharpness(img).enhance(1.6)
    img = img.convert("RGBA")
    # dark fade on the left 55% only, so the subject on the right stays bright
    grad = Image.new("L", (W, H))
    gd = ImageDraw.Draw(grad)
    for x in range(W):
        gd.line([(x, 0), (x, H)], fill=int(245 * min(1.0, max(0.0, 1.15 - x / (W * 0.62))) ** 1.2))
    img = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 255)), img, grad)
    # subtle vignette
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).rectangle((0, 0, W, H), outline=110, width=60)
    vig = vig.filter(ImageFilter.GaussianBlur(60))
    img = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 255)), img, vig)
    head = None
    if char is not None:
        # the channel's own puppet character, big, with a strong emotion = the 'face' that drives clicks
        sh = int(H * 1.35)
        spr = char.resize((int(char.size[0] * sh / char.size[1]), sh), Image.LANCZOS)
        cx = int(W * 0.79)
        top = int(H * 0.11 - 0.155 * sh)
        shadow = Image.new("RGBA", spr.size, (0, 0, 0, 0))
        shadow.paste((0, 0, 0, 170), (0, 0), spr.split()[3])
        shadow = shadow.filter(ImageFilter.GaussianBlur(14))
        img.paste(shadow, (cx - spr.size[0] // 2 + 14, top + 14), shadow)
        img.paste(spr, (cx - spr.size[0] // 2, top), spr)
        head = (cx, top + int(0.333 * sh), int(0.178 * sh))

    d = ImageDraw.Draw(img)
    big, small = clean_caps(big), clean_caps(small)
    canvas = img
    img = Image.new("RGBA", (W, H * 2), (0, 0, 0, 0))  # the words get their own layer (see the end)
    y, right = 128, 0
    if big:
        f, _ = fit_font(d, big, 700 if head else 780, 270, start=300)
        w, h = draw_text(img, (30, y), big, f, accent, stroke=13, shadow=12, angle=3)
        y += h - 14
        right = max(right, 30 + w)
    if small:
        words = small.split()
        half = len(words) // 2 + len(words) % 2
        lines = [small] if len(small) <= 13 or len(words) == 1 else [" ".join(words[:half]), " ".join(words[half:])]
        space = max(120, H - y - 30)
        for line in lines:
            f, _ = fit_font(d, line, 660 if head else 720, min(170, space // len(lines)), start=190)
            w, h = draw_text(img, (44, y), line, f, (255, 255, 255), stroke=11, shadow=10)
            y += h - 20
            right = max(right, 44 + w)
    box = img.getbbox()
    if box and box[3] > H - 24:  # 'BOOKLET' once ran off the bottom: shrink the whole block until it fits
        k = (H - 24 - box[1]) / (box[3] - box[1])
        part = img.crop(box)
        part = part.resize((max(1, int(part.size[0] * k)), max(1, int(part.size[1] * k))), Image.LANCZOS)
        img = Image.new("RGBA", (W, H * 2), (0, 0, 0, 0))
        img.paste(part, (box[0], box[1]))
        right = box[0] + int((right - box[0]) * k)
    canvas.alpha_composite(img.crop((0, 0, W, H)))
    img = canvas
    d = ImageDraw.Draw(img)
    bf = ImageFont.truetype(fx.big_font_path(), 50)
    badge = clean_caps(badge) or "TRUE STORY"
    l, t, r, b = d.textbbox((0, 0), badge, font=bf)
    d.rounded_rectangle((40, 30, 40 + (r - l) + 44, 30 + (b - t) + 30), radius=12, fill=tuple(badge_fill),
                        outline=(255, 255, 255), width=3)
    d.text((62 - l, 45 - t), badge, font=bf, fill=tuple(badge_text))
    if arrow:
        if head:
            tip = (head[0] - head[2] - 10, head[1] + head[2] // 2)
        else:
            tip = (min(W - 60, max(right + 290, 960)), 470)
        if tip[0] - 255 > right - 10:  # only draw when it does not cover the text
            draw_arrow(img, tip, (255, 40, 40, 255))
    img.convert("RGB").save(path, "JPEG", quality=92)


def thumb_background(data, query, plain_video, name):
    if data:
        print(f"Thumbnail {name}: AI background")
        return Image.open(io.BytesIO(data)).convert("RGB")
    print(f"Thumbnail {name}: drawn background")
    return scene_mod.drawn_background(scene_mod.theme_for(query) if name == "bg_a" else "stage", W, H,
                                      seed=7 if name == "bg_a" else 8)


def fetch_thumb_images(o):
    """Called first, while the free AI image budget is still available."""
    ch = o.get("character", "")
    a = visuals.ai_image(visuals.scene_prompt(o.get("thumb_prompt") or o["topic"], ch), important=True)
    b = visuals.ai_image(visuals.scene_prompt(o.get("thumb_prompt_b") or o.get("thumb_prompt") or o["topic"], ch),
                         important=True)
    print("Thumbnail AI images:", int(bool(a)) + int(bool(b)), "of 2")
    return a, b


FACT_SEC = 5.0


def fact_box_time(ch_start, ch_end, busy, want=12.0):
    """When the 'did you know' box appears: about 12 s into the chapter, never over a chart (the chart's numbers
    and the box would compete) and never into the closing question. None when there is no free spot."""
    t = ch_start + min(want, (ch_end - ch_start) * 0.4)
    last = ch_end - 3.5 - FACT_SEC
    while t <= last:
        clash = [b for a, b in busy if a < t + FACT_SEC and t < b]
        if not clash:
            return round(t, 2)
        t = max(clash) + 0.5
    return None


def same_fact(a, b):
    """'The formula sat in a vault for 86 years' ~ 'The vault stayed locked for 86 years?' -> True"""
    stop = {"the", "a", "an", "of", "in", "for", "and", "to", "was", "is", "its", "it", "that", "did", "you",
            "know", "on", "by", "with", "at", "from", "as", "were", "has", "had", "than", "more"}

    def parts(s):
        ws = re.findall(r"[a-z0-9$.%]+", s.lower().replace("\u2019", "'"))
        return {w for w in ws if w not in stop and not re.fullmatch(r"[\d.,$%]+", w)}, set(re.findall(r"\d[\d.,]*", s))
    wa, na = parts(a)
    wb, nb = parts(b)
    shared = len(wa & wb)
    return (bool(na & nb) and shared >= 1) or shared >= max(3, min(len(wa), len(wb)) * 0.6)


HYPE = {"UNBELIEVABLE", "SHOCKING", "INSANE", "CRAZY", "WOW", "AMAZING", "INCREDIBLE", "MIND-BLOWING",
        "MIND BLOWING", "EPIC", "OMG", "WILD", "STUNNING", "JAW-DROPPING", "UNREAL", "MUST WATCH", "SHOCKED",
        "STUNNED", "SHOCK", "WHOA", "UNSTOPPABLE", "LEGENDARY", "GENIUS", "HUGE", "MASSIVE", "BRILLIANT",
        "GAME CHANGER", "GAME-CHANGER", "ICONIC", "EMPIRE", "SUCCESS", "BIG WIN", "RECORD"}
# the corner badge follows the story angle (the writer's own badge was often a generic 'THE RISE')
ANGLE_BADGE = {"THE RISE": "THE RISE", "THE COLLAPSE": "THE FALL", "THE COMEBACK": "COMEBACK",
               "THE RIVALRY": "RIVALRY", "THE GAMBLE": "THE BET", "THE BIG MISTAKE": "BIG MISTAKE",
               "THE HIDDEN MACHINE": "HOW IT WORKS", "THE NUMBERS": "TRUE STORY",
               "WENT HILARIOUSLY WRONG": "EPIC FAIL", "THE ABSURD DETAIL": "TRUE STORY"}


GOOD_ANGLES = ("THE RISE", "THE COMEBACK")
BAD_ANGLES = ("THE COLLAPSE", "THE BIG MISTAKE", "WENT HILARIOUSLY WRONG")


def story_mood(o, ending=""):
    """+1 good-news story, -1 bad-news story, 0 unclear: from the angle, the titles and how the story ends."""
    angle = str(o.get("angle", "")).split(":")[0].strip().upper()
    if angle in GOOD_ANGLES:
        return 1
    if angle in BAD_ANGLES:
        return -1
    words = " ".join([str(o.get("title", "")), " ".join(o.get("alt_titles") or []), str(o.get("topic", ""))])
    v = acting.valence(words) + acting.valence(ending)
    return 1 if v >= 1 else -1 if v <= -1 else 0


def story_prop(scenes):
    """The object that turns up most often in the story (cash, car, box...): it goes on the cover."""
    count = {}
    for s in scenes or []:
        p = props.clean_prop(s.get("prop"))
        if p and p not in ("contract", "briefcase", "laptop", "phone"):
            count[p] = count.get(p, 0) + 1
    return max(count, key=count.get) if count else None


def cover_pair(o, bg_a, bg_b, look, emo_a, emo_b):
    """Cover A (used at upload) and cover B (rescue.py puts it on after two slow days): other words, other
    colours, other face."""
    name, words = o.get("name") or o.get("brand", ""), list(o["covers"])
    second = words[1] if len(words) > 1 else words[0]
    cols = rig.brand_colors(o.get("brand"))
    badge = badge_colors(cols[0]) if cols else ((225, 20, 30), (255, 255, 255))
    art = [objects.plain(n, 420) for n in o.get("cover_objects") or [] if objects.exists(n)]
    obj = story_prop(o.get("_scenes"))
    if not art and obj:
        art = [props.draw_prop(obj, 420)]
    for (l1, l2), bg, emo, shift, prop, path in (
            (words[0], bg_a, emo_a, 0, art[0] if art else None, "thumbnail_a.jpg"),
            (second, bg_b, emo_b, 2, art[1] if len(art) > 1 else None, "thumbnail_b.jpg")):
        emo = covers.face_for(l1, l2, emo, second=path.endswith("_b.jpg"))
        char = rig.draw_character(look, emo, covers.pose_for(emo), mouth=2, size=1500, facing=-1)
        covers.draw(OUT / path, bg, l1, l2, name, char, covers.palette_for(shift=shift),
                    prop, (W, H), badge)
    print("Covers:", " / ".join(words[0]), "|", " / ".join(second))


def thumbnails(o, plain_video, ai_bgs, ending=""):
    q = o.get("thumb_prompt") or o.get("thumb_query") or o["topic"]
    bg_a = thumb_background(ai_bgs[0], q, plain_video, "bg_a")
    bg_b = thumb_background(ai_bgs[1] or ai_bgs[0], q, plain_video, "bg_b")
    num = o.get("thumb_number", "")
    t1, t2 = o["thumb_texts"]
    brand = o.get("brand", "")
    look = main_look(o)  # the same character (and brand colours) as in the video
    emo_a = rig.clean_emotion(o.get("thumb_emotion") or "shocked")
    if emo_a in ("neutral", "thinking", "sad"):
        emo_a = "shocked"
    # open, expressive eyes sell a thumbnail: 'amazed' (wide eyes, sparkles) instead of 'excited' (eyes shut)
    if emo_a in ("excited", "happy"):
        emo_a = "amazed"
    mood = story_mood(o, ending)
    if mood > 0 and emo_a in ("shocked", "worried", "angry"):
        emo_a = "amazed"  # Rudolph's success story once got a sweating, shocked face
    elif mood < 0 and emo_a in ("amazed", "smug"):
        emo_a = "shocked"
    emo_b = {"shocked": "amazed", "amazed": "shocked", "worried": "smug", "smug": "worried",
             "angry": "shocked"}.get(emo_a, "amazed")
    if mood > 0 and emo_b in ("shocked", "worried"):
        emo_b = "happy"
    print(f"Thumbnail faces: {emo_a} / {emo_b} (story mood {mood:+d})")
    char_a = rig.draw_character(look, emo_a, rig.pick_pose(emo_a), mouth=2, size=900, facing=-1)
    char_b = rig.draw_character(look, emo_b, rig.pick_pose(emo_b), mouth=1, size=900, facing=-1)
    if o.get("covers"):
        try:
            return cover_pair(o, bg_a, bg_b, look, emo_a, emo_b)
        except Exception as e:  # noqa: BLE001
            print("New cover failed, the old layout is used:", str(e)[:120])
    # A: big number + the story's words (or the brand), yellow;  B: brand name + second text, red arrow
    badge = ANGLE_BADGE.get(str(o.get("angle", "")).split(":")[0].strip().upper()) or o["thumb_badge"]
    def stems(x):
        return {w.rstrip("S") for w in re.findall(r"[A-Z]{3,}", str(x or "").upper())}

    def repeats(text):  # '2.4M BOOKLETS' over 'FREE BOOKLET' says the same word twice
        return bool(num and text and stems(text) & stems(num))
    if repeats(t1) and t2 and not repeats(t2) and t2.upper().strip("!?. ") not in HYPE:
        t1, t2 = t2, t1
    weak = (t1 or "").upper().strip("!?. ") in HYPE
    if num and t1 and (set(t1.upper().split()) <= set(num.upper().split()) or repeats(t1)):
        weak = True  # '$30,000 CEREAL FUND' over 'CEREAL FUND' only repeats itself
    title_words = stems(o.get("title"))

    def echoes_title(text):  # the thumbnail should say what the title does not (2026 CTR studies)
        w = stems(text)
        return bool(w) and w <= title_words
    if echoes_title(t1) and t2 and not echoes_title(t2) and not repeats(t2) \
            and t2.upper().strip("!?. ") not in HYPE:
        t1, t2 = t2, t1
    big_a, small_a = num or t1, (brand if weak and brand else t1) if num else brand
    if num and small_a and len(str(small_a).split()) > 2 and brand and len(brand.split()) <= 2:
        small_a = brand  # thumbnails with 3 words or fewer get more clicks (never cut a phrase in half)
    badge_a, fill_a, text_a = badge, (225, 20, 30), (255, 255, 255)
    shown = f"{big_a} {small_a}".upper()
    if brand and brand.upper() not in shown and len(brand) <= 18:
        # viewers must see WHICH company it is: the brand name goes in the corner, in the brand's colour
        badge_a = brand.upper()
        cols = rig.brand_colors(brand)
        if cols:
            fill_a, text_a = badge_colors(cols[0])
    make_thumb(bg_a, big_a, small_a, badge_a, (255, 220, 0), False, OUT / "thumbnail_a.jpg", char_a,
               badge_fill=fill_a, badge_text=text_a)
    make_thumb(bg_b, brand or t2, t2, badge, (255, 70, 50), True, OUT / "thumbnail_b.jpg", char_b)


# ---------------------------------------------------------------- Main
def mmss(t):
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


def choose_long(used, S):
    """The story of the day with its research: (pick or None, angle, niche)."""
    used = list(used) + gates.failed_today()  # a story that failed a quality gate today is not tried again
    used += library.reserved()  # the hand-written stories on the shelf are not told here first
    angle = learn.pick_angle(ANGLES, "long")
    niche = strategy.pick_niche()
    print("Story angle:", angle, "| niche:", niche)
    pick = agents.choose_story(ask, used, angle, "long video (9-10 minutes, needs enough story for 8 chapters)",
                               niche)
    added = agents.deepen(ask_light, pick)
    if pick and len(pick.get("facts") or []) < THIN_STORY:  # not enough material for nine minutes: another story
        print(f"Story too thin for a long video ({len(pick['facts'])} facts): {pick.get('topic')}")
        other = agents.choose_story(ask, used + [history_entry(pick.get("brand"), pick.get("topic"), pick)], angle,
                                    "long video (9-10 minutes, needs enough story for 8 chapters)", niche)
        if other:
            added = agents.deepen(ask_light, other)
            if len(other.get("facts") or []) > len(pick["facts"]):
                pick = other
    S.log("content", "Arşivci", "ok" if added else "warn", f"makalenin tamamından {added} ek bilgi, toplam "
          f"{len((pick or {}).get('facts') or [])}")
    angle = story_seeds.fit_angle(angle, pick, ANGLES)
    return pick, angle, niche


def room_long(used, S):
    """Today's long story, written by the writers' room and packaged. Raises when no script passes the exam."""
    pick = None
    try:
        pick, angle, _niche = choose_long(used, S)
        if not pick:
            raise SystemExit("no verified story today")
        name = agents.famous_name(pick, pick.get("brand", "")) or pick.get("brand", "")
        S.log("content", "Hikaye avcısı + araştırmacı", "ok", pick["topic"], topic=pick["topic"], angle=angle)
        o, chapters = room.as_long(room.make(pick, "long", name, S), pick, angle)
        return pack_long(S, o, chapters, name, room.ask), chapters
    except (SystemExit, Exception) as e:
        S.log("content", "Yazar odası", "warn", f"senaryo çıkmadı: {str(e)[:120]}")
        if pick:
            gates.remember_failed(history_entry(pick.get("brand"), pick.get("topic"), pick))
        raise


def write_long(used, S, pick, angle):
    """The older writers (outline, then chapter by chapter), kept for days on which the writers' room is empty.
    Returns (outline, chapters, verify)."""
    used = list(used) + gates.failed_today() + library.reserved()
    o = ask(outline_prompt(used, angle, pick), ok_outline)
    o["topic"] = clean_topic(o["topic"], angle, pick, o.get("brand"))
    o["_pick"] = pick
    o["angle"] = angle
    name = agents.famous_name(pick, o.get("brand", "")) or o.get("brand", "")
    print("The name viewers know:", name)
    o["chapters"] = o["chapters"][:N_CHAPTERS]
    dropped = agents.clean_key_points(o["chapters"], pick)
    if dropped:
        S.log("quality", "Plan denetçisi", "fixed", f"kaynakta olmayan {dropped} madde plandan çıkarıldı")
    titles = [c["title"] for c in o["chapters"]]
    print("Topic:", o["topic"], "|", o["title"], "| Cast:", o.get("cast"))
    S.log("content", "Hikaye avcısı + araştırmacı", "ok" if pick else "warn",
          (pick or {}).get("topic", "no verified story, free writing"), topic=o["topic"], angle=angle)

    chapters, verify = [], [v for v in o.get("verify", []) if real_claim(v)]
    for i in range(len(o["chapters"])):
        cd = ask(chapter_prompt(o, i, titles), ok_chapter)
        chapters.append(cd["scenes"])
        o["chapters"][i]["fact_box"] = norm_text(cd.get("fact_box"))[:90]
        o["chapters"][i]["cliffhanger"] = clean_cliffhanger(cd.get("cliffhanger"))
        verify += cd.get("verify", [])
        o.setdefault("_told", []).append(" ".join(s["narration"] for s in cd["scenes"])[:520 if i else 900])
        print(f"Chapter {i + 1}/{len(o['chapters'])} written")
        time.sleep(2)

    if llm._MODELS.get("small_used", 0) > 5 and bank.files("short"):
        # nine minutes from a small model means invented people and dull repeats: a good banked Short instead
        raise SystemExit("every strong writer is used up today - no long video from a small model")

    # ---- agent team: length -> story -> comedy -> retention editor -> fact checkers -> producer -> packager
    total = sum(len(sc["narration"].split()) for scenes in chapters for sc in scenes)
    print(f"Script: {total} words (target {TARGET_WORDS})")
    S.log("content", "Senarist", "ok", f"{len(chapters)} chapters, {total} words")
    if total < TARGET_WORDS * 0.9:  # too short for 9-10 minutes: lengthen the shortest chapters with true detail
        per = TARGET_WORDS // max(1, len(chapters))
        for scenes in sorted(chapters, key=lambda c: sum(len(s["narration"].split()) for s in c))[:4]:
            agents.expand(ask, scenes, per, agents.fact_sheet(o.get("_pick")))
        total2 = sum(len(sc["narration"].split()) for scenes in chapters for sc in scenes)
        S.log("content", "Uzunluk editörü", "fixed" if total2 > total else "warn", f"{total} -> {total2} words")
    context = f"{o['topic']} | {o['title']} | angle: {angle}"
    n = 0
    for scenes in chapters:  # the story editor only steps in when a chapter reads like a dated list
        n += agents.story_shape(ask, scenes, agents.fact_sheet(o.get("_pick")), "documentary chapter", max_ratio=1.3)
    S.log("content", "Hikaye editörü", "fixed" if n else "ok", f"{n} scenes rewritten as a story")
    flat = [sc for scenes in chapters for sc in scenes]
    n = agents.punch_up(ask, flat, agents.fact_sheet(o.get("_pick")), jokes=3, max_ratio=1.3, chunk=16)
    S.log("content", "Komedi yazarı", "fixed" if n else "ok", f"{n} jokes added")
    half = len(flat) // 2
    for part_scenes in (flat[:half], flat[half:]):  # two halves keep each request small
        agents.edit_for_retention(ask, part_scenes, context)
    notes, still = agents.fact_check(ask, flat, context, verify, agents.fact_sheet(o.get("_pick")))
    verify = still + verify
    checked = [s["narration"] for s in flat]  # what the fact checker approved
    S.log("quality", "Doğruluk kontrolü", "fixed" if notes else "ok", f"{len(notes)} fixes, {len(still)} unconfirmed")
    web_notes, sources = agents.web_verify(flat, context, ask, o.get("_pick"))
    S.log("quality", "Kaynak + web kontrolü", "fixed" if web_notes else "ok",
          f"{len(web_notes)} fixes, {len(sources)} sources", unverified=len(still), sources=len(sources))
    charts0 = sum(1 for s in flat if s.get("chart"))
    agents.validate_charts(flat, o.get("_pick"))
    charts1 = sum(1 for s in flat if s.get("chart"))
    S.log("quality", "Grafik denetçisi", "fixed" if charts1 < charts0 else "ok", f"{charts0 - charts1} charts removed")
    # the producer judges the opening (cold open + chapter 2): that is where most viewers decide to stay
    scores, better_title = agents.producer_review(ask, flat[:8], o.get("title", ""), o.get("thumb_number", ""),
                                                  "long YouTube video (opening chapters)",
                                                  agents.fact_sheet(o.get("_pick")), max_fix=3, max_ratio=1.25)
    o["producer"] = scores
    S.log("quality", "Yapımcı", "ok" if scores else "skip", str(scores or "no score"),
          producer_overall=(scores or {}).get("overall"))
    hook = agents.hook_doctor(ask, flat, agents.fact_sheet(o.get("_pick")), "documentary (the cold open)",
                              topic=f"{o.get('brand', '')}: {o['topic']}")
    S.log("content", "Kanca doktoru", "fixed" if hook else "ok", hook or "kept the opening")
    recheck(S, flat, checked, context, agents.fact_sheet(o.get("_pick")))
    agents.drop_invented_quotes(flat, agents.fact_sheet(o.get("_pick")) + " " +
                                str((o.get("_pick") or {}).get("source_text", "")))
    o["gates"] = final_desks(S, flat, o.get("_pick"), web_notes, context, brand=name, kind="long")
    o["verify"], o["agent_notes"] = verify, notes + web_notes
    o["sources"] = list(dict.fromkeys([s["title"] for s in (o.get("_pick") or {}).get("sources") or []] + sources))
    return pack_long(S, o, chapters, name, ask), chapters, verify


def pack_long(S, o, chapters, name, ask):  # noqa: F811  (the packaging uses the writers it is given)
    """Front pages, titles, covers, description for a finished script. Returns the outline with everything filled in."""
    pick, titles = o.get("_pick"), [c["title"] for c in o["chapters"]]
    flat = [sc for scenes in chapters for sc in scenes]
    n = agents.headlines(ask_light, flat, agents.fact_sheet(o.get("_pick")), n=3, gap=8)
    S.log("content", "Manşet yazarı", "ok", f"{n} newspaper front pages")
    script_text = "\n".join(f"[{titles[i]}] " + " ".join(s["narration"] for s in sc) for i, sc in enumerate(chapters))
    o["searches"] = search_desk.suggestions(name)
    S.log("publishing", "Arama masası", "ok" if o["searches"] else "warn", "; ".join(o["searches"][:4]) or "cevap yok")
    pk = agents.package(ask, script_text, name, agents.fact_sheet(o.get("_pick")), searches=o["searches"])
    known = "\n".join([script_text, agents.fact_sheet(o.get("_pick")), str((o.get("_pick") or {}).get("source_text", ""))])
    if pk:
        agents.clean_package(pk, known)
        merged = dict(o, **{k: v for k, v in pk.items() if v})
        merged["chapters"] = o["chapters"]
        if ok_outline(merged):
            o = merged
            print("Packaged title:", o["title"])
    agents.clean_package(o, known)  # also the outline's own titles/description when the packager failed
    ok_outline(o)
    # standards editor: no title / thumbnail text / description may promise something untrue
    now = [o["title"]] + list(o.get("alt_titles") or [])
    if agents.seed_title(pick, name):  # the hand-written headline of a seed story competes too
        now.append(agents.seed_title(pick, name))
    now = agents.plain_titles(now)
    good, o["description"], bad_screen, safe = agents.claim_check(
        ask_light, now, o.get("description", ""), [o.get("thumb_number", "")] + list(o["thumb_texts"]),
        agents.fact_sheet(o.get("_pick")), script_text, topic=f"{o.get('brand', '')}: {o['topic']}")
    if not good and safe:
        good = [safe]
    if good and good != now:
        o["titles"], o["best_title"] = good, 0
    if o.get("titles"):
        o["titles"] = [agents.fix_brand_glue(agents.fix_brand_glue(t, name), o.get("brand", "")) for t in o["titles"]]
    if len(o.get("titles") or []) > 1:  # research-based guard against vague or question titles
        o["best_title"] = agents.pick_title(o["titles"], int(o.get("best_title") or 0), name, "long")
        # the packaging meeting: 8 colleagues vote; accuracy and policy officers can veto
        o["best_title"], mins = meeting.decide(ask, o["titles"], int(o.get("best_title") or 0), script_text,
                                               [o.get("thumb_number", "")] + list(o.get("thumb_texts") or []),
                                               "long", craft=[agents.title_score(t, name) for t in o["titles"]])
        S.log("publishing", "Toplantı odası", "fixed" if mins.get("changed") else "ok", meeting.summary(mins))
    if o.get("thumb_number") in bad_screen:
        o["thumb_number"] = ""
    o["thumb_texts"] = [t for t in o["thumb_texts"] if t not in bad_screen]
    ok_outline(o)
    o["name"] = name
    o["covers"] = covers.pick(ask, name, o["title"], script_text, agents.fact_sheet(o.get("_pick")), ask_light)
    S.log("publishing", "Kapak odası", "ok" if o["covers"] else "warn",
          " | ".join(" / ".join(c) for c in o["covers"][:2]) or "yeni kapak sözü çıkmadı, eski kapak düzeni kullanıldı")
    S.log("quality", "Standartlar editörü", "fixed" if len(good) < len(now) or bad_screen else "ok",
          f"{len(now) - len(good)} misleading titles removed")
    S.log("publishing", "Paketleyici", "ok" if pk else "warn", o["title"][:80])
    q = re.sub(r"\s+", " ", norm_text(o.get("pinned_comment"))).strip()
    if 10 <= len(q) <= 110 and q.endswith("?") and agents._nums_ok(q, agents._numbers(known)) and q not in o.get("description", ""):
        o["description"] = f"{q} \U0001F447\n\n{o.get('description', '')}".strip()  # the comment prompt
    return o


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    OUT.mkdir(exist_ok=True)

    used = json.loads(HIST.read_text()) if HIST.exists() else []
    S = Studio("long")
    # order of the day: a seasonal story of the shelf, the writers' room, the shelf, the older writers
    story, o = library.take("long", used, seasonal=True), None
    if not story and room.wanted():  # written in the evening by the room, with time and unused limits
        ready = bank.take("long", used, room_only=True)
        if ready:
            o, chapters = bank.open_long(ready)
            S.log("content", "Senaryo deposu", "ok", f"akşam yazılan senaryo: {o['title'][:70]} {ready.get('room')}",
                  topic=o["topic"], angle=o.get("angle", ""))
    if o is None and not story and room.open_today():
        try:
            o, chapters = room_long(used, S)
        except (SystemExit, Exception) as e:  # noqa: BLE001
            print("Writers' room:", str(e)[:300])
            o = None
    verify = []
    if o is None and not story:
        story = library.take("long", used)
    if o is not None:
        pass
    elif story:  # a finished script of the shelf: straight to the voice and the pictures
        o, chapters = library.as_long(story)
        verify = []
        S.log("content", "Senaryo kütüphanesi", "ok", f"{story['file']}: {o['title'][:70]}", topic=o["topic"],
              angle=o["angle"])
    else:
        pick, angle, _niche = choose_long(used, S)
        o, chapters, verify = write_long(used, S, pick, angle)
    name = o.get("name") or o.get("brand", "")
    titles = [c["title"] for c in o["chapters"]]
    script_text = "\n".join(f"[{titles[i]}] " + " ".join(s["narration"] for s in sc) for i, sc in enumerate(chapters))

    visuals.avoid(o.get("brand"), name)  # the image model would try to write the brand name (and misspell it)
    thumb_imgs = fetch_thumb_images(o)  # first, while the daily image budget is fresh
    voice = narrator_for(o)
    print("Voice:", voice, "| main character:", o["cast"]["main"].get("gender"))

    cast = make_cast(o, H)
    VOICE_RATE["value"] = "-7%"  # ~170 words a minute (measured 22 Dec: +5 % = 191, too fast for a long story)
    all_words, video_parts, audio_parts, ch_marks = [], [], [], []
    pool, chart_times, kinds, places, chart_sfx, chart_kinds = [], [], {}, {}, [], []
    shown_facts, pop_times, mute = [], [], []
    for scenes in chapters:
        for sc in scenes:
            sc["narration"] = speakable(sc["narration"])
            sc["chart"] = visuals.clean_chart(sc["chart"]) if sc.get("chart") else None  # (whoever made it)
    chapters[0][0].update(extras=0, sign_text="", rival=False)  # the opening words stand on a clean picture
    chapters[0][0]["_pop_from"] = 3.4
    for sc in (x for scenes in chapters for x in scenes):
        if sc.get("headline"):  # a newspaper page opens this scene
            sc["_pop_from"] = 2.6
    for i, scenes in enumerate(chapters[:-1]):  # room for the closing question of the chapter
        if o["chapters"][i].get("cliffhanger"):
            scenes[-1]["_pop_to"] = 3.3
    voiced = voice_all([sc["narration"] for scenes in chapters for sc in scenes], voice, "voice_", tail=0.12)
    for k, sc in enumerate(sc for scenes in chapters for sc in scenes):
        if sc.get("joke"):
            voiced[k] = add_beat(voiced[k])
            sc["_beat"] = BEAT_SEC
    k = 0
    for i, scenes in enumerate(chapters):   # the question box needs its 3.3 seconds even when the last scene is shorter
        k += len(scenes)
        if i < len(chapters) - 1 and o["chapters"][i].get("cliffhanger"):
            rest = 3.3
            for back, sc in enumerate(reversed(scenes), 1):
                sc["_pop_to"] = round(min(rest, voiced[k - back][1]), 2)
                rest -= voiced[k - back][1]
                if rest <= 0:
                    break
    offset, n_scene, badges = 0.0, 0, []
    look = zlib.crc32(o["title"].encode()) % 997   # every video has its own colours, poses, camera moves and patterns
    scene_mod.cutaway.STATE["count"] = look
    total = max(1.0, sum(v[1] for v in voiced) + CARD_SEC * (len(chapters) - 1))
    extras, fx_events = [], []   # on-screen boxes/cards and their sound effects
    for ci, scenes in enumerate(chapters):
        if ci > 0:
            # full-screen chapter card: a clear 'new part' moment that resets attention
            card = WORK / f"card_{ci}.mp4"
            thing = next((m[1] for sc in scenes for m in sc.get("pops") or []), None)
            scene_mod.chapter_card(card, W, H, ci + 1, titles[ci], CARD_SEC, seed=look, thing=thing)
            silence = WORK / f"card_{ci}.wav"
            run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{CARD_SEC:.3f}",
                 "-c:a", "pcm_s16le", str(silence)])
            video_parts.append(card)
            audio_parts.append(silence)
            fx_events += [(offset, "whoosh"), (offset + 0.15, "boom")]
            offset += CARD_SEC
        ch_marks.append((offset, titles[ci]))
        ch_start = offset
        last_bg = prev_bg = None
        for si, scene in enumerate(scenes):
            words, length, wav = voiced[n_scene]
            words = fx.punctuate(words, scene["narration"])
            audio_parts.append(wav)
            part = WORK / f"part_{n_scene}.mp4"
            chart_ev = (scene_mod.safe_chart(scene, length, part, W, H, cast["chart"], fx.read_wav(wav)[0][:, 0])
                        if scene.get("chart") else None)
            if chart_ev is not None:
                for et, ek in chart_ev:
                    chart_sfx.append((offset + et, ek))
                chart_times.append((offset, offset + length))
                chart_kinds.append((offset, scene["chart"].get("type")))
                kind = "chart"
                prev_bg = None
            else:
                place = (scene.get("background") or "").lower().strip()[:80]
                if place and place in places:          # same place as an earlier scene -> same background
                    bg, kind = Image.open(places[place]).convert("RGB"), "same place"
                elif last_bg is not None and not visuals.available():
                    bg, kind = Image.open(last_bg).convert("RGB"), "reused background"
                else:
                    bg, kind = pick_background(scene, n_scene, W, H, pool, allow_new=True, seed=look * 100 + n_scene)
                    if kind == "ai background":
                        places[place] = pool[-1]
                        last_bg = pool[-1]
                # whip pan (and its whoosh) only for a change of place between two cartoon scenes;
                # after a chart or in the same place it is a clean cut
                whip = si > 0 and prev_bg is not None and not scene_mod.same_picture(bg, prev_bg)
                # the channel's name plate: after the first fifth and once more near the end
                at = (offset + length) / total
                scene["_badge"] = (not badges and at > 0.17) or (len(badges) == 1 and at > 0.72 and offset - badges[0] > 120)
                punches, shakes = scene_mod.safe_scene(part, W, H, length, scene, words, str(wav), cast, bg,
                                                        shot_len=(OPENER_SEC if n_scene == 0 else FAST_SEG)
                                                        if offset < FAST_FOR else SEG,
                                                        seed=look * 100 + n_scene, flash=(si == 0), whip=whip)
                pop_times += [(offset + pt, offset + pt + objects.POP_SEC) for pt, _ in scene.get("_pops") or []]
                pop_times += [(offset + a, offset + b) for a, b in scene.get("_inserts") or []]
                mute += [(offset + a, offset + b) for a, b in scene.get("_mute") or []]
                if scene.get("_badge_at") is not None:
                    badges.append(offset + scene["_badge_at"])
                    pop_times.append((badges[-1], badges[-1] + badge.SEC))
                if whip:
                    fx_events.append((offset, "whoosh"))
                prev_bg = bg
                fx_events += [(offset + st, "boom") for st in shakes]
                fx_events += [(offset + st, k) for st, k in scene.get("_sfx", [])]
                part, news_sfx = add_headline(part, scene, length, bg, cast, W, H, o.get("brand", ""))
                fx_events += [(offset + st, k) for st, k in news_sfx]
            video_parts.append(part)
            kinds[kind] = kinds.get(kind, 0) + 1
            all_words += [(w, s + offset, e + offset) for (w, s, e) in words]
            offset += length
            n_scene += 1
        # 'did you know' box in the middle of the chapter, open-loop question at its end
        fact = norm_text(o["chapters"][ci].get("fact_box")).strip()
        fact = re.sub(r"^\s*did you know[,:]?\s*(that\s+)?", "", fact, flags=re.I).strip()  # the box says it
        fact = fact[:1].upper() + fact[1:]
        if fact and any(same_fact(fact, f) for f in shown_facts):
            fact = ""  # the same fact twice looks lazy: show it once
        said = [x for sc in scenes for x in re.split(r"(?<=[.!?])\s+", sc["narration"]) if x.strip()]
        if fact and any(same_fact(fact, x) for x in said):
            fact = ""  # 'did you know' must add something: never what the narrator says in this chapter
        t0 = fact_box_time(ch_start, offset, chart_times + pop_times) if fact else None
        if fact and t0 is not None:
            shown_facts.append(fact)
            extras.append((t0, t0 + FACT_SEC, "Fact", fact))
            fx_events.append((t0, "ding"))
        cliff = norm_text(o["chapters"][ci].get("cliffhanger")).strip()
        if cliff and ci < len(chapters) - 1:
            t0 = max(ch_start, offset - 3.2)
            crowd = bool(scenes[-1].get("rival") or scenes[-1].get("extras"))
            extras.append((t0, offset, "Question^" if crowd else "Question", cliff))
            fx_events.append((offset, "riser"))
        print(f"Chapter {ci + 1} rendered ({mmss(offset)} so far)")
    print("Scene visuals:", kinds)
    # one short subscribe reminder at ~20% of the video (after the viewer got value), away from charts/boxes
    busy = chart_times + pop_times + [(a, b) for a, b, _, _ in extras]
    t_sub = offset * 0.2
    for _ in range(40):
        if not any(a - 1 <= t_sub <= b + 1 or a - 1 <= t_sub + 3 <= b + 1 for a, b in busy):
            break
        t_sub += 2.0
    if not badges and t_sub + 3 < offset * 0.6:   # (the name plate of badge.py found no free place)
        extras.append((t_sub, t_sub + 3.0, "Sub", "SUBSCRIBE FOR A NEW STORY EVERY DAY"))
        fx_events.append((t_sub, "pop"))

    for track, parts in (("video", video_parts), ("audio", audio_parts)):
        (WORK / f"{track}.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "video.txt"),
         "-c", "copy", str(WORK / "video.mp4")])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "audio.txt"),
         "-c:a", "pcm_s16le", str(WORK / "voice.wav")])

    # the words the viewer clicked on come back in the first seconds
    opener = " ".join(o["covers"][0]).strip() if o.get("covers") else (o.get("thumb_number") or o["thumb_texts"][0])
    opener = "\\N".join(x for x in o["covers"][0] if x) if o.get("covers") else wrap(opener, 13)  # the cover's own lines
    stats = write_ass(all_words, ch_marks, WORK / "captions.ass", opener, chart_times, extras, pop_times, mute)
    reveals = fx.reveal_times(chart_kinds, max_n=3, gap=60.0)  # the 3 biggest reveals, not every chart
    events = ([(0.0, "whoosh")] + [(a, "whoosh") for a, _ in chart_times]
              + [(r, "sting") for r in reveals]
              + chart_sfx + fx_events + [(t, "pop") for t, _ in stats])
    fx.sfx_track(events, offset, WORK / "sfx.wav")
    music = fx.music_input(str(WORK), offset, fx.mood_for(o.get("angle")))
    final = OUT / "long.mp4"
    # drawn at 720p (render time), delivered at 1080p: captions are drawn sharp at full size, and YouTube gives
    # 1080p uploads a much higher bitrate (and VP9) than 720p ones
    fc = (f"[0:v]scale={OUT_W}:{OUT_H}:flags=lanczos,unsharp=5:5:0.45:5:5:0,{fx.CINEMA},"
          f"{fx.subtitles_filter()}[v];"
          + fx.final_audio_filter(offset, reveals=reveals))
    run(["ffmpeg", "-y", "-i", str(WORK / "video.mp4"), "-i", str(WORK / "voice.wav"),
         "-stream_loop", "-1", "-i", music, "-i", str(WORK / "sfx.wav"),
         "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-t", f"{offset:.2f}", *fx.final_encode("long"), str(final)], cwd=WORK)

    o["_scenes"] = [s for scenes in chapters for s in scenes]
    thumbnails(o, WORK / "video.mp4", thumb_imgs, ending=" ".join(s["narration"] for s in chapters[-1][-3:]))

    found = o.get("searches") or (search_desk.suggestions(name) if o.get("library") else [])
    tags = agents.smart_tags(name or o.get("brand"), o.get("topic"), o.get("angle"),
                             found[:4] + [t.strip().lstrip("#") for t in o.get("tags", [])], limit=18)
    if ch_marks:  # YouTube only shows chapters when the first one starts at 0:00 and each lasts 10 s or more
        ch_marks[0] = (0.0, ch_marks[0][1])
        ch_marks = [m for k, m in enumerate(ch_marks) if k == 0 or m[0] - ch_marks[k - 1][0] >= 10]
    chapter_lines = "\n".join(f"{mmss(t)} {title}" for t, title in ch_marks)
    seen, checks = set(), []
    for v in verify:
        k = v.lower().strip()
        if k and k not in seen:
            seen.add(k)
            checks.append(v)
    info = (f"TITLE:\n{o['title']}\n\n"
            f"OTHER TITLE OPTIONS (pick one if you like it more):\n" + "\n".join(f"- {t}" for t in o["alt_titles"]) +
            f"\n\nDESCRIPTION:\n{o.get('description', '')}\n\n"
            f"CHAPTERS:\n{chapter_lines}\n\n#business #brandstory #businesshistory\n\n"
            f"TAGS:\n{', '.join(tags)}\n\n"
            f"PINNED COMMENT (post it right after upload):\n{o['pinned_comment']}\n\n"
            "THUMBNAILS: thumbnail_a.jpg and thumbnail_b.jpg (use one, or use YouTube's Test & compare)\n\n"
            f"STORY ANGLE: {o.get('angle', '')}\nSCENE VISUALS: {kinds}\n\n"
            f"PRODUCER SCORES (opening): {o.get('producer') or '-'}\n\n"
            "FACT CHECKER AGENT CORRECTED:\n" + ("\n".join(f"- {n}" for n in o.get("agent_notes", [])) or "- nothing")
            + "\n\nCHECK BEFORE UPLOAD (verify these facts online):\n" + "\n".join(f"- {v}" for v in checks) + "\n")
    (OUT / "upload_info.txt").write_text(info, encoding="utf-8")
    S.log("production", "Ses + görüntü + montaj", "ok" if visuals._state["used"] else "warn",
          f"{mmss(offset)}, {visuals._state['used']} AI images, scenes {kinds}", seconds=round(offset, 1),
          script=script_text)
    rest = f"{chapter_lines}\n\n" + sources_line(o.get("sources")) + "#business #brandstory #businesshistory"
    loc = o.get("localizations") or agents.translate_meta(ask, o["title"], o.get("description", ""),
                                                          keep=(name, o.get("brand")))
    S.log("publishing", "Çevirmen", "ok" if loc else "warn", f"{len(loc)} languages")
    write_meta("long", o["title"], f"{o.get('description', '')}\n\n" + rest, tags, "thumbnail_a.jpg", loc, rest,
               o.get("alt_titles"))

    used.append(history_entry(o.get("brand"), o["topic"], o.get("_pick")))
    HIST.write_text(json.dumps(used, indent=1))
    learn.log_produced("long", o["title"], o.get("alt_titles"), o.get("angle", ""), o.get("brand", ""),
                       niche=(o.get("_pick") or {}).get("niche", "business"))
    print(f"DONE: {final} ({mmss(offset)})")
    if toyfilm.on("long"):   # the toy studio gets its own plan of the same story; without it this 2D video goes out
        try:
            flat, said, k = [], [], 0
            for ci, scenes in enumerate(chapters):
                if ci:
                    flat.append({"card": titles[ci], "number": ci + 1})
                    said.append(([], CARD_SEC, None))
                cliff = norm_text(o["chapters"][ci].get("cliffhanger")).strip()
                for si, sc in enumerate(scenes):
                    flat.append(dict(sc, ask=cliff if cliff and si == len(scenes) - 1 and ci < len(chapters) - 1 else ""))
                    said.append(voiced[k])
                    k += 1
            toyfilm.prepare("long", flat, said, cast, o, offset, WORK / "voice.wav", music,
                            lambda path, mute, _plates: write_ass(all_words, ch_marks, path, opener, (), (), [(0.0, 1e9)], mute))
        except Exception as e:  # noqa: BLE001
            print("3D plan skipped:", repr(e)[:300])
            shutil.rmtree(toyfilm.DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
