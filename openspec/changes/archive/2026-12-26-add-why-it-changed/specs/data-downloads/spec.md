## ADDED Requirements

### Requirement: Files of the passages and of the committee vote sentences
The downloads SHALL offer a file with one row per stored passage (dossier, document, its type, part, part heading, reading, language, heading and articles as printed, whether only the ends of a range are listed, whose numbering it follows and why, pages, anchors, the path of its page, reader version) and a file with one row per vote sentence of a committee report (the sentence as printed, what it names first, the heading and articles it stands under, page, anchor, reader version), each with origin "software" and the source columns of its PDF. Neither file SHALL say that a passage led to a change or derive a result from a sentence.

#### Scenario: Rows
- **WHEN** the passages file is asked for
- **THEN** it has one row per stored passage, each with origin "software" and the digest of its PDF
