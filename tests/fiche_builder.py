"""Builds synthetic Chamber-style dossier pages (same table structure as the real page) for tests.

Synthetic on purpose: the real page is a website, not an official act, so it is not committed. Tests marked
"real page" run only when copies exist under var/inbox/.
"""
from html import escape


def author_row_a(name, party, role="AUTEUR", key=""):
    return (f'<img src="/images/user_green.jpg"> <a href="showpage.cfm?section=/depute&language=nl&cfm=cvview.cfm?key={key}">'
            f"{escape(name)}</a> {escape(party)} <small><i>({role})</i></small>")


def author_row_b(name, party, role="AUTEUR"):
    return f'<img src="/images/user_grey.jpg"> {escape(name)}&emsp;{escape(party)}&emsp;<small><i>({role})</i></small>&nbsp;'


def sub_doc(num, kind, filed, dist, authors=(), dossier="9999", leg="55", note=None, size=50, pdf=True):
    link = (f'<a href="/FLWB/PDF/{leg}/{dossier}/{leg}K{dossier}{num}.pdf"><img src="/i.gif"></a>'
            f' <a href="/FLWB/PDF/{leg}/{dossier}/{leg}K{dossier}{num}.pdf">{num}</a>') if pdf else num
    rows = [
        f'<tr><td class="td0xs">{link} <small>&nbsp;[{size} Kb]</small></td>'
        f'<td class="td0xs">{filed} <font color="#006600">{escape(kind)} </font></td></tr>',
        f'<tr><td class="td0xs1"> Datum ronddeling</td><td class="td0xs">{dist}</td></tr>',
    ]
    for i, a in enumerate(authors):
        label = "Auteur(s)" if i == 0 else ""
        rows.append(f'<tr><td class="td0xs">{label}</td><td class="td0xs">{a}</td></tr>')
    if note:
        rows.append(f'<tr><td class="td0xs1"></td><td class="td0xs">{escape(note)}</td></tr>')
    rows.append('<tr><td class="td0xs">&nbsp;</td></tr>')
    return "\n".join(rows)


SENATE = """<tr><td class="td1x" valign="top"><b>Document Senaat </b></td><td class="td0x">
 <a href="//www.senate.be/www/?MIval=dossier&LEG=7&NR=481&LANG=nl"><img src="/i.gif"></a>&nbsp; <a href="//www.senate.be/www/?MIval=dossier&LEG=7&NR=481&LANG=nl">55S0481001</a>
 <br>OVERGEZONDEN ONTWERP <br>Zittingsperiode : 55 &nbsp;-&nbsp; Zitting : 2022/2023-0 </td></tr>
<tr><td class="td1x"><img src="/s.gif"> Indieningsdatum</td><td class="td0x">05/10/2023</td></tr>
<tr><td class="td1x" valign="top"><img src="/s.gif"> Auteur(s)</td><td class="td0x">Sénat/Senaat (AUTEUR)<br></td></tr>"""

LINKED = """<tr><td class="td1x" valign="top"><img src="/s.gif"> Gekoppeld(e)/verbonden document(en)</td>
<td class="td0x">(GEKOPPELDE DOCUMENTEN)<br><a href="/FLWB/PDF/55/3333/55K3333001.pdf">55K3333001</a> (151 Kb)</td></tr>"""


