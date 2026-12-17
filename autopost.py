"""Autopost — fresh content per cron run, no batches, no git state.

Run: python autopost.py <rebelz-ai|johnson-services>

Flow:
1. Query Meta for last post timestamp on FB + IG.
2. If last post was < MIN_HOURS_BETWEEN_POSTS ago, skip.
3. Derive deterministic rotation index from today's date.
4. Generate image (Gemini) + caption (Gemini) honouring CLAUDE.md iron rules.
5. Publish to FB page and IG account.

Env vars (required):
  {REBELZ|JOHNSON}_META_ACCESS_TOKEN (or META_ACCESS_TOKEN)
  {REBELZ|JOHNSON}_PAGE_ID
  {REBELZ|JOHNSON}_INSTAGRAM_ACCOUNT_ID
  GEMINI_API_KEY
"""

import os
import sys
import tempfile
import time
from datetime import date, datetime, timezone
from pathlib import Path

import requests

from caption_writer import write_caption
from creative_generator import generate_image

DRY_RUN = "--dry-run" in sys.argv
_args = [a for a in sys.argv[1:] if not a.startswith("--")]
BRAND = _args[0] if _args else None
if BRAND not in ("rebelz-ai", "johnson-services"):
    print("Usage: python autopost.py <rebelz-ai|johnson-services> [--dry-run]")
    sys.exit(2)

BRAND_UPPER = "REBELZ" if BRAND == "rebelz-ai" else "JOHNSON"
TOKEN = os.environ.get(f"{BRAND_UPPER}_META_ACCESS_TOKEN") or os.environ.get("META_ACCESS_TOKEN", "")
PAGE_ID = os.environ.get(f"{BRAND_UPPER}_PAGE_ID", "")
IG_ID = os.environ.get(f"{BRAND_UPPER}_INSTAGRAM_ACCOUNT_ID", "")

if not (TOKEN and PAGE_ID and IG_ID):
    print(f"ERROR: missing env vars (TOKEN set={bool(TOKEN)}, PAGE_ID={PAGE_ID!r}, IG_ID={IG_ID!r})")
    sys.exit(1)

GRAPH = "https://graph.facebook.com/v21.0"
# Taktung macht der Hetzner-Wrapper (Cron Di + Fr 19:00 Berlin). Das hier ist
# nur ein Sicherheitsnetz gegen Doppelposts am selben Tag.
MIN_HOURS_BETWEEN_POSTS = 30

BRIDGE_AUTH = "bf71c2011c1405018890ad934d2b6d3e16da728761dd1aaf6a38e42835a7da4d"
WHATSAPP_RECIPIENT = "+491621811123"
TELEGRAM_CHAT = "1051747418"

# Läuft auf dem Hetzner-VPS -> Bridge über localhost. Lokal per Env BRIDGE_HOST überschreiben.
BRIDGE_HOST = os.environ.get("BRIDGE_HOST", "localhost")
WHATSAPP_IMAGE_ENDPOINTS = [
    f"http://{BRIDGE_HOST}:9090/send/whatsapp-image",
    f"http://{BRIDGE_HOST}:80/send/whatsapp-image",
]
TELEGRAM_ENDPOINTS = [
    f"http://{BRIDGE_HOST}:9090/send/telegram",
    f"http://{BRIDGE_HOST}:80/send/telegram",
]

STATUS_IMAGE_PROMPTS = {
    "success": "Minimalist flat icon: a single bold green checkmark centred on a clean white background, vector style, no text.",
    "skip":    "Minimalist flat icon: a single grey pause symbol centred on a clean white background, vector style, no text.",
    "failure": "Minimalist flat icon: a bold red warning triangle with an exclamation mark centred on a clean white background, vector style, no text.",
}


def notify(text: str, kind: str = "success") -> None:
    """Push notification to WhatsApp (image+caption) and Telegram. Best-effort."""
    headers = {"Authorization": f"Bearer {BRIDGE_AUTH}", "Content-Type": "application/json"}
    image_prompt = STATUS_IMAGE_PROMPTS.get(kind, STATUS_IMAGE_PROMPTS["success"])

    wa_body = {"to": WHATSAPP_RECIPIENT, "caption": text, "imagePrompt": image_prompt}
    for url in WHATSAPP_IMAGE_ENDPOINTS:
        try:
            r = requests.post(url, headers=headers, json=wa_body, timeout=120)
            print(f"notify WhatsApp {url} -> {r.status_code}")
            if r.ok:
                break
        except Exception as e:
            print(f"notify WhatsApp {url} failed: {e}")

    for url in TELEGRAM_ENDPOINTS:
        try:
            r = requests.post(url, headers=headers, json={"to": TELEGRAM_CHAT, "message": text}, timeout=15)
            print(f"notify Telegram {url} -> {r.status_code}")
            if r.ok:
                break
        except Exception as e:
            print(f"notify Telegram {url} failed: {e}")

