"""Creative generator — Gemini image generation with brand-specific prompts.

Rewritten 2026-04-11 after Clarence's feedback that Johnson images were
visually identical (same female caregiver + elderly woman in living room,
repeating). See CLAUDE.md in this directory for the full creative rules.

Core principle: every post in a batch MUST use a DIFFERENT visual scene
category (A–J) AND a different visual style. We enforce this by rotating
categories by post index, not by random.choice() — randomness allowed the
model to converge on the same scene type.
"""

import json
import os
import random
import time
from pathlib import Path
from google import genai
from google.genai import types
from config import BRANDS, GEMINI_API_KEY, BATCHES_DIR

# Bildmodell: Nano Banana 2 (GA). Per Env überschreibbar, z. B.
# GEMINI_IMAGE_MODEL=gemini-3-pro-image (Nano Banana Pro).
IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")
# Vision-Prüfer: erkennt Text/Logos im Foto, bevor gepostet wird.
CHECK_MODEL = os.getenv("GEMINI_CHECK_MODEL", "gemini-2.5-flash")
MAX_IMAGE_ATTEMPTS = 3


def _get_client():
    return genai.Client(api_key=GEMINI_API_KEY)


# ─────────────────────────────────────────────────────────────────────────
# 10 VISUAL SCENE CATEGORIES (see CLAUDE.md — rotate through these per batch)
# ─────────────────────────────────────────────────────────────────────────
# Each category has Johnson-specific and Rebelz-specific scene prompts.
# The generator picks category by (post_index % 10), so a batch of 10 posts
# gets exactly one of each. Within a category, we pick a variant that
# matches the ICP.

SCENE_CATEGORIES = [
    "A_hero_team_action",
    "B_process_bts",
    "C_transformation",
    "D_human_moment",
    "E_abstract_flatlay",
    "F_data_stats_card",
    "G_text_first_poster",
    "H_environment_regional",
    "I_documentary_flash",
    "J_aerial_topdown",
]

# Human-readable labels passed to Gemini in the prompt. The internal ID
# (e.g. "F_data_stats_card") must NEVER appear in the prompt directly
# because Gemini will sometimes render it as visible text on the image.
CATEGORY_LABELS = {
    "A_hero_team_action":    "Hero-/Team-Aktionsshot",
    "B_process_bts":         "Prozess-/Behind-the-Scenes-Detail",
    "C_transformation":      "Vorher-/Nachher-Transformation",
    "D_human_moment":        "Authentischer menschlicher Moment",
    "E_abstract_flatlay":    "Abstraktes Flatlay / symbolische Komposition",
    "F_data_stats_card":     "Daten-/Statistik-Karte mit großer Zahl",
    "G_text_first_poster":   "Typografie-Poster mit Headline als Hero",
    "H_environment_regional":"Umgebungs-/Stadtansicht mit regionalem Bezug",
    "I_documentary_flash":   "Dokumentarischer Direkt-Blitz-Stil",
    "J_aerial_topdown":      "Drohnen-/Top-Down-Perspektive",
}

# ─────────────────────────────────────────────────────────────────────────
# JOHNSON SERVICES — scenes per category (do NOT reuse the old living-room
# caregiver scene — that's the visual fatigue we're fixing)
# ─────────────────────────────────────────────────────────────────────────

