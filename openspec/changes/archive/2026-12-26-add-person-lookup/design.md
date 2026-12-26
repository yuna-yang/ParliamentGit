## Context

Three prints name a member: the author lines of a dossier page (with the Chamber's member key in the link and a
party label), the signature lines and headings of an amendment sheet (name only, a group in brackets on a signature
line), and the annex of a plenary report (family name first). Work items 24 and 25 store them as printed and join
nothing. The Chamber's data service (`https://data.dekamer.be/opda`) lists, per body of a legislature, the persons
with a role in it and the dates of that role; every answer carries the notice "De beschikbare gegevens zijn niet
noodzakelijk up-to-date en compleet. De gegevens die in de huidige fase op deze site gepubliceerd worden, zijn
test-gegevens." (read on 2026-12-26).

## Goals / Non-Goals

Goals: one person behind each printed name, only where the evidence allows it; the outcome of every printed name
stored and shown with its reason; an independent second answer for the signatories of a sheet; plain lists on a
member page. Non-goals: scores, rankings, attendance, loyalty or cohesion figures, profiles, party aggregates, the
group presented as a current fact, any personal data beyond names, keys and the labels and dates the register prints.

## Decisions

- **Two numbers, joined by name only.** The member key of the dossier pages and the number of the register are
  different series: in legislature 56 they are equal for 129 of the 150 persons who have both and differ for 21.
  A key and a register number are one person only when exactly one person on each side bears the same full name
  (letters only, case and accents set aside). A number alone joins nobody. The page address of a person is the
  member key, or `actr_<number>` for a person only the register lists; the earlier address redirects once a key is
  printed.
- **The roster is the plenary assembly.** A person the register lists in a group and never in the plenary assembly
  has no seat to sign or vote from and is not on the roster (legislature 56: four lines under a group named "ZZZ").
- **Matching is typography only.** `people.names.match` compares letters (NFKD, case-folded, alphabetic characters
  only) of the printed name with every name form the sources print for each person of the legislature: full name in
  either order, family name alone, or initials that begin the given names with the family name. Spelling is never
  corrected; the persons that come near a name nobody has are stored as candidates and shown, never chosen. More
  than one fit is no match. The government rule runs first: a line that starts with a title of the government
  ("De minister van …, ", "Le premier ministre, ", "staatssecretaris") is the government's signature, whatever the
  name. One function serves signatures, headings and ballots.
- **Stored per printed text, not per occurrence.** The outcome depends on the text and the roster only, so one row
  per distinct text of a legislature (`PrintedName`, keyed by the SHA-256 of the text) holds the status, person,
  fit, reason, candidates, method version and origin, and how often each place prints it. `NameUse` rows tie the
  amendments to it so that a member page lists signatures without reading every amendment; a ballot is tied by its
  printed name (`proceedings.Member.name_printed`), so the vote tables are not changed. Everything is remade in one
  transaction at each run of `match_names`.
- **The cross-check shares the roster, says so.** The signature side is the PDF of the sheet; the other side is the
  dossier page, whose member key gives the person directly. Only a page line without a key is joined by name, by the
  same rules. Headings are not used (they print first names only and "c.s."). A side with a name not joined to one
  person gives no answer; fewer signatories than listed authors while some amendment of the sheet has no signature
  line read is not compared, because the signatures are then incomplete.
- **What a page says about a group.** A party text of a dossier page is shown with the dossier whose page was read
  last and the day it was read; a register line with its begin and end as printed and the day the answer was read,
  and the service's own notice. The site never says which group a person belongs to.
- **Releases.** The matches are not added to the frozen release JSON (they are remade at each run of `match_names`);
  they are in the working-copy lists and the CSV files.

## Risks / Trade-offs

- A family name alone is matched when exactly one person of the legislature has it. A former member who became a
  minister stays on the roster of the register; a heading that names only that family name on a member's amendment
  would be joined to the minister. The signature lines, which print the full name, are the base of the lists and
  the cross-check; heading names are shown on the amendments page only.
- The register is test data. It is used to say who sat in the legislature and how the register prints the name; a
  person the register omits is still on the roster when a dossier page prints the member key, and a person it lists
  wrongly would be a candidate no printed name may fit.
- A name nobody has is not joined, also when one letter differs ("Sofie De Wit" printed 21 times under amendments of
  legislature 56 is not joined to "Sophie De Wit"). That is the rule: an editor could confirm such a join, which is
  not built.
