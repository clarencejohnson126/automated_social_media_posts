# Automated Social Media — Creative Fundamentals

This file is auto-loaded whenever Claude works in this directory. It encodes the
strategic rules that the image/caption generators must follow. Written after
Clarence's 2026-04-11 feedback that the Johnson posts were visually identical
(same female caregiver + elderly woman + living room + boxes, over and over)
and missing regional context.

## The fundamental problem

**Creative fatigue kills organic reach.** If every post looks the same, the
algorithm stops showing them and the audience stops engaging. You cannot go
viral by posting variations of the same image. The single biggest lever for
organic traction is VARIETY — different visuals, different hooks, different
moments, different angles on the same core value prop.

**One clear message per post, but every post must look and feel different
from the last.**

## IRON RULES (never break)

0. **NIEMALS Referenzen, Zahlen oder Statistiken erfinden.** (Hinzugefügt
   2026-06-02 nach Clarence' Feedback.) Keine erfundenen Kundenzahlen ("über
   80 Familien", "147 Kunden"), keine erfundenen Erfahrungsjahre ("seit 15
   Jahren"), keine erfundenen Prozent-/"X von Y"-Statistiken, keine erfundenen
   Testimonials oder benannten Einzelfälle, die als real dargestellt werden.
   Das ist irreführende Werbung (UWG) UND ein Risiko bei einer Steuerprüfung.
   **Erlaubt** sind nur belegbare, wahre Aussagen: Familienbetrieb, Region
   (Rhein-Neckar / Rhein-Main), realistische Service-Versprechen ("besenrein
   übergeben") und nicht-numerische Beschreibungen der Arbeitsweise. Im Zweifel
   WEGLASSEN. Der `_check_no_fabrication`-Guard in `caption_writer.py` erzwingt
   das und wirft bei Verstößen einen Retry — verlasse dich aber nicht darauf,
   schreibe von vornherein ehrlich.

1. **Visual diversity within a batch is non-negotiable.** No two posts in the
   same batch may use the same scene, the same characters, the same location
   type, the same composition, or the same treatment. If you're about to
   generate "young female caregiver + elderly woman in a living room" for the
   second time, STOP and pick a different scene category.

2. **Regional specificity for Johnson Services is non-negotiable.** Every
   Johnson caption MUST mention the service area. Use `Rhein-Neckar` and/or
   `Rhein-Main` explicitly, and name at least one real city from the whitelist
   below. This filters out inquiries from regions we cannot serve.

3. **City whitelist for Johnson Services.** When naming a city (for social
   proof, testimonials, location tags, etc.) you may ONLY use:
   - **Rhein-Neckar**: Mannheim, Heidelberg, Ludwigshafen, Weinheim, Speyer,
     Worms, Schwetzingen, Viernheim, Heppenheim, Bensheim
   - **Rhein-Main**: Frankfurt, Darmstadt, Wiesbaden, Offenbach, Hanau, Mainz,
     Rüsselsheim, Bad Homburg
   - **NEVER use**: Köln, Berlin, Hamburg, München, Stuttgart, Leipzig,
     Dresden, Düsseldorf, Nürnberg, Bremen, or any city outside the two
     metropolitan regions above. If a previous caption used an invalid city
     (the old ones used "Köln"), that was a bug — fix it.

4. **ICP rotation.** Each brand has multiple ICPs. Every batch must rotate
   through them — never generate two posts in a row targeting the same ICP.
   - Johnson: Betreuer, Erbgemeinschaften, Studenten, junge Familien, Kinder
     die die Wohnung ihrer Eltern auflösen
   - Rebelz: Trockenbauer, Bodenleger, Elektriker, Abdichter, Dachdecker,
     Maler, Fliesenleger

5. **German only.** Zero English words in any caption, image text, or
   hashtag. Address construction trades by name, formal Ihr-Form for Rebelz.
   **Johnson: IMMER du/ihr auf ALLEN Plattformen** (Claude-Design-System
   `johnson-services-design`, seit 2026-12-17). Nie Sie/Ihnen. Guard in
   `caption_writer._check_du_form`.

8. **Johnson-Bilder: KI malt NIE Text oder Logo.** (2026-12-17) Nano Banana 2
   (`gemini-3.1-flash-image`, Env `GEMINI_IMAGE_MODEL`) liefert nur ein textfreies
   Foto, ein Vision-Check verwirft Bilder mit Text/Logo (max. 3 Versuche), dann setzt
   `brand_overlay.py` ein Onyx-Band mit geprüfter Headline (Plus Jakarta Sans) und
   dem ECHTEN Chrom-Logo. Neue Headlines nur in `JOHNSON_HEADLINES` ergänzen,
   Rechtschreibung prüfen. Posting: Di + Fr 19:00 Berlin (Hetzner-Cron).
   **Redaktionsplan:** EINE Zielgruppe pro Woche (`autopost.WEEKLY_THEMES`),
   Di und Fr je eine Leistung (Umzug / Entrümpelung / Haushaltsauflösung).
   Johnson macht Entrümpelung UND Umzüge, beides muss regelmäßig vorkommen.
   **Saisonkalender** (`content_calendar.py`): Anlässe mit Vorlauf-Fenster
   (Advent+Weihnachten und Silvester/Neujahr = jeder Slot, sonst 1–2 Posts),
   am Feiertag selbst ein reiner Gruß ohne Verkauf, jeder Post mit Jahreszeit-
   Bildstimmung. Vorschau: `WEEKS=52 python content_calendar.py`. Rabatte nur
   über `JANUARY_OFFER` (echtes Angebot von Clarence), nie erfinden.

6. **Budget discipline.** MAX 10 Gemini images per day. If you need more,
   split across days. Never shotgun 60 variants — pick the 10 best concepts.

7. **No stock-photo feel.** If the prompt would produce something that could
   come from Shutterstock, rewrite it. Specificity beats genericness every
   time.

## Hook formulas — rotate through all of these

Every caption has a hook (first line / first 5 words). Posts in the same
batch must use DIFFERENT hook formulas. Here are the 10 proven categories —
tag each caption with which one it's using to prevent accidental repetition:

**Achtung:** Keiner dieser Hooks darf erfundene Zahlen/Statistiken behaupten
(siehe Iron Rule 0). Die Beispiele unten sind bewusst zahlenfrei bzw. ehrlich.

| # | Formula | German example |
|---|---------|----------------|
| 1 | Curiosity | "Das Schwierigste an einer Haushaltsauflösung ist selten das Tragen." |
| 2 | Story/Moment (allgemein, kein erfundener Einzelfall) | "Manche Wohnung soll in zwei Wochen leer sein — und niemand weiß, wo anfangen." |
| 3 | Contrarian | "Entrümpelung muss nicht wochenlang dauern. Hier ist, warum." |
| 4 | Klartext / ehrliche Ansage (ersetzt 'Shock stat') | "Klartext: Eine Wohnungsauflösung muss weder teuer noch chaotisch sein." |
| 5 | Vorher/Nachher | "Vorher: volle Räume. Nachher: leer, gewischt, schlüsselfertig." |
| 6 | Direct question | "Haben Sie schon einmal einen Umzug zwischen zwei Klausuren geplant?" |
| 7 | Personal/BTS (Arbeitsweise, keine Kennzahlen) | "Wie wir eine Wohnung anpacken: erst sortieren, dann räumen, dann besenrein übergeben." |
| 8 | Scarcity (nur wenn real) | "Gerade in den Sommermonaten sind Termine schnell vergeben — früh anfragen lohnt sich." |
| 9 | Empathie (ersetzt 'Social proof') | "Eine Wohnung aufzulösen ist nie nur Arbeit — es hängen Erinnerungen daran." |
| 10 | Myth-bust | "Mythos: Entrümpelung ist Männerarbeit. Realität: Unser Team ist gemischt." |

## Visual scene categories — rotate within a batch

**Every post in a batch MUST use a different scene category.** In a 10-post
batch, use 10 different categories. Never repeat.

| # | Category | What it looks like |
|---|----------|--------------------|
| A | Hero / team action | Van with branded sign, team mid-work, crew portrait |
| B | Process / BTS | Macro of hands wrapping a vase, labelling a box, motion blur |
| C | Transformation | Before/after split screen, empty-vs-full, chaos-to-order |
| D | Human moment | Customer handshake, emotional smile, one face in natural light |
| E | Abstract / flat lay | Supplies arranged geometrically, symbolic composition |
| F | Data / stats card | Bold number card, testimonial card, price transparency |
| G | Text-first poster | Bold German typography as the hero element |
| H | Environment / regional | Skyline, landmark, street, Rhein bridge, Altstadt |
| I | Documentary flash | Direct flash, nighttime, candid, paparazzi-style |
| J | Aerial / top-down | Drone view, bird's eye of packed truck, flat overhead |

**Explicit negative constraint for Johnson:** Do NOT generate "young female
caregiver in blue shirt sitting with a white-haired elderly woman in a
bookshelf-lined living room surrounded by boxes labelled FOTOS / BÜCHER /
UMZUG." That is the exact repeating scene we are replacing. Zero tolerance
for it in new creative.

## Johnson caption structure template

Every Johnson caption follows this skeleton (with a different hook formula each time):

```
[Hook — one of the 10 formulas]

[2–4 sentences of body: paint the situation, empathize, or drop the value]

[Ein ehrliches, konkretes Detail — ein realistischer Zeitraum oder ein Ortsbezug. KEINE erfundenen Kundenzahlen/Statistiken/Testimonials.]

📍 Wir sind für Sie da im [Rhein-Neckar | Rhein-Main | Rhein-Neckar und Rhein-Main] Raum — [name 1–3 real cities from the whitelist].

👉 [CTA — johnson-services.de or "schreiben Sie uns"]

#Entrümpelung #[Region-Tag] #[ICP-Tag] #[ContentType-Tag] #JohnsonServices
```

Region tags to use: `#Mannheim`, `#Heidelberg`, `#RheinNeckar`, `#Ludwigshafen`,
`#Frankfurt`, `#Darmstadt`, `#RheinMain`, `#Wiesbaden`, `#Offenbach`.

## Rebelz caption structure template

```
[Hook addressing a specific trade by name — "Als Trockenbauer kennen Sie das..."]

[Pain point → consequence → better way, 2–4 sentences, formal Ihr-Form]

[Konkreter Rebelz-AI-Nutzen — eine echte Funktion, weniger Fehler, gesparte Zeit. KEINE erfundenen Kennzahlen ("spart 10 Stunden/Woche"), wenn nicht belegbar.]

👉 Kostenloses Erstgespräch: rebelzai.com

#[Trade] #Baustellendoku #RebelzAI #[AngleTag]
```

## Quality checklist — run this before shipping any new batch

Before committing any new batch to git, walk through this list:

- [ ] Every caption has a DIFFERENT hook formula (no two #3 Contrarian in a row)
- [ ] Every post uses a DIFFERENT visual scene category (A–J)
- [ ] Every ICP appears at most twice per batch
- [ ] Every Johnson caption mentions Rhein-Neckar or Rhein-Main explicitly
- [ ] Every Johnson caption names at least one city from the whitelist
- [ ] Zero invalid cities anywhere (grep for Köln/Berlin/Hamburg/München)
- [ ] ZERO erfundene Referenzen/Zahlen: keine Kundenzahlen, Erfahrungsjahre,
  Prozent-/"X von Y"-Statistiken oder benannte Testimonials (Iron Rule 0)
- [ ] Zero English words anywhere (grep for obvious English tokens)
- [ ] No "young female caregiver + elderly woman in living room" scene
- [ ] Each image has a clearly different composition (top-down vs side, macro
  vs wide, etc.)
- [ ] Every caption ends with a CTA and 3–5 relevant hashtags

## Why this matters

Clarence's business depends on first paying customers. Johnson Services is
the priority because it's closer to revenue. Every repeating image is a lost
chance to hook someone new. Every missing region mention is an inbound
inquiry from someone we can't serve — that wastes Clarence's time. Every
generic hook is a post the algorithm won't push.

**Do not generate creative that you would scroll past.**