# 2026-12-17: Johnson-Szenen sind REINE FOTOS. Kein Text, keine Logos, keine
# Beschriftung im Bild. Headline + echtes Logo setzt brand_overlay.py danach.
# Team: divers (überwiegend afrikanisch- und arabischstämmig), schlichte
# dunkelblaue Arbeitskleidung OHNE Aufdruck. Fahrzeug: weißer Mercedes-Benz
# Sprinter 310 ohne Beschriftung, bzw. Umzugs-Lkw mit Hebebühne.
JOHNSON_SCENES = {
    "A_hero_team_action": [
        "Weißer Mercedes-Benz Sprinter 310 Kastenwagen ohne jede Beschriftung steht vor dem Mannheimer Wasserturm zur goldenen Stunde, ein dunkelhäutiger Mitarbeiter in schlichter dunkelblauer Arbeitsjacke öffnet die Hecktür",
        "Dreiköpfiges Umzugsteam (ein Mann afrikanischer Herkunft, zwei Männer arabischer Herkunft) in schlichter dunkelblauer Arbeitskleidung trägt gemeinsam ein schweres Sofa aus einem Heidelberger Altbau, korrekte Griffe, realistische Körperhaltung",
        "Umzugs-Lkw mit ausgefahrener Hebebühne vor einem Mehrfamilienhaus in Ludwigshafen, zwei Mitarbeiter schieben einen in Decken gewickelten Schrank auf die Plattform",
    ],
    "B_process_bts": [
        "Makroaufnahme zweier dunkelhäutiger Hände, die ein Porzellan-Erinnerungsstück in Packpapier wickeln, warmes Fensterlicht, sehr geringe Schärfentiefe",
        "Ein Teammitglied reicht im Treppenhaus eines Jugendstilhauses einem Kollegen einen schlichten braunen Karton, leichte Bewegungsunschärfe, authentisch",
        "Draufsicht auf einen Küchentisch mit Umzugsmaterial: Luftpolsterfolie, Packpapier, Klebebandabroller, schlichte braune Kartons, exakt ausgerichtet",
    ],
    "C_transformation": [
        "Dachgeschoss komplett leer und frisch gefegt, Sonnenlicht strömt durch die Dachfenster auf die Holzdielen, ruhige cinematische Stimmung",
        "Leere, saubere Garage mit offenem Tor, Morgenlicht, nur ein Besen lehnt an der Wand",
        "Leerer, gefegter Raum mit einem einzigen schlichten Karton in der Mitte, weiches Nachmittagslicht durch hohe Altbaufenster",
    ],
    "D_human_moment": [
        "Ältere Frau Anfang 70 übergibt einem freundlichen Mitarbeiter arabischer Herkunft in dunkelblauer Arbeitsjacke einen Schlüsselbund an der Wohnungstür, Fokus auf die Hände, weicher Hintergrund",
        "Junger Student Mitte 20 lacht, während er mit einem Mitarbeiter afrikanischer Herkunft den letzten Karton in einen weißen Sprinter in einer Heidelberger Altstadtgasse lädt, sonniger Vormittag",
        "Erwachsene Geschwister sitzen ruhig am Küchentisch in der Wohnung ihrer Eltern und sehen gemeinsam ein altes Fotoalbum durch, im Hintergrund ein paar gepackte Kartons, natürliches Licht",
    ],
    "E_abstract_flatlay": [
        "Flat Lay von oben auf hellem Holz: ein Schlüsselbund, eine Tasse Kaffee, ein Bleistift und eine Rolle Klebeband, geometrisch angeordnet, viel Weißraum",
        "Flat Lay von oben: ein Zollstock und ein Schlüsselbund auf leeren Holzdielen, minimalistisch, Morgenlicht",
        "Offene Wohnungstür, durch die helles Licht in einen leeren Flur fällt, auf der Schwelle ein einzelner schlichter Karton",
    ],
    "F_data_stats_card": [
        "Ordentlich gestapelte schlichte braune Umzugskartons in einem hellen, leeren Wohnzimmer mit Parkett, warmes Licht",
        "Detailaufnahme: Hände in Arbeitshandschuhen schließen einen Karton mit Klebeband, Werkbank-Atmosphäre",
        "Gepackter Laderaum eines weißen Transporters von hinten, Kartons und in Decken gewickelte Möbel sauber gesichert",
    ],
    "G_text_first_poster": [
        "Leerer heller Altbauflur mit Fischgrätparkett, lange Perspektive, ruhige minimalistische Stimmung",
        "Ein einzelner alter Holzstuhl in einem leer geräumten, weiß gestrichenen Raum, Fensterlicht, viel Ruhe",
        "Helles, aufgeräumtes Kellerabteil mit leeren Regalen, sauber gefegter Boden",
    ],
    "H_environment_regional": [
        "Frankfurter Skyline in der Dämmerung, im Vordergrund ein weißer Sprinter ohne Beschriftung am Mainufer",
        "Heidelberger Altstadtgasse am frühen Morgen, zwei Mitarbeiter in dunkelblauer Arbeitskleidung tragen Kartons zu einem Haus",
        "Mannheimer Wasserturm zur blauen Stunde, im Vordergrund unscharf ein weißer Transporter mit offener Seitentür",
    ],
    "I_documentary_flash": [
        "Direkter Blitz, nächtliche Straßenszene in Mannheim, ein Team lädt den letzten Karton in einen weißen Sprinter, dokumentarische Ästhetik",
        "Blitzaufnahme in einer halb geräumten Wohnung, zwei Mitarbeiter tragen eine Kommode, harte Schatten, roh und echt",
        "Kandider Moment: zwei Mitarbeiter in dunkelblauer Arbeitskleidung machen auf der Laderampe eine kurze Pause mit Wasserflaschen",
    ],
    "J_aerial_topdown": [
        "Drohnenperspektive direkt von oben auf einen weißen Transporter mit offenen Türen, Kartons darin ordentlich gestapelt, Kopfsteinpflaster",
        "Vogelperspektive auf einen leeren Dielenboden mit Zollstock und Schlüsselbund, grafisch und minimal",
        "Draufsicht auf einen ordentlichen Stapel schlichter Umzugskartons auf dem Gehweg vor einem Altbau, Sonnenlicht",
    ],
}