def fiche(code="55K9999", title="Test dossier about something", subdocs=None, voted="02/05/2024",
          law="15/05/2024", gazette_no="110", dossier="9999", leg="55", with_title=True, extra_header="",
          main_authors="Sénat/Senaat (AUTEUR)<br>", after_main="", senate=False, linked=False, end=True,
          status="AANGENOMEN KAMER <br> AANGENOMEN SENAAT", submitted="05/10/2023", submitted_label="Indieningsdatum",
          main_filed="24/11/2023", main_filed_label="Indieningsdatum", stage_remark="", calendar_extra=""):
    """status=None leaves the status row out; submitted=None leaves the submission-date row out. The Chamber prints
    pages without a status row whose submission-date row has an empty label (seen on 208 dossiers of legislature 56,
    e.g. 56K0001): status=None, submitted_label="", and the same date as main_filed.
    main_filed_label="" prints the main document's filing date without its label (seen once, on a Senate document of
    56K0229). stage_remark fills the row without a label that closes every stage (e.g. "VOOR ADVIES/POUR AVIS";
    79 of the 1,629 stages of legislature 56 print one, the others leave it empty). calendar_extra adds lines to the
    procedure calendar, each "dd/mm/yyyy &nbsp; LABEL <br>"."""
    subdocs = subdocs if subdocs is not None else [
        sub_doc("002", "VERSLAG", "04/04/2024", "04/04/2024",
                [author_row_b("Ann, Example", "cd&v"), author_row_a("Bea, Sample", "Ecolo-Groen", key="07108")]),
        sub_doc("003", "AMENDEMENT", "25/04/2024", "02/05/2024",
                [author_row_a("Cor, Tester", "Open Vld", key="00972"), author_row_b("Dan, Mock", "N-VA")],
                note="APRÈS RAPPORT / NA VERSLAG"),
    ]
    h4 = f"<h4><center>{title}</center></h4>" if with_title else ""
    tail = ('<p><a href="showpage.cfm?x=chrono">Chronologisch overzicht van de vergaderingen</a></p>' if end else "")
    status_row = f'<tr><td class="td1x"> </td><td class="td0x"> {status} </td></tr>' if status is not None else ""
    submitted_row = (f'<tr><td class="td1x"> {submitted_label}</td><td class="td0x"> {submitted} </td></tr>'
                     if submitted is not None else "")
    body = f"""<div id="Story"><h3><center>Parlementair Document {code}</center></h3>{h4}
<table>
<tr><td class="td0x"></td><td class="td0x"><A HREF="showpage.cfm?x=1">Volledige Fiche</A></td></tr>
{status_row}
{submitted_row}
<tr><td class="td1x"> Stemming Kamer</td><td class="td0x">{voted}</td></tr>
<tr><td class="td1x"> Datum wet</td><td class="td0x">{law}</td></tr>
<tr><td class="td1x"> Staatsblad nr.</td><td class="td0x">{gazette_no}</td></tr>
{extra_header}
<tr><td class="td1x" valign="top"><b>Document Kamer </b></td><td class="td0x">
 <a href="/FLWB/PDF/{leg}/{dossier}/{leg}K{dossier}001.pdf"><img src="/i.gif"></a>&nbsp; <a href="/FLWB/PDF/{leg}/{dossier}/{leg}K{dossier}001.pdf">{code}001</a>
 &nbsp;&nbsp;173 Kb<br>OVERGEZONDEN ONTWERP <br>Zittingsperiode : 55 &nbsp;-&nbsp; Zitting : 2023/2024-0 </td></tr>
<tr><td class="td1x"><img src="/s.gif"> {main_filed_label}</td><td class="td0x">{main_filed}</td></tr>
<tr><td class="td1x"><img src="/s.gif"> Datum ronddeling</td><td class="td0x">28/11/2023</td></tr>
<tr><td class="td1x" valign="top"><img src="/s.gif"> Auteur(s)</td><td class="td0x">{main_authors}</td></tr>
{after_main}
<tr><td class="td1x" valign="top"><img src="/s.gif"> Subdocumenten </td><td class="td0x"><table>
{''.join(subdocs)}
</table></td></tr>
{LINKED if linked else ''}
{SENATE if senate else ''}
<tr><td class="td1x" valign="top"><b>1. COMMISSIE KAMER </b></td><td class="td0x">GRONDWET (OPENBAAR)<br></td></tr>
<tr><td class="td1x"><img src="/s.gif"> Rapporteur</td><td class="td0x">Example, Ann cd&v<br></td></tr>
<tr><td class="td1x"><img src="/s.gif"> Kalender</td><td class="td0x">13/12/2023 &nbsp; IN BESPREKING <br>20/03/2024 &nbsp; AANGENOMEN <br>{calendar_extra}
<tr><td class="td1x"><b></b></td><td class="td0x">{stage_remark}</td></tr>
<tr><td class="td1x"><b>Eurovoc descriptoren</b></td><td class="td0x">ONE | TWO</td></tr>
</table>{tail}</div>"""
    return f'<html><head><meta http-equiv="Content-Type" content="text/html; charset=iso-8859-1"></head><body>{body}</body></html>'.encode("iso-8859-1", "replace")
