# text-compare Specification

## Purpose
TBD - created by archiving change add-compare. Update Purpose after archive.

## Requirements

### Requirement: Editor-declared text stages
For a dossier imported from a case file, a version of the bill's text SHALL exist only as declared in the manifest: a run of blocks of an imported document, or a pointer to an earlier stage. Import SHALL stop when a declared run does not exist, a key repeats, a pointer names a stage not declared before it, or the evidence block of a pointer does not contain a resolved reference to the document of the stage it points to, either as a whole or to a page of that stage. For a dossier read in bulk, versions are those found by software (see detected-versions).

#### Scenario: Pointer without evidence
- **WHEN** a stage is declared the same as another but its evidence block does not refer to that stage's document
- **THEN** import stops and no stage is stored

#### Scenario: Pointer by whole-document reference
- **WHEN** the evidence block says the text is identical to the text adopted by the committee "(DOC 55 3469/004)" and the target stage is in document 004
- **THEN** the pointer is accepted

### Requirement: Deterministic word-level comparison
The system SHALL compare two versions in one language by aligning paragraphs and then comparing words, giving the same result for the same input. Paragraphs SHALL be paired in one alignment of the whole text, in order: of all ways to pair them without crossing, the one with the most identical pairs, then the most pairs whose words are at least half alike, then the highest similarity in all. Similarity SHALL be twice the longest sequence of words both paragraphs hold in order, by the words of both. The number of a division ("HOOFDSTUK 2") SHALL be joined to its title before the alignment, and a division SHALL be judged by its title, not by its number or note. Changed numbers, punctuation, negations and accents SHALL be reported. A hyphen SHALL be ignored only between two letters or after a letter at the end of a word; a hyphen between digits or standing alone SHALL be compared. Differences consisting only of the style of quotation marks or apostrophes, of spacing (also between the letters of a word), of letter case, of the Unicode encoding of the same character, or of invisible soft hyphens SHALL NOT be reported. Before alignment, in both versions alike, an article number printed on a line of its own SHALL be joined to the following paragraph, also when it carries the note of its former number ("vroeger art.", "ancien art.") or that it is new ("nieuw", "nouveau"), and a paragraph ending without closing punctuation SHALL be joined to a following paragraph that starts with a lower-case letter. Blocks whose language could not be determined SHALL be part of the text in every language.

#### Scenario: A number changes
- **WHEN** "dertig dagen" becomes "zestig dagen"
- **THEN** "dertig" is marked removed and "zestig" added, and the surrounding words are unmarked

#### Scenario: Word split at a line end
- **WHEN** one version reads "iden-tique" because of a line break and the other "identique"
- **THEN** no change is reported

#### Scenario: Range of numbers
- **WHEN** "artikelen 10-12" becomes "artikelen 1012"
- **THEN** a change is reported

#### Scenario: Inserted paragraph
- **WHEN** the later version has a paragraph the earlier one lacks
- **THEN** that paragraph is shown as added and the paragraphs around it stay paired

#### Scenario: Paragraph cut by a page break
- **WHEN** one printing cuts a paragraph at a page break, the software can tell that it goes on, and the other prints it whole
- **THEN** no paragraph is reported as added or removed for that reason

#### Scenario: Centred article number
- **WHEN** an article number is set across both columns and its language cannot be determined
- **THEN** it is part of the Dutch and of the French text, and a change of that number is reported

#### Scenario: Heading of a renumbered article
- **WHEN** the adopted text prints "Art. 4 (vroeger art. 3)" on a line of its own above the article
- **THEN** the heading is part of that article's paragraph and is not reported as an added paragraph

#### Scenario: A list that stands elsewhere
- **WHEN** two identical paragraphs move from the end of the text to its beginning, and three identical and two reworded paragraphs keep their order
- **THEN** the three are unchanged and the two reworded, and the other two are marked as moved

#### Scenario: Only spaces or capitals differ
- **WHEN** "etla durée" becomes "et la Durée"
- **THEN** no change is reported

