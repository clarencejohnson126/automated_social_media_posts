"""Caption writer — generates German social media captions using Gemini.

Rewritten 2026-04-11 after Clarence's feedback:
- Johnson captions MUST mention Rhein-Neckar and/or Rhein-Main service area
- Johnson captions must only name cities from the whitelist (no Köln, Berlin,
  Hamburg, München etc. — previous generator invented "Familie Schmidt aus
  Köln" which caused inquiries from out-of-area leads)
- Every post in a batch must use a different hook formula (rotated by index)

See CLAUDE.md in this directory for the full rules.
"""

import os
import re
import time
from google import genai
from config import BRANDS, GEMINI_API_KEY


# Patterns that almost always signal a FABRICATED reference/stat. These are
# misleading advertising (UWG) and a tax-audit liability — so we hard-block
# them and force a regeneration. Operational numbers ("in 2 Tagen", "2 Teams")
# are deliberately NOT matched.
_FABRICATION_PATTERNS = [
    # "über 80 Familien", "mehr als 147 Kunden", "rund 200 Aufträge", "100 Haushalte"
    re.compile(
        r"\b(?:über|mehr als|rund|ca\.?|fast|knapp|bereits|schon)?\s*\d+\s*"
        r"(?:zufriedene\s+)?"
        r"(?:kunden|familien|haushalte|aufträge|auftraege|projekte|wohnungen|"
        r"umzüge|umzuege|entrümpelungen|entruempelungen|kundinnen|mandanten)\b",
        re.IGNORECASE,
    ),
    # Percentage / statistic claims: "87 %", "8 von 10", "9 von zehn"
    re.compile(r"\b\d+\s?(?:%|prozent\b)", re.IGNORECASE),
    re.compile(r"\b\d+\s+von\s+\d+\b", re.IGNORECASE),
    # Fabricated tenure: "seit 15 Jahren", "20 Jahre Erfahrung" (a real founding
    # year like "seit 2011" has 4 digits and is allowed).
    re.compile(r"\bseit\s+\d{1,3}\s+jahren?\b", re.IGNORECASE),
    re.compile(r"\b\d{1,3}\s+jahre?n?\s+erfahrung\b", re.IGNORECASE),
    # Erfundene Einzelfälle: "Familie Müller", "Herr K.", "Frau Schmidt"
    re.compile(r"\bFamilie\s+[A-ZÄÖÜ][a-zäöüß]+"),
    re.compile(r"\b(?:Herr|Frau)\s+[A-ZÄÖÜ][a-zäöüß]*\.?"),
    # Erfundene Zeitversprechen: "an nur einem Tag", "in 48 Stunden", "innerhalb von 2 Tagen"
    re.compile(r"\b(?:an|in|innerhalb von)\s+(?:nur\s+)?(?:einem|zwei|drei|\d+)\s+(?:Tag|Tagen|Stunden)\b", re.IGNORECASE),
    # Künstliche Verknappung: "Nur noch 7 freie Termine"
    re.compile(r"\bnur noch\s+\d+", re.IGNORECASE),
]

# Johnson spricht laut Design-System NUR du/ihr. Großgeschriebenes "Ihr" am
# Satzanfang ist mehrdeutig und wird daher nicht geprüft; Sie/Ihnen/Ihre schon.
_SIE_FORM = re.compile(r"\b(?:Sie|Ihnen|Ihrem|Ihren|Ihrer|Ihres)\b")


def _check_du_form(caption: str) -> None:
    m = _SIE_FORM.search(caption)
    if m:
        raise ValueError(f"Johnson caption uses Sie-Form ({m.group(0)!r}): {caption[:200]}")


def _allowed_offer_figures() -> list[re.Pattern]:
    """Echte, von Clarence freigegebene Angebotszahlen (content_calendar.JANUARY_OFFER)."""
    try:
        from content_calendar import BLACK_FRIDAY_OFFER, JANUARY_OFFER
    except Exception:
        return []
    offers = " ".join(o for o in (JANUARY_OFFER, BLACK_FRIDAY_OFFER) if o)
    return [re.compile(rf"\b{re.escape(n)}\s?(?:%|prozent\b)", re.I)
            for n in set(re.findall(r"(\d+)\s?%", offers))]


def _check_no_fabrication(caption: str) -> None:
    """Raise ValueError if the caption contains an invented reference/stat.
    Ausnahme: die echte, freigegebene Angebotszahl (z. B. 15 % Neujahrsrabatt)."""
    for allowed in _allowed_offer_figures():
        caption = allowed.sub("[ANGEBOT]", caption)
    for pattern in _FABRICATION_PATTERNS:
        match = pattern.search(caption)
        if match:
            raise ValueError(
                f"Caption contains a likely FABRICATED reference/stat "
                f"({match.group(0)!r}) — invented customer counts, tenure or "
                f"statistics are forbidden: {caption[:200]}"
            )


