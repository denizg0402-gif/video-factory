"""Boardroom Tales Studio - the automation organised like a company.

    Genel Müdür (CEO)            decides: publish, or hold the video (unlisted) for you to look at
    ├─ İçerik Müdürü             story scout, researcher, writer, story editor, comedy writer, length editor
    ├─ Kalite Müdürü             fact checker, source checker, web checker, chart validator, producer,
    │                            standards editor
    ├─ Yapım Müdürü              voice, visuals, render, quality control (qc.py)
    ├─ Yayın Müdürü              packager, translator, thumbnail inspector, metadata inspector, uploader
    └─ Analiz Müdürü             weekly stats, learning which stories work (stats.py, learn.py)

Every worker reports to its manager in output/studio_log.json while the video is made. After the quality
control, `python studio.py decide short|long` runs the inspectors and the CEO decision:
  - the decision goes into output/meta.json ("hold": reasons) - upload.py keeps a held video unlisted
  - a short Turkish management report goes to output/studio_summary.txt (sent to the tablet)
Holds are rare on purpose: a channel needs a video every day, so only real problems stop one.
"""
import json
import os
import re
import subprocess
import sys

OUT = os.environ.get("STUDIO_OUT", "output")
LOG_FILE = "studio_log.json"

DEPARTMENTS = {
    "content": "İçerik",
    "quality": "Kalite",
    "production": "Yapım",
    "publishing": "Yayın",
    "analytics": "Analiz",
}
STATUS_TR = {"ok": "tamam", "fixed": "düzeltti", "warn": "uyarı", "fail": "başarısız", "skip": "atlandı"}


class Studio:
    """The work log of one video: who did what, and the numbers the CEO decides with."""

    def __init__(self, kind, out=None):
        self.kind, self.out = kind, out or OUT
        self.items, self.metrics = [], {}

    def log(self, dept, role, status="ok", note="", **metrics):
        self.items.append({"dept": dept, "role": role, "status": status, "note": str(note)[:200]})
        self.metrics.update(metrics)
        self.save()

    def save(self):
        try:
            os.makedirs(self.out, exist_ok=True)
            with open(os.path.join(self.out, LOG_FILE), "w", encoding="utf-8") as fh:
                json.dump({"kind": self.kind, "items": self.items, "metrics": self.metrics}, fh, indent=1,
                          ensure_ascii=False)
        except OSError as e:  # the log must never stop a video
            print("studio log not saved:", e)


def load_log(out=None):
    try:
        with open(os.path.join(out or OUT, LOG_FILE), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"items": [], "metrics": {}}


# ------------------------------------------------------------------ inspectors (Yayın Müdürü's team)
HYPE = {"unbelievable", "shocking", "insane", "crazy", "you won't believe", "mind-blowing", "gone wrong",
        "must watch", "omg", "epic"}


# YouTube's advertiser-friendly guidelines: these words in a title, the first line of the description or a lot of
# them in the narration can mean "limited ads" (yellow icon) - less money for the same views
AD_UNFRIENDLY = re.compile(r"\b(f+u+c+k\w*|shit\w*|bitch\w*|porn\w*|sex\w*|nude\w*|rape\w*|murder\w*|"
                           r"suicide\w*|massacre\w*|terroris\w*|nazi\w*|cocaine|heroin|overdose\w*|gore|"
                           r"bloodbath|genocide)\b", re.I)  # ('killed Blockbuster' is business talk: allowed)


def ad_words(text):
    return sorted({m.group(0).lower() for m in AD_UNFRIENDLY.finditer(str(text))})


def similar_titles(title, previous, limit=0.8):
    """Earlier titles that look almost the same (YouTube's 'repetitive content' rule watches for templates)."""
    import difflib
    t = str(title).lower()
    return [p for p in previous if p and difflib.SequenceMatcher(None, t, str(p).lower()).ratio() >= limit]