# ─────────────────────────────────────────────────────────────────────────
# REBELZ AI — scenes per category
# ─────────────────────────────────────────────────────────────────────────

REBELZ_SCENES = {
    "A_hero_team_action": [
        "Trockenbauer auf einer Baustelle in Arbeitskleidung, konzentriert, mit einem Tablet in der Hand, im Hintergrund unscharfe Trockenbauwände, Heldenporträt",
        "Elektriker mit Tablet vor einem modernen Sicherungskasten, LEDs glimmen blau, futuristische Atmosphäre",
        "Dachdecker auf einem steilen Dach mit Stadtpanorama, heroische Pose gegen dramatischen Abendhimmel",
    ],
    "B_process_bts": [
        "Makroaufnahme einer präzise gezogenen Fliesenfuge, Wassertropfen perlen ab, hochauflösendes Detail",
        "Nahaufnahme einer Hand, die mit Bleistift und Maßband präzise Maße auf einem Bauplan notiert, warmes Seitenlicht",
        "Farbroller wird über eine halb gestrichene Wand gezogen, cremige Textur, sinnliches Detail",
    ],
    "C_transformation": [
        "Vorher/Nachher einer Wohnzimmerwand: links staubig und unverputzt, rechts frisch gestrichen und elegant",
        "Split-Screen: links ein chaotischer Stapel Papierzettel und Notizen, rechts ein sauberes iPad-Dashboard mit denselben Daten digital erfasst",
        "Vorher/Nachher eines Badezimmers: links alte Fliesen, rechts perfekt verlegtes Mosaik, gleicher Winkel",
    ],
    "D_human_moment": [
        "Ehrliches Porträt eines Dachdeckers mittleren Alters mit Stolz und Erschöpfung im Gesicht nach Feierabend, dokumentarisch",
        "Zwei Handwerker lachen ehrlich auf einer Kaffeepause auf einer Baustelle, echt und warm",
        "Handwerker zeigt seinem Sohn oder Lehrling etwas auf einem Bauplan, lehrende Geste, fokussiert",
    ],
    "E_abstract_flatlay": [
        "Flat Lay von oben: Maßband, Wasserwaage, Bleistift, Notizblock, Kaffee, perfekt geometrisch auf einer Holzfläche",
        "Grafische Komposition: verschiedene Werkzeuge aus der Vogelperspektive, fast wie ein Stillleben, magazinreif",
        "Symbolisches Bild: ein Schlüssel, ein Bauplan und ein Kaffeebecher arrangiert auf einem Tisch, warmer Morgen",
    ],
    # KEINE erfundenen Zeit-/Prozent-Ersparnisse oder Testimonials (siehe CLAUDE.md Iron Rule 0).
    "F_data_stats_card": [
        "Poster-Stil: fetter weißer Text 'SCHLUSS MIT ZETTELWIRTSCHAFT' in Playfair Display auf schwarzem Grund, darunter dezent 'Baustellendoku digital — Rebelz AI'",
        "Typo-Karte: 'WENIGER BÜROARBEIT, MEHR BAUSTELLE' in gewaltiger weißer Schrift auf schwarzem Grund, minimalistisch, kein Prozentwert",
        "Leistungs-Karte im Bauhaus-Layout: drei schlichte Stichworte 'Dokumentieren · Erfassen · Abrechnen' untereinander, weiß auf schwarz, dezentes Rebelz-AI-Logo, KEINE erfundenen Zitate oder Namen",
    ],
    "G_text_first_poster": [
        "Fetter Poster-Stil: 'STUNDENZETTEL? GELÖST.' in riesiger Playfair Display auf tiefschwarzem Grund, weiß",
        "Minimal-Poster: 'KEIN NACHTRAG MEHR VERGESSEN.' in weißer Schrift auf schwarzem Grund, sonst nichts",
        "Frage-Poster: 'WARUM MACHEN SIE IHRE BÜROARBEIT NOCH IMMER HANDSCHRIFTLICH?' bold schwarz auf weiß",
    ],
    "H_environment_regional": [
        "Baustelle in Mannheim bei Dämmerung, im Vordergrund ein Handwerker mit Tablet, im Hintergrund Kräne gegen den Himmel",
        "Frankfurter Bankenviertel-Skyline mit einem Gerüstarbeiter in Hochposition im Vordergrund",
        "Typische deutsche Kleinstadt-Baustelle an einem Altbau, authentisch und regional verankert",
    ],
    "I_documentary_flash": [
        "Direkter Blitz, nächtliche Baustelle, ein Handwerker räumt seine Werkzeuge zusammen, gritty",
        "Flash-Aufnahme im Inneren einer Rohbauwohnung, Team in Aktion, harte Schatten, ungeschönt",
        "Kandid-Stil mit Blitz: ein Elektriker prüft eine Verdrahtung, ehrlich und fokussiert",
    ],
    "J_aerial_topdown": [
        "Drohnenperspektive direkt von oben auf ein Dach, auf dem Dachdecker arbeiten, grafisch klare Komposition",
        "Top-down auf einen Werkzeugkasten, der perfekt organisiert ist, fast wie eine Installation",
        "Bird's-eye auf einen Baustellen-Parkplatz mit Handwerker-Fahrzeugen in Reihe, regional und authentisch",
    ],
}