#### Scenario: A chapter that got another number
- **WHEN** "HOOFDSTUK 2" with the title "Slotbepaling" is printed as "HOOFDSTUK 3" with the same title
- **THEN** the two are one paragraph, reworded in its number, and the new chapter 2 is added

### Requirement: Comparison page
The system SHALL offer a page to choose two versions and a language and SHALL show a summary and the paragraphs with additions and removals marked in a way that does not depend on colour, each paragraph linked to its block in the source document. The page SHALL work without JavaScript; with HTMX the result alone is replaced. An unknown version or a language the versions do not share SHALL give a "not found" answer with an explanation.

#### Scenario: Same text by the document's statement
- **WHEN** one of the chosen versions points to the other
- **THEN** the page says the document states the text is identical, links to that sentence, and marks nothing as changed

#### Scenario: HTMX request
- **WHEN** the comparison is requested by HTMX
- **THEN** only the result fragment is returned

### Requirement: Limits are stated
The comparison page SHALL state who located the versions (an editor's choice recorded in the case file, or software) and which kinds of difference are not shown. It SHALL state that a word broken at the end of a printed line is compared as the other version prints it and that a line holding only the number of an article, chapter, title, section or book is taken as a heading of its own, where the stored text shows the line ends, and that both versions are shown as printed. It SHALL state that differences only in spaces or capitals are not shown, that some of these are corrections the Chamber printed, that a printed note of a former number names the paragraph compared, and what is marked as moved. It SHALL state that notes at the foot of a page are left out where the software recognised them and that the number that calls one is shown and not compared. It SHALL state what is still shown as a change although the wording is the same (several paragraphs, a list or a quoted text that one printing stores as one block and the other as several, and a paragraph cut by a page break where the software cannot tell that it goes on) with the share measured on a named set of comparisons at a named date. For versions found by software it SHALL also state that a note at the foot of a page that was not recognised is compared with the text, that annexes are meant to be left out but a version can run on into one, and, for whichever of amendments and votes nothing is stored for the dossier, that they have not been read.

#### Scenario: Reader opens the page
- **WHEN** the page of a dossier with editor-declared versions is shown
- **THEN** the note about the editor's choice, about hyphens and quotation marks, about words broken at a line end and about what is still shown as a change is on the page, under "About this comparison", where it may be folded

#### Scenario: Detected versions
- **WHEN** the page of a dossier with detected versions is shown and neither an amendment nor a vote is stored for it
- **THEN** the note says software decided the versions, and the page does not promise amendments or votes

#### Scenario: Detected versions with a vote stored
- **WHEN** a vote read in bulk prints the dossier's number
- **THEN** the page does not say that votes have not been read

### Requirement: Explanations reach the reader in every mode
When a comparison cannot be shown (unknown version, no shared language, a version that can no longer be located), the explanation SHALL be displayed both on a full page load and when the result is replaced by HTMX, and the language choices SHALL match the chosen versions. When both versions are pointers to the same text, each document's statement SHALL be cited.

#### Scenario: Language not shared, by HTMX
- **WHEN** HTMX requests a language the two versions do not share
- **THEN** the fragment is delivered so that it is displayed, with the explanation and the current language list

#### Scenario: Two pointers
- **WHEN** documents 003 and 005 each say their text is identical to document 001 and the two are compared
- **THEN** both statements are cited with their passages

### Requirement: The page says who located the versions
When the versions being compared were found by software, the comparison page SHALL say so, say that no editor checked them and that they may start or end a few lines off, and SHALL NOT say they are an editor's choice.

#### Scenario: Bulk dossier
- **WHEN** a reader opens the comparison of a dossier whose versions were detected
- **THEN** the page carries that notice and names the finder version

### Requirement: A dossier with fewer than two versions is explained
When fewer than two versions exist, the comparison page SHALL say that nothing is compared. When software found exactly one, the page SHALL name it and link to its document, and SHALL NOT speak of versions in the plural or of an editor's choice.

#### Scenario: One detected version
- **WHEN** only the bill as introduced was found
- **THEN** the page names that version, links to its document and says the other documents gave none

### Requirement: The comparison is fully addressable
The address of the comparison page SHALL carry the two versions, the language and, when one is selected, the change (`row`, `change`). Opened as a page, such an address SHALL show the same comparison with that change's detail beside it and the change marked as selected. When a change is selected with HTMX, that address SHALL be put in the address bar.

#### Scenario: Copied link
- **WHEN** a reader opens the comparison address with a row and a change
- **THEN** the page shows the comparison, the detail of that change, and marks the change as the current one

### Requirement: Parameters are never ignored
A parameter name the comparison does not know, or a name given twice, SHALL be refused with "bad request" and an explanation. An unknown version or language, and a change that is not part of the comparison, SHALL answer "not found". A row or change SHALL be read only when written in ASCII digits without a sign, a space, a separator or a leading zero; any other spelling names no change and SHALL answer "not found", never the change of the number it resembles. An address that names the version of the comparison software, with or without a selected change, SHALL answer "not found" and say why when that version is not the running one. For a dossier with fewer than two versions, only the address without parameters SHALL be the page that says nothing is compared; with any parameter the answer SHALL be "not found".

#### Scenario: Mistyped parameter
- **WHEN** the address says `form=bill` instead of `from=bill`
- **THEN** the answer is "bad request" naming the parameter, and no comparison is shown

#### Scenario: Other engine version
- **WHEN** an address selects a change and names a comparison software version that is not the running one
- **THEN** the answer is "not found" and says the change numbering may differ

#### Scenario: Other engine version without a change
- **WHEN** an address names two versions and a comparison software version that is not the running one, and no row
- **THEN** the answer is "not found", says which software runs, and shows the comparison with no change selected

#### Scenario: Number spelled another way
- **WHEN** the address gives `row=0_2`, `row=+2`, `row=02` or a digit of another script
- **THEN** the answer is "not found" and row 2 is not shown as selected

#### Scenario: Parameters on a dossier with one version
- **WHEN** an address names versions, a language, a row or an engine for a dossier that has fewer than two versions
- **THEN** the answer is "not found" with an explanation, and the address without parameters still answers with the page that says nothing is compared

### Requirement: A changed paragraph names the amendments that propose its wording
In the comparison of a working copy, under each changed or added paragraph for which an amendment read for the dossier matches by the rule of the change detail, the page SHALL show one collapsed line per amendment, "Amendment no. N in document M proposed wording that matches this change", which opens to: that the match was made by software on wording, with the matcher's version; that it does not show the amendment was adopted or is why the text changed; whether software read the amendment; and links to the amendment as printed and to the block of its proposed text. The page SHALL say how many paragraphs have such a line and that a stock phrase can match several amendments. The lines SHALL NOT be shown in the comparison of a release. A dossier without read amendments SHALL show none, and the page SHALL say whether amendments were read for the dossier.

#### Scenario: Wording proposed by amendment 1
- **WHEN** the later version's second article is the wording amendment 1 of document 002 proposes
- **THEN** the line "Amendment no. 1 in document 002 proposed wording that matches this change" stands collapsed under that paragraph

#### Scenario: Amendment not read
- **WHEN** the only amendment with that wording is stored as not read
- **THEN** no line is shown

#### Scenario: Large dossier
- **WHEN** a dossier has 92 read amendments and 436 changed or added paragraphs
- **THEN** the lines are computed with the request, from wording prepared once for the page

### Requirement: The comparison page says what the other program methods found
For versions located by software, the comparison page SHALL show one line, in addition to and not instead of the notice that no editor checked the versions, saying for each such version whether the program methods agree on where it starts and ends, agree within the stated tolerance, or disagree, with a link to the methods' answers. The number of methods said to agree SHALL count only the methods that give paragraphs; a bookmark of the PDF, which gives pages, SHALL be named apart. The line SHALL say that agreement of methods is evidence and not proof. A stored check made for other first and last paragraphs than the version has now SHALL NOT be shown as its check. The line SHALL stand outside the part replaced on a new selection and SHALL NOT appear on the comparison of a release.

#### Scenario: Methods agree within the tolerance
- **WHEN** only the PDF's bookmark answered beside the first way and the text lies on its pages
- **THEN** the line says that no second method gives paragraphs, and never that methods agree

#### Scenario: Three methods give the same paragraphs
- **WHEN** three methods give the same first and last paragraph and the PDF's bookmark gives the pages the text lies on
- **THEN** the line reads "document 001: 3 of 3 program methods agree on the first and the last paragraph; the text lies on the pages the PDF's bookmark gives" and links to the checks of the dossier

#### Scenario: Only a bookmark answered beside the first way
- **WHEN** no second method gives paragraphs and the text lies on the pages the PDF's bookmark gives
- **THEN** the line says so and does not say that methods agree

#### Scenario: Methods disagree
- **WHEN** the methods disagree on a version
- **THEN** the line says so, tells the reader to see the check, and is shown as a warning

#### Scenario: One method differs alone
- **WHEN** the methods disagree and without one of them the others agree within the tolerance
- **THEN** the line still says that the methods disagree and is shown as a warning, and names the one method that differs beyond the tolerance

#### Scenario: The version was stored again
- **WHEN** a version has other first and last paragraphs than the stored check was made for
- **THEN** the line says the version was not cross-checked since it was last stored

### Requirement: A word broken at a stored line end is not a difference
Where the stored text of a paragraph keeps its printed line ends, the comparison SHALL take a line end for a break inside a word only when the line ends in a letter followed by a hyphen (the hyphen-minus, or the soft, non-breaking or plain hyphen character a PDF can hold there) and the next line starts with a lower-case letter. Such a word SHALL be compared as the other version prints it when, and only when, the other version prints it one of the two ways the line end can be read: as one word, or as a word with a hanging hyphen followed by the next word. The rule SHALL be the same in Dutch and French, and its outcome SHALL NOT depend on which of the two versions is named first: the two paragraphs SHALL be aligned in both orders, and the alignment that leaves fewer words apart SHALL be taken (when both leave as many, the one that starts from the paragraph that sorts first), so that a paragraph is unchanged in both directions or in neither and the same number of words is set aside. A hyphen that does not stand at a stored line end SHALL be compared as before: a compound printed with a hyphen inside a line is not merged with, or split into, other words by this rule. Without stored line ends the rule SHALL NOT apply.

#### Scenario: Soft hyphen at the line end
- **WHEN** one version stores "discrimi" and a soft hyphen at the end of a line and "nerende" on the next, and the other version prints "discriminerende"
- **THEN** no difference is marked for that word

#### Scenario: The same in the other direction
- **WHEN** the earlier version prints the word whole and the later version breaks it at a line end
- **THEN** no difference is marked for that word either

#### Scenario: Hanging hyphen kept by the other printing
- **WHEN** one version stores a line that ends in "netwerk-" followed by a line that starts with "en", and the other version prints "netwerk- en" in one line
- **THEN** no difference is marked for those words

#### Scenario: Hanging hyphen against two separate words
- **WHEN** one version stores a line that ends in "netwerk-" followed by a line that starts with "en", and the other version prints "netwerk en" without a hyphen
- **THEN** a difference is marked, as without the rule

#### Scenario: The words at the line end come back later in the paragraph
- **WHEN** one version stores a line that ends in "inlichtingen-" followed by a line that starts with "en veiligheidsdiensten", the other version prints "inlichtingen- en veiligheidsdiensten" in one line, and the same words stand again further on in the paragraph
- **THEN** no difference is marked at the line end, whichever of the two versions is named first

#### Scenario: The same hanging word several times, broken at another of them in each printing
- **WHEN** a paragraph holds "netwerk- en" three times, one printing ends a line after the first and the third "netwerk-" and the other after the second, and nothing else differs
- **THEN** the paragraph is unchanged and three words are counted as set aside, whichever of the two versions is named first

#### Scenario: The joined word stands elsewhere in the other version
- **WHEN** the other version holds the word that the other reading gives, but only at another place of the paragraph
- **THEN** the comparison is the one made without the rule and no word is counted as set aside

#### Scenario: A capital follows the line end
- **WHEN** a line ends in a letter and a hyphen and the next line starts with a capital letter
- **THEN** the line end is not taken for a break inside a word

#### Scenario: Compound inside a line
- **WHEN** "vice-eersteminister", "e-mail", "niet-" or "c'est-à-dire" is printed inside a line in one version and differently in the other
- **THEN** the comparison is the one made without the rule

#### Scenario: Other difference in the same paragraph
- **WHEN** a paragraph holds a word broken at a line end and, elsewhere, "dertig" becomes "zestig"
- **THEN** only "dertig" and "zestig" are marked

### Requirement: A heading printed inside a stored block is compared on its own
Where the stored text of a block keeps its printed line ends, the comparison SHALL divide the block before a line that holds only an article number, with its note of a former number or that it is new, and before and after a line that holds only the number of a chapter, title, section, subsection or book in Dutch or French, with such a note. A line SHALL be taken for such a heading only when the line before it does not end in a comma or a hyphen and the line after it does not start with a lower-case letter. The division SHALL be made in both versions alike and before the other steps that join paragraphs. Without stored line ends it SHALL NOT be made.

#### Scenario: Chapter heading and article in one block
- **WHEN** one version stores "HOOFDSTUK 1", "Algemene bepaling", "Artikel 1" and the text of the article as the lines of one block, and the other version stores the chapter heading, its title and the article apart
- **THEN** the chapter heading, its title and the article are paired with their counterparts and none is shown as added, removed or changed for that reason

#### Scenario: Reference at the start of a line
- **WHEN** a line inside a sentence starts with "Artikel 5" and the sentence goes on in lower case on the next line, or the line before ends in a comma
- **THEN** the block is not divided there

#### Scenario: Heading with a note of its former number
- **WHEN** a block holds the line "HOOFDSTUK 9 (VROEGER HOOFDSTUK 5)" between two other lines
- **THEN** the block is divided before and after that line

### Requirement: What was read from the line ends is counted and nothing shown is altered
The comparison SHALL show the wording of both versions as printed, hyphens included, whatever it read from the line ends: a paragraph in which every difference was a word broken at a line end SHALL be shown as unchanged with the later version's printed wording. Above the result the page SHALL state how many words broken at a line end were not marked as a difference and in how many places a block was divided at a heading, and SHALL state neither when both are zero. The page of a document SHALL keep showing its text as stored.

#### Scenario: One word set aside
- **WHEN** a comparison holds one word broken at a line end that the other version prints whole, and one changed number
- **THEN** the page says that 1 word broken at the end of a line is not marked, the paragraph with the broken word is shown as unchanged with its printed wording, and the number is marked

#### Scenario: Nothing read from the line ends
- **WHEN** neither rule applied to a comparison
- **THEN** the page carries no such statement

### Requirement: The comparison page links to the votes and names no cause
When at least one vote read in bulk prints the dossier's number, the comparison page SHALL say on which dates such votes took place in plenary and link to the dossier's Votes page. It SHALL say that a vote is a fact of its day and is not shown as the cause of any change between the versions, and SHALL NOT attach a vote to a changed paragraph.

#### Scenario: Vote stored
- **WHEN** a vote of 4 December 2025 prints the dossier's number
- **THEN** the page gives that date with a link to the Votes page and the statement that it is not shown as a cause

#### Scenario: No vote stored
- **WHEN** no vote read in bulk prints the dossier's number
- **THEN** the page shows no such line

### Requirement: A changed paragraph names what is printed under its article number
Under every reworded, moved or removed paragraph whose article, in the earlier version, has at least one passage stored in the numbering of that version, the comparison SHALL show a collapsed line that starts "Printed under this article number:" and names each passage by its source (the commentary, the committee report), its document number and its page, each opening the passage and the page of the official PDF. A passage of the opinion of the Council of State SHALL stand beside no paragraph (article-discussion). No line SHALL be shown while the discussion is switched off. The page SHALL say that the passages were found by software from the printed headings and checked by no editor, that a passage may be about another paragraph of the article, and that the site does not say that it led to the change. A paragraph the later version adds, and a paragraph under no article, SHALL get no line. A release-pinned comparison SHALL show no line.

#### Scenario: Three sources
- **WHEN** the commentary, the opinion and a report print a passage under "Art. 2" and the paragraph of article 2 is reworded
- **THEN** one line names the commentary and the report, and not the opinion, whose numbers are those of the preliminary draft

#### Scenario: No affirmative cause
- **WHEN** the comparison is shown with such lines
- **THEN** no text on it says that a passage is the reason or the cause of a change

### Requirement: What could not be read is said beside a comparison
Not-text blocks SHALL NOT be compared. When either version holds one in the compared language or in none, outside the page margins, the comparison SHALL say that not all of it could be read, naming per version the pages concerned, and SHALL NOT say without qualification that no difference was found. Counts of paragraphs shown with it SHALL be worded as counts of what could be read, saying that a difference may come from what could not be read and that a paragraph shown as added or removed may stand in a passage that could not be read; the detail of one change SHALL say the same.

#### Scenario: Equal readable text and an unread passage
- **WHEN** the readable paragraphs of two versions are equal and one of them holds a not-text block
- **THEN** the page says no difference was found in what could be read, and links to the passage that was not

#### Scenario: A paragraph that could not be read in one version
- **WHEN** a paragraph readable in one version is in a passage that could not be read in the other
- **THEN** the counts are given as of what could be read, and the page says the paragraph shown as removed or added may stand in that passage

### Requirement: A printed note names the partner of an article or a division
Where the later version prints the former number of an article or a division behind its heading ("Art. 4 (vroeger art. 3)", "HOOFDSTUK 3 (ancien chapitre 2)"), the system SHALL pair it with the paragraph of the earlier version that bears that number, before the alignment, whatever their similarity and order.

#### Scenario: An article rewritten and renumbered
- **WHEN** the later version prints "Art. 4 (vroeger art. 3)" with a text that shares few words with article 3 of the earlier version
- **THEN** the two are shown as one changed paragraph

### Requirement: Notes are read against the numbering they were printed for
When the earlier version prints such notes itself, the partner SHALL be the paragraph with the same note, or the one without a note that bears the number. The pair SHALL be made only when exactly one such paragraph exists and has no partner yet. A paragraph marked "(nieuw)" or "(nouveau)" SHALL be shown as added when the earlier version prints no notes. A note that names no paragraph, or several, SHALL be ignored.

#### Scenario: Notes in both versions
- **WHEN** both versions print "Art. 4 (vroeger art. 3)"
- **THEN** the two are compared with each other

#### Scenario: New at the second reading
- **WHEN** the earlier version prints notes and the later one prints "Art. 5 (nieuw)"
- **THEN** the note is ignored and the article is paired by its words

### Requirement: Moved paragraphs are marked as moved
Of the paragraphs left without a partner, the system SHALL pair the largest possible number that are at least 80% alike, in any order, and SHALL mark each as moved, where the later version has it, with its anchors in both versions and its changed words marked. A moved paragraph SHALL be shown neither as removed nor as added.

#### Scenario: A list printed elsewhere
- **WHEN** two paragraphs stand at the end of the earlier version and, unchanged, at the start of the later one
- **THEN** both are marked as moved once, and nothing is shown as removed or added

### Requirement: Notes at the foot of a page are no part of a version
A block of the role `footnote` SHALL be no paragraph of a version, in the comparison, the counts, the trace of a paragraph through the versions and a release, also where a version is marked as ending with one. The number that calls a note SHALL be shown raised, as printed, and SHALL NOT be compared. A number SHALL be taken for a call only when a note on the same page has it, and when in the text of one language on that page it is set against exactly one word, date, closing mark, number of an act the document also prints without it ("2016/679") or stop behind such a one; a block without a language counts in every language of its page. A place where it cannot be told whether the note is called, as a figure too many in the number of an act, or a word and a full stop before a sentence that goes on ("artikel.2, § 1"), SHALL count as one, and no number SHALL be taken out there or beside it. It SHALL NOT be one behind a unit or a formula ("km2", "CO2"), behind a word that is numbered itself ("artikel5", "artikel 20112"), behind a word the document prints with that number where no such note stands, or behind an abbreviation the document never prints without a number, unless the number stands nowhere else in that language on the page. In doubt the number SHALL stay in the text and be compared.

#### Scenario: One note more before it
- **WHEN** the bill prints "Enabel8" and the adopted text "Enabel3", and each page has a note with that number
- **THEN** the paragraph is unchanged and the page shows the number raised

#### Scenario: A number of the text
- **WHEN** a page with a note 2 prints "NIS2" and a call 2 behind another word
- **THEN** only the other number is taken for the call

#### Scenario: A call hidden in a number
- **WHEN** a page with a note 2 prints "2022/25552" and "NIS2", and the act stands nowhere without the 2
- **THEN** both numbers stay in the text

#### Scenario: An article number with a raised part
- **WHEN** one version prints "artikel 20111" and the other "artikel 20112", and each page has a note with the last figure
- **THEN** the paragraph is shown as changed

#### Scenario: A version that ends on a note
- **WHEN** the last block of a stored version is a footnote
- **THEN** the version is found and its last paragraph is the one before the note

### Requirement: A paragraph cut by a page is one paragraph
In both versions alike, the last paragraph of a page that has no closing punctuation, or that ends in a quotation mark or bracket while the next page goes on in lower case, SHALL be joined to the first one of the page after it whatever that begins with, unless its last stored line is shorter than seven tenths of the longest line of its page, as where a paragraph ends; or the first is a number, a table's row or caption, or a heading or the title under its number; or the second opens with the mark of a list or of a numbered paragraph, a heading or a caption; or the second opens as a sentence does, with a capital on an article, a preposition or a conjunction, while the last word of the first leaves no sentence open. A number behind which a comma or a word as "van" stands ("5°, pour autant que", "6° van de wet") is a reference and no mark, unless the text over it ends in the "or" or "and" of a list. A mark in lower case ("c)") behind a paragraph without any closing mark is joined, on one page as over two, by the older rule for lower case.

#### Scenario: A year on the next page
- **WHEN** a page ends with "het schaap voor 1 juni" and the next one begins with "2025 werd gevaccineerd"
- **THEN** both are one paragraph

#### Scenario: Quoted words at the foot of a page
- **WHEN** a page ends with "worden de woorden “een lidstaat”" and the next one begins with "vervangen door"
- **THEN** both are one paragraph

#### Scenario: A title without a stop
- **WHEN** a page ends with the short line "Art. 7.3.44. Voortijdige beëindiging" and the next one begins with "Bruikleen eindigt"
- **THEN** they stay two paragraphs

#### Scenario: A list goes on
- **WHEN** a page ends with "... opvraagbare vorm; of" and the next one begins with "2° door een nauwkeurig verslag"
- **THEN** they stay two paragraphs

#### Scenario: The title of an article
- **WHEN** a page ends with "Art. 7.4.42. Ignorance du mandataire" and the next one begins with "Lorsque le mandataire"
- **THEN** they stay two paragraphs
