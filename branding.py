"""Channel branding drawn with the same code as the videos: profile picture, banner and watermark.

    python branding.py        -> branding/profile.png (800x800), branding/banner.png (2560x1440),
                                 branding/watermark.png (150x150)

The banner keeps everything important inside YouTube's safe area (1546x423 in the middle), which is the only
part every device shows.
"""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import fx
import rig
import scene

OUT = "branding"
NAVY, GOLD, CREAM, INK = (27, 36, 64), (255, 199, 44), (255, 246, 228), (22, 20, 28)


def font(size):
    return ImageFont.truetype(fx.big_font_path(), int(size))


def outlined(d, xy, text, f, fill, stroke, width, anchor="mm"):
    d.text(xy, text, font=f, fill=fill, stroke_width=width, stroke_fill=stroke, anchor=anchor)


def boss(size, emotion="smug", pose="presenting", suit="#1b2a49", tie="#ffc72c", seed=7, hat="none", mouth=1):
    look = rig.clean_look({"hat": hat}, seed)
    look["suit"], look["tie"] = rig._hex(suit, look["suit"]), rig._hex(tie, look["tie"])
    look["hat"] = hat
    return rig.draw_character(look, emotion, pose, mouth=mouth, size=size)


def profile(path, s=800):
    """Shown as a small circle: no text (unreadable that small), just the narrator's face, big and friendly."""
    img = Image.new("RGBA", (s, s), GOLD + (255,))
    d = ImageDraw.Draw(img)
    d.ellipse((s * 0.06, s * 0.06, s * 0.94, s * 0.94), fill=NAVY + (255,))
    for r in range(int(s * 0.44), 0, -6):  # soft spotlight behind the character
        k = r / (s * 0.44)
        c = tuple(int(a * k + b * (1 - k)) for a, b in zip(NAVY, (78, 104, 168)))
        d.ellipse((s / 2 - r, s * 0.45 - r, s / 2 + r, s * 0.45 + r), fill=c + (255,))
    ch = boss(int(s * 1.45), "happy", "down", mouth=0)
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).ellipse((s * 0.06, s * 0.06, s * 0.94, s * 0.94), fill=255)
    layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    layer.alpha_composite(ch, ((s - ch.width) // 2, int(s * 0.16)))
    img.paste(layer, (0, 0), Image.composite(layer.split()[3], Image.new("L", (s, s), 0), mask))
    img.convert("RGB").save(path, quality=95)


def banner(path, w=2560, h=1440):
    bg = scene.drawn_background("office", w, h, seed=11).convert("RGB")
    bg = bg.filter(ImageFilter.GaussianBlur(6))
    shade = Image.new("RGB", (w, h), NAVY)
    img = Image.blend(bg, shade, 0.55).convert("RGBA")
    d = ImageDraw.Draw(img)
    sx0, sy0, sx1, sy1 = (w - 1546) // 2, (h - 423) // 2, (w + 1546) // 2, (h + 423) // 2  # safe area
    # everything that matters stays inside the safe area (phones show only that part)
    outlined(d, (w / 2, sy0 + 125), "BOARDROOM TALES", font(138), CREAM, INK, 9)
    outlined(d, (w / 2, sy0 + 240), "TRUE BUSINESS STORIES, TOLD IN CARTOONS", font(50), GOLD, INK, 5)
    pill_w, pill_h = 520, 70
    d.rounded_rectangle((w / 2 - pill_w / 2, sy0 + 300, w / 2 + pill_w / 2, sy0 + 300 + pill_h), radius=35,
                        fill=(214, 40, 40), outline=INK, width=5)
    outlined(d, (w / 2, sy0 + 300 + pill_h / 2), "NEW STORY EVERY DAY", font(44), CREAM, INK, 0)
    left = boss(390, "happy", "presenting", "#c8102e", "#1a1a1a", seed=3)
    right = boss(390, "shocked", "hands_up", "#004b93", "#e32934", seed=5)
    img.alpha_composite(left, (sx0 - 40, sy1 - left.height + 10))
    img.alpha_composite(right, (sx1 - right.width + 40, sy1 - right.height + 10))
    img.convert("RGB").save(path, quality=93)


def watermark(path, s=150):
    """Small 'subscribe' watermark YouTube shows in the corner of every video (Studio > Customisation)."""
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((4, 4, s - 4, s - 4), fill=NAVY + (255,), outline=GOLD + (255,), width=8)
    ch = boss(int(s * 1.0), "happy", "thumbs_up", seed=7)
    img.alpha_composite(ch.resize((int(ch.width * 0.82), int(ch.height * 0.82))), (int(s * 0.1), int(s * 0.12)))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).ellipse((4, 4, s - 4, s - 4), fill=255)
    out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    out.save(path)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    profile(os.path.join(OUT, "profile.png"))
    banner(os.path.join(OUT, "banner.png"))
    watermark(os.path.join(OUT, "watermark.png"))
    print("branding written to", OUT)
