# Spec Delta

## ADDED Requirements

### Requirement: A word broken at a stored line end is not a difference
Where the stored text of a paragraph keeps its printed line ends, the comparison SHALL take a line end for a break inside a word only when the line ends in a letter followed by a hyphen (the hyphen-minus, or the soft, non-breaking or plain hyphen character a PDF can hold there) and the next line starts with a lower-case letter. Such a word SHALL be compared as the other version prints it when, and only when, the other version prints it one of the two ways the line end can be read: as one word, or as a word with a hanging hyphen followed by the next word. The rule SHALL be the same in both directions and in Dutch and French. A hyphen that does not stand at a stored line end SHALL be compared as before: a compound printed with a hyphen inside a line is not merged with, or split into, other words by this rule. Without stored line ends the rule SHALL NOT apply.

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

## MODIFIED Requirements

### Requirement: Limits are stated
The comparison page SHALL state who located the versions (an editor's choice recorded in the case file, or software) and which kinds of difference are not shown. It SHALL state that a word broken at the end of a printed line is compared as the other version prints it and that a line holding only the number of an article, chapter, title, section or book is taken as a heading of its own, where the stored text shows the line ends, and that both versions are shown as printed. It SHALL state what is still shown as a change although the wording is the same (several paragraphs, a list or a quoted text that one printing stores as one block and the other as several, and a paragraph cut by a page break before a capital letter or a number) with the share measured on a named set of comparisons at a named date. For versions found by software it SHALL also state that footnotes printed at the foot of a page are compared with the text, that annexes are meant to be left out but a version can run on into one, and that amendments and votes have not been read for the dossier.

#### Scenario: Reader opens the page
- **WHEN** the page of a dossier with editor-declared versions is shown
- **THEN** the note about the editor's choice, about hyphens and quotation marks, about words broken at a line end and about what is still shown as a change is visible

#### Scenario: Detected versions
- **WHEN** the page of a dossier with detected versions is shown
- **THEN** the note says software decided the versions, and the page does not promise amendments or votes
