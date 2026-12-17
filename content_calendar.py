"""Saisonaler Redaktionskalender für Johnson Services (seit 2026-12-17).

Grundrauschen = Wochen-Zielgruppe (autopost.WEEKLY_THEMES). Darüber liegen
ANLÄSSE (Feiertage, Jahreszeiten, Semesterstart ...):

  * Jeder Anlass hat ein Zeitfenster, das schon Wochen vorher beginnt.
  * `posts`: wie viele Di/Fr-Slots im Fenster zum Anlass-Post werden (die dem
    Anker-Datum am nächsten). `posts=None` = Dauerfeuer, JEDER Slot im Fenster
    (z. B. Weihnachten, Silvester/Neujahr).
  * `greeting`: Der Slot, der dem Feiertag am nächsten liegt, wird ein reiner
    Gruß ("Frohe Weihnachten"), nicht salesy: kein Angebot, kein CTA-Druck.
  * Zusätzlich bekommt JEDER Post die Bildstimmung der Jahreszeit (season_scene).

Deterministisch und zustandslos: `python content_calendar.py` zeigt die
nächsten Wochen (WEEKS=52 für ein Jahr).

Neuen Anlass ergänzen: Eintrag in `_events_for_year` + Headlines (du/ihr,
Satzschreibweise, keine erfundenen Zahlen/Rabatte, Rechtschreibung prüfen).
Rabatte NUR mit echtem Angebot: `JANUARY_OFFER` setzen, sonst kein Rabatt.
"""

from __future__ import annotations

from datetime import date, timedelta

POST_WEEKDAYS = (1, 4)  # Di, Fr

# Echtes Angebot von Clarence, sonst None (dann wird kein Rabatt erwähnt).
JANUARY_OFFER: str | None = None


