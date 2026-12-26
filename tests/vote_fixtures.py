"""Builds synthetic plenary reports in the layouts of legislature 56, and the list of sittings, with the paragraph
structure of the Chamber's files (measured on 15 reports on 2026-12-26). Nothing here is an official file."""
from html import escape

from .report_builder import ABST, NO, YES, fr, nl, p

LABELS = (("Ja", "Oui"), ("Nee", "Non"), ("Onthoudingen", "Abstentions"), ("Totaal", "Total"))
BEGIN = (p("Begin van de stemming / Début du vote.") + p("Heeft iedereen gestemd en zijn stem nagekeken? / Tout le monde a-t-il voté et vérifié son vote?")
         + p("Einde van de stemming / Fin du vote.") + p("Uitslag van de stemming / Résultat du vote."))


def heading(number, title_nl, title_fr, layout="old", anchor=""):
    """The two lines of an agenda heading, Dutch first as legislature 56 prints them."""
    mark = f'<a name="{anchor}"></a>' if anchor else ""
    if layout == "new":
        return f"<p class=Titre2NL>{mark}{number} {escape(title_nl)}</p><p class=Titre2FR>{number} {escape(title_fr)}</p>"
    return f"<h2>{mark}{number} {escape(title_nl)}</h2><h2>{number} {escape(title_fr)}</h2>"


def section(title_nl, title_fr, layout="old"):
    if layout == "new":
        return f"<p class=Titre1NL>{escape(title_nl)}</p><p class=Titre1FR>{escape(title_fr)}</p>"
    return f"<h1>{escape(title_nl)}</h1><h1>{escape(title_fr)}</h1>"


def block(yes, no, abstain, total=None, french_first=False):
    total = yes + no + abstain if total is None else total
    return "".join(p(b if french_first else a) + p(str(n)) + p(a if french_first else b) for (a, b), n in zip(LABELS, (yes, no, abstain, total)))


def group_block(rows):
    """A block in three columns (Dutch language group, everyone, French language group): rows of three numbers."""
    return p("N") + p("Tot.") + p("F") + "".join(p(a) + "".join(p(str(n)) for n in row) + p(b) for (a, b), row in zip(LABELS, rows))


def question(text_nl, text_fr):
    return nl(f"Stemming over {text_nl}") + fr(f"Vote sur {text_fr}")


def taken(number, yes, no, abstain, outcome=("Bijgevolg is het amendement verworpen.", "En conséquence, l'amendement est rejeté."), total=None, counts=None):
    return BEGIN + p(f"(Stemming/vote {number})") + (counts if counts is not None else block(yes, no, abstain, total)) + result(*outcome)


def result(text_nl, text_fr):
    return (nl(text_nl) if text_nl else "") + (fr(text_fr) if text_fr else "")


def carried(number, of=None, outcome=("Bijgevolg is het amendement verworpen.", "En conséquence, l'amendement est rejeté."), ask=True):
    """A marker without counts. of: the vote the question names ("stemming 9"); None for "de vorige stemming"."""
    asked = ""
    if ask:
        asked = (nl(f"Mag de uitslag van {'de vorige stemming' if of is None else f'stemming {of}'} ook gelden voor deze stemming? (Ja)")
                 + fr(f"Peut-on considérer que le résultat du vote {'précédent' if of is None else of} est valable pour celui-ci? (Oui)"))
    return asked + p(f"(Stemming/vote {number})") + result(*outcome)


def counted(number, yes, yes_fr=None, outcome=("Bijgevolg neemt de Kamer het verzoek aan.", "En conséquence, la Chambre adopte la demande.")):
    """An electronic count: supporters are counted, no names are printed."""
    return (p(f"(Stemming/vote {number})") + nl(f"Uitslag van de telling: {yes} leden hebben JA geantwoord.")
            + fr(f"Résultat du comptage: {yes if yes_fr is None else yes_fr} membres ont répondu OUI.") + result(*outcome))


def names(number, yes=(), no=(), abstain=(), old=False, printed=None, french_first=False):
    """The list of names of one vote in the annex. printed: {answer: count} to print another count than the names."""
    out = p(f"Vote nominatif - Naamstemming: {number:03d}" if old else f"Naamstemming - Vote nominatif: {number}")
    for key, (a, b), listed in zip(("yes", "no", "abstain"), LABELS, (yes, no, abstain)):
        count = (printed or {}).get(key, len(listed))
        out += p(b if french_first else a) + p(f"{count:03d}" if old else str(count)) + p(a if french_first else b)
        if listed:
            out += p(", ".join(listed))
    return out


def count_line(number, yes):
    return p(f"Elektronische telling – comptage électronique: {number}") + p("Ja") + p(str(yes)) + p("Oui")


def toc(lines):
    return "".join(f"<p class=som{1 + i % 3}>{escape(line)}</p>" for i, line in enumerate(lines))


