# video-factory

Free, automatic animated videos for the **Boardroom Tales** YouTube channel (business & brand stories).

| Day | Video | Time (Turkey) |
|-----|-------|---------------|
| Mon, Wed, Fri, Sun | Long video (9-10 min, 16:9) | 08:00 |
| Tue, Thu, Sat | Short (40-60 s, 9:16) | 08:00 |

When a video is ready, a notification arrives on the tablet (ntfy). Tap it to download ONE zip file
(video, thumbnails, title/description/tags, fact-check list).
Before uploading, check the facts listed under **CHECK BEFORE UPLOAD** in `upload_info.txt`.

## How it works
- `main.py` – Shorts, plus shared helpers (script writing, voice, backgrounds)
- `long_video.py` – long videos and thumbnails
- `rig.py` – code-drawn puppet characters (looks, emotions, poses, blinking, talking mouth)
- `scene.py` – animated scenes: backgrounds, camera framings every few seconds, zoom punches, shakes
- `visuals.py` – AI backgrounds (with a daily budget) and animated charts
- `fx.py` – caption effects, music bed, sound effects, audio mix
- `package.py` – packs each video into ONE zip; `upload.py` – optional YouTube upload

Characters are drawn by code, so they look identical in every scene. The AI only paints empty
backgrounds (Cloudflare free plan, about 40 a day, resets 03:00 Turkey time). When they run out,
earlier backgrounds are reused, then backgrounds drawn in code.

Optional: put royalty-free `.mp3` files in a `music/` folder to replace the generated music.

## Automatic YouTube upload (off)
`upload.py` uploads the video with title, description, tags, thumbnail and a scheduled time (18:00 Turkey).
It only runs when the secrets `YT_AUTO_UPLOAD=on`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN`
exist. YouTube locks API uploads as private unless the Google Cloud project passed the YouTube API audit,
so turn it on only after the audit is approved.
