"""Spinning newspaper headline: the classic documentary insert for a big moment ('SAMSUNG RECALLS EVERY NOTE 7').

The paper spins in over the scene's own (blurred) background, lands with a thud and drifts slowly while the
narrator keeps talking; then the cartoon scene continues. Drawn in code: masthead, date, headline, a picture
block in the brand's colour and column lines.
"""
import subprocess

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import fx

FPS = 30
PAPER, INK, GREY = (243, 236, 217), (25, 22, 20), (150, 142, 128)
SPIN_SEC = 0.6


def _font(size, big=True):
    path = fx.big_font_path() if big else fx.DEJAVU
    return ImageFont.truetype(path, max(8, int(size)))


def _wrap(d, text, font, width):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=font) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def draw_paper(headline, date="", w=900, h=1100, color=(200, 40, 40), masthead="THE BUSINESS LEDGER",
               portrait=None):
    """The newspaper page as an RGBA image. portrait: an RGBA picture for the photo block (the character)."""
    img = Image.new("RGBA", (w, h), PAPER + (255,))
    d = ImageDraw.Draw(img)
    m = int(w * 0.06)
    d.text((w / 2, m + h * 0.04), masthead, font=_font(h * 0.07), fill=INK, anchor="mm")
    y = m + h * 0.09
    d.line((m, y, w - m, y), fill=INK, width=max(3, h // 220))
    d.text((m, y + h * 0.012), date.upper() if date else "SPECIAL EDITION", font=_font(h * 0.022, False), fill=INK)
    d.text((w - m, y + h * 0.012), "PRICE 25 CENTS", font=_font(h * 0.022, False), fill=INK, anchor="ra")
    y += h * 0.045
    d.line((m, y, w - m, y), fill=INK, width=max(2, h // 400))
    size = h * 0.12  # the headline: as big as it fits in at most 3 lines
    while True:
        f = _font(size)
        lines = _wrap(d, headline.upper(), f, w - 2 * m)
        if len(lines) <= 3 or size < h * 0.05:
            break
        size *= 0.9
    y += h * 0.03
    for line in lines:
        d.text((w / 2, y), line, font=f, fill=INK, anchor="ma")
        y += size * 1.05
    y += h * 0.02
    pic = (m, y, w * 0.58, min(h - m, y + h * 0.36))  # a picture block in the brand's colour
    d.rectangle(pic, fill=color, outline=INK, width=3)
    pw_, ph_ = int(pic[2] - pic[0]) - 6, int(pic[3] - pic[1]) - 6
    if portrait is not None and pw_ > 10 and ph_ > 10:  # the story's character, as the front-page photo
        k = ph_ * 1.7 / portrait.height
        face = portrait.resize((max(1, int(portrait.width * k)), max(1, int(portrait.height * k))))
        box = Image.new("RGBA", (pw_, ph_), (0, 0, 0, 0))
        box.alpha_composite(face, ((pw_ - face.width) // 2, int(ph_ * 0.08)))
        img.alpha_composite(box, (int(pic[0]) + 3, int(pic[1]) + 3))
    else:
        d.ellipse((pic[0] + (pic[2] - pic[0]) * 0.3, pic[1] + (pic[3] - pic[1]) * 0.15,
                   pic[0] + (pic[2] - pic[0]) * 0.7, pic[1] + (pic[3] - pic[1]) * 0.6), fill=PAPER)
    yy = pic[1]
    while yy < h - m:  # column text, as grey lines
        for x0, x1 in ((pic[2] + w * 0.03, w - m),) if yy < pic[3] else ((m, w / 2 - w * 0.02), (w / 2 + w * 0.02, w - m)):
            d.line((x0, yy, x1, yy), fill=GREY, width=max(2, h // 300))
        yy += h * 0.022
    edge = Image.new("RGBA", (w, h), (0, 0, 0, 0))  # a slightly aged edge
    ImageDraw.Draw(edge).rectangle((0, 0, w - 1, h - 1), outline=(120, 105, 80, 160), width=max(4, w // 120))
    img.alpha_composite(edge)
    return img


def segment(headline, seconds, out, w, h, backdrop=None, date="", color=(200, 40, 40), portrait=None):
    """Writes the headline clip. Returns [(time, sound)] for the sound effects track."""
    vertical = h > w
    pw = int(w * (0.88 if vertical else 0.37))  # tall enough to read, never cut by the frame
    paper = draw_paper(headline, date, pw, int(pw * 1.22), color, portrait=portrait)
    if backdrop is None:
        bg = Image.new("RGB", (w, h), (60, 50, 45))
    else:
        bg = backdrop.convert("RGB").resize((w, h)).filter(ImageFilter.GaussianBlur(max(4, w // 160)))
        bg = ImageEnhance.Brightness(bg).enhance(0.55)
    frames = max(2, int(round(seconds * FPS)))
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-frames:v", str(frames),
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                             str(out)], stdin=subprocess.PIPE)
    shadow = Image.new("RGBA", paper.size, (0, 0, 0, 110))
    try:
        for fi in range(frames):
            t = fi / FPS
            if t < SPIN_SEC:  # spin in: two full turns, from tiny to full size, easing out
                k = 1 - (1 - t / SPIN_SEC) ** 3
                angle, scale = (1 - k) * 720 + 4, 0.08 + 0.92 * k
            else:  # landed: a slow drift closer
                angle, scale = 4 - min(1.0, (t - SPIN_SEC) / 1.5) * 1.5, 1.0 + (t - SPIN_SEC) * 0.025
            sz = (max(2, int(paper.width * scale)), max(2, int(paper.height * scale)))
            p = paper.resize(sz, Image.BILINEAR).rotate(angle, expand=True, resample=Image.BICUBIC)
            s = shadow.resize(sz).rotate(angle, expand=True)
            frame = bg.copy().convert("RGBA")
            cx, cy = (w - p.width) // 2, (h - p.height) // 2 - int(h * (0.04 if vertical else 0.02))
            frame.alpha_composite(s, (cx + int(w * 0.012), cy + int(w * 0.012)))
            frame.alpha_composite(p, (cx, cy))
            proc.stdin.write(frame.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
    return [(0.05, "whoosh"), (SPIN_SEC, "boom")]


def headline_seconds(scene_len):
    """How long the paper stays: enough to read, never most of the scene."""
    return max(1.4, min(2.6, scene_len * 0.45))


def with_headline(scene_clip, news_clip, news_sec, out):
    """Paper first, then the rest of the cartoon scene: same total length as the scene clip."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(news_clip), "-ss", f"{news_sec:.3f}",
                    "-i", str(scene_clip), "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                   check=True)
    return out

