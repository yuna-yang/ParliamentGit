"""What each cross-check asks, how each of its methods answers, what the methods share, and when they count as agreeing.
One text, shown on the page of the checks and repeated nowhere else, so the page and the code cannot drift apart."""
from __future__ import annotations

from . import facts, sittings, votes
from .pdfwords import MIN_LINE
from .rules.text import COVER_PAGES, TEXT_CHARACTERS, TEXT_LINES
from .runner import CHECKS

# Said once on the page, for every check.
SOURCES_DIFFER = ("The sources differ: the methods agree on what each source prints, and the Chamber's own documents print two different values "
                  "(the dossier page and the cover, the body and the annex of a report, the Dutch and the French column, the dossier page and a sheet, a "
                  "sheet and the register). A row has this verdict only when each value comes from a different printed source, the methods reading each "
                  "source agree on it or a second reading of that source confirms it, and the row shows each value with its source and its place. It is "
                  "neither agreement nor disagreement of the methods, and nothing is corrected by it: the site still shows what it read, and which value "
                  "is right is for a person to say.")
NOT_COMPARABLE = ("Not comparable: the first way gave no answer, or no second method could, so nothing was compared. Every such row names its reason "
                  "with a fixed key (its reason class), listed under each check below, and says it in a sentence.")

# version-bounds and document-parts cut a doubled file where the record says, without testing it (fix item PDF-8).
SECOND_COPY_PAGE = ("Of a file that holds its document twice, the page on which the second copy starts is taken from the record of the stored text, "
                    "made by the first way's reader. This check does not test it: the check of the text does, with PDFium, and shows its own verdict.")