def report56(body, annex="", *, layout="old", sitting=80, date_line="Donderdag 4 december 2025", part="Namiddag", criv=True, with_annex=True, tail=""):
    head = fr("Séance plénière") + nl("Plenumvergadering") + fr("du") + fr("Jeudi 4 décembre 2025") + fr("Après-midi") + nl("van")
    head += (nl(date_line) if date_line else "") + nl(part) + nl("De vergadering wordt geopend om 14.17 uur en voorgezeten door de heer Test.")
    if layout == "new":  # a cover and a table of contents that repeats every heading, the annex heading included
        head = (p("KAMER VAN VOLKSVERTEGENWOORDIGERS") + toc(["Naamstemmingen", "Votes nominatifs"] + [f"Punt {n} van de agenda" for n in range(70)]
                                                             + ["DETAIL VAN DE NAAMSTEMMINGEN", "DÉTAIL DES VOTES NOMINATIFS"]) + head)
    close = (p(f"De bijlage is opgenomen in een aparte brochure met nummer CRIV 56 PLEN {sitting:03d} bijlage.") if criv
             else p("Dit verslag heeft geen bijlage." if not with_annex else "De vergadering is gesloten."))
    annex_part = ""
    if with_annex:
        titles = (("Detail van de naamstemmingen", "Détail des votes nominatifs") if layout == "new"
                  else ("DETAIL VAN DE NAAMSTEMMINGEN", "DETAIL DES VOTES NOMINATIFS"))
        annex_part = section(*titles, layout=layout) + annex
    html = (f"<html><head><meta charset=windows-1252></head><body>{head}{section('Naamstemmingen', 'Votes nominatifs', layout)}{body}{close}"
            f"{annex_part}</body></html>{tail}")
    return html.encode("windows-1252")


AMENDMENT_1 = ("amendement nr. 1 van Cor Tester op artikel 3. (1550/8)", "l'amendement n° 1 de Cor Tester à l'article 3. (1550/8)")
AMENDMENT_3 = ("amendement nr. 3 van Cor Tester op artikel 4. (1550/8)", "l'amendement n° 3 de Cor Tester à l'article 4. (1550/8)")
ADOPTED = ("Bijgevolg neemt de Kamer het wetsontwerp aan. Het zal aan de Koning ter bekrachtiging worden voorgelegd. (1550/9)",
           "En conséquence, la Chambre adopte le projet de loi. Il sera soumis à la sanction royale. (1550/9)")
REMARK = "(Mevrouw Bea De Smet heeft zoals haar fractie gestemd.)"


def standard(layout="old", old_annex=False, **kw):
    """A sitting with five votes: an amendment (and a second amendment the result is applied to), a whole text with a
    printed note about a member's vote, a motion closing an interpellation, an electronic count, and a vote under a
    heading that prints two dossier numbers."""
    body = (
        heading(12, "Aangehouden amendementen op het wetsontwerp houdende een test (1550/1-8)",
                "Amendements réservés au projet de loi portant un test (1550/1-8)", layout, "_Toc12")
        + question(*AMENDMENT_1) + taken(1, 3, 2, 1)
        + question(*AMENDMENT_3) + carried(1)
        + heading(13, "Geheel van het wetsontwerp houdende een test (1550/8)", "Ensemble du projet de loi portant un test (1550/8)", layout, "_Toc13")
        + nl("13.01 Bea De Smet (Groen): Mevrouw de voorzitster, ik zal mijn stem verklaren.")
        + taken(2, 5, 0, 1, outcome=ADOPTED) + p(REMARK) + nl("Reden van onthouding? (Nee)")
        + heading(14, 'Moties ingediend tot besluit van de interpellatie van mevrouw Eva Janssens over "de test" (nr. 62)',
                  'Motions déposées en conclusion de l\'interpellation de Mme Eva Janssens sur "le test" (n° 62)', layout, "_Toc14")
        + taken(3, 4, 2, 0, outcome=("De eenvoudige motie is aangenomen. Bijgevolg vervalt de motie van aanbeveling.",
                                     "La motion pure et simple est adoptée. Par conséquent, la motion de recommandation est caduque."))
        + heading(15, "Verzoek om advies aan de Raad van State", "Demande d'avis au Conseil d'État", layout, "_Toc15")
        + counted(4, 4)
        + heading(16, "Wetsontwerp over het eerste (1551/3) en wetsvoorstel over het tweede (1552/2)",
                  "Projet de loi sur le premier (1551/3) et proposition de loi sur le second (1552/2)", layout, "_Toc16")
        + taken(5, 6, 0, 0, outcome=("Bijgevolg neemt de Kamer het wetsontwerp aan.", "En conséquence, la Chambre adopte le projet de loi.")))
    annex = (names(1, YES, NO, ABST, old=old_annex) + names(2, YES + NO, (), ABST, old=old_annex) + names(3, YES + ABST, NO, (), old=old_annex)
             + count_line(4, 4) + names(5, YES + NO + ABST, old=old_annex))
    return report56(body, annex, layout=layout, **kw)


def sitting_list(rows, legislature=56, table=True):
    """rows: (number, day and part, Dutch date, state of the report). The list prints the newest sitting first."""
    out = ""
    for number, day, when, status in rows:
        out += f"""<TR valign="top"><TD CLASS="TD1"><img src="/images/bullet_10.gif"><A HREF="/doc/PCRI/pdf/{legislature}/ip{number:03d}.pdf">{number:04d}</A></TD>
            <TD CLASS="TD1"><I style="color: 999999;">{day}  </TD><TD CLASS="TD1"> {when}   </TD>
            <TD align="center" CLASS="TD1"><a href="/doc/PCRI/pdf/{legislature}/ip{number:03d}.pdf" title="Gedrukte brochure">pdf</a>&nbsp;&nbsp;
              <a href="/doc/PCRI/html/{legislature}/ip{number:03d}x.html" title="Kopieervriendelijke HTML versie">text</a>&nbsp;</TD>
            <TD CLASS="TD1"><I style="color: 999999;">{status}                    </i>&nbsp;<A HREF="/doc/PCRI/pdf/{legislature}/ip{number:03d}a.pdf">Bijlage</A></TD></tr>"""
    lst = f'<TABLE WIDTH="100%" id="lst">{out}</TABLE>' if table else "<p>Even geduld.</p>"
    return f"<!DOCTYPE html><html><head><title>Integrale verslagen</title></head><body><table><tr><td>menu</td></tr></table>{lst}</body></html>".encode("iso-8859-1")