# ─────────────────────────────────────────────────────────────────────────
# VISUAL TREATMENTS — one per scene (rotated independently)
# ─────────────────────────────────────────────────────────────────────────

TREATMENTS = [
    "goldene Stunde, warmes seitliches Licht",
    "helles Tageslicht, klare Schatten",
    "Studio-Weiß, gleichmäßig ausgeleuchtet",
    "moody dunkel mit einem einzelnen Lichtakzent",
    "leuchtende Farbblöcke im Bauhaus-Stil",
    "monochrom, körniger Film-Look",
    "direkter harter Kamerablitz, dokumentarisch",
    "blaue Stunde / Dämmerung, cinematisch",
]

REGIONAL_CITIES_JOHNSON = [
    "Mannheim", "Heidelberg", "Ludwigshafen", "Weinheim", "Speyer",
    "Frankfurt", "Darmstadt", "Wiesbaden", "Offenbach", "Mainz",
]

# Hard negative constraints — Gemini must NOT produce these
NEGATIVE_CONSTRAINTS_JOHNSON = """
VERMEIDE UNBEDINGT (diese Kompositionen haben zu Creative-Fatigue geführt):
- KEINE junge Pflegerin in blauem Poloshirt mit weißhaariger älterer Frau
- KEINE Szene in einem Wohnzimmer mit Bücherregal und beschrifteten Kartons "FOTOS/BÜCHER/WOHNZIMMER"
- KEIN Stock-Foto-Look von zwei Frauen sortieren Erinnerungsstücke
- KEINE generische Shutterstock-Ästhetik
- KEIN englischer Text im Bild
"""

NEGATIVE_CONSTRAINTS_REBELZ = """
VERMEIDE UNBEDINGT:
- KEIN generischer Bauarbeiter mit Bohrmaschine im Stock-Foto-Stil
- KEIN englischer Text im Bild
- KEIN übertrieben gestellter Werbefoto-Look
"""


def _pick_category(post_index: int) -> str:
    """Scene category is DETERMINED by post index — not random.

    This guarantees that a 10-post batch uses all 10 categories exactly once
    and a 5-post batch uses 5 distinct categories.
    """
    return SCENE_CATEGORIES[(post_index - 1) % len(SCENE_CATEGORIES)]


def _pick_scene(brand: str, category: str, target_audience: str) -> str:
    pool = JOHNSON_SCENES if brand == "johnson-services" else REBELZ_SCENES
    # target_audience could be used to further narrow down in the future
    variants = pool.get(category, [])
    if not variants:
        variants = list(pool.values())[0]
    return random.choice(variants)


