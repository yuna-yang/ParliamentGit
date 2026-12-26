# Licence of the data

The publisher of Parliament Git offers the site's **own compilation of the data** under the
[Creative Commons Attribution 4.0 International licence (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/),
chosen on 25 December 2026. You may copy, share and adapt it for any purpose, including commercially, if you give
credit, link the licence and say whether you changed anything. The licence text at that address is what counts;
this file only says what it is applied to.

## What it covers

What this project made out of the official sources, wherever it is offered (the CSV files and the data dictionary
on `/downloads/`, the JSON interface under `/api/v1/`, the Atom feeds, the frozen releases):

- the selection and structure of the records (dossiers, documents, calendar lines, text versions, roll calls, ballots, recorded changes, the roster of a legislature);
- the joins of printed names to persons made by software, with their reasons;
- the anchors given to paragraphs, and the versions of a text located by software or declared by an editor;
- the links an editor made between records, with the passages quoted for them;
- the comparisons and counts computed from the texts.

Credit: name "Parliament Git", give the address of the page or file and the day you took it, and cite the official
document for what it says. A single paragraph, change or vote has a "cite" control on its page.

## What it does not cover

- **The official documents themselves.** Bills, amendments, reports, adopted texts and the plenary reports are
  official acts of the Belgian Chamber of Representatives. Official acts of the authorities carry no copyright in
  Belgium, so no licence is needed for them and none can be granted here. The rule was read in article 8, § 2, of the
  Copyright Act of 30 June 1994 in WIPO's English translation ("Copyright shall not subsist in official acts of the
  authorities"); copyright law moved to Book XI of the Code of Economic Law on 1 January 2015, where a secondary
  source places the same rule at article XI.172, § 2. That article was not opened when this file was written. The
  documents of the Chamber remain the authority: the records here are a reading of them, made by software unless a
  record says otherwise, and can contain errors of reading.
- **The Chamber's website.** Its pages and files are not redistributed by this repository (`var/` is not committed).
- **The code.** The source code in this repository is not covered by this file. The repository holds no licence
  file for the code yet; until its owner adds one, no permission to reuse the code is given by this file.
- **Third-party files in the repository**, which keep their own licences (`reader/static/reader/vendor/README.md`,
  `reader/static/reader/island/README.md`).
- **Names of persons.** Members of the Chamber appear only as official documents print them, on author lines,
  under amendments and under roll calls. Data protection law applies to their reuse whatever the copyright licence says.
  Since work item 26 (the person lookup) software joins a printed name to one person of the legislature when exactly
  one person has that name, and stores the result as matched by software, not checked by an editor. For that it keeps,
  per person, only the names as printed, the Chamber's own keys (the member key of its dossier pages and the number of
  its data service, data.dekamer.be) and the seats and political groups that service prints, with their dates, as
  printed. No date or place of birth, address, telephone, e-mail, photograph, form of address, sex, language group or
  profession is read into the site's tables, shown or published, even where a source offers it. The service's answers
  themselves are kept whole, byte for byte, as the stored copy each line points to (like every stored copy, they are
  not published by the site). Besides names, keys and dates they carry fields the site never reads: on every line of a
  seat or a group a language code (N or F; for a seat in the plenary assembly, the member's language group), a date
  the service names `prestationDate`, chair and rank numbers and codes for why a mandate ended. The 18 answers stored
  on 2026-12-26 hold no date of birth, address, telephone, e-mail or photograph. The data service says of its own data that they are
  test data, not necessarily complete or up to date: what it prints is offered as what it printed on the day it was
  read, not as a fact about a person.

## Another deployment

The licence shown by a running site comes from `DATA_LICENCE_NAME` and `DATA_LICENCE_URL` (see `.env.example`).
Someone who runs this software for their own collection chooses their own licence there; this file speaks for the
publisher of Parliament Git only.
