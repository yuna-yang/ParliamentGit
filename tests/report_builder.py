"""Builds a synthetic plenary report with the same paragraph structure as the Chamber's Word export."""
from html import escape


def p(text, cls="MsoNormal"):
    return f'<p class={cls}><span lang=NL>{escape(text)}</span></p>'


def fr(text):
    return p(text, "NormalFR")


def nl(text):
    return p(text, "NormalNL")


def counts(yes, no, abstain, total=None, french_first=False):
    total = yes + no + abstain if total is None else total
    rows = [("Ja", yes, "Oui"), ("Nee", no, "Non"), ("Onthoudingen", abstain, "Abstentions"), ("Totaal", total, "Total")]
    return "".join(p(b if french_first else a) + p(str(n)) + p(a if french_first else b) for a, n, b in rows)


def vote(number, yes, no, abstain, outcome_nl="Bijgevolg is het amendement verworpen.", subject=None, total=None, french_first=False):
    out = ""
    if subject:
        out += fr(f"Vote sur {subject[0]}") + nl(f"Stemming over {subject[1]}")
    out += p("Begin van de stemming / Début du vote.") + p(f"(Stemming/vote {number})") + counts(yes, no, abstain, total, french_first)
    return out + fr("En conséquence, c'est décidé.") + nl(outcome_nl)


def carried(number, subject, outcome_nl="Bijgevolg is het amendement verworpen."):
    return (fr(f"Vote sur {subject[0]}") + nl(f"Stemming over {subject[1]}")
            + fr("Peut-on considérer que le résultat du vote précédent est valable pour celui-ci? (Oui)")
            + nl("Mag de uitslag van de vorige stemming ook gelden voor deze stemming? (Ja)")
            + p(f"(Stemming/vote {number})") + fr("En conséquence, l'amendement est rejeté.") + nl(outcome_nl))


def item(number, title_fr, title_nl, ref, body):
    return f"<h2>{number} {escape(title_fr)} ({ref})</h2><h2>{number} {escape(title_nl)} ({ref})</h2>" + body


def annex(number, yes=(), no=(), abstain=(), yes_count=None):
    out = p(f"Vote nominatif - Naamstemming: {number:03d}")
    for label_fr, label_nl, names, n in (("Oui", "Ja", yes, yes_count), ("Non", "Nee", no, None), ("Abstentions", "Onthoudingen", abstain, None)):
        out += p(label_fr) + p(f"{len(names) if n is None else n:03d}") + p(label_nl)
        if names:
            out += p(", ".join(names))
    return out


YES = ["Peeters Ann", "De Smet Bea", "De Smet Carl"]
NO = ["Tester Cor", "Janssens Eva"]
ABST = ["Mock Dan"]


def report(items=None, annexes=None, sitting=77, date_line="Donderdag 2 mei 2024", criv=True, tail=""):
    items = items if items is not None else (
        item(5, "Amendements réservés au projet de test", "Aangehouden amendementen op het testontwerp", "9999/1-3",
             fr("On me signale que M. Mock a retiré son amendement n° 2.")
             + vote(1, 3, 2, 1, subject=("l'amendement n° 1 de Cor Tester à l'article 3. (9999/3)", "amendement nr. 1 van Cor Tester op artikel 3. (9999/3)"))
             + carried(1, ("l'amendement n° 3 de Cor Tester à l'article 4. (9999/3)", "amendement nr. 3 van Cor Tester op artikel 4. (9999/3)")))
        + item(6, "Ensemble du projet de test", "Geheel van het testontwerp", "9999/1",
               nl("6.01 Bea De Smet (Groen): Mevrouw de voorzitster, ik zal mijn stem verklaren.") + nl("Dit is de rest van de toespraak.")
               + vote(2, 5, 0, 1, outcome_nl="Bijgevolg neemt de Kamer het wetsontwerp aan.", french_first=True))
        + item(7, "Autre projet", "Ander ontwerp", "1234/1", vote(3, 1, 0, 0, outcome_nl="Bijgevolg neemt de Kamer het wetsontwerp aan.")))
    annexes = annexes if annexes is not None else (
        annex(1, YES, NO, ABST) + annex(2, YES + NO, (), ABST) + annex(3, ["Peeters Ann"]))
    head = (fr("Séance plénière") + fr("du") + fr("Jeudi 2 mai 2024") + fr("Soir") + fr("van") + fr(date_line) + fr("Avond")
            + nl("De vergadering wordt geopend om 20.17 uur.") + "<h1>Naamstemmingen</h1><h1>Votes nominatifs</h1>")
    close = p(f"De bijlage is opgenomen in een aparte brochure met nummer CRIV 55 PLEN {sitting} bijlage.") if criv else p("De vergadering is gesloten.")
    html = f"<html><head><meta charset=windows-1252></head><body>{head}{items}{close}<h1>DETAIL DES VOTES NOMINATIFS</h1><h1>DETAIL VAN DE NAAMSTEMMINGEN</h1>{annexes}</body></html>{tail}"
    return html.encode("windows-1252")
