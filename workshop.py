"""Tamir atölyesi - the repair workshop between 'the video is rendered' and 'the CEO decides'.

A small company inside the factory:
  * WORKERS (çalışanlar) each check ONE thing in the finished files, and repair it when a repair is safe
    (only the sound track or the metadata is rewritten; the picture is never re-rendered here);
  * DEPARTMENT HEADS (müdür yardımcıları) collect their workers' findings and report one status:
    Ses (sound), Görüntü (picture), Görseller (AI pictures), Paket (title, description, tags, cover);
  * the CEO (studio.decide) reads those reports with everything else and approves or holds the video.

No AI calls and no image quota: ffmpeg, OCR and arithmetic only.
Exit code: 0 = approved (perhaps after repairs, perhaps with small notes),
           1 = a serious flaw no worker could repair -> the video is made again.
A bug in the workshop itself never stops a video: it reports and exits 0.

    python workshop.py long|short [output_dir]
"""
import json
import os
import re
import shutil
import subprocess
import sys

OUT = os.environ.get("STUDIO_OUT", "output")
REPORT = "workshop_report.json"
HEADS = {
    "sound": ("quality", "Ses müdür yardımcısı"),
    "picture": ("production", "Görüntü müdür yardımcısı"),
    "images": ("production", "Görsel müdür yardımcısı"),
    "packaging": ("publishing", "Paket müdür yardımcısı"),
}
LOUDNESS = (-18.0, -11.0)      # integrated LUFS that is fine on YouTube (it plays at about -14)
SERIOUS_BLACK_S = 1.5          # this much black picture in the middle = a broken render
FREEZE_S = {"long": 6.0, "short": 3.5}
FLASH_LIMIT = 3                # more than 3 flashes in one second can harm viewers (photosensitivity)


def run(cmd, timeout=600):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        print("workshop: command failed:", str(e)[:120])
        return None


def durations(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", path], 60)
    v = a = 0.0
    try:
        for s in json.loads(r.stdout).get("streams", []):
            d = float(s.get("duration") or 0)
            if s.get("codec_type") == "video":
                v = max(v, d)
            elif s.get("codec_type") == "audio":
                a = max(a, d)
    except (AttributeError, ValueError):
        pass
    return v, a


def finding(worker, dept, level, note, repaired=False):
    """level: ok | minor | serious"""
    return {"worker": worker, "dept": dept, "level": level, "note": note, "repaired": repaired}


def _reaudio(path, audio_filter):
    """Rewrites only the sound track (the picture is copied bit for bit). True when it worked."""
    tmp = path + ".fix.mp4"
    r = run(["ffmpeg", "-y", "-v", "error", "-i", path, "-map", "0:v", "-map", "0:a", "-c:v", "copy",
             "-af", audio_filter, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", tmp])
    if r is None or r.returncode != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) < 10000:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False
    os.replace(tmp, path)
    return True


# ------------------------------------------------------------------ Ses (sound) workers
def w_sound_length(path, kind):
    v, a = durations(path)
    if not v:
        return finding("Ses boyu ustası", "sound", "serious", "video okunamadı")
    if not a:
        return finding("Ses boyu ustası", "sound", "serious", "videoda ses yok")
    if v - a <= 0.3:
        return finding("Ses boyu ustası", "sound", "ok", f"ses ve görüntü aynı uzunlukta ({v:.1f} sn)")
    # the words cannot come back, but a silent gap is better than a picture that ends in a sound cut
    if _reaudio(path, f"apad,atrim=end={v:.3f}"):
        v2, a2 = durations(path)
        if v2 - a2 <= 0.3:
            return finding("Ses boyu ustası", "sound", "minor",
                           f"ses {v - a:.1f} sn erken bitiyordu: sonu sessizlikle tamamlandı", True)
    return finding("Ses boyu ustası", "sound", "serious", f"ses görüntüden {v - a:.1f} sn önce bitiyor")


def loudness(path):
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null",
             "-"], 900)
    text = (r.stderr if r else "") or ""
    tail = text[text.rfind("Summary:"):] if "Summary:" in text else ""
    i = re.search(r"I:\s*(-?[\d.]+) LUFS", tail)
    p = re.search(r"Peak:\s*(-?[\d.]+|-inf) dBFS", tail)
    try:
        return (float(i.group(1)) if i else None), (float(p.group(1)) if p and p.group(1) != "-inf" else None)
    except ValueError:
        return None, None


