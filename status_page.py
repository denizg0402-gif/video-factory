"""DURUM.md: the channel on one page, readable on any phone without signing in anywhere.

    https://github.com/denizg0402-gif/video-factory/blob/main/DURUM.md

Written several times a day (status.yml). Read-only on YouTube. The repository is public, so only things that everybody
can see on the channel anyway belong here: no address, no account, no key.
"""
import datetime
import json
import os
import statistics
import sys

import learn
import stats

PAGE = "DURUM.md"
TR = datetime.timezone(datetime.timedelta(hours=3))
DAYS = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")
MONTHS = ("", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")


def number(n):
    return f"{int(n):,}".replace(",", ".")


def when(t):
    return f"{t.day} {MONTHS[t.month]} {DAYS[t.weekday()]}, {t:%H:%M}"


def next_slots(now, n=3):
    """The next publishing moments: [(Turkish time, 'long' | 'short')] (the same rule as the two video workflows)."""
    out, day = [], now.astimezone(datetime.timezone.utc).date()
    while len(out) < n:
        kind = "long" if (day - datetime.date(1970, 1, 1)).days % 2 == 0 else "short"
        hour = (15 if day.weekday() == 6 else 19) if kind == "long" else 18
        t = datetime.datetime(day.year, day.month, day.day, hour, tzinfo=datetime.timezone.utc)
        if t > now:
            out.append((t.astimezone(TR), kind))
        day += datetime.timedelta(days=1)
    return out


def clean(title):
    return " ".join(str(title).split()).replace("|", "/").replace("[", "(").replace("]", ")")


def table(rows):
    stay = any(u.get("watched_pct") for u in rows)
    out = ["| Video | Tür | İzlenme | Beğeni |" + (" İzlenen kısım |" if stay else ""), "|---|---|---:|---:|" + ("---:|" if stay else "")]
    for u in rows:
        link = f"https://youtu.be/{u['id']}"
        out.append(f"| [{clean(u['title'])}]({link}) | {'Short' if u['kind'] == 'short' else 'Uzun'} "
                   f"| **{number(u['views'])}** | {number(u['likes'])} |"
                   + ((f" %{u['watched_pct']:.0f} |" if u.get("watched_pct") else " - |") if stay else ""))
    return out


def page(channel, subs, views, uploads, history, now, stock="", looks=(), links=()):
    """channel: {'title', 'handle', 'id'}; uploads as stats.recent_uploads gives them."""
    now = now.astimezone(TR)
    today = str(now.date())
    link = f"https://www.youtube.com/{channel['handle']}" if channel.get("handle") else \
        f"https://www.youtube.com/channel/{channel.get('id', '')}"
    out = [f"# {channel.get('title') or 'Boardroom Tales'}", "",
           f"Kanal: [{channel.get('handle') or channel.get('title')}]({link}) (giriş yapmadan açılır)", "",
           f"Son güncelleme: {when(now)} (Türkiye saati)", "",
           "| Abone | Toplam izlenme | Yayındaki video |", "|---:|---:|---:|",
           f"| **{number(subs)}** | **{number(views)}** | {sum(1 for u in uploads if u.get('public'))} |", ""]
    grown = []
    for days, name in ((1, "Son 1 günde"), (7, "Son 7 günde"), (30, "Son 30 günde")):
        old = stats._entry_before([h for h in history if h["date"] != today], now.date(), days)
        if old and (now.date() - datetime.date.fromisoformat(old["date"])).days <= days + 2:
            grown.append(f"{name}: {views - old['views']:+d} izlenme, {subs - old['subs']:+d} abone")
    if grown:
        out += [f"- {g}" for g in grown] + [""]
    waiting = sorted((u for u in uploads if not u.get("public") and u.get("publish_at")), key=lambda u: u["publish_at"])
    out += ["## Sıradaki videolar", ""]
    for u in waiting[:3]:
        t = datetime.datetime.fromisoformat(u["publish_at"].replace("Z", "+00:00")).astimezone(TR)
        out.append(f"- **{when(t)}**: {clean(u['title'])} (hazır, kendi yayınlanacak)")
    ready = {u["publish_at"][:10] for u in waiting}
    for t, kind in next_slots(now, 3):
        if str(t.astimezone(datetime.timezone.utc).date()) not in ready:
            out.append(f"- {when(t)}: {'uzun video' if kind == 'long' else 'Short'} (o gün üretilecek)")
    shown = [u for u in uploads if u.get("public")]
    out += ["", "## Son videolar", ""] + table(sorted(shown, key=lambda u: u["published"], reverse=True)[:10])
    if len(shown) > 5:
        out += ["", "## En çok izlenenler", ""] + table(sorted(shown, key=lambda u: -u["views"])[:5])
    if looks:
        out += ["", "## 3D mi, 2D mi?", ""] + list(looks)
    if links:
        out += ["", "## Short'tan uzun videoya köprü (istersen, 20 saniye)", "",
                "YouTube bunu programlara açmadı, sadece elle yapılabiliyor: Studio > İçerik > Short > Düzenle > **İlgili video**. Yapmazsan da bir şey bozulmaz.", ""]
        out += [f"- Short: [{clean(x['short_title'])}](https://youtu.be/{x['short']}) → uzun video: **{clean(x['long_title'])}**" for x in reversed(list(links)[-3:])]
    if stock:
        out += ["", "## Otomasyon", "", stock]
    return "\n".join(out) + "\n"


def look_lines(uploads, produced, now):
    """Is the 3D look better than the drawn one? Middle value of the views, videos that are at least two days old."""
    looks = {}
    for x in produced:
        for t in [x.get("title")] + list(x.get("alt_titles") or []):
            looks[learn._norm(t)] = x.get("look") or "2d"
        looks[x.get("video_id")] = x.get("look") or "2d"
    out = []
    for kind, name in (("short", "Short"), ("long", "Uzun video")):
        got = {"3d": [], "2d": []}
        for u in uploads:
            old = (now.astimezone(TR).date() - datetime.date.fromisoformat(u["published"][:10])).days
            look = looks.get(u["id"]) or looks.get(learn._norm(u["title"]))
            if u.get("public") and u["kind"] == kind and look in got and old >= 2:
                got[look].append(u["views"])
        if got["3d"]:
            says = [f"{a}: ortanca **{number(round(statistics.median(v)))}** izlenme ({len(v)} video)" for a, v in (("3D", got["3d"]), ("2D", got["2d"])) if v]
            out.append(f"- {name}: " + ", ".join(says))
    return out


def stock_line():
    try:
        import bank  # noqa: PLC0415
        import library  # noqa: PLC0415
        used = json.load(open("topics.json", encoding="utf-8")) if os.path.exists("topics.json") else []
        return (f"Yedekte hazır senaryo: {len(bank.files('long')) + len(library.shelf('long', used))} uzun, "
                f"{len(bank.files('short')) + len(library.shelf('short', used))} Short. "
                "Yeni senaryoları her gün otomasyon kendisi yazar.")
    except Exception as e:  # noqa: BLE001
        print("stock skipped:", str(e)[:120])
        return ""


def channel_card(tok):
    c = stats.get(tok, "channels", part="snippet", mine="true")["items"][0]
    s = c.get("snippet", {})
    return {"title": s.get("title", ""), "handle": s.get("customUrl", ""), "id": c.get("id", "")}


def main():
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    refresh = stats.load_token(secret) if secret else None
    if not (cid and refresh):
        print("not connected to YouTube - no page")
        return
    tok = stats.access_token(cid, secret, refresh)
    subs, views, playlist = stats.channel_numbers(tok)
    uploads = stats.recent_uploads(tok, playlist)
    known = stats._load(stats.VIDEOS, {})
    for u in uploads:
        u["watched_pct"] = (known.get(u["id"]) or {}).get("watched_pct")
    now = datetime.datetime.now(datetime.timezone.utc)
    text = page(channel_card(tok), subs, views, uploads, stats._load(stats.HISTORY, []), now, stock_line(), look_lines(uploads, learn.load(), now),
                (stats._load("yt_state.json", {}) or {}).get("link_todo") or ())
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001  (a page must never break anything)
        print("status page skipped:", str(e)[:200])
    sys.exit(0)