CAPTION_MODEL = os.getenv("GEMINI_CAPTION_MODEL", "gemini-3.5-flash")


def _proofread(client, text: str) -> str:
    """Zweiter Durchlauf: nur Rechtschreibung/Grammatik korrigieren, Inhalt unverändert."""
    resp = client.models.generate_content(
        model=CAPTION_MODEL,
        contents=(
            "Korrigiere in folgendem deutschen Social-Media-Text AUSSCHLIESSLICH "
            "Rechtschreib-, Grammatik- und Zeichensetzungsfehler sowie zusammengeschriebene "
            "Wörter. Ändere sonst nichts (Inhalt, Emojis, Hashtags, Zeilenumbrüche bleiben). "
            "Gib nur den korrigierten Text zurück.\n\n" + text
        ),
    )
    fixed = (resp.text or "").strip()
    return fixed if fixed and abs(len(fixed) - len(text)) < 0.2 * len(text) else text


def _get_client():
    return genai.Client(api_key=GEMINI_API_KEY)


# WICHTIG: Kein Hook darf erfundene Zahlen, Statistiken, Kundenmengen oder
# Erfahrungsjahre behaupten. Die Beispiele unten sind bewusst zahlenfrei bzw.
# nutzen nur ehrliche, belegbare Aussagen. Siehe NO_FABRICATION_BLOCK.
HOOK_FORMULAS = [
    {
        "id": "curiosity",
        "label": "Neugier-Hook",
        "example": "Das Schwierigste an einer Haushaltsauflösung ist selten das Tragen.",
    },
    {
        "id": "story_moment",
        "label": "Story-/Moment-Hook (allgemein, kein erfundener Einzelfall)",
        "example": "Manche Wohnung soll in zwei Wochen leer sein — und niemand weiß, wo anfangen.",
    },
    {
        "id": "contrarian",
        "label": "Contrarian-Hook",
        "example": "Entrümpelung muss nicht wochenlang dauern. Hier ist, warum.",
    },
    {
        "id": "value_klartext",
        "label": "Klartext / ehrliche Ansage",
        "example": "Klartext: Eine Wohnungsauflösung muss weder teuer noch chaotisch sein.",
    },
    {
        "id": "before_after",
        "label": "Vorher-/Nachher",
        "example": "Vorher: volle Räume. Nachher: leer, gewischt, schlüsselfertig.",
    },
    {
        "id": "direct_question",
        "label": "Direkte Frage",
        "example": "Schon mal einen Umzug zwischen zwei Klausuren geplant?",
    },
    {
        "id": "personal_bts",
        "label": "Persönlich / Behind-the-Scenes (Arbeitsweise, keine erfundenen Kennzahlen)",
        "example": "Wie wir eine Wohnung anpacken: erst sortieren, dann räumen, dann besenrein übergeben.",
    },
    {
        "id": "scarcity",
        "label": "Knappheit / Dringlichkeit (nur wenn real, sonst weglassen)",
        "example": "Gerade in den Sommermonaten sind Termine schnell vergeben — früh anfragen lohnt sich.",
    },
    {
        "id": "empathy",
        "label": "Empathie / Verständnis (ersetzt erfundenen 'Sozialen Beweis')",
        "example": "Eine Wohnung aufzulösen ist nie nur Arbeit — es hängen Erinnerungen daran.",
    },
    {
        "id": "myth_bust",
        "label": "Mythos-Widerlegung",
        "example": "Mythos: Entrümpelung ist Männerarbeit. Realität: Unser Team ist gemischt.",
    },
]

# HARTE ANTI-FABRIKATIONS-REGEL — gilt für JEDE Caption, beide Marken.
# Grund: erfundene Referenzen (z.B. "über 80 Familien geholfen", "147 Kunden")
# sind irreführende Werbung (UWG) und ein echtes Risiko bei einer Steuerprüfung.
NO_FABRICATION_BLOCK = """
HARTE REGEL — KEINE ERFUNDENEN REFERENZEN ODER ZAHLEN:
- ERFINDE NIEMALS Kundenzahlen ("über 80 Familien", "147 Kunden", "hunderte Aufträge").
- ERFINDE NIEMALS Erfahrungsjahre oder Statistiken ("seit 15 Jahren", "8 von 10", "87 %").
- ERFINDE NIEMALS Testimonials, Bewertungen, Namen zufriedener Kunden oder Einzelfälle,
  die als real dargestellt werden.
- ERFINDE NIEMALS Zeitversprechen ("an einem Tag", "in 48 Stunden", "wenige Tage nach Besichtigung").
- Keine Superlative, die sich wie ein Faktencheck lesen ("der größte", "Nr. 1", "marktführend").
- ERLAUBT sind nur belegbare, wahre Aussagen: Familienbetrieb, die Region (Rhein-Neckar /
  Rhein-Main), realistische Service-Versprechen (z.B. "besenrein übergeben") und allgemeine,
  nicht-numerische Beschreibungen der Arbeitsweise.
- Im Zweifel: Referenz/Zahl WEGLASSEN. Lieber ehrlich und vage als beeindruckend und gelogen.
"""