# Fixed reference date so post_index is stable across runs.
POST_INDEX_REF_DATE = date(2026, 4, 22)
# Ab 2026-12-17: Posting Di + Fr. Index zählt die Slots ab diesem Dienstag.
SLOT_REF_TUESDAY = date(2026, 12, 15)
SLOT_INDEX_OFFSET = 121  # letzter alter Index war 120


def slot_index(today: date) -> int:
    """Fortlaufender Index für Di/Fr-Slots (Fr = +1, andere Tage zählen zum letzten Slot)."""
    weeks = (today - SLOT_REF_TUESDAY).days // 7
    return SLOT_INDEX_OFFSET + weeks * 2 + (1 if today.weekday() >= 4 else 0)


def write_caption_retry(*args, attempts: int = 4, **kw) -> str:
    for i in range(1, attempts + 1):
        try:
            return write_caption(*args, **kw)
        except ValueError as e:
            print(f"[{BRAND}] caption rejected ({i}/{attempts}): {e}")
            if i == attempts:
                raise

ICPS = {
    "rebelz-ai": [
        "Trockenbauer", "Bodenleger", "Elektriker", "Abdichter",
        "Dachdecker", "Maler", "Fliesenleger",
    ],
    "johnson-services": [
        "Betreuer",
        "Erbgemeinschaften",
        "Studenten die umziehen",
        "Junge Familien die umziehen",
        "Kinder die die Wohnung ihrer Eltern auflösen",
    ],
}
CONTENT_TYPES = ["educational", "social_proof", "pain_point", "branded", "engagement"]

# Johnson-Redaktionsplan (seit 2026-12-17, Clarence): EINE Zielgruppe pro Woche.
# Dienstag = services[0], Freitag = services[1]. Reihenfolge = Wochen-Rotation.
# Zielgruppen ändern/ergänzen: nur hier + Headlines in brand_overlay.JOHNSON_HEADLINES.
WEEKLY_THEMES = [
    {"audience": "Junge Familien", "services": ["Umzug", "Entrümpelung"]},
    {"audience": "Erbengemeinschaften", "services": ["Haushaltsauflösung", "Entrümpelung"]},
    {"audience": "Studenten und Azubis", "services": ["Umzug", "Entrümpelung"]},
    {"audience": "Senioren und Betreuer", "services": ["Umzug", "Haushaltsauflösung"]},
    {"audience": "Singles und Berufstätige", "services": ["Umzug", "Entrümpelung"]},
    {"audience": "Kinder, die die Wohnung ihrer Eltern auflösen", "services": ["Umzug der Eltern", "Haushaltsauflösung"]},
]