def build_image_prompt(
    brand: str,
    platform: str,
    content_type: str,
    target_audience: str,
    post_index: int,
) -> str:
    """Build a Gemini image generation prompt for a specific post.

    post_index (1-based) drives visual category rotation so no two posts
    in a batch end up with the same scene type.
    """
    brand_config = BRANDS[brand]
    fmt = brand_config["formats"]["instagram" if platform == "ig" else "facebook"]

    category = _pick_category(post_index)
    category_label = CATEGORY_LABELS[category]
    scene = _pick_scene(brand, category, target_audience)
    treatment = TREATMENTS[(post_index - 1) % len(TREATMENTS)]

    if brand == "rebelz-ai":
        brand_block = f"""Szene: {scene}
Visuelle Behandlung: {treatment}
Farben: Schwarz (#000000) und Weiß (#FFFFFF). Alles andere ist Akzent.
Branding: Kleines stilisiertes 'R' Logo dezent in einer Ecke.
Text im Bild: Kurze deutsche Headline (max 5 Wörter), bold Playfair Display, groß und selbstbewusst.
Stimme: Formelle Ihr-Form. Direkt, schmerzpunktbezogen.

{NEGATIVE_CONSTRAINTS_REBELZ}
"""
    else:  # johnson-services: reines Foto, Text + Logo kommen per Overlay
        city_hint = random.choice(REGIONAL_CITIES_JOHNSON)
        return f"""Erstelle ein fotorealistisches, hochwertiges Foto für Instagram (Hochformat 4:5).

Szene: {scene}
Visuelle Behandlung: {treatment}
Zielgruppe (nur für Stimmung, NICHT ins Bild schreiben): {target_audience}
Regionaler Bezug, falls ein Ort erkennbar ist: {city_hint} / Rhein-Neckar oder Rhein-Main.
Farbstimmung: natürlich, warm-neutral, dezente Blautöne erlaubt. Kein Filter, kein Grain.

ABSOLUT VERBOTEN im Bild:
- Text, Buchstaben, Wörter, Zahlen, Schilder, Beschriftungen jeder Art
- Logos, Markennamen, Aufdrucke auf Kleidung, Kartons oder Fahrzeugen
- Kennzeichen mit lesbarem Text
Kleidung, Kartons und Fahrzeuge sind komplett SCHLICHT und unbedruckt.

Komposition: Hauptmotiv im oberen und mittleren Bildbereich. Das untere Viertel
ist ruhiger Hintergrund (Boden, Wand, Straße), dort wird später ein Band gesetzt.
Realistische Physik: korrekte Griffe, natürliche Körperhaltungen, keine
verschmolzenen Körper, keine doppelten Gliedmaßen.

{NEGATIVE_CONSTRAINTS_JOHNSON}
Authentisch, dokumentarisch, nicht Stock-Foto-mäßig."""

    return f"""Erstelle ein einzigartiges, hochwertiges Social-Media-Bild.

Zielformat: {fmt['width']}x{fmt['height']} Pixel ({fmt['style']}).
Visueller Bildtyp: {category_label}
Inhaltstyp: {content_type}
Zielgruppe: {target_audience}

{brand_block}

WICHTIG:
- Das Bild MUSS sich visuell deutlich von den bisherigen Posts unterscheiden.
- Der Bildtyp oben ist Leitfaden — NICHT als Text im Bild darstellen.
- Keine internen Codes, Kategorie-IDs oder Beschriftungen im Bild sichtbar machen.
- Jegliche sichtbaren Textelemente MÜSSEN auf Deutsch sein und aussagekräftig zur Szene passen.
- Authentisch, nicht Stock-Foto-mäßig."""


def _image_has_text_or_logo(client, image_bytes: bytes, mime: str) -> bool:
    """Vision-Check: True, wenn das Foto sichtbaren Text, Zahlen oder Logos enthält."""
    try:
        resp = client.models.generate_content(
            model=CHECK_MODEL,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime),
                "Enthält dieses Bild irgendwo lesbaren Text, Buchstaben, Zahlen, "
                "Schilder, Aufdrucke oder Logos (auch auf Kleidung, Kartons, "
                "Fahrzeugen)? Antworte nur mit JSON: {\"has_text\": true|false}",
            ],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        return bool(json.loads(resp.text).get("has_text"))
    except Exception as e:  # Prüfer-Ausfall blockiert den Post nicht
        print(f"WARNING: text check failed ({e}); accepting image")
        return False


