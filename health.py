"""Weekly health check: tests every key and the YouTube connection. Sends a notification ONLY when
something needs the owner (in Turkish, with the exact fix), so a quiet phone means all is well.
Run by .github/workflows/health.yml every Monday, or by hand."""
import os
import sys

import requests

T = 25
problems, ok = [], []


def env(k):
    return (os.environ.get(k) or "").strip()


def test(name, fn, fix):
    try:
        res = fn()
        if res is True or res is None:
            ok.append(name)
        else:
            problems.append(f"- {name}: {res}. {fix}")
    except Exception as e:  # noqa: BLE001
        problems.append(f"- {name}: {str(e)[:100]}. {fix}")


def groq():
    if not env("GROQ_API_KEY"):
        return "anahtar yok"
    r = requests.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {env('GROQ_API_KEY')}"},
                     timeout=T)
    return True if r.ok else f"hata {r.status_code}"


def gemini():
    if not env("GEMINI_API_KEY"):
        return "anahtar yok"
    base, hdr = "https://generativelanguage.googleapis.com/v1beta", {"x-goog-api-key": env("GEMINI_API_KEY")}
    lst = requests.get(f"{base}/models", headers=hdr, timeout=T, params={"pageSize": 200})
    if lst.status_code in (400, 401, 403):
        return f"anahtar geçersiz (hata {lst.status_code})"
    names = [m["name"] for m in (lst.json().get("models") or [])
             if "generateContent" in m.get("supportedGenerationMethods", [])] if lst.ok else []
    # Google retires model names often: test a flash model that the key really has
    flash = [n for n in names if "flash" in n and not any(x in n for x in ("image", "tts", "live", "exp", "audio"))]
    flash.sort(key=lambda n: "lite" not in n)  # the light model answers fastest
    model = (flash or names or ["models/gemini-2.5-flash"])[0]
    try:
        r = requests.post(f"{base}/{model}:generateContent", headers=hdr, timeout=60,
                          json={"contents": [{"parts": [{"text": "Reply with OK"}]}]})
    except requests.RequestException as e:
        print("Gemini slow / no answer (videos still work without it):", str(e)[:80])
        return True
    if r.ok:
        return True
    # Gemini is only a backup (research also uses Wikipedia): a full quota is printed, not sent to the tablet
    print(f"Gemini {model}: {r.status_code} - backup unavailable this week, videos still work")
    return True if r.status_code in (429, 404, 500, 503) else f"hata {r.status_code}"


def openrouter():
    if not env("OPENROUTER_API_KEY"):
        return True  # optional backup
    r = requests.get("https://openrouter.ai/api/v1/auth/key",
                     headers={"Authorization": f"Bearer {env('OPENROUTER_API_KEY')}"}, timeout=T)
    return True if r.ok else f"hata {r.status_code}"


def cloudflare():
    acc, tok = env("CLOUDFLARE_ACCOUNT_ID"), env("CLOUDFLARE_API_TOKEN")
    if not (acc and tok):
        return "anahtar yok (videolar yine çıkar ama arka planlar kodla çizilir)"
    h = {"Authorization": f"Bearer {tok}"}
    for url in (f"https://api.cloudflare.com/client/v4/accounts/{acc}/tokens/verify",
                "https://api.cloudflare.com/client/v4/user/tokens/verify"):
        r = requests.get(url, headers=h, timeout=T)
        if r.ok and r.json().get("success"):
            return True
    return "token geçersiz veya süresi dolmuş"


def pexels():
    if not env("PEXELS_API_KEY"):
        return True  # optional backup
    r = requests.get("https://api.pexels.com/v1/search", params={"query": "office", "per_page": 1},
                     headers={"Authorization": env("PEXELS_API_KEY")}, timeout=T)
    return True if r.ok else f"hata {r.status_code}"


def youtube():
    cid, secret = env("YT_CLIENT_ID"), env("YT_CLIENT_SECRET")
    if not (cid and secret):
        return True  # not connected yet: manual uploads, nothing broken
    import upload
    refresh = upload.load_token(secret)
    if not refresh:
        return True
    r = requests.post("https://oauth2.googleapis.com/token", timeout=T, data={
        "client_id": cid, "client_secret": secret, "refresh_token": refresh, "grant_type": "refresh_token"})
    if not r.ok:
        return "bağlantı kopmuş"
    data = r.json()
    tok = data["access_token"]
    # Google apps left in 'Testing' get refresh tokens that die after 7 days; Google then reports the time left
    left = data.get("refresh_token_expires_in")
    if left is not None:
        days = int(left) / 86400
        print(f"YouTube token expires in {days:.1f} days (app in Testing mode)")
        if days < 3:
            return (f"YouTube bağlantısı {days:.0f} gün içinde kopacak (Google uygulaması 'Testing' modunda). "
                    "console.cloud.google.com > APIs & Services > OAuth consent screen > 'Publish app', sonra "
                    "GitHub > Actions > 'YouTube connect' ile yeniden bağlan")
    else:
        print("YouTube token: no expiry reported (app published)")
    c = requests.get(f"{upload.API}/channels", params={"part": "snippet", "mine": "true"},
                     headers={"Authorization": f"Bearer {tok}"}, timeout=T)
    return True if c.ok else f"kanal okunamadı ({c.status_code})"