def plan_for(today: date) -> dict:
    """Thema dieses Slots: Zielgruppe der Woche + Leistung (Di/Fr)."""
    weeks = (today - SLOT_REF_TUESDAY).days // 7
    theme = WEEKLY_THEMES[weeks % len(WEEKLY_THEMES)]
    slot = 1 if today.weekday() >= 4 else 0
    service = theme["services"][slot]
    from brand_overlay import pick_headline
    from content_calendar import event_for, season_scene
    ev = event_for(today)
    plan = {
        "audience": (ev and ev.get("audience")) or theme["audience"],
        "service": service,
        "cycle": weeks // len(WEEKLY_THEMES),
        "event": ev["label"] if ev else None,
        "greeting": bool(ev and ev["greeting"]),
        "occasion_hint": ev["caption_hint"] if ev else None,
        "scene_hint": (ev["scene"] if ev and ev["scene"] else "") or season_scene(today),
        "headline": ev["headline"] if ev else pick_headline(theme["audience"], service, weeks // len(WEEKLY_THEMES)),
    }
    if plan["greeting"]:
        plan["prompt_audience"] = "alle Menschen in der Rhein-Neckar- und Rhein-Main-Region (Feiertagsgruß)"
    else:
        topic = ev["label"] if ev else service
        plan["prompt_audience"] = f"{plan['audience']} (Thema dieses Posts: {topic})"
    return plan


def get_page_token(page_id: str) -> str:
    """Return a page-scoped token. Falls back to TOKEN if the exchange is denied
    (e.g. TOKEN is already a page token, or lacks pages_manage_metadata)."""
    r = requests.get(
        f"{GRAPH}/{page_id}",
        params={"fields": "access_token", "access_token": TOKEN},
        timeout=30,
    )
    if r.status_code == 403 or r.status_code == 400:
        print(f"[{BRAND}] get_page_token: exchange returned {r.status_code} — using TOKEN directly as page token")
        return TOKEN
    r.raise_for_status()
    data = r.json()
    return data.get("access_token", TOKEN)


def last_post_ts() -> datetime | None:
    """Return the most recent post time across FB + IG, or None."""
    page_token = get_page_token(PAGE_ID)
    times: list[datetime] = []

    fb = requests.get(
        f"{GRAPH}/{PAGE_ID}/posts",
        params={"fields": "created_time", "limit": 1, "access_token": page_token},
        timeout=30,
    )
    if fb.ok and fb.json().get("data"):
        t = fb.json()["data"][0]["created_time"].replace("+0000", "+00:00")
        times.append(datetime.fromisoformat(t))

    ig = requests.get(
        f"{GRAPH}/{IG_ID}/media",
        params={"fields": "timestamp", "limit": 1, "access_token": TOKEN},
        timeout=30,
    )
    if ig.ok and ig.json().get("data"):
        t = ig.json()["data"][0]["timestamp"].replace("+0000", "+00:00")
        times.append(datetime.fromisoformat(t))

    return max(times) if times else None


def publish_fb(page_token: str, image_path: Path, caption: str) -> dict:
    with open(image_path, "rb") as f:
        r = requests.post(
            f"{GRAPH}/{PAGE_ID}/photos",
            files={"source": (image_path.name, f, "image/jpeg")},
            data={"message": caption, "access_token": page_token},
            timeout=120,
        )
    r.raise_for_status()
    return r.json()


def publish_ig(page_token: str, image_path: Path, caption: str) -> dict:
    # Upload unpublished to FB to obtain a public image URL for IG.
    with open(image_path, "rb") as f:
        r = requests.post(
            f"{GRAPH}/{PAGE_ID}/photos",
            files={"source": (image_path.name, f, "image/jpeg")},
            data={"published": "false", "access_token": page_token},
            timeout=120,
        )
    r.raise_for_status()
    photo_id = r.json()["id"]

    r = requests.get(
        f"{GRAPH}/{photo_id}",
        params={"fields": "images", "access_token": page_token},
        timeout=30,
    )
    r.raise_for_status()
    image_url = r.json()["images"][0]["source"]

    r = requests.post(
        f"{GRAPH}/{IG_ID}/media",
        data={"image_url": image_url, "caption": caption, "access_token": TOKEN},
        timeout=60,
    )
    r.raise_for_status()
    container_id = r.json()["id"]

    time.sleep(5)
    r = requests.post(
        f"{GRAPH}/{IG_ID}/media_publish",
        data={"creation_id": container_id, "access_token": TOKEN},
        timeout=60,
    )
    r.raise_for_status()
    return r.json()


NOT_A_POST_DAY = 10  # Exit-Code: heute kein Posttag (Wrapper aktualisiert dann keinen State)


def main() -> None:
    if DRY_RUN:
        return dry_run()
    if BRAND == "johnson-services":
        from content_calendar import is_post_day
        if not is_post_day(date.today()):
            print(f"[{BRAND}] {date.today()} ist kein Posttag (nur Di/Fr + Feiertage).")
            sys.exit(NOT_A_POST_DAY)
    last = last_post_ts()
    now = datetime.now(timezone.utc)
    if last is not None:
        age_h = (now - last).total_seconds() / 3600
        if age_h < MIN_HOURS_BETWEEN_POSTS:
            print(f"[{BRAND}] SKIP — last post {age_h:.1f}h ago (< {MIN_HOURS_BETWEEN_POSTS}h)")
            notify(
                f"⏭ Autopost {BRAND}: SKIP\nletzter Post war vor {age_h:.1f}h (Mindestabstand {MIN_HOURS_BETWEEN_POSTS}h). Nächster Versuch morgen 08:00 Berlin.",
                kind="skip",
            )
            return
        print(f"[{BRAND}] Last post {age_h:.1f}h ago — proceeding.")
    else:
        print(f"[{BRAND}] No prior posts found — proceeding.")

    post_index = slot_index(date.today())
    content_type = CONTENT_TYPES[(post_index - 1) % len(CONTENT_TYPES)]
    headline = None
    plan = {}
    if BRAND == "johnson-services":
        plan = plan_for(date.today())
        audience = plan["prompt_audience"]
        headline = plan["headline"]
    else:
        icps = ICPS[BRAND]
        audience = icps[(post_index - 1) % len(icps)]
    print(f"[{BRAND}] post_index={post_index} audience={audience!r} content={content_type!r} headline={headline!r}")

    with tempfile.TemporaryDirectory() as tmp:
        img = Path(tmp) / "post.jpg"
        print(f"[{BRAND}] Generating image via Gemini...")
        ok = generate_image(
            brand=BRAND,
            platform="ig",  # IG format (1080x1080 / 1080x1350) displays fine on FB too
            content_type=content_type,
            target_audience=audience,
            post_index=post_index,
            output_path=img,
            headline=headline,
            scene_hint=plan.get("scene_hint"),
        )
        if not ok or not img.exists() or img.stat().st_size == 0:
            raise RuntimeError("image generation failed (Gemini returned no usable image)")
        print(f"[{BRAND}] Image OK ({img.stat().st_size} bytes)")

        print(f"[{BRAND}] Generating captions...")
        occ = dict(occasion=plan.get("occasion_hint"), greeting=plan.get("greeting", False))
        fb_caption = write_caption_retry(BRAND, "fb", content_type, audience, post_index, **occ)
        ig_caption = write_caption_retry(BRAND, "ig", content_type, audience, post_index, **occ)
        print(f"[{BRAND}] Captions OK ({len(fb_caption)} fb, {len(ig_caption)} ig chars)")

        page_token = get_page_token(PAGE_ID)

        print(f"[{BRAND}] Publishing to Facebook...")
        fb_res = publish_fb(page_token, img, fb_caption)
        print(f"[{BRAND}] FB published: {fb_res}")

        print(f"[{BRAND}] Publishing to Instagram...")
        ig_res = publish_ig(page_token, img, ig_caption)
        print(f"[{BRAND}] IG published: {ig_res}")

    print(f"\n[{BRAND}] SUCCESS fb_post_id={fb_res.get('post_id')} ig_media_id={ig_res.get('id')}")
    notify(
        f"✅ Autopost {BRAND}: ERFOLG\n"
        f"FB + IG live. Zielgruppe: {audience}. Content: {content_type}.\n"
        f"FB: {fb_res.get('post_id')}\n"
        f"IG: {ig_res.get('id')}",
        kind="success",
    )


def dry_run() -> None:
    """Erzeugt Bild + Captions nach ./preview/, ohne zu posten oder zu benachrichtigen."""
    post_index = int(os.environ.get("DRY_RUN_INDEX") or slot_index(date.today()))
    day = date.fromisoformat(os.environ["DRY_RUN_DATE"]) if os.environ.get("DRY_RUN_DATE") else date.today()
    plan = plan_for(day)
    audience = plan["prompt_audience"]
    headline = plan["headline"]
    print(f"[DRY-RUN] {day} event={plan['event']!r} greeting={plan['greeting']} scene={plan['scene_hint']!r}")
    content_type = CONTENT_TYPES[(post_index - 1) % len(CONTENT_TYPES)]
    out = Path(__file__).resolve().parent / "preview"
    img = out / f"{BRAND}-{post_index}.jpg"
    print(f"[DRY-RUN] post_index={post_index} audience={audience!r} content={content_type!r}")
    print(f"[DRY-RUN] headline={headline!r}")
    if not generate_image(BRAND, "ig", content_type, audience, post_index, img, headline=headline,
                          scene_hint=plan["scene_hint"]):
        raise RuntimeError("image generation failed")
    cap = write_caption_retry(BRAND, "ig", content_type, audience, post_index,
                              occasion=plan["occasion_hint"], greeting=plan["greeting"])
    (out / f"{BRAND}-{post_index}.txt").write_text(cap)
    print(f"[DRY-RUN] image: {img}\n\n{cap}")


if __name__ == "__main__":
    if DRY_RUN:
        main()
        sys.exit(0)
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:
        import traceback
        tb = traceback.format_exc()
        print(tb)
        try:
            notify(
                f"❌ Autopost {BRAND}: FEHLER\n{type(e).__name__}: {e}\n\n{tb[-1200:]}",
                kind="failure",
            )
        except Exception:
            pass
        raise