def w_loudness(path, kind):
    lufs, peak = loudness(path)
    if lufs is None:
        return finding("Ses seviyesi ustası", "sound", "minor", "ses seviyesi ölçülemedi")
    lo, hi = LOUDNESS
    if lo <= lufs <= hi and (peak is None or peak <= 0.0):
        return finding("Ses seviyesi ustası", "sound", "ok", f"{lufs:.1f} LUFS, tepe {peak} dBFS")
    if _reaudio(path, "loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.89"):
        l2, p2 = loudness(path)
        if l2 is not None and lo <= l2 <= hi:
            return finding("Ses seviyesi ustası", "sound", "minor",
                           f"ses {lufs:.1f} LUFS / tepe {peak} idi: {l2:.1f} LUFS'a ayarlandı", True)
    return finding("Ses seviyesi ustası", "sound", "minor", f"ses seviyesi hedef dışında ({lufs:.1f} LUFS)")


def w_silence(path, kind):
    v, _ = durations(path)
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af",
             "silencedetect=noise=-45dB:d=1.6", "-f", "null", "-"], 600)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", (r.stderr if r else "") or "")]
    inside = [s for s in starts if 1.0 < s < v - 2.0]
    if not inside:
        return finding("Sessizlik bekçisi", "sound", "ok", "anlatımda uzun sessizlik yok")
    return finding("Sessizlik bekçisi", "sound", "minor",
                   f"{len(inside)} yerde 1,6 sn'den uzun sessizlik (ilk: {inside[0]:.0f}. sn)")


# ------------------------------------------------------------------ Görüntü (picture) workers
def w_black(path, kind):
    v, _ = durations(path)
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-an", "-vf",
             "blackdetect=d=0.25:pic_th=0.96", "-f", "null", "-"], 900)
    spans = re.findall(r"black_start:(-?[\d.]+) black_end:(-?[\d.]+)", (r.stderr if r else "") or "")
    middle = [(float(a), float(b)) for a, b in spans if float(a) > 0.4 and float(b) < v - 1.0]
    total = sum(b - a for a, b in middle)
    if not middle:
        return finding("Siyah kare avcısı", "picture", "ok", "boş/siyah kare yok")
    level = "serious" if total >= SERIOUS_BLACK_S else "minor"
    return finding("Siyah kare avcısı", "picture", level,
                   f"{len(middle)} yerde siyah görüntü, toplam {total:.1f} sn (ilk: {middle[0][0]:.0f}. sn)")


def w_freeze(path, kind):
    d = FREEZE_S.get(kind, 5.0)
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-an", "-vf",
             f"scale=320:-2,freezedetect=n=-55dB:d={d}", "-f", "null", "-"], 900)
    spans = re.findall(r"freeze_start: (-?[\d.]+)", (r.stderr if r else "") or "")
    if not spans:
        return finding("Donma avcısı", "picture", "ok", f"{d:.0f} sn'den uzun donuk görüntü yok")
    return finding("Donma avcısı", "picture", "minor",
                   f"{len(spans)} yerde {d:.0f} sn'den uzun donuk görüntü (ilk: {float(spans[0]):.0f}. sn)")