def last_video():
    """Dead-man check: a video should come out every day from 17 Dec 2026."""
    import datetime
    repo, tok = env("GITHUB_REPOSITORY"), env("GH_TOKEN")
    if not (repo and tok):
        return True
    today = datetime.datetime.now(datetime.timezone.utc)
    if today.date() < datetime.date(2026, 12, 19):
        return True
    r = requests.get(f"https://api.github.com/repos/{repo}/releases", params={"per_page": 5}, timeout=T,
                     headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
    if not r.ok:
        return True
    rel = [x for x in r.json() if x.get("tag_name", "").startswith(("short-", "long-"))]
    if not rel:
        return "hiç video bulunamadı"
    newest = max(datetime.datetime.fromisoformat(x["created_at"].replace("Z", "+00:00")) for x in rel)
    days = (today - newest).total_seconds() / 86400
    return True if days < 2.2 else f"son video {days:.0f} gün önce üretildi"


def voices():
    """Both narrators (Andrew for men's stories, Ava for women's) must still answer: Microsoft has renamed and
    retired voices before. Three tries each - the free service drops single calls now and then."""
    import asyncio
    import time
    try:
        import edge_tts
    except ImportError:
        return True  # not installed here: the video run installs it
    bad = []
    for v in ("en-US-AndrewNeural", "en-US-AvaNeural"):
        for k in range(3):
            try:
                async def go():
                    n = 0
                    async for ch in edge_tts.Communicate("Quick voice check.", v).stream():
                        n += len(ch.get("data") or b"") if ch.get("type") == "audio" else 0
                    return n
                if asyncio.run(go()) > 1000:
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(5)
        else:
            bad.append(v)
    return True if not bad else "cevap vermeyen ses: " + ", ".join(bad)


def languagetool():
    r = requests.post("https://api.languagetool.org/v2/check", data={"text": "This are a test.", "language": "en-US"},
                      timeout=T)
    return True if r.ok and r.json().get("matches") else f"hata {r.status_code}"


def main():
    import datetime
    weekly = datetime.datetime.now(datetime.timezone.utc).weekday() == 0 or env("GITHUB_EVENT_NAME") != "schedule"
    test("YouTube bağlantısı", youtube, "GitHub > Actions > 'YouTube connect' > Run workflow, gelen kodu "
                                        "google.com/device adresine gir.")
    test("Günlük video üretimi", last_video,
         "GitHub > Actions sayfasını aç. Kırmızı çalıştırmalar varsa 'Long Video' ya da 'Shorts' > Run workflow "
         "ile elle başlat. Aynı hata sürerse Actions'ın aylık dakikası bitmiş olabilir (Settings > Billing).")
    if not weekly:
        print("OK:", ", ".join(ok))
        if problems:
            notify_problems()
            sys.exit(1)
        return
    test("Groq (senaryo yazan yapay zeka)", groq,
         "console.groq.com > API Keys > yeni anahtar oluştur, GitHub > Settings > Secrets > GROQ_API_KEY'i güncelle.")
    test("Gemini (yedek yazar + internet doğrulama)", gemini,
         "aistudio.google.com > Get API key > yeni anahtar, GitHub secret GEMINI_API_KEY'i güncelle.")
    test("OpenRouter (yedek)", openrouter, "openrouter.ai > Keys > yeni anahtar, OPENROUTER_API_KEY'i güncelle.")
    test("Cloudflare (AI arka planlar)", cloudflare,
         "dash.cloudflare.com > My Profile > API Tokens > 'Workers AI' şablonuyla yeni token, "
         "CLOUDFLARE_API_TOKEN'ı güncelle.")
    test("Pexels (yedek görseller)", pexels, "pexels.com/api > yeni anahtar, PEXELS_API_KEY'i güncelle.")
    test("Anlatıcı sesleri (Andrew + Ava)", voices,
         "Microsoft bir sesi kaldırmış olabilir. Bir şey yapmana gerek yok: video yedek sesle çıkar. Sürerse "
         "GitHub > Settings > Variables'a NARRATOR_VOICE / NARRATOR_VOICE_FEMALE ekleyip başka bir ses adı yaz "
         "(ör. en-US-BrianNeural / en-US-EmmaNeural).")
    test("İngilizce dil denetimi (LanguageTool)", languagetool,
         "Bir şey yapmana gerek yok: videolar dil denetimi olmadan da çıkar. Birkaç hafta sürerse bana yaz.")
    print("OK:", ", ".join(ok))
    if problems:
        notify_problems()
        sys.exit(1)
    print("All good.")


def notify_problems():
    if problems:
        msg = "Otomasyon çalışmaya devam ediyor ama şunlara bakman lazım:\n" + "\n".join(problems)
        print(msg)
        topic = env("NTFY_TOPIC")
        if topic and topic != "none":  # 'none' = quiet test run
            requests.post(f"https://ntfy.sh/{topic}", data=msg.encode("utf-8"), timeout=T,
                          headers={"Title": "Boardroom Tales: bakim gerekiyor", "Tags": "wrench", "Priority": "high"})


if __name__ == "__main__":
    main()
