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

def black_friday(year: int) -> date:
    """Freitag nach dem 4. Donnerstag im November."""
    d = date(year, 11, 1)
    first_thu = d + timedelta(days=(3 - d.weekday()) % 7)
    return first_thu + timedelta(weeks=3, days=1)


# Black-Friday-Angebot (Clarence muss es festlegen). Solange None, läuft die
# Black Week OHNE Posts, weil ein Black-Friday-Post ohne echtes Angebot leer wirkt.
BLACK_FRIDAY_OFFER: str | None = "20 % Black-Friday-Rabatt"  # Clarence, 2026-12-17

# Echtes Angebot von Clarence, sonst None (dann wird kein Rabatt erwähnt).
JANUARY_OFFER: str | None = "15 % Neujahrsrabatt, gültig bis 31. Januar"  # Clarence, 2026-12-17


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


def holidays(y: int) -> dict[date, dict]:
    """Feste Feiertage: werden IMMER bespielt (auch außerhalb Di/Fr), als reiner Gruß.

    Bewusst weggelassen: Karfreitag und Allerheiligen (stille Tage, kein
    fröhlicher Post), Pfingstmontag/Ostermontag (ein Gruß am Sonntag reicht,
    sonst zwei Grüße hintereinander).
    """
    ost = easter(y)
    G = lambda label, caption, scene, headlines: {  # noqa: E731
        "label": label, "caption": f"{label}: " + caption, "scene": scene, "headlines": headlines}
    return {
        date(y, 1, 1): G("Neujahr", GREETING_RULE,
            "Wunderkerzen und Lichter über der verschneiten Mannheimer Altstadt in der Neujahrsnacht, festlich, keine lesbaren Schilder",
            ["Frohes neues Jahr von deinem Johnson-Team.", "Ein gutes neues Jahr für dich."]),
        ost: G("Ostern", GREETING_RULE,
            "Frühlingstisch mit Tulpen und ein paar bemalten Ostereiern in einer hellen Wohnung, Sonnenlicht, keine Personen",
            ["Frohe Ostern von deinem Johnson-Team.", "Schöne Ostertage für dich."]),
        date(y, 5, 1): G("1. Mai", GREETING_RULE + " Wünsche einen schönen Feiertag, gern mit Bezug auf Frühling und Maiglöckchen.",
            "Strauß Maiglöckchen auf einem Holztisch im Sonnenlicht, frühlingshaft, keine Personen",
            ["Einen schönen 1. Mai für dich.", "Genieß den Feiertag."]),
        ost + timedelta(days=39): G("Christi Himmelfahrt", GREETING_RULE + " Wünsche einen schönen Feiertag und ein entspanntes langes Wochenende.",
            "sonniger Frühsommertag, Ausflug mit Fahrrädern an den Rheinwiesen, entspannte Stimmung, keine lesbaren Schilder",
            ["Schönen Feiertag von deinem Johnson-Team.", "Genieß das lange Wochenende."]),
        ost + timedelta(days=49): G("Pfingsten", GREETING_RULE,
            "sonniger Frühsommertag am Rheinufer, Picknickdecke, entspannte Stimmung, keine lesbaren Schilder",
            ["Schöne Pfingsten von deinem Johnson-Team.", "Genieß die Pfingsttage."]),
        date(y, 10, 3): G("Tag der Deutschen Einheit", GREETING_RULE + " Schlicht einen schönen Feiertag wünschen, nicht politisch.",
            "goldener Herbsttag, Spaziergang durch einen Park mit buntem Laub, ruhig, keine Fahnen, keine Schilder",
            ["Einen schönen Feiertag für dich.", "Genieß den freien Tag."]),
        date(y, 12, 24): G("Heiligabend", GREETING_RULE,
            "festlicher Weihnachtsbaum mit warmen Lichtern in einer gemütlichen Wohnung, Schnee vor dem Fenster, keine Personen",
            ["Frohe Weihnachten von deinem Johnson-Team.", "Wir wünschen dir ein schönes Fest."]),
        date(y, 12, 25): G("1. Weihnachtsfeiertag", GREETING_RULE + " Schöne, ruhige Feiertage mit der Familie wünschen.",
            "verschneite, stille Altstadtgasse am Weihnachtsmorgen, warm beleuchtete Fenster, keine Personen",
            ["Schöne Feiertage für dich und deine Familie.", "Ruhige Weihnachtstage für dich."]),
        date(y, 12, 26): G("2. Weihnachtsfeiertag", GREETING_RULE + " Schöne, ruhige Feiertage mit der Familie wünschen.",
            "gemütliches Wohnzimmer mit Kerzen und Weihnachtsbaum, Tee auf dem Tisch, Schneefall draußen, keine Personen",
            ["Ruhige Weihnachtstage für dich.", "Schöne Feiertage für dich und deine Familie."]),
        date(y, 12, 31): G("Silvester", GREETING_RULE + " Danke fürs Jahr sagen, einen guten Rutsch wünschen.",
            "Feuerwerk über dem Rhein bei Mannheim in der Silvesternacht, festlich, keine lesbaren Schilder",
            ["Guten Rutsch von deinem Johnson-Team.", "Danke für dieses Jahr. Guten Rutsch!"]),
    }