ABOUT = {
    "version-bounds": {
        "question": "Which paragraphs of a document are the text of the bill: where does it start and where does it end?",
        "unit": "one document that prints the text (the main document, each adopted text), in dossiers read in bulk",
        "methods": [
            ("headings and closing lines", "The first way, whose answer the site shows: the headings the Chamber prints over the text and the line that closes it."),
            ("run of numbered articles", "The articles themselves: the last run of articles numbered from 1, in Dutch and in French, closed by a dating line. "
             "It starts at the headings of the first division above article 1 (\"BOEK 1\", \"HOOFDSTUK I\", \"TITRE PREMIER\" and their titles), read by their number. A code that numbers its articles by book (\"Art. 1.12\") is read too. "
             "Of several closed runs the bill is the one the King closes (\"Gegeven te\"); a treaty behind it is closed by its parties. "
             "An adopted text prints no dating line: there this way ends with the document, or before the annex behind the text."),
            ("run of recitals and requests", "Only for a committee report that prints the resolution it discussed, in place of the run of articles: the first recitals A, B, C and "
             "the requests 1, 2, 3 behind them, in Dutch and in French, up to the next numbered section of the report."),
            ("wording shared with another document", "The run of paragraphs whose wording another document of the same dossier also prints (for the main "
             "document: every adopted text). It never crosses what is printed around a text: the address of a resolution, a heading such as WETSVOORSTEL, the "
             "dating line, the order to publish the law, the signatures. Where several parts of a file hold the articles (the draft, the bill, the coordinated text), it takes the part of whose words "
             "the other document holds the largest share. Where the words at its edge are not shared (the first or last article was amended, or an annex follows), "
             "it cannot say which paragraph is the first or the last: it then gives a range, contradicts a paragraph outside it and confirms none inside it."),
            ("bookmarks of the PDF", "Government bills only: the bookmark the Chamber's typesetting leaves on the part of the file that is the bill. "
             "It gives pages, not paragraphs: all it can say is that a text starts on the first page of that part and ends somewhere inside it. "
             "Of a file that holds its document twice, only the bookmarks of the first copy are read; a file with several numbered bills gives no answer. "
             "It is therefore not counted among the methods that give the same paragraphs, and a text cut short inside the bill's pages would pass it."),
        ],
        "shares": "The first three read the same stored blocks, made by one PDF reader: a block cut wrongly misleads all three. All three stop at the "
                  "printed dating line (in a report, the first two at its next section), each recognising it by patterns of its own. The run of articles and the shared wording take the annex behind an adopted text off by the same rule (what the main document prints behind "
                  "the bill, or a page behind the last article that opens with the heading of an annex, which the first way reads too). The bookmarks come from the file itself and share nothing with the others but the file. " + SECOND_COPY_PAGE,
        "agreement": f"Agree: at least two methods give paragraphs, all of them the same first and the same last paragraph, and with a bookmark the text starts on the "
                     f"first page of the bill's part and ends inside it. There is no tolerance: 4 blocks are "
                     f"a whole article in two languages, so any difference in the first or the last paragraph is a disagreement. Where the shared wording gives a range, it is not counted among the "
                     f"methods that agree, and when no other method gives paragraphs the row cannot be compared. Within tolerance, and never agreement: only the bookmark "
                     f"answered beside the first way and the text lies on its pages; no paragraph was compared.",
    },
    "pdf-text": {
        "question": "Is the stored text of a document what its PDF holds?",
        "unit": "one document whose text is stored",
        "methods": [
            ("pdfplumber (the stored text)", "The first way: the text stored on this site, read from the PDF with pdfplumber (pdfminer.six)."),
            ("PDFium", "The same file read again with PDFium (pypdfium2), a reader written by others. It gives only the letters PDFium's own data shows "
             "to be painted, each once: it leaves out invisible letters, letters outside the page, letters a clip cuts off or painted near white or "
             "see-through where rendering the page without them changes no pixel, and a copy of a letter drawn again on the same spot. Other letters "
             "are not rendered and are kept: an opaque letter in any colour but near white is given, on a shape of its own colour or under a shape "
             "drawn after it too. One fault is known: where a letter is drawn several times at one place, PDFium gives only the first drawing, so a "
             "letter whose first drawing is not painted and a later one is can be lost from this reading although it is seen on the page (seen on "
             "slides); the row then counts it as only in the stored text."),
        ],
        "shares": "Both read the same stored file, so this checks the reading of the file, never the file. Only letters and digits are compared, without case: "
                  "the two readers differ in spaces and in whether they join a word split at a line end. The order of the lines and blocks of a page is not compared: "
                  "each stored line is looked for anywhere in the second reading of its page, so a page whose lines or columns are stored in another order than "
                  "they are read in still agrees. Text in a font that gives no letters (the stored text marks its area as not text, or the gap in a line, and PDFium "
                  "gives no letter for its glyphs) is left out of both counts, in page headers and footers too: neither reader can read it. A glyph number "
                  "that PDFium gives as a right-to-left letter, in a font for which it gives no letter for some other glyph of the file, is taken as such a "
                  "glyph. Letters PDFium does read in an area marked as not text count as letters only the second reading gives, unless the stored text "
                  "holds them in a block at that place. Of a file that holds its document twice, the second copy is not stored: PDFium's words of the two "
                  "halves must match, page against page and in their order, the halves must hold the same letters, figures and numbers, and a page with the "
                  "letters of its counterpart must have them in the same order, no page may both have numbers its counterpart lacks and lack some of them, or the row disagrees; only the first copy is compared.",
        "agreement": f"Agree: on every page both give the same letters and digits, and after the first {COVER_PAGES} pages every stored line of {MIN_LINE} letters or digits or more "
                     f"of the body stands as one run in the second reading (the cover, the page of abbreviations and the header and footer of every page are compared "
                     f"on their characters only: the file holds headings in pieces there). "
                     + ("There is no tolerance: any letter only one reader gives, and any line that does not stand as one run, is a disagreement. "
                        if not (TEXT_CHARACTERS or TEXT_LINES) else
                        f"Within tolerance: at most {TEXT_CHARACTERS:.1%} of the characters differ and at most {TEXT_LINES:.0%} of the lines do not stand as one run. ")
                     + "A line that does not stand as one run was put together otherwise than the file holds it: columns read as one line, table cells, or text "
                       "read backwards. A line that does not stand as one run where PDFium shows different letters drawn on one spot (two texts drawn over each "
                       "other) is counted apart; a document whose only differences are such lines is not comparable, and so is a document wholly in a font that "
                       "gives no letters.",
    },
    "document-facts": {
        "question": "Are the number and the date of a document, as read from the dossier page, those the document itself prints?",
        "unit": "one document of the Chamber whose text is stored",
        "methods": [
            ("dossier page", "The first way: number, filing date and distribution date as read from the Chamber's dossier page. Where the cover's "
             "date lies outside the window below, the page's dates are read a second time by a plain text search of the stored page (no HTML parser): "
             "the dates after “Indieningsdatum” and “Datum ronddeling” in the document's own part of the page."),
            ("first page of the PDF", "The number in the header of the document's first page and the date printed there, once in Dutch and once in French, "
             "and whether the page says it replaces the document distributed before (“TER VERVANGING VAN HET VROEGER RONDGEDEELDE STUK”)."),
            ("properties of the PDF file", "The document number the Chamber's typesetting writes in the file's properties (keywords)."),
        ],
        "shares": "The first page is read from the stored blocks (the same PDF reader as every stored text); the properties are read with PDFium. Neither uses "
                  "the dossier page. The text search and the parser of the dossier page read the same stored page.",
        "agreement": "The numbers must be the same. The date on the cover is taken, by this site's definition, as the document's own date (the day it was dated, "
                     "signed or printed), a different fact from the day the Chamber filed it; no published rule of the Chamber saying which it is was found. It agrees when it lies from "
                     f"{facts.COVER_BEFORE_FILING} days before the filing date up to the later of the filing and distribution dates, but at most "
                     f"{facts.COVER_AFTER_FILING} days after filing, and the row says which date it matches (on legislature 56, December 2026, the covers dated "
                     "before filing lie at most 18 days before it, the next 89 days; those dated after filing at most 64 days after it, the next 123 days). "
                     "A cover that says it replaces the document distributed before may be dated up to the latest date the page prints for it, with no "
                     f"limit of {facts.COVER_AFTER_FILING} days. Outside that window the sources differ, when the Dutch and French covers print the same "
                     "date and the text search finds the page's dates; otherwise the methods disagree. There is no tolerance. Not comparable: the document "
                     "gives neither a number nor a date in these places.",
    },
    "page-rules": {
        "question": "Does what was read from a dossier page hold together?",
        "unit": "one dossier",
        "methods": [
            ("five rules", "Documents numbered from 001 without a gap; no document filed before the submission date; none distributed before it was filed; "
             "a dossier adopted in the Chamber lists an adopted text; a law is not published before its date."),
        ],
        "shares": "One source: the dossier page as read. This is not a second reading, and no method agrees with another here. A page that breaks a rule is printed "
                  "so by the Chamber or read wrongly by this site, and only a person who opens the official page can say which; a page that breaks none is not "
                  "thereby read rightly. A second reading from the French page of each dossier is not made: those pages are not stored.",
        "agreement": "No rule is broken: every rule that could be tested holds. A rule is broken: at least one does not. A rule is tested only when the page prints "
                     "the values it needs (a law is not published before its date needs both dates; the rule about an adopted text needs a status that says adopted "
                     "in the Chamber); a rule that was not tested is shown as such and is not counted as holding. These rows are counted apart from the checks in "
                     "which methods agree.",
    },
    "change-counts": {
        "question": "How many paragraphs are unchanged, reworded, moved, removed and added between the first and the last version of a dossier?",
        "unit": "one compared dossier in one language (not those whose two versions are the same text by the document's own statement)",
        "methods": [
            ("comparison shown by the site", "The first way, whose counts the site shows. A printed note of a former number names the partner of an article. The other paragraphs are paired in one step over the whole text, in order: the most identical pairs, then the most pairs at least half alike, then the highest similarity. What is left and at least four fifths alike has moved."),
            ("second count from the stored lines", "The same definitions worked out again without any code of the first: how the stored lines are cut into paragraphs, how headings and notes are read, how alike two paragraphs are and which are paired."),
        ],
        "shares": "Both start from the same two versions, as located by the site, and from their stored text: an error in where a version starts or ends, in the language of a block, or in the text itself, is in "
                  "both: a note at the foot of a page that was not stored as one is counted alike and gives no difference, and so is a number of the text that both take for the call of a note, or two paragraphs that both take for one cut by a page. Each leaves the stored notes and the numbers that call them out by itself, and joins a paragraph that a page break cuts where it can tell that it goes on. Both follow the same definitions, so agreement says that both cut the text into the same paragraphs and arrive at the same numbers. It does not say that both made the same pairs, nor that a reader would.",
        "agreement": "Agree: the same paragraphs in both versions, and the same five counts. There is no tolerance. Two texts can be paired in several ways that are equally good by the definitions; the two ways may then "
                     "choose different ones, and this can change how many of the paragraphs left over have moved.",
    },
    "amendment-numbers": {
        "question": "Which amendments does an amendment sheet hold?",
        "unit": "one amendment sheet that was read",
        "methods": [
            ("amendment reader", "The first way: the amendments stored for the sheet."),
            ("Dutch headings in a second reading of the PDF", "The headings “Nr. 3 van …” counted in the text PDFium gives."),
            ("French headings in a second reading of the PDF", "The headings “N° 3 de …” counted in the same text."),
        ],
        "shares": "All three know a heading by its printed form (a capital N, a number and who tables the amendment, with or without “van” or “de”), each by its own "
                  "rules, so a heading of another form is missed by all. The two counts share the second reading of the file (the painted letters only, as for the check of the text; a heading on the line "
                  "after a word split at a line end starts its own line). With the first way they share the file and that form, not the reading of the file nor "
                  "the way a sheet is cut into amendments. "
                  "Of a file that holds its document twice, the record of the stored text says on which page the second copy starts, as the first way's reader "
                  "found it; this check reads the headings of both halves and leaves the second out only when they are the same as the first's.",
        "agreement": "Agree: the three lists of numbers are the same. There is no tolerance. Where the sheet prints a heading in one language in both columns, the "
                     "second counts for the other column and the row says so. The sources differ: the two columns print different numbers over one amendment, and "
                     "the first way and the second reading find the same two headings.",
    },
    "document-parts": {
        "question": "On which page of a government bill's main document do the preliminary draft, the opinion of the Council of State and the bill itself start?",
        "unit": "one main document of a government bill whose parts were marked from its printed headings",
        "methods": [
            ("printed headings", "The first way, whose answer the site uses: the headings the Chamber prints over each part (“VOORONTWERP VAN WET”, "
             "“ADVIES VAN DE RAAD VAN STATE NR. …” or “RAAD VAN STATE AFDELING WETGEVING ADVIES …”, “WETSONTWERP”), read from the stored text after the first page."),
            ("bookmarks of the PDF", "The bookmarks the Chamber's typesetting leaves on the first page of each file the document was put together from, named after "
             "the part (AVP, RVS, PRJ). It reads the names of the bookmarks and nothing of the text; of a file that holds its document twice, those of the first copy."),
        ],
        "shares": "Only the file. The headings come from the text as one PDF reader gives it, the bookmarks from the outline of the file as another reader gives it. "
                  "Three parts are compared and no more: the bookmark of the memorandum stands on the cover and not on its heading, bookmarks do not tell the commentary "
                  "on the articles from the rest of the memorandum, and those of impact analyses, coordinated texts and annexes are named in too many ways. "
                  "So this check says nothing about where the commentary on the articles starts, and nothing about committee reports. " + SECOND_COPY_PAGE,
        "agreement": "Agree: for each of the three parts both ways give the same page or pages, and a part one way does not find the other does not find either. "
                     "There is no tolerance: a part starts on the page its file starts on. A heading that numbers the next part of its kind "
                     "(“VOORONTWERP VAN WET (2)” after the first) and stands behind a bookmark of that kind, before the bookmark of any other file, is printed in the "
                     "same file: it is no difference, and the row names it.",
    },
    "sheet-signatories": {
        "question": "Which persons put an amendment sheet forward?",
        "unit": "one amendment sheet whose amendments are stored",
        "methods": [
            ("signature lines of the sheet", "The names printed under the amendments of the sheet, each joined to a person of the legislature by name: only "
             "when exactly one person fits. A line printed with a title of the government counts as the government and is joined to no member."),
            ("authors on the dossier page", "The authors the Chamber's dossier page lists for the sheet as a document: the member key on the line gives the "
             "person; a line without a key is joined by name in the same way; the line “Gouvernement/Regering” counts as the government."),
        ],
        "shares": "The two are printed apart, one in the PDF and one on the dossier page. Both rest on the roster of the legislature, and a line of the dossier "
                  "page without a member key is joined by the same rules as a signature. The names in the headings of the amendments are not used: a heading "
                  "prints the first names only and “c.s.” for the others. A side with a name that could not be joined to one person gives no answer.",
        "agreement": "Agree: the same set of persons, and the government named by both or by neither. There is no tolerance. The sources differ when the sheet and "
                     "the dossier page print different names and a second search of each, of all stored text of the sheet and of the stored page, finds the same; a "
                     "printed name that nobody in the register has is shown beside the nearest name of the register and joined to nobody. Not compared when a side "
                     "gives no answer, and also when the dossier page lists persons no signature line names while the names under an amendment of the sheet could "
                     "not be read: the signatures are then incomplete. Nothing here says who signed which amendment.",
    },
}

