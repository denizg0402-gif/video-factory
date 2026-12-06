# video-factory

Free, automatic animated videos for the **Boardroom Tales** YouTube channel (business & brand stories).

| Day | Video | Time (Turkey) |
|-----|-------|---------------|
| Mon, Wed, Fri, Sun | Long video (9-10 min, 16:9) | 08:00 |
| Tue, Thu, Sat | Short (40-60 s, 9:16) | 08:00 |

When a video is ready, a notification arrives on the tablet (ntfy). Tap it to open the download page.
Before uploading, check the facts listed under **CHECK BEFORE UPLOAD** in `upload_info.txt`.

## How it works
- `main.py` – Shorts, plus shared helpers (script writing, voice)
- `long_video.py` – long videos and thumbnails
- `visuals.py` – cartoon AI images, camera motion, animated charts
- `fx.py` – captions effects, music bed, sound effects, audio mix

Cartoon images come from Cloudflare's free plan (about 30 a day, resets 03:00 Turkey time).
When they run out, earlier images are reused from other angles, and stock footage is the last resort.

Optional: put royalty-free `.mp3` files in a `music/` folder to replace the generated music.
