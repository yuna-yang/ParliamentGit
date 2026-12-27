## Context

The reader works on stored blocks. The local database holds texts of extractor `pdftext-0.2` (485 reports) and
`pdftext-0.4` (16); the branch has a newer extractor, but stored texts are not rebuilt in this change.

## Decisions

1. **Heading rule by components.** A title is the discussion of the articles when it is "(artikel(s)gewijze
   (toelichting en) bespreking | bespreking van de artikelen | bespreking van het enig artikel | discussion des
   articles | ...) [(en|et|dash) (stemming(en)|vote(s))]", or a bare "bespreking/discussion ... stemming(en)/vote(s)".
   A title that opens with a word for discussion or vote and names a vote is a voting part; its article headings (if
   any) follow no established text unless the title is bare. The article 82.1 meeting is a voting part of that kind:
   it works on the adopted text, whose numbering the report does not state.
2. **Two headings with the same numeral within three blocks are one part**, of the stronger kind (discussion, then
   votes, then other). This joins a misspelled Dutch heading ("BESRPEKING") to its French one.
3. **Grammar: subject, auxiliary, participle.** The subject starts the sentence (after a connector or an item label)
   with a determiner or a votable noun; between the auxiliary and the participle no clause marker may stand; before the
   participle no modal verb or conditional; quoted spans are set aside; comma-enclosed relative clauses are set aside
   for these two tests. Past tense counts only with a printed count or a vote by name, and never with a year or a
   mention of a first reading or the plenary.
4. **Strict gate outside voting parts.** Result formula (unanimity, counts, vote by name) or withdrawal of numbered
   amendments, and not inside an open quotation. Checked on all 501 reports: every narrative sentence that was counted
   before fails the gate, and the real committee votes printed outside voting parts pass it.
5. **No new section or vote kind, no migration.** A vote outside a voting part is stored under its "other" section;
   votes before the first heading under an "other" section without a heading. The Discussion page lists such sections.
6. **`BASIS_VERSION` stays**: the rules of `report_basis` are unchanged; which parts take them is the reader's, under
   `reports-0.3`.

7. **Dotted article numbers in reports only.** Two large reports on bills that write codes printed no passage at all.
   The shared heading reader takes such numbers only when the report reader asks (`dotted=True`), so main documents,
   comparisons and `passages-0.1` stay as they are.
8. **Committee opinions.** A report that only gives an opinion on a budget section prints one vote, in the active
   voice; that one form is read.

## Risks

- A vote printed in the active voice otherwise (requests for hearings and written opinions) is not read.

- A sentence printed over two columns or pages is still not recognised (stated on the page).
- Letter-spaced text from the old extractor ("Ar t ikel 13 8 wor d t a ang eno m en") stays unread until the texts
  are rebuilt.
- Article headings inside a general discussion (1403002, the minister's replies) stay unread and noted: the report
  does not mark where such a passage ends.
