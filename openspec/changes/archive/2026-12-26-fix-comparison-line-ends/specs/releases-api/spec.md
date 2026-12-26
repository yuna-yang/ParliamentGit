# Spec Delta

## MODIFIED Requirements

### Requirement: Comparison pinned to a release
For a release that holds two or more text versions, the system SHALL serve a comparison and the detail of one change at an address under the release, with the same parameters as the working comparison, computed only from the texts frozen in the release. The page SHALL say that the texts are frozen and the marking is made by the running comparison software. A release holds each paragraph without its printed line ends: the comparison under a release SHALL NOT read anything from line ends, SHALL compare a word broken at a line end and a heading printed inside a block as they stand in the frozen paragraphs, and its page SHALL say so and that the working comparison can show fewer changes. The working comparison SHALL show that address when the latest release of the dossier holds exactly the texts compared, read from the same stored copies of the PDFs, including each document whose statement makes a text the text of a compared version, and the working comparison read nothing from the line ends of the stored text; it SHALL NOT show it otherwise.

#### Scenario: Working copy changed afterwards
- **WHEN** the text of a version is changed after release 1 was published
- **THEN** the comparison under release 1 still shows the frozen wording, and the working comparison no longer offers release 1 as its permanent link

#### Scenario: Release without versions
- **WHEN** a release holds fewer than two text versions
- **THEN** its comparison address answers "not found" with an explanation

#### Scenario: Another copy of a PDF stored since
- **WHEN** the paragraphs compared equal the frozen ones but a PDF they were read from is now stored with another digest than the release recorded
- **THEN** the working comparison does not offer the release as its permanent link

#### Scenario: Working comparison read a line end
- **WHEN** the latest release holds exactly the texts compared, and the working comparison did not mark a word because it is broken at a stored line end
- **THEN** the working comparison does not offer the release as its permanent link, and the comparison under the release marks that word

#### Scenario: Released material after a change of the comparison software
- **WHEN** the comparison software is replaced by a version that reads line ends
- **THEN** the JSON of every release is the same bytes as before, and the rows and marking of the comparison under a release are the same as before

### Requirement: The working copy carries the stored change counts
The working copy of a dossier SHALL list its current stored change counts: language, the two versions compared, the four counts and how many of the reworded differ only in their article number, how many words broken at a line end were set aside and in how many places a block was divided at a heading, whether the text is the same by statement, the reason when it could not be counted, the versions of the code that counted and the time of the count. A dossier without current counts SHALL have an empty list.

#### Scenario: Counted dossier
- **WHEN** the working copy of a dossier with stored counts is requested
- **THEN** it holds one entry per language with the counts, the two figures read from the line ends and the keys of the two versions
