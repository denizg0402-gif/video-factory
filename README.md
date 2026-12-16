# video-factory

> **Türkçe bakım rehberi: [BAKIM.md](BAKIM.md)** (bildirimler, anahtar değiştirme, YouTube bağlantısı, durdurma)


Free, automatic animated videos for the **Boardroom Tales** YouTube channel (business & brand stories).

Long videos (9-10 min, 16:9) and Shorts (40-55 s, 9:16) **alternate every day**: one day long, the
next day a Short, forever (even day number = long, odd = short). Made at 08:00 Turkey time, with backup
attempts at 10:30 and 13:00 if GitHub skips a run. Only one video per day.

When a video is ready, a notification arrives on the tablet (ntfy). Tap it to download ONE zip file
(video, thumbnails, title/description/tags, fact-check list).
Before uploading, check the facts listed under **CHECK BEFORE UPLOAD** in `upload_info.txt`.

## How it works
Script: writer -> **agent team** (retention editor, fact checker, packager for titles/thumbnail text)
-> voice -> animated scenes -> captions, sound, music -> one zip.

- `main.py` – Shorts, plus shared helpers (voice, backgrounds, captions)
- `long_video.py` – long videos and thumbnails
- `llm.py` – the AI writers: Groq (rotating models) -> Gemini -> OpenRouter, every answer checked
- `agents.py` – the agent team: story scout, researcher, editors, comedy writer, hook doctor, fact checkers,
  producer, standards editor, packager, translator
- `studio.py` – the company: departments log their work, inspectors check the result, the CEO publishes or holds
- `trends.py` – famous brands that are in the news this week (Wikipedia's most-read list)
- `learn.py` / `stats.py` – which story angles get views; daily channel numbers and the Monday report
- `story_seeds.py` – 200 famous, documented business stories (each with its Wikipedia article), used before the AI scout
- `comments.py` – the comment desk: reads comments (read-only), brands viewers ask for go to the story scout
- `rescue.py` – second chance: a slow video switches once to its checked backup title / thumbnail
- `newspaper.py` – spinning newspaper front pages for the big news moments
- `bank.py` – finished scripts kept for days when every AI writer is down
- `rig.py` – code-drawn puppet characters (looks, brand colours, emotions, poses, walking, blinking, talking)
- `props.py` – code-drawn props (money bag, phone, coffee...) and effects (money rain, confetti, sparkles)
- `scene.py` – animated scenes: camera framings, zoom punches, shakes, gags, deadpan beats after punchlines
- `visuals.py` – AI backgrounds (with a daily budget)
- `fx.py` – caption effects, the pizzicato score made in code, sound effects, audio mix
- `charts.py` – animated charts: line, bar, versus, donut, counter, with callouts and the character
- `qc.py` – technical quality control of the finished video; `health.py` – daily health check
- `tests/` – offline tests of everything (they run automatically when code changes)
- `package.py` – packs each video into ONE zip; `upload.py` – optional YouTube upload

Characters are drawn by code, so they look identical in every scene. The AI only paints empty
backgrounds (Cloudflare free plan, about 40 a day, resets 03:00 Turkey time). When they run out,
earlier backgrounds are reused, then backgrounds drawn in code.

Optional: put royalty-free `.mp3` files in a `music/` folder to replace the generated music.

## Automatic YouTube upload (off)
`upload.py` uploads the video with title, description, tags, thumbnail and a scheduled time (long videos 19:00 UTC = 2 pm New York, Shorts 18:00 UTC = 1 pm New York).
It only runs when the secrets `YT_AUTO_UPLOAD=on`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN`
exist. Until 2 Nov 2026 YouTube locked API uploads from unaudited projects as private; the API revision history
of 2 Nov 2026 lifted that, and upload.py still checks every upload as a safety net.

Competitor report and the measured targets behind the Shorts format: `docs/RAKIP_RAPORU.md`.