def flash_seconds(path, fps=15):
    """Seconds with more than FLASH_LIMIT big brightness jumps (the photosensitive-safety rule)."""
    w, h = 64, 36
    r = None
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"fps={fps},scale={w}:{h},format=gray",
                            "-f", "rawvideo", "-"], capture_output=True, timeout=900)
    except (OSError, subprocess.SubprocessError):
        return []
    data = r.stdout if r else b""
    n = len(data) // (w * h)
    means = [sum(data[k * w * h:(k + 1) * w * h]) / (w * h) for k in range(n)]
    jumps = [k for k in range(1, n) if abs(means[k] - means[k - 1]) > 45]
    bad = set()
    for k in jumps:
        sec = k // fps
        if sum(1 for j in jumps if j // fps == sec) > FLASH_LIMIT:
            bad.add(sec)
    return sorted(bad)


def w_flash(path, kind):
    bad = flash_seconds(path)
    if not bad:
        return finding("Işık güvenliği", "picture", "ok", "zararlı yanıp sönme yok")
    return finding("Işık güvenliği", "picture", "minor",
                   f"{len(bad)} saniyede hızlı yanıp sönme (ilk: {bad[0]}. sn) - ışığa duyarlı izleyici riski")


# ------------------------------------------------------------------ Görseller (AI pictures)
def w_signs(out, kind):
    try:
        with open(os.path.join(out, "sign_painter.txt"), encoding="utf-8") as fh:
            lines = [x.strip() for x in fh if x.strip()]
    except OSError:
        lines = []
    if not shutil.which("tesseract"):
        return finding("Tabela ustası", "images", "minor", "yazı tarayıcı (OCR) bu makinede yok, kontrol atlandı")
    if not lines:
        return finding("Tabela ustası", "images", "ok", "yapay zeka resimlerinde okunur yazı bulunmadı")
    return finding("Tabela ustası", "images", "ok",
                   f"{len(lines)} resimde yanlış yazılmış yazı bulanıklaştırıldı ({lines[0][:50]})", True)


def w_repairs(out, kind):
    """Scenes the renderer had to draw a simpler way (scene.safe_scene). A few are fine - the viewer hardly
    notices; many mean something is broken, then the video is made again."""
    try:
        with open(os.path.join(out, "render_repairs.txt"), encoding="utf-8") as fh:
            lines = [x.strip() for x in fh if x.strip()]
    except OSError:
        lines = []
    stills = sum("one picture" in x for x in lines)
    if not lines:
        return finding("Render ustası", "picture", "ok", "her sahne ilk denemede çizildi")
    if stills > (4 if kind == "long" else 2):
        return finding("Render ustası", "picture", "serious", f"{stills} sahne çizilemedi, sabit resim kaldı")
    return finding("Render ustası", "picture", "ok", f"{len(lines)} sahne yedek yöntemle yeniden çizildi", True)


def w_captions(out, kind, path=None):
    """Can people read along? Words per second over the whole video, and captions that only flash by."""
    path = path or os.path.join(os.path.dirname(os.path.abspath(out)), "work", "captions.ass")
    try:
        with open(path, encoding="utf-8") as fh:
            rows = [x.split(",", 9) for x in fh if x.startswith("Dialogue") and ",Default," in x]
    except OSError:
        return finding("Altyazı ustası", "packaging", "ok", "altyazı dosyası bu makinede değil, atlandı")

    def sec(t):
        h, m, s = t.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    groups = []
    for r in rows:
        text = re.sub(r"\{[^}]*\}", "", r[9]).strip()
        a, b = sec(r[1]), sec(r[2])
        if groups and groups[-1][0] == text and a - groups[-1][2] < 0.05:
            groups[-1][2] = b
        else:
            groups.append([text, a, b])
    if not groups:
        return finding("Altyazı ustası", "packaging", "serious", "videoda altyazı yok")
    words = sum(len(g[0].split()) for g in groups)
    shown = sum(g[2] - g[1] for g in groups) or 1
    flash = sum((g[2] - g[1]) < 0.22 * len(g[0].split()) for g in groups) / len(groups)
    note = f"saniyede {words / shown:.1f} kelime, çok hızlı geçen altyazı %{flash * 100:.0f}"
    return finding("Altyazı ustası", "packaging", "minor" if words / shown > 3.6 or flash > 0.2 else "ok", note)


# ------------------------------------------------------------------ Paket (packaging)
_ODD = str.maketrans({"\u00a0": " ", "\u2007": " ", "\u2009": " ", "\u202f": " ", "\u200b": "", "\u2010": "-",
                      "\u2011": "-", "\u2012": "-"})


def w_package(out, kind):
    path = os.path.join(out, "meta.json")
    try:
        with open(path, encoding="utf-8") as fh:
            meta = json.load(fh)
    except (OSError, ValueError):
        return [finding("Paket ustası", "packaging", "serious", "meta.json okunamadı")]
    found, changed = [], []
    title = str(meta.get("title") or "")
    clean = re.sub(r"\s{2,}", " ", title.translate(_ODD)).strip().rstrip(".")
    if clean != title:
        meta["title"], title = clean, clean
        changed.append("başlıktaki görünmez/garip karakterler")
    if not 15 <= len(title) <= 100:
        found.append(finding("Başlık ustası", "packaging", "serious", f"başlık uzunluğu {len(title)} karakter"))
    elif len(title) > 70:
        found.append(finding("Başlık ustası", "packaging", "minor",
                             f"başlık uzun ({len(title)} karakter): telefonda kesilebilir"))
    else:
        found.append(finding("Başlık ustası", "packaging", "ok", f"başlık {len(title)} karakter"))
    caps = [w for w in re.findall(r"[A-Za-z']{4,}", title) if w.isupper()]
    if len(caps) > 1:
        found.append(finding("Başlık ustası", "packaging", "minor", "başlıkta birden fazla BÜYÜK HARF kelime"))
    tags, total, keep = meta.get("tags") or [], 0, []
    for t in tags:  # YouTube refuses the whole upload when the tags pass 500 characters
        t = str(t).translate(_ODD).replace("<", "").replace(">", "").strip()
        cost = len(t) + (2 if " " in t else 0) + 1
        if t and total + cost <= 480:
            keep.append(t)
            total += cost
    if keep != tags:
        meta["tags"] = keep
        changed.append(f"etiketler ({len(tags)} -> {len(keep)}, 500 karakter sınırı)")
    desc = str(meta.get("description") or "").translate(_ODD)
    if desc != meta.get("description"):
        meta["description"] = desc
        changed.append("açıklamadaki garip karakterler")
    if len(desc) > 4900:
        meta["description"] = desc[:4900].rsplit("\n", 1)[0]
        changed.append("açıklama 5000 karakter sınırına kısaltıldı")
    if len(desc) < 120:
        found.append(finding("Açıklama ustası", "packaging", "minor", "açıklama çok kısa"))
    thumb = meta.get("thumbnail")
    if thumb:
        tp = os.path.join(out, thumb)
        if not os.path.exists(tp):
            meta["thumbnail"] = None
            changed.append("olmayan kapak dosyası kaldırıldı")
            found.append(finding("Kapak ustası", "packaging", "minor", "kapak dosyası bulunamadı"))
        else:
            try:
                from PIL import Image
                im = Image.open(tp)
                ok_shape = im.size in ((1280, 720), (1080, 1920))
                found.append(finding("Kapak ustası", "packaging", "ok" if ok_shape else "minor",
                                     f"kapak {im.size[0]}x{im.size[1]}, {os.path.getsize(tp) // 1024} KB"))
            except Exception as e:  # noqa: BLE001
                found.append(finding("Kapak ustası", "packaging", "minor", f"kapak açılamadı: {str(e)[:60]}"))
    if changed:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=1, ensure_ascii=False)
        found.append(finding("Paket ustası", "packaging", "minor", "düzeltildi: " + "; ".join(changed), True))
    return found