# The checks of the votes read in bulk have one unit per plenary sitting (crosscheck.sittings), not per dossier.
SITTING_ABOUT = {
    "vote-numbers": {
        "question": "Which votes does the report of a sitting number?",
        "unit": "one plenary sitting read in bulk",
        "methods": [
            ("vote reader", "The first way: the votes stored for the sitting, read or not, each with its stored questions (one per marker it met, "
             "and how many carry an earlier result over), whether it read a line for it in the annex, its stored form and whether it stores it annulled."),
            ("vote markers in the text of the file, and votes it states annulled", "Every marker of a vote before the first heading of the annex, read by a "
             "recogniser of its own: each line is compared without spaces, accents or capitals, and a bracketed line of two label words (“stemming” and "
             "“vote”, or “elektronische telling” and “comptage électronique”) in either order with a number is a marker. Its distinct numbers, how often each "
             "is marked, how many of those follow the question whether an earlier result also holds, the form the body states, and every sign of a vote held "
             "(the sentence of the result, that question, a block of counts) that no marker numbers. A vote that a bracketed sentence states annulled "
             "(“(Stemming nr. 43 is geannuleerd.)”, “(Le vote n° 43 est annulé.)”) is a number the body prints."),
            ("headings of the lists in the annex", "The numbers of the headings of the annex, read the same loose way: “Naamstemming” and “Vote nominatif”, "
             "or the two words of an electronic count, in either order and with any dash, then “:” and the number, and a status in brackets such as "
             "“(geannuleerd/annulé)”. Any line shaped like a heading ends a list of names. No answer when the report has no annex: it says so "
             "(“Dit verslag heeft geen bijlage”) and neither a heading of a list nor the title of an annex stands in it (some reports print that sentence "
             "and an annex all the same)."),
        ],
        "shares": "All three read the stored file of the report. The second and third count read it as plain text with a recogniser of their own, written apart "
                  "from the first way: no HTML parser, no paragraph, no pattern and no list of labels in common, only the Chamber's words. A vote printed with "
                  "words neither recogniser knows is missed by both; a sign of a vote held that no marker numbers is listed.",
        "agreement": "Agree: the lists of numbers are the same (two when the report has no annex); for each vote the reader stores as many markers, and as many "
                     "carried over, as the body prints, a line in the annex where the annex heads it, the form the body or the annex states, and the status "
                     "annulled where the body or the annex states it; the numbers run from 1 to the highest "
                     f"without a gap (an annulled vote printed in the annex or stated annulled in the body is no gap; the series is checked up to {votes.MOST:,}, and a "
                     "number above it disagrees on its own); and no sign of a vote is left without a number. There is no tolerance.",
    },
    "vote-totals": {
        "question": "For each vote: what does each place of the report print, and do the body and the annex print the same?",
        "unit": "one plenary sitting read in bulk; an annulled vote is not compared on figures; a vote not read is compared only on what the reader kept "
                "of it and is not counted as a vote compared",
        "methods": [
            ("vote reader: the figures it stored (at the vote, in the annex, and the ballots counted per answer)",
             "The first way: for each vote the status it stores (taken, annulled, quorum not reached), the counts and total printed at the vote, the members "
             "who took part (where the stored row states them: after a block of counts the stored total does not say whether that sentence was printed, and a "
             "figure of the second reading is then compared with that total), the counts printed in the annex and the stored ballots counted per answer "
             "(none where it stores that the names are not printed)."),
            ("counts printed at the vote, second reading", "After the marker in the text of the file: the figures after “Ja/Oui”, “Nee/Non”, "
             "“Onthoudingen/Abstentions” and “Totaal/Total”, the sentence of an electronic count or its green lights (“Er branden 53 groene lichtjes”), and, in "
             "the lines right after the vote, the members who took part (“65 leden hebben deelgenomen aan de stemming”) and the statement that the quorum "
             "was not reached; whether the body or the annex states the vote annulled."),
            ("counts and names printed in the annex, second reading", "The figures printed with the list of names (after the sentence that the detail of the "
             "vote is not available, where one is printed), and the names between the labels counted by their commas. No answer when the report has no annex."),
        ],
        "shares": "All read the stored file. Each place of the report is read twice, by the reader and by the second reading, so a figure that both give is a "
                  "figure the report prints there; neither can find a name that is misprinted, nor a member recorded under the wrong answer by the Chamber.",
        "agreement": "Agree: for every vote compared, both readings give the same status and the same figures at every place that prints them (a figure one gives "
                     "and the other does not is a difference), the ballots are the names counted, and the body and the annex print the same counts, the total "
                     "is their sum and the members who took part are the total. Where the two readings agree on every place and only the body and the annex "
                     "differ (as the reader also stores), the sources differ: both printed values are shown and nothing is corrected. There is no tolerance.",
    },
}

# Named reason_words, not reasons: the rows of totals carry "reasons", the classes counted, and are merged with these.
for _kind, _about in ABOUT.items():  # the reason classes come from each check's rules file, so the page and the code cannot drift apart
    _about["reason_words"] = list(CHECKS[_kind].REASONS.items())
for _kind, _about in SITTING_ABOUT.items():
    _about["reason_words"] = list(sittings.REASONS[_kind].items())