def is_post_day(day: date) -> bool:
    if day == easter(day.year) - timedelta(days=2):  # Karfreitag: stiller Tag, kein Post
        return False
    return day.weekday() in POST_WEEKDAYS or day in holidays(day.year)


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
        # Black Week (Mo vor Black Friday bis Cyber Monday): Dauerfeuer, nur mit echtem Angebot.
        *([_ev("blackfriday", "Black Week", black_friday(y), 7, 3, None,
            f"Black Week Aktion: {BLACK_FRIDAY_OFFER}. Nenne das Angebot genau so, nichts dazu erfinden, "
            "keine Gültigkeitsdauer erfinden. Jetzt Termin sichern, bevor die Weihnachtszeit voll wird.",
            "dunkler Spätherbstabend, Team lädt Möbel in einen weißen Transporter vor einem beleuchteten Altbau, Regen glänzt auf dem Pflaster",
            [f"Black Week: {BLACK_FRIDAY_OFFER.split(' ')[0]} {BLACK_FRIDAY_OFFER.split(' ')[1]} Rabatt."
             if "%" in BLACK_FRIDAY_OFFER else "Black Week bei Johnson Services.",
             "Black Week: jetzt Termin sichern.", "Black Friday für deinen Keller."])]
          if BLACK_FRIDAY_OFFER else []),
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
        ),
        # Dauerfeuer zwischen den Jahren bis kurz nach Neujahr.
        _ev("neujahr", "Silvester und Neujahr", date(y, 1, 1), 4, 4, None,
            "Jahreswechsel: Neustart, frischer Platz für Neues, gute Vorsätze, Danke fürs Jahr.",
            "helle, leere Wohnung am Neujahrsmorgen, Wintersonne durch große Fenster, ein paar Luftschlangen auf dem Holzboden",
            ["Neues Jahr, neuer Platz.", "Leichter ins neue Jahr starten.", "Gute Vorsätze? Wir helfen beim Ausmisten."],
        ),
        # Clarence: Ausmistzeit früh im Januar (um den 10.-12.), nicht erst Ende Januar.
        _ev("januar", "Januar-Ausmistzeit", date(y, 1, 11), 5, 5, 3, jan_caption,
            "klarer Wintertag, aufgeräumter Keller oder Abstellraum, ordentlich gestapelte Kartons, kühles helles Licht",
            (["15 % Neujahrsrabatt im Januar.", "Neues Jahr, 15 % Rabatt.", "Januar ist Ausmistzeit. Mit 15 % Rabatt."]
             if JANUARY_OFFER else
             ["Januar ist Ausmistzeit.", "Gute Vorsätze? Wir helfen beim Ausmisten.", "Leichter ins neue Jahr starten."])),
        _ev("valentin", "Valentinstag", date(y, 2, 14), 7, 0, 1,
            "Valentinstag: Zusammenziehen, zwei Haushalte werden ein Zuhause. Herzlich, nicht kitschig.",
            "junges Paar trägt lachend einen Karton in eine helle neue Wohnung, Wintersonne",
            ["Zusammenziehen? Wir tragen.", "Zwei Haushalte, ein Zuhause.", "Endlich eine gemeinsame Wohnung."],
            audience="Paare, die zusammenziehen"),
        _ev("fruehling", "Frühlingsanfang", date(y, 3, 20), 19, 4, 2,
            "Frühlingsanfang und Frühjahrsputz: Licht, frische Luft, Glücksgefühle, Keller und Dachboden ausmisten.",
            "geöffnete Fenster, Frühlingssonne strömt in einen leeren, frisch gefegten Raum, blühende Zweige draußen",
            ["Frühjahrsputz für Keller und Dachboden.", "Frühling: Zeit für mehr Platz.", "Licht rein, Ballast raus."]),
        _ev("mai", "Mai und Frühsommer", date(y, 5, 1), 4, 7, 1,
            "Mai, Maiglöckchen, Übergang zum Sommer: Winterballast raus, Leichtigkeit, Platz zum Durchatmen.",
            "Strauß Maiglöckchen auf einer Fensterbank, dahinter eine helle, leere Wohnung, sonniger Maitag",
            ["Raus mit dem Winterballast.", "Frühling draußen, Ordnung drinnen.", "Der Mai bringt Platz zum Durchatmen."]),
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
    """Anlass für diesen Tag oder None.

    1. Fester Feiertag -> reiner Gruß (an jedem Wochentag).
    2. Sonst Di/Fr-Slot in einem Anlass-Fenster -> Anlass-Post.
    Rückgabe: dict mit label, caption_hint, scene, headline, greeting, audience.
    """
    hol = holidays(day.year).get(day)
    if hol:
        return {"label": hol["label"], "greeting": True, "audience": None, "caption_hint": hol["caption"],
                "scene": hol["scene"], "headline": hol["headlines"][day.year % len(hol["headlines"])]}
    if not is_post_day(day):
        return None
    for y in (day.year, day.year + 1, day.year - 1):
        for ev in _events_for_year(y):
            if not (ev["start"] <= day <= ev["end"]) or not ev["headlines"]:
                continue
            slots = [s for s in _slots(ev["start"], ev["end"]) if s not in holidays(s.year)]
            by_dist = sorted(slots, key=lambda s: (abs((s - ev["anchor"]).days), s))
            chosen = sorted(slots if ev["posts"] is None else by_dist[: ev["posts"]])
            if day not in chosen:
                continue
            n = chosen.index(day)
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
        if is_post_day(d):
            p = plan_for(d)
            if p.get("event"):
                tag = ("GRUSS " if p["greeting"] else "ANLASS ") + p["event"] + f" ({p['audience']})"
            else:
                tag = f"{p['audience']} / {p['service']}"
            print(f"{d:%a %d.%m.%Y}  {tag:62}  {p['headline']}")
        d += timedelta(days=1)