def _generate_raw(client, prompt: str, aspect_ratio: str | None):
    cfg = {"response_modalities": ["IMAGE"]}
    if aspect_ratio:
        cfg["image_config"] = types.ImageConfig(aspect_ratio=aspect_ratio)
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=IMAGE_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(**cfg),
            )
            break
        except Exception as e:
            if ("429" in str(e) or "RESOURCE_EXHAUSTED" in str(e)) and attempt < 2:
                print("Rate limited, waiting 30s...")
                time.sleep(30)
                continue
            raise
    for cand in response.candidates or []:
        for part in cand.content.parts:
            if part.inline_data and part.inline_data.mime_type.startswith("image/"):
                return part.inline_data.data, part.inline_data.mime_type
    return None, None


def generate_image(
    brand: str,
    platform: str,
    content_type: str,
    target_audience: str,
    post_index: int,
    output_path: Path,
    headline: str | None = None,
    scene_hint: str | None = None,
) -> bool:
    """Generate a single image and save to output_path.

    Johnson: textfreies Foto (Nano Banana 2) -> Vision-Check auf Text/Logos
    (max. MAX_IMAGE_ATTEMPTS Versuche) -> Overlay mit geprüfter Headline und
    echtem Logo (brand_overlay.py).
    """
    client = _get_client()
    try:
        if brand != "johnson-services":
            prompt = build_image_prompt(brand, platform, content_type, target_audience, post_index)
            data, _ = _generate_raw(client, prompt, None)
            if not data:
                print(f"WARNING: No image in response for {output_path.name}")
                return False
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(data)
            return True

        from brand_overlay import apply_johnson_overlay
        if not headline:
            raise ValueError("Johnson image needs a headline (brand_overlay.pick_headline)")

        for attempt in range(1, MAX_IMAGE_ATTEMPTS + 1):
            prompt = build_image_prompt(brand, platform, content_type, target_audience, post_index)
            if scene_hint:
                prompt += (f"\n\nSAISONALE BILDSTIMMUNG (hat Vorrang vor der Szene oben, "
                           f"wenn sie sich widersprechen): {scene_hint}. Weiterhin KEIN Text im Bild.")
            data, mime = _generate_raw(client, prompt, "4:5")
            if not data:
                print(f"[image] attempt {attempt}: no image returned")
                continue
            if _image_has_text_or_logo(client, data, mime):
                print(f"[image] attempt {attempt}: text/logo detected, regenerating")
                continue
            raw = output_path.with_suffix(".raw")
            raw.parent.mkdir(parents=True, exist_ok=True)
            raw.write_bytes(data)
            apply_johnson_overlay(raw, output_path, headline)
            raw.unlink(missing_ok=True)
            print(f"[image] OK on attempt {attempt} ({IMAGE_MODEL}), headline={headline!r}")
            return True
        print(f"ERROR: no clean image after {MAX_IMAGE_ATTEMPTS} attempts")
        return False

    except Exception as e:
        print(f"ERROR generating {output_path.name}: {e}")
        return False


def generate_images_for_batch(batch: dict, batch_dir: Path) -> dict:
    """Generate all images for a batch. Respects MAX 10 images per day."""
    generated = 0

    for account_key, posts in batch.items():
        account_dir = batch_dir / account_key
        account_dir.mkdir(parents=True, exist_ok=True)

        for post in posts:
            if post["media_type"] != "image":
                continue
            if post["file_path"] is not None:
                continue

            output_path = account_dir / f"post-{post['index']:02d}.png"

            if generated >= 10:
                print(f"HIT 10 IMAGE LIMIT. Remaining images need another session.")
                return batch

            success = generate_image(
                brand=post["brand"],
                platform=post["platform"],
                content_type=post["content_type"],
                target_audience=post["target_audience"],
                post_index=post["index"],
                output_path=output_path,
            )

            if success:
                post["file_path"] = str(output_path.relative_to(batch_dir))
                generated += 1
                print(f"[{generated}/10] Generated {output_path.name} for {account_key}")
                time.sleep(2)  # Rate limit

    print(f"Generated {generated} images total.")
    return batch
