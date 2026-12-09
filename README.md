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

- `main.py` – Shorts, plus shared helpers (script writing, voice, backgrounds)
- `long_video.py` – long videos and thumbnails
- `rig.py` – code-drawn puppet characters (looks, emotions, poses, walking, blinking, talking mouth)
- `props.py` – code-drawn props (money bag, phone, coffee...) and effects (money rain, confetti, sparkles)
- `scene.py` – animated scenes: backgrounds, camera framings every few seconds, zoom punches, shakes
- `visuals.py` – AI backgrounds (with a daily budget) and animated charts
- `fx.py` – caption effects, music bed, sound effects (whoosh, pop, ding, boom, riser), audio mix
- `charts.py` – animated charts: line, bar, versus, donut, counter, with callouts and the character
- `agents.py` – the agent team that reviews every script
- `tests/smoke_test.py` – offline test of both pipelines (runs automatically when code changes)
- `package.py` – packs each video into ONE zip; `upload.py` – optional YouTube upload

Characters are drawn by code, so they look identical in every scene. The AI only paints empty
backgrounds (Cloudflare free plan, about 40 a day, resets 03:00 Turkey time). When they run out,
earlier backgrounds are reused, then backgrounds drawn in code.

Optional: put royalty-free `.mp3` files in a `music/` folder to replace the generated music.

## Automatic YouTube upload (off)
`upload.py` uploads the video with title, description, tags, thumbnail and a scheduled time (17:00 UTC = noon in New York).
It only runs when the secrets `YT_AUTO_UPLOAD=on`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN`
exist. YouTube locks API uploads as private unless the Google Cloud project passed the YouTube API audit,
so turn it on only after the audit is approved.
