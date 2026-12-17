"""Brand overlay: setzt Headline + ECHTES Logo per Pillow auf ein textfreies KI-Foto.

Eingeführt 2026-12-17. Hintergrund: Wenn das Bildmodell Text und Logo selbst
malt, entstehen Tippfehler ("STSTUNDEN", "RAM FÜR ERINNERUNG"), doppelte Wörter
und jedes Mal ein anderes Fantasie-Logo. Deshalb gilt jetzt:

  * Das Bildmodell liefert NUR das Foto (ohne Text, ohne Logo).
  * Headline kommt aus einer geprüften, festen Liste (JOHNSON_HEADLINES).
  * Logo ist das echte Chrom-Logo aus dem Claude-Design-System
    (assets/logo-johnson-services-chrome.jpeg).
  * Farben/Schrift laut Design-Skill `johnson-services-design`:
    Onyx-Band #1A1A1A, Johnson-Blau #0066CC, Plus Jakarta Sans.

Neue Headlines: nur du/ihr, Satzschreibweise, keine erfundenen Zahlen,
keine Gedankenstriche, max. ~45 Zeichen. Rechtschreibung vor dem Commit prüfen.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ASSETS = Path(__file__).resolve().parent / "assets"
FONT_PATH = ASSETS / "fonts" / "PlusJakartaSans-Variable.ttf"
LOGO_PATH = ASSETS / "logo-johnson-services-chrome.jpeg"

CANVAS = (1080, 1350)          # Instagram 4:5
BAND_H = 300                   # Onyx-Band unten
PAD = 52

ONYX = (26, 26, 26)            # --js-onyx #1A1A1A
JS_BLUE = (0, 102, 204)        # --js-blue #0066CC
WHITE = (255, 255, 255)
SILVER = (168, 168, 168)       # --js-silver-500 #A8A8A8

EYEBROW = "Entrümpelung · Umzug · Rhein-Neckar"
FOOTER = "johnson-services.de"

# Geprüfte Headlines je Wochen-Zielgruppe (Schlüssel = autopost.WEEKLY_THEMES)
# und Leistung. Nichts erfinden: keine Kundenzahlen, Prozente, Reaktionszeiten,
# Testimonials. Pro Durchlauf der Themen-Rotation kommt die nächste Headline.
JOHNSON_HEADLINES = {
    "Junge Familien": {
        "Umzug": ["Neue Wohnung, neuer Anfang.", "Wir tragen. Ihr plant euer neues Kapitel.", "Sorgfältig verpackt. Sicher angekommen."],
        "Entrümpelung": ["Erst ausmisten, dann umziehen.", "Mehr Platz für das, was zählt.", "Keller voll? Wir schaffen Platz."],
    },
    "Erbengemeinschaften": {
        "Haushaltsauflösung": ["Erinnerungen bewahren, Platz schaffen.", "Haushaltsauflösung mit Respekt.", "Wir räumen. Ihr atmet durch."],
        "Entrümpelung": ["Besenrein übergeben.", "Ein Ansprechpartner für alle Erben.", "Kostenlose Besichtigung vor Ort."],
    },
    "Studenten und Azubis": {
        "Umzug": ["Studium vorbei? Umzug erledigt.", "Neue Stadt, neuer Anfang.", "Umzug ohne Kartonchaos."],
        "Entrümpelung": ["WG-Zimmer leer, Kopf frei.", "Weniger schleppen, mehr ankommen.", "Was nicht mit muss, nehmen wir mit."],
    },
    "Singles und Berufstätige": {
        "Umzug": ["Dein Umzug, während du arbeitest.", "Du packst aus. Wir haben eingepackt.", "Feierabend statt Kartonschleppen."],
        "Entrümpelung": ["Weniger Ballast, mehr Platz.", "Ordnung zurück, Ruhe zurück.", "Vom vollen Keller zum leeren Raum."],
    },
    "Senioren und Betreuer": {
        "Umzug": ["Der Umzug ins neue Zuhause, in Ruhe.", "Sorgfältig verpackt. Sicher angekommen.", "Wir kümmern uns um den schweren Teil."],
        "Haushaltsauflösung": ["Für Betreuer, die Entlastung brauchen.", "Leise, ordentlich, mit Respekt.", "Besenrein übergeben."],
    },
    "Kinder, die die Wohnung ihrer Eltern auflösen": {
        "Haushaltsauflösung": ["Die Wohnung deiner Eltern. Mit Respekt geräumt.", "Eine Wohnung auflösen, ohne allein zu sein.", "Erinnerungen bewahren, Platz schaffen."],
        "Entrümpelung": ["Aufräumen fällt schwer. Wir machen es leichter.", "Wir kümmern uns um den schweren Teil.", "Kostenlose Besichtigung vor Ort."],
        "Umzug der Eltern": ["Deine Eltern ziehen um? Wir helfen.", "Kleiner wohnen, gut ankommen.", "Der Umzug deiner Eltern, in Ruhe geplant."],
    },
}
_GENERAL = ["Weniger Ballast, mehr Platz.", "Vom vollen Keller zum leeren Raum.", "Ordnung zurück, Ruhe zurück."]


def pick_headline(audience: str, service: str, cycle: int) -> str:
    pool = JOHNSON_HEADLINES.get(audience, {}).get(service, _GENERAL)
    return pool[cycle % len(pool)]


def _font(size: int, weight: str = "ExtraBold") -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT_PATH), size)
    f.set_variation_by_name(weight)
    return f


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _fit_headline(draw, text: str, max_w: int, max_h: int):
    for size in range(58, 33, -2):
        font = _font(size)
        lines = _wrap(draw, text, font, max_w)
        line_h = int(size * 1.15)
        if len(lines) <= 2 and line_h * len(lines) <= max_h and all(
            draw.textlength(l, font=font) <= max_w for l in lines
        ):
            return font, lines, line_h
    font = _font(34)
    return font, _wrap(draw, text, font, max_w)[:2], int(34 * 1.15)


def _round_logo(diameter: int) -> Image.Image:
    logo = Image.open(LOGO_PATH).convert("RGB")
    logo = ImageOps.fit(logo, (diameter, diameter), Image.LANCZOS)
    big = diameter * 4
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    mask = mask.resize((diameter, diameter), Image.LANCZOS)
    out = Image.new("RGBA", (diameter, diameter), (0, 0, 0, 0))
    out.paste(logo, (0, 0), mask)
    return out


def apply_johnson_overlay(src: Path, dst: Path, headline: str) -> None:
    """Foto auf 1080x1350 zuschneiden, Onyx-Band mit Headline + echtem Logo setzen."""
    photo = Image.open(src).convert("RGB")
    canvas = ImageOps.fit(photo, CANVAS, Image.LANCZOS, centering=(0.5, 0.4))
    draw = ImageDraw.Draw(canvas)

    W, H = CANVAS
    top = H - BAND_H
    draw.rectangle((0, top, W, H), fill=ONYX)
    draw.rectangle((0, top, W, top + 8), fill=JS_BLUE)

    logo_d = 196
    logo = _round_logo(logo_d)
    lx = W - PAD - logo_d
    ly = top + 8 + (BAND_H - 8 - logo_d) // 2
    canvas.paste(logo, (lx, ly), logo)

    text_x = PAD
    text_max_w = lx - PAD - 36

    draw.text((text_x, top + 34), EYEBROW, font=_font(24, "Bold"), fill=SILVER)

    font, lines, line_h = _fit_headline(draw, headline, text_max_w, 140)
    y = top + 76
    if len(lines) == 1:
        y += line_h // 2
    for line in lines:
        draw.text((text_x, y), line, font=font, fill=WHITE)
        y += line_h

    draw.text((text_x, H - 58), FOOTER, font=_font(24, "SemiBold"), fill=SILVER)

    dst.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst, "JPEG", quality=92, optimize=True)