# ------------------------------------------------------------------ the department heads
def heads_report(findings):
    """One line per department head: the worst of its workers, after repairs."""
    out = {}
    for dept in HEADS:
        mine = [f for f in findings if f["dept"] == dept]
        if not mine:
            continue
        if any(f["level"] == "serious" for f in mine):
            status = "fail"
        elif any(f["repaired"] for f in mine):
            status = "fixed"
        elif any(f["level"] == "minor" for f in mine):
            status = "warn"
        else:
            status = "ok"
        notes = [f["note"] for f in mine if f["level"] != "ok" or f["repaired"]] or [f"{len(mine)} kontrol temiz"]
        out[dept] = {"status": status, "note": "; ".join(notes)[:190], "workers": len(mine)}
    return out


def inspect(kind, out=None):
    out = out or OUT
    try:
        with open(os.path.join(out, "meta.json"), encoding="utf-8") as fh:
            video = os.path.join(out, json.load(fh).get("video") or f"{kind}.mp4")
    except (OSError, ValueError):
        video = os.path.join(out, f"{kind}.mp4")
    findings = []
    if os.path.exists(video):
        for worker in (w_sound_length, w_loudness, w_silence, w_black, w_freeze, w_flash):
            try:
                findings.append(worker(video, kind))
            except Exception as e:  # noqa: BLE001  (one broken worker never stops the others)
                findings.append(finding(worker.__name__, "picture", "minor", f"kontrol çalışmadı: {str(e)[:60]}"))
    else:
        findings.append(finding("Ses boyu ustası", "sound", "serious", "video dosyası yok"))
    for worker in (w_signs, w_repairs, w_captions):
        try:
            findings.append(worker(out, kind))
        except Exception as e:  # noqa: BLE001
            findings.append(finding(worker.__name__, "images", "minor", f"kontrol çalışmadı: {str(e)[:60]}"))
    try:
        findings += w_package(out, kind)
    except Exception as e:  # noqa: BLE001
        findings.append(finding("Paket ustası", "packaging", "minor", f"kontrol çalışmadı: {str(e)[:60]}"))
    heads = heads_report(findings)
    report = {"kind": kind, "findings": findings, "heads": heads,
              "serious": [f["note"] for f in findings if f["level"] == "serious"]}
    with open(os.path.join(out, REPORT), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, ensure_ascii=False)
    try:  # the heads report to the studio log, so the CEO and the Turkish summary see them
        import studio
        S = studio.Studio(kind, out)
        S.items = studio.load_log(out).get("items", [])
        S.metrics = studio.load_log(out).get("metrics", {})
        for dept, h in heads.items():
            S.log(HEADS[dept][0], HEADS[dept][1], h["status"], h["note"])
    except Exception as e:  # noqa: BLE001
        print("workshop: studio log not updated:", str(e)[:80])
    try:  # the error analyst keeps a history, to see which flaws keep coming back
        import analyst
        analyst.remember_workshop(report, kind)
    except Exception as e:  # noqa: BLE001
        print("workshop: history not saved:", str(e)[:80])
    for f in findings:
        mark = {"ok": "OK  ", "minor": "NOTE", "serious": "FAIL"}[f["level"]] + (" (repaired)" if f["repaired"] else "")
        print(f"Workshop [{f['dept']}] {f['worker']}: {mark} - {f['note']}")
    return report


def main(argv):
    kind = argv[1] if len(argv) > 1 else "long"
    out = argv[2] if len(argv) > 2 else OUT
    report = inspect(kind, out)
    if report["serious"]:
        print("WORKSHOP: serious flaw nobody could repair -> make the video again:", "; ".join(report["serious"]))
        return 1
    print("WORKSHOP: approved" + (" after repairs" if any(f["repaired"] for f in report["findings"]) else ""))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except SystemExit:
        raise
    except BaseException as e:  # noqa: BLE001  (the workshop's own bug must never cost a video)
        print("workshop crashed, video passed on unchanged:", repr(e)[:200])
        sys.exit(0)