# Cities we actually serve — used to enforce regional specificity
JOHNSON_CITY_WHITELIST = [
    # Rhein-Neckar
    "Mannheim", "Heidelberg", "Ludwigshafen", "Weinheim", "Speyer", "Worms",
    "Schwetzingen", "Viernheim", "Heppenheim", "Bensheim",
    # Rhein-Main
    "Frankfurt", "Darmstadt", "Wiesbaden", "Offenbach", "Hanau", "Mainz",
    "Rüsselsheim", "Bad Homburg",
]

# Cities we explicitly do NOT serve — captions must never mention these
JOHNSON_CITY_BLACKLIST = [
    "Köln", "Berlin", "Hamburg", "München", "Stuttgart", "Leipzig",
    "Dresden", "Düsseldorf", "Nürnberg", "Bremen", "Hannover", "Essen",
    "Dortmund", "Bonn",
]


def _pick_hook(post_index: int) -> dict:
    """Deterministic hook rotation by post index — no repetition within a batch."""
    return HOOK_FORMULAS[(post_index - 1) % len(HOOK_FORMULAS)]


def write_caption(
    brand: str,
    platform: str,
    content_type: str,
    target_audience: str,
    post_index: int,
    occasion: str | None = None,
    greeting: bool = False,
) -> str:
    """Generate a German caption for a social media post.

    occasion: saisonaler Anlass (content_calendar), wird in den Text eingebaut.
    greeting: reiner Feiertagsgruß, nicht salesy (eigene Struktur, kein CTA).

    post_index (1-based) drives hook formula rotation so no two posts in a
    batch share the same hook type.
    """
    brand_config = BRANDS[brand]
    platform_name = "Instagram" if platform == "ig" else "Facebook"
    hook = _pick_hook(post_index)

    if brand == "johnson-services":
        region_block = f"""
HARTE REGEL — REGIONALE VERANKERUNG (Johnson Services):
- Der Post MUSS den Service-Raum explizit erwähnen: 'Rhein-Neckar' und/oder 'Rhein-Main'.
- Nenne mindestens EINE konkrete Stadt aus unserer Whitelist:
  {', '.join(JOHNSON_CITY_WHITELIST)}
- VERBOTEN — diese Städte darfst du NICHT nennen (außerhalb unserer Region):
  {', '.join(JOHNSON_CITY_BLACKLIST)}
- Füge eine kurze Standortzeile ein, z.B. '📍 Wir sind im Rhein-Neckar-Raum für dich da (Mannheim, Heidelberg, Ludwigshafen).'
- KEINE erfundenen Beispielkunden, Namen oder Testimonials. Wenn ein Szenario beschrieben
  wird, klar allgemein/hypothetisch halten ("Wenn eine Wohnung in zwei Wochen leer sein soll...")
  und NICHT als realen Einzelfall mit Namen und Kundenzahl ausgeben.
"""
        cta_block = """
CTA: 'Jetzt kostenloses Angebot anfordern: johnson-services.de'
"""
        voice_block = (
            "Tonalität: warm-professionell, ruhig, verlässlich, kurze Sätze. "
            "ANREDE: IMMER du (Einzelperson) bzw. ihr (Familien). NIEMALS 'Sie', "
            "'Ihnen', 'Ihre'. Keine Gedankenstriche (— oder ' - '), nutze Komma, Punkt oder Doppelpunkt. "
            "Keine Emojis in der ersten Zeile."
        )
        hashtag_hint = (
            "Hashtags (3–5): Mische Service-Tags (#Entrümpelung #Haushaltsauflösung #Umzug), "
            "Region-Tags (#Mannheim #Heidelberg #RheinNeckar oder #Frankfurt #RheinMain), "
            "und ein Branding-Tag (#JohnsonServices)."
        )
    else:  # rebelz-ai
        region_block = ""
        cta_block = """
CTA: 'Kostenloses Erstgespräch' oder 'Jetzt testen' und Link rebelzai.com.
"""
        voice_block = "Tonalität: Direkt, pain-point-first, formelle Ihr-Form. Sprich Handwerks-Gewerke beim Namen an."
        hashtag_hint = (
            "Hashtags (3–5): Mische Gewerk-Tags (#Trockenbauer #Elektriker etc.), "
            "Pain-Tags (#Baustellendoku #Stundenzettel), und #RebelzAI."
        )

    if greeting and brand == "johnson-services":
        prompt = f"""Du schreibst für {brand_config['name']}, einen Familienbetrieb aus Mannheim
(Entrümpelung und Umzüge, Rhein-Neckar und Rhein-Main), einen {platform_name}-Post.

{occasion}

Anrede: du/ihr, NIEMALS Sie/Ihnen. Keine Gedankenstriche. Kein englisches Wort.
Nenne einmal 'Rhein-Neckar' oder 'Rhein-Main' und eine Stadt aus: {', '.join(JOHNSON_CITY_WHITELIST)}.
{NO_FABRICATION_BLOCK}
Gib NUR den fertigen Post-Text zurück."""
    else:
        prompt = None

    if prompt is None:
      prompt = f"""Du bist ein deutscher Social-Media-Texter für {brand_config['name']}.
Branche: {brand_config['niche']}
Zielgruppe dieses Posts: {target_audience}
Plattform: {platform_name}
Inhaltstyp: {content_type}

HOOK-FORMEL für diesen Post (#{hook['id']} — {hook['label']}):
Der erste Satz MUSS dieser Formel folgen.
Beispiel derselben Formel: "{hook['example']}"
Wichtig: Nicht das Beispiel kopieren — eigene Variante für diese Zielgruppe schreiben.

{region_block}
{NO_FABRICATION_BLOCK}
{voice_block}

{"ANLASS / SAISON (muss im Text klar vorkommen): " + occasion if occasion else ""}

Struktur:
1. Hook-Satz (nach der vorgegebenen Formel)
2. 2–4 Sätze Body: Situation malen, empathisch sein ODER Wert rüberbringen
3. Ein konkretes, EHRLICHES Detail: ein realistischer Zeitraum oder ein Ortsbezug.
   KEINE erfundenen Kundenzahlen, Erfahrungsjahre oder Statistiken.
4. Standort-Zeile mit 📍 Emoji (nur Johnson)
5. CTA-Zeile mit 👉 Emoji
6. Eine Leerzeile
7. 3–5 deutsche Hashtags

{cta_block}
{hashtag_hint}

Harte Regeln:
- KEIN einziges englisches Wort (auch nicht in Hashtags)
- Max 150 Wörter für Instagram, 200 für Facebook
- Keine generische Floskel am Anfang — die Hook-Formel ist Pflicht
- KEINE erfundenen Referenzen, Kundenzahlen, Erfahrungsjahre, Statistiken oder
  Testimonials (siehe Anti-Fabrikations-Regel oben). Im Zweifel weglassen.

Gib NUR den fertigen Post-Text zurück, keine Erklärungen, kein Kommentar."""

    client = _get_client()
    response = client.models.generate_content(
        model=CAPTION_MODEL,
        contents=prompt,
    )

    caption = _proofread(client, response.text.strip())

    # Anti-fabrication guard — applies to BOTH brands. Invented customer
    # counts / tenure / statistics get rejected so the retry loop regenerates.
    _check_no_fabrication(caption)

    # Post-validation for Johnson — if no whitelist city was mentioned OR a
    # blacklist city leaked in, raise so the caller can retry.
    if brand == "johnson-services":
        _check_du_form(caption)
        if "—" in caption or " - " in caption:
            raise ValueError(f"Johnson caption contains dashes: {caption[:200]}")
        has_whitelist_city = any(c in caption for c in JOHNSON_CITY_WHITELIST)
        has_region_name = "Rhein-Neckar" in caption or "Rhein-Main" in caption
        if not has_whitelist_city or not has_region_name:
            raise ValueError(
                f"Johnson caption missing regional mention "
                f"(whitelist_city={has_whitelist_city}, region={has_region_name}): {caption[:200]}"
            )
        leaked = [c for c in JOHNSON_CITY_BLACKLIST if c in caption]
        if leaked:
            raise ValueError(f"Johnson caption contains blacklisted cities {leaked}: {caption[:200]}")

    return caption


def write_captions_for_batch(batch: dict) -> dict:
    """Generate captions for all posts in a batch."""
    for account_key, posts in batch.items():
        for post in posts:
            if post["caption"] is not None:
                continue
            # Retry up to 3 times if Johnson validation fails
            for attempt in range(3):
                try:
                    caption = write_caption(
                        brand=post["brand"],
                        platform=post["platform"],
                        content_type=post["content_type"],
                        target_audience=post["target_audience"],
                        post_index=post["index"],
                    )
                    post["caption"] = caption
                    break
                except ValueError as e:
                    print(f"  [retry {attempt + 1}/3] {e}")
                    if attempt == 2:
                        raise
            time.sleep(1)  # Rate limit

    return batch
