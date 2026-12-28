# Design

- **Cut sentences.** Stored text blocks end at column and page breaks. A sentence without end punctuation is joined with
  the first block of the same language within 6 blocks that starts as a continuation (lower case, or a number followed by
  "tegen", "voix", "en" ...), over at most 3 blocks. The joined sentence is kept only when it reads as a vote; only then
  are the continuation blocks consumed. A sentence that already states its result and count is read on only where the
  next block continues the count.
- **Closed vocabularies.** Mending and the new sentence forms list their words. No fuzzy matching: a wrong vote is worse
  than a missed one.
- **Withdrawals.** A wish or question before the verb, or a negation, condition, intention, another meeting or body or
  reading anywhere in the sentence, keeps it out.
- **Active voice** needs the committee as subject, a closed verb, a request, proposal, list or position as object and a
  printed result. "Report" is not an object: approving the report is not a vote on the matter.
- **Lettered replies.** Only subdivisions headed as replies or questions, so a speaker's initial opens none. Bounded on both sides by lettered headings; an unbounded subdivision stays unread and is said.
- **Not read**, on purpose or not yet: unnumbered withdrawals ("het amendement wordt ingetrokken" with no number),
  "withdraws all amendments except ...", withdrawals announced for later, sentences whose words the stored text scatters
  over several blocks (56K0909013 p142), and article headings the stored text corrupts ("A/rtikel 4", 56K1403002).
- **Filing limits, older heading rules left as they are:** French "(nouveaux)" headings are not read (56K1508005 pp7-8),
  "Opschrift" / "Intitulé" lines end no passage (56K1368007 p22), and a vote on a run of articles stands under the last
  heading (56K0487005 p9).