def inspect_policy(meta, script="", previous_titles=()):
    """YouTube rules that touch money: advertiser-friendly words and repeated titles. Returns (holds, warns)."""
    holds, warns = [], []
    title = str(meta.get("title", ""))
    first = str(meta.get("description", "")).split("\n")[0]
    bad = ad_words(title + " " + first)
    if bad:
        holds.append("başlıkta/açıklamada reklam dostu olmayan kelime: " + ", ".join(bad))
    many = ad_words(script)
    if len(many) >= 3:
        warns.append("anlatımda reklamları kısıtlayabilecek kelimeler: " + ", ".join(many[:5]))
    same = similar_titles(title, previous_titles)
    if same:
        warns.append(f"başlık önceki bir videoya çok benziyor: \"{same[0][:50]}\"")
    return holds, warns


def inspect_metadata(meta, kind):
    """Title / description / tags rules. Returns (fails, warns, score 0-10)."""
    fails, warns = [], []
    title = str(meta.get("title", "")).strip()
    desc = str(meta.get("description", "")).strip()
    tags = [str(t) for t in meta.get("tags") or []]
    if len(title) < 10:
        fails.append("başlık yok")
    if len(title) > 100:
        fails.append("başlık 100 karakterden uzun")
    elif len(title) > 70:
        warns.append(f"başlık uzun ({len(title)} karakter, telefonda kesilir)")
    if title and sum(w.isupper() and len(w) > 3 for w in title.split()) > 2:
        warns.append("başlıkta çok fazla BÜYÜK harf")
    if any(h in title.lower() for h in HYPE):
        warns.append("başlıkta boş abartı kelimesi")
    if "<" in title or ">" in title:
        fails.append("başlıkta yasak karakter")
    first = desc.split("\n")[0] if desc else ""
    if len(desc) < 40:
        fails.append("açıklama yok")
    elif len(first) < 30:
        warns.append("açıklamanın ilk satırı çok kısa (aramada görünen kısım)")
    if desc.count("#") > 15:
        fails.append("15'ten fazla hashtag (YouTube hepsini yok sayar)")
    if kind == "short" and "#shorts" not in desc.lower():
        warns.append("#shorts etiketi yok")
    if len(tags) < 5:
        warns.append(f"az etiket ({len(tags)})")
    if len(",".join(tags)) > 500:
        warns.append("etiketler 500 karakteri aşıyor (yükleyici kısaltacak)")
    low = [t.lower() for t in tags]
    if len(set(low)) < len(low):
        warns.append("tekrarlanan etiket")
    if kind == "long" and "0:00" not in desc:
        warns.append("bölüm zamanları (0:00) yok")
    if not meta.get("localizations"):
        warns.append("çeviri yok")
    score = max(0, 10 - 4 * len(fails) - len(warns))
    return fails, warns, score


def inspect_thumbnail(path):
    """Brightness, contrast, colour and sharpness of the thumbnail. Returns (warns, score 0-10)."""
    try:
        from PIL import Image, ImageFilter, ImageStat
    except ImportError:
        return [], None
    if not path or not os.path.exists(path):
        return ["kapak resmi yok"], 0
    im = Image.open(path).convert("RGB")
    warns, score = [], 10
    w, h = im.size
    if abs(w / h - 16 / 9) > 0.03:
        warns.append(f"kapak oranı 16:9 değil ({w}x{h})")
        score -= 3
    if w < 1280:
        warns.append(f"kapak küçük ({w}px, en az 1280)")
        score -= 2
    small = im.resize((320, 180))
    gray = small.convert("L")
    st = ImageStat.Stat(gray)
    bright, contrast = st.mean[0], st.stddev[0]
    if bright < 55:
        warns.append("kapak çok karanlık")
        score -= 2
    if bright > 215:
        warns.append("kapak çok soluk")
        score -= 2
    if contrast < 38:
        warns.append("kapakta kontrast düşük (küçük ekranda seçilmez)")
        score -= 2
    sat = ImageStat.Stat(small.convert("HSV").split()[1]).mean[0]
    if sat < 50:
        warns.append("kapak renkleri soluk")
        score -= 1
    edges = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).mean[0]
    if edges < 6:
        warns.append("kapak bulanık")
        score -= 2
    return warns, max(0, score)