def easter(year: int) -> date:
    """Ostersonntag (Anonymous-Gregorian-Algorithmus)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def first_advent(year: int) -> date:
    xmas = date(year, 12, 25)
    fourth = xmas - timedelta(days=(xmas.weekday() + 1) % 7 or 7)  # letzter Sonntag vor dem 25.
    return fourth - timedelta(weeks=3)


def season_scene(day: date) -> str:
    m = day.month
    if m in (12, 1, 2):
        return "Winter: kalte, klare Luft, warmes Innenlicht, evtl. Schnee oder Raureif draußen, Winterjacken"
    if m in (3, 4, 5):
        return "Frühling: frisches Grün, Blüten, helles freundliches Licht"
    if m in (6, 7, 8):
        return "Sommer: kräftige Sonne, lange Schatten, leichte Kleidung, Sommerstimmung"
    return "Herbst: goldenes Licht, bunte Blätter, gemütliche Stimmung"


def _ev(key, label, anchor, before, after, posts, caption, scene, headlines,
        greeting=None, audience=None):
    return {
        "key": key, "label": label, "anchor": anchor,
        "start": anchor - timedelta(days=before), "end": anchor + timedelta(days=after),
        "posts": posts, "caption": caption, "scene": scene, "headlines": headlines,
        "greeting": greeting,  # dict(caption, headlines) oder None
        "audience": audience,  # Zielgruppe überschreiben (z. B. Semesterstart -> Studenten)
    }


GREETING_RULE = (
    "REINER FEIERTAGSGRUSS, NICHT SALESY: kein Angebot, keine Leistungsbeschreibung, "
    "kein Rabatt, kein Verkaufs-CTA. Kurz und herzlich (40 bis 80 Wörter), vom "
    "Familienbetrieb aus Mannheim an alle in der Rhein-Neckar- und Rhein-Main-Region. "
    "Am Ende nur die Signatur 'Dein Team von Johnson Services' und 2 bis 3 Hashtags."
)


def _events_for_year(y: int) -> list[dict]:
    ost = easter(y)
    jan_caption = (
        f"Januar-Aktion: {JANUARY_OFFER}. Nenne das Angebot genau so, nichts dazu erfinden."
        if JANUARY_OFFER else
        "Gute Vorsätze, ausmisten, leichter ins neue Jahr. KEINEN Rabatt und keinen Preis erwähnen."
    )
    return [
        # Dauerfeuer: JEDER Slot ab dem 1. Advent bis zum 2. Feiertag.
        _ev("weihnachten", "Advent und Weihnachten", date(y, 12, 24), (date(y, 12, 24) - first_advent(y)).days, 2, None,
            "Weihnachtszeit: Winter, Lichter, Zeit mit der Familie. Verbinde die Leistung der Woche "
            "mit Weihnachten (z. B. Platz für den Baum und die Gäste, Umzug vor oder nach den Feiertagen, "
            "Nachlass in Ruhe nach dem Fest regeln). Warm, nicht aufdringlich.",
            "winterliche, festlich geschmückte Wohnung oder Altbaustraße, Weihnachtsbaum oder Lichterketten, "
            "warmes Licht, Schnee oder Raureif draußen",
            ["Weniger Ballast, mehr Weihnachten.", "Platz unterm Baum, Ruhe im Kopf.",
             "Platz für Baum und Besuch.", "Entspannt in die Feiertage.", "Leichter ins Fest.",
             "Platz schaffen, bevor die Gäste kommen.", "Ruhige Adventszeit statt Kistenchaos.",
             "Advent: Zeit für das Wesentliche."],
            greeting={
                "caption": "Weihnachten: " + GREETING_RULE,
                "headlines": ["Frohe Weihnachten von deinem Johnson-Team.", "Wir wünschen dir ein schönes Fest."],
                "scene": "festlicher Weihnachtsbaum mit warmen Lichtern in einer gemütlichen Wohnung, Schnee vor dem Fenster, keine Personen",
            }),
        # Dauerfeuer zwischen den Jahren bis kurz nach Neujahr.
        _ev("neujahr", "Silvester und Neujahr", date(y, 1, 1), 4, 4, None,
            "Jahreswechsel: Neustart, frischer Platz für Neues, gute Vorsätze, Danke fürs Jahr.",
            "helle, leere Wohnung am Neujahrsmorgen, Wintersonne durch große Fenster, ein paar Luftschlangen auf dem Holzboden",
            ["Neues Jahr, neuer Platz.", "Leichter ins neue Jahr starten.", "Gute Vorsätze? Wir helfen beim Ausmisten."],
            greeting={
                "caption": "Neujahr: " + GREETING_RULE.replace("Feiertagsgruss".upper(), "NEUJAHRSGRUSS"),
                "headlines": ["Frohes neues Jahr von deinem Johnson-Team.", "Ein gutes neues Jahr für dich."],
                "scene": "Wunderkerzen und Lichter über der verschneiten Mannheimer Altstadt in der Silvesternacht, festlich, keine lesbaren Schilder",
            }),
        _ev("januar", "Januar-Ausmistzeit", date(y, 1, 20), 13, 11, 2, jan_caption,
            "klarer Wintertag, aufgeräumter Keller oder Abstellraum, ordentlich gestapelte Kartons, kühles helles Licht",
            ["Januar ist Ausmistzeit.", "Gute Vorsätze? Wir helfen beim Ausmisten.", "Leichter ins neue Jahr starten."]),
        _ev("valentin", "Valentinstag", date(y, 2, 14), 7, 0, 1,
            "Valentinstag: Zusammenziehen, zwei Haushalte werden ein Zuhause. Herzlich, nicht kitschig.",
            "junges Paar trägt lachend einen Karton in eine helle neue Wohnung, Wintersonne",
            ["Zusammenziehen? Wir tragen.", "Zwei Haushalte, ein Zuhause.", "Endlich eine gemeinsame Wohnung."],
            audience="Paare, die zusammenziehen"),
        _ev("fruehling", "Frühlingsanfang", date(y, 3, 20), 19, 4, 2,
            "Frühlingsanfang und Frühjahrsputz: Licht, frische Luft, Glücksgefühle, Keller und Dachboden ausmisten.",
            "geöffnete Fenster, Frühlingssonne strömt in einen leeren, frisch gefegten Raum, blühende Zweige draußen",
            ["Frühjahrsputz für Keller und Dachboden.", "Frühling: Zeit für mehr Platz.", "Licht rein, Ballast raus."]),
        _ev("ostern", "Ostern", ost, 5, 1, 1, "Ostern.", "", [],
            greeting={
                "caption": "Ostern: " + GREETING_RULE,
                "headlines": ["Frohe Ostern von deinem Johnson-Team.", "Schöne Ostertage für dich."],
                "scene": "Frühlingstisch mit Tulpen und ein paar bemalten Ostereiern in einer hellen Wohnung, Sonnenlicht, keine Personen",
            }),
        _ev("mai", "Mai und Frühsommer", date(y, 5, 1), 4, 7, 1,
            "Mai, Maiglöckchen, Übergang zum Sommer: Winterballast raus, Leichtigkeit, Platz zum Durchatmen.",
            "Strauß Maiglöckchen auf einer Fensterbank, dahinter eine helle, leere Wohnung, sonniger Maitag",
            ["Raus mit dem Winterballast.", "Frühling draußen, Ordnung drinnen.", "Der Mai bringt Platz zum Durchatmen."]),
        _ev("pfingsten", "Pfingsten", ost + timedelta(days=49), 5, 1, 1, "Pfingsten.", "", [],
            greeting={
                "caption": "Pfingsten: " + GREETING_RULE,
                "headlines": ["Schöne Pfingsten von deinem Johnson-Team.", "Genieß das lange Wochenende."],
                "scene": "sonniger Frühsommertag am Rheinufer, Picknickdecke, entspannte Stimmung, keine lesbaren Schilder",
            }),
        _ev("sommer", "Sommeranfang", date(y, 6, 21), 7, 7, 1,
            "Sommeranfang: Sonne, Spaß, Leichtigkeit, Gerümpel raus, Platz für den Sommer.",
            "sonnendurchfluteter, leerer Balkon oder Garten, Sommerlicht, Liegestuhl, Leichtigkeit",
            ["Hallo Sommer, tschüss Gerümpel.", "Sommer, Sonne, leerer Keller.", "Mehr Platz für den Sommer."]),
        _ev("sommerferien", "Sommerferien und Urlaub", date(y, 7, 30), 14, 14, 2,
            "Sommerferien und Urlaub: Umziehen, während die Familie Ferien hat, entspannt statt gestresst.",
            "Familie mit Kindern im Sommerlicht vor einem Haus, daneben ein weißer Transporter, Urlaubsstimmung",
            ["Urlaub für dich, Umzug für uns.", "Umziehen in den Sommerferien.", "Sommerferien sind Umzugszeit."],
            audience="Junge Familien"),
        _ev("semester", "Semesterstart", date(y, 10, 1), 12, 4, 1,
            "Semesterstart: Studenten ziehen in die neue WG oder Wohnung in Mannheim, Heidelberg, Darmstadt.",
            "Student trägt Kartons in eine Altbau-WG, Herbstsonne, Fahrräder vor dem Haus",
            ["Neues Semester, neue Wohnung.", "Semesterstart ohne Umzugsstress.", "Ab in die neue WG."],
            audience="Studenten und Azubis"),
        _ev("herbst", "Herbst", date(y, 10, 20), 14, 14, 2,
            "Herbst: Keller und Dachboden vor dem Winter frei machen, gemütlich wird es mit mehr Platz.",
            "goldenes Herbstlicht, bunte Blätter vor dem Fenster, aufgeräumter Dachboden mit Holzbalken",
            ["Herbst: Keller frei vor dem Winter.", "Dachboden aufräumen, bevor es kalt wird.", "Gemütlich wird es mit mehr Platz."]),
    ]


def _slots(start: date, end: date) -> list[date]:
    d, out = start, []
    while d <= end:
        if d.weekday() in POST_WEEKDAYS:
            out.append(d)
        d += timedelta(days=1)
    return out


def event_for(day: date) -> dict | None:
    """Anlass für diesen Slot oder None.

    Rückgabe: dict mit label, caption_hint, scene, headline, greeting (bool).
    """
    if day.weekday() not in POST_WEEKDAYS:
        return None
    for y in (day.year, day.year + 1, day.year - 1):
        for ev in _events_for_year(y):
            if not (ev["start"] <= day <= ev["end"]):
                continue
            slots = _slots(ev["start"], ev["end"])
            by_dist = sorted(slots, key=lambda s: (abs((s - ev["anchor"]).days), s))
            chosen = slots if ev["posts"] is None else by_dist[: ev["posts"]]
            if day not in chosen:
                continue
            g = ev["greeting"]
            if g and day == by_dist[0]:
                return {"label": ev["label"], "greeting": True, "audience": None, "caption_hint": g["caption"],
                        "scene": g["scene"], "headline": g["headlines"][day.year % len(g["headlines"])]}
            regular = [s for s in sorted(chosen) if not (g and s == by_dist[0])]
            if not ev["headlines"]:
                continue
            n = regular.index(day)
            return {"label": ev["label"], "greeting": False, "caption_hint": ev["caption"], "audience": ev["audience"],
                    "scene": ev["scene"], "headline": ev["headlines"][(n + day.year) % len(ev["headlines"])]}
    return None


if __name__ == "__main__":
    import os
    import sys

    sys.argv = [sys.argv[0], "johnson-services"]
    for k in ("JOHNSON_META_ACCESS_TOKEN", "JOHNSON_PAGE_ID", "JOHNSON_INSTAGRAM_ACCOUNT_ID"):
        os.environ.setdefault(k, "x")
    from autopost import plan_for  # noqa: E402

    d = date.today()
    for _ in range(int(os.environ.get("WEEKS", "16")) * 7):
        if d.weekday() in POST_WEEKDAYS:
            p = plan_for(d)
            if p.get("event"):
                tag = ("GRUSS " if p["greeting"] else "ANLASS ") + p["event"] + f" ({p['audience']})"
            else:
                tag = f"{p['audience']} / {p['service']}"
            print(f"{d:%a %d.%m.%Y}  {tag:62}  {p['headline']}")
        d += timedelta(days=1)
