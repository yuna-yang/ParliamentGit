## Decisions

**One document at a time, outside `import_case`.** A case import is all-or-nothing for the dossier, which is right when an editor curates five files and wrong for 1,275 PDFs of unknown shape: one scanned PDF would deny a dossier all its texts. The text step therefore stores each document in its own transaction (text, blocks, and the XML of the dossier's texts rebuilt so cross-references stay consistent). It reuses `acquire`, the PDF parser and the XML builder; no second extraction path exists.

**No import run is recorded.** A stored text already names its extractor version and its snapshot. Import runs keep their meaning "an import of the dossier from its sources list", so "any run that read something other than the page" still identifies a case-file dossier, and the bare existence of a text no longer does.

**Which documents.** Chamber documents that are the main document, or whose printed type label starts with `AANGENOMEN TEKST` or `ARTIKELEN` (articles adopted at first vote, in plenary, in second reading), in dossiers that list at least one of the latter. Labels are compared as printed on the Dutch page. Senate documents are left out: the Senate's site refuses scripts.

**Archive first.** If a snapshot of the PDF's address exists and its bytes are a PDF, the text is extracted from the archive without a request. This makes an interrupted run, and a later extractor version, cost no requests. A saved answer that is not a PDF (a maintenance page) is not reused; the address is requested again.

**Size.** A document the page lists as larger than the fetch limit is not requested. The limit stays at 8 MB.

**Stop rules.** Failed requests in a row, and answers in a row that are not PDF files. A PDF that came back, readable or not, shows the site serves documents and resets both; a run of scanned documents is not a site in trouble. Outcomes that made no request change neither count.

**A damaged archived PDF** is asked for again only with `--refetch-unreadable`: a scan must not be requested on every run, and snapshots are never changed.

**Two writers.** The storing transaction locks the dossier row before it rechecks and writes; a page import locks the same row when it updates the dossier. On SQLite, which has one write lock for the file, transactions are opened in IMMEDIATE mode so a second writer waits for the busy timeout instead of failing when it first writes after reading (reproduced by the reviewer: every overlapping text run stopped with "database is locked" before the change, none after).

**An editor takes over.** A case import removes the texts its file does not name. Without this, references in the editor's documents would resolve, or not, depending on whether the bulk text step had run.

## Not done here

Text versions and comparison; amendment sheets, reports and other documents; dossiers without an adopted text; a re-fetch of a PDF that changed at the site after it was archived (official documents are not expected to change; errata are separate documents).