def video_seconds(path):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                           capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def inspect_video(kind, path):
    """Length rules for the format. Returns (fails, warns, seconds)."""
    sec = video_seconds(path)
    fails, warns = [], []
    if sec is None:
        return ["video okunamadı"], [], None
    if kind == "short":
        if sec > 180:
            fails.append(f"Short 3 dakikadan uzun ({sec:.0f} sn)")
        elif sec > 50:
            warns.append(f"Short hedeften uzun ({sec:.0f} sn, hedef ~37)")
        if sec < 18:
            fails.append(f"Short çok kısa ({sec:.0f} sn)")
    else:
        if sec < 300:
            fails.append(f"uzun video çok kısa ({sec / 60:.1f} dk)")
        elif sec < 480:
            warns.append(f"uzun video hedefin altında ({sec / 60:.1f} dk, hedef 9-10)")
    return fails, warns, sec


PACING = {"short": (2.0, 7.0), "long": (1.0, 15.0)}  # min visual changes per 10 s, longest still stretch (s)


def change_times(path, threshold=0.12, timeout=180):
    """Times (s) where the picture visibly changes (cuts, new framing, pop-ups), measured on small frames."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-threads", "2", "-i", path, "-vf",
                            f"scale=192:-2,select='gt(scene,{threshold})',metadata=print:file=-", "-an",
                            "-f", "null", "-"], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stdout)]


def motion_times(path, kind, fps=2, thresh=5.0, timeout=180):
    """Times where the picture MOVES (camera glides, walks, zooms - which a cut detector misses): tiny grey
    frames every 0.5 s, the caption band left out (captions change all the time), mean difference > thresh."""
    import numpy as np
    w, h = (36, 64) if kind == "short" else (64, 36)
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-threads", "2", "-i", path, "-vf",
                            f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                           capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    data = np.frombuffer(r.stdout, dtype=np.uint8)
    n = len(data) // (w * h)
    if n < 2:
        return None
    f = data[:n * w * h].reshape(n, h, w).astype(np.int16)
    keep = np.ones(h, bool)
    if kind == "short":
        keep[int(h * 0.62):int(h * 0.80)] = False   # the caption band of a Short
    else:
        keep[int(h * 0.80):] = False                 # subtitles at the bottom of a long video
    diff = np.abs(np.diff(f[:, keep, :], axis=0)).mean(axis=(1, 2))
    return [round((k + 1) / fps, 2) for k, d in enumerate(diff) if d > thresh]


def pacing(times, seconds):
    """(changes per 10 s, longest stretch without a change, where it starts)."""
    pts = [0.0] + sorted(t for t in times if 0 < t < seconds) + [seconds]
    gaps = [(b - a, a) for a, b in zip(pts, pts[1:])]
    longest, at = max(gaps) if gaps else (seconds, 0.0)
    return len(pts) - 2, round(10 * (len(pts) - 2) / max(1.0, seconds), 2), round(longest, 1), round(at, 1)


def inspect_pacing(kind, path, seconds):
    """Editor's measure (like measuring a reference channel frame by frame): how often the picture changes and
    the longest stretch where nothing changes - the moments viewers swipe away. Returns (warns, metrics)."""
    if not seconds or not path or not os.path.exists(path):
        return [], {}
    import fx  # noqa: PLC0415
    path = fx.light(path)
    times = change_times(path)
    if times is None:
        return [], {}
    n, rate, _l, _a = pacing(times, seconds)
    moving = motion_times(path, kind)  # the still stretch counts camera moves too, not only cuts
    _n, _r, longest, at = pacing(sorted(set(times) | set(moving or [])), seconds)
    lo, gap = PACING["short" if kind == "short" else "long"]
    warns = []
    if rate < lo:
        warns.append(f"görüntü az değişiyor ({rate} değişim / 10 sn, hedef ≥{lo})")
    if longest > gap:
        warns.append(f"{int(at // 60)}:{int(at % 60):02d}'dan itibaren {longest:.0f} sn hiçbir şey değişmiyor")
    return warns, {"changes": n, "per_10s": rate, "longest_still": longest, "longest_at": at}


def inspect_frames(path, seconds, samples=24):
    """Yapım Müdürü's visual check: small frames across the video. Finds long dark stretches, a picture that
    hardly changes (viewers leave when nothing moves) and a weak first frame. Returns (warns, score 0-10)."""
    try:
        from PIL import Image, ImageChops, ImageStat
    except ImportError:
        return [], None
    if not seconds or not path or not os.path.exists(path):
        return [], None
    import tempfile
    import fx  # noqa: PLC0415
    tmp = tempfile.mkdtemp()
    step = max(0.5, seconds / samples)
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-i", fx.light(path), "-vf", f"fps=1/{step:.2f},scale=160:-2",
                        "-frames:v", str(samples + 1), os.path.join(tmp, "f%03d.png")],
                       capture_output=True, timeout=240)
    except (OSError, subprocess.SubprocessError):
        return [], None
    names = sorted(n for n in os.listdir(tmp) if n.endswith(".png"))
    if len(names) < 4:
        return [], None
    frames = [Image.open(os.path.join(tmp, n)).convert("L") for n in names]
    bright = [ImageStat.Stat(f).mean[0] for f in frames]
    same = sum(1 for a, b in zip(frames, frames[1:]) if ImageStat.Stat(ImageChops.difference(a, b)).mean[0] < 2.0)
    warns, score = [], 10
    dark = sum(1 for b in bright if b < 35) / len(bright)
    if dark > 0.2:
        warns.append(f"görüntünün %{dark * 100:.0f}'i çok karanlık")
        score -= 3
    if same / (len(frames) - 1) > 0.3:
        warns.append("görüntü uzun süre neredeyse hiç değişmiyor")
        score -= 3
    if bright[0] < 40:
        warns.append("ilk kare karanlık (Shorts akışında ilk kare önemli)")
        score -= 2
    return warns, max(0, score)


# ------------------------------------------------------------------ the CEO
HOLD_PRODUCER_BELOW = 5.0     # the producer's overall score (0-10)
HOLD_UNVERIFIED_FROM = 6      # claims the fact checkers could not confirm


def decide(kind, out=None):
    out = out or OUT
    log = load_log(out)
    m = log.get("metrics", {})
    meta_path = os.path.join(out, "meta.json")
    with open(meta_path, encoding="utf-8") as fh:
        meta = json.load(fh)
    if kind == "auto":  # e.g. the long-video day fell back to a Short
        kind = meta.get("kind", "long")
    try:
        with open(os.path.join(out, "qc_report.json"), encoding="utf-8") as fh:
            qc = json.load(fh)
    except (OSError, ValueError):
        qc = {}

    holds, warns = [], []
    mf, mw, mscore = inspect_metadata(meta, kind)
    holds += mf
    warns += mw
    tw, tscore = ([], None)
    if kind == "long":
        tw, tscore = inspect_thumbnail(os.path.join(out, meta.get("thumbnail") or "thumbnail_a.jpg"))
        warns += tw
    vf, vw, sec = inspect_video(kind, os.path.join(out, meta.get("video", "")))
    holds += vf
    warns += vw
    fw, fscore = inspect_frames(os.path.join(out, meta.get("video", "")), sec)
    warns += fw
    pw_, pace = inspect_pacing(kind, os.path.join(out, meta.get("video", "")), sec)
    warns += pw_
    try:
        import learn
        previous = [x.get("title") for x in learn.load()[-30:] if x.get("title") != meta.get("title")]
    except Exception:  # noqa: BLE001
        previous = []
    ph, pw = inspect_policy(meta, m.get("script", ""), previous)
    holds += ph
    warns += pw
    try:    # a copy of one of the last videos: same cover layout, face, opening, place, colours (variety.py)
        import variety
        warns += variety.report((variety.history(kind) or [{}])[-1], kind)
    except Exception as e:  # noqa: BLE001
        print("variety check skipped:", str(e)[:100])
    prod = m.get("producer_overall")
    if isinstance(prod, (int, float)) and prod < HOLD_PRODUCER_BELOW:
        holds.append(f"yapımcı puanı düşük ({prod}/10)")
    unv = m.get("unverified", 0) or 0
    if unv >= HOLD_UNVERIFIED_FROM:
        holds.append(f"{unv} bilgi doğrulanamadı")
    if qc.get("problems"):
        warns += [f"kalite kontrol: {p}" for p in qc["problems"]]
    try:  # the repair workshop's department heads (workshop.py) report here
        with open(os.path.join(out, "workshop_report.json"), encoding="utf-8") as fh:
            ws = json.load(fh)
        holds += [f"atölye: {x}" for x in ws.get("serious") or []]
        warns += [f"atölye: {f['note']}" for f in ws.get("findings", []) if f.get("level") == "minor"
                  and not f.get("repaired")][:4]
    except (OSError, ValueError):
        pass

    decision = "hold" if holds else "publish"
    meta["hold"] = holds
    meta["studio"] = {"decision": decision, "metadata_score": mscore, "thumbnail_score": tscore,
                      "picture_score": fscore, "pacing": pace,
                      "seconds": round(sec or 0, 1), "warnings": warns[:12]}
    with open(meta_path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1, ensure_ascii=False)
    text = summary(kind, log, meta, holds, warns, sec, mscore, tscore, fscore)
    with open(os.path.join(out, "studio_summary.txt"), "w", encoding="utf-8") as fh:
        fh.write(text)
    try:  # also on the download page
        with open(os.path.join(out, "upload_info.txt"), "a", encoding="utf-8") as fh:
            fh.write("\nSTUDIO REPORT:\n" + text + "\n")
    except OSError:
        pass
    print(text)
    return decision, holds, warns


def summary(kind, log, meta, holds, warns, sec, mscore, tscore, fscore=None):
    m = log.get("metrics", {})
    head = ("GENEL MÜDÜR: BEKLETİLDİ - " + "; ".join(holds)) if holds else "GENEL MÜDÜR: ONAYLANDI"
    lines = [head]
    by = {}
    for it in log.get("items", []):
        by.setdefault(it["dept"], []).append(it)
    for dept, name in DEPARTMENTS.items():
        its = by.get(dept)
        if not its:
            continue
        bad = [i for i in its if i["status"] in ("fail", "warn")]
        fixed = sum(1 for i in its if i["status"] == "fixed")
        part = f"{name}: {len(its)} iş"
        if fixed:
            part += f", {fixed} düzeltme"
        if bad:
            part += ", sorun: " + ", ".join(f"{i['role']} ({STATUS_TR.get(i['status'])})" for i in bad[:3])
        lines.append(part)
    facts = []
    if m.get("topic"):
        facts.append(f"Konu: {str(m['topic'])[:70]}")
    if m.get("producer_overall") is not None:
        facts.append(f"yapımcı puanı {m['producer_overall']}/10")
    if sec:
        facts.append(f"süre {int(sec // 60)}:{int(sec % 60):02d}" if kind == "long" else f"süre {sec:.0f} sn")
    facts.append(f"başlık/açıklama {mscore}/10")
    if tscore is not None:
        facts.append(f"kapak {tscore}/10")
    if fscore is not None:
        facts.append(f"görüntü {fscore}/10")
    pace = (meta.get("studio") or {}).get("pacing") or {}
    if pace.get("per_10s") is not None:
        facts.append(f"tempo {pace['per_10s']} değişim/10 sn")
    if meta.get("localizations"):
        facts.append(f"{len(meta['localizations'])} dilde başlık")
    lines.append(" | ".join(facts))
    if warns:
        lines.append("Uyarılar: " + "; ".join(warns[:5]))
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "decide":
        try:
            decide(sys.argv[2])
        except Exception as e:  # noqa: BLE001  (the CEO must never block the delivery by crashing)
            print("studio decision skipped:", str(e)[:200])
    else:
        print(__doc__)
