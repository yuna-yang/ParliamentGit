# Spec Delta

## ADDED Requirements

### Requirement: A rebuild from the archive only
With `--archive-only`, for either scope, the bulk text step SHALL make no request. A document whose last kept answer
is a PDF SHALL be read from the archive. A document that would need a request SHALL be counted as waiting for a run
that may ask the site and SHALL be left as it is. Such a document SHALL NOT be logged, SHALL NOT be an error and
SHALL NOT be reported as stopped by the limit. The command SHALL print the number of waiting documents. The switch
SHALL be refused together with the option to ask again for unreadable archived documents.

#### Scenario: Documents never obtained
- **WHEN** three version documents hold no text and have no copy in the archive, and the command runs with `--archive-only`
- **THEN** no request is made, nothing is written, and the command reports 3 waiting documents and ends without error

#### Scenario: New extractor version
- **WHEN** the extractor version changed and every version document has a PDF in the archive
- **THEN** every text is made again from the archive and no request is made

#### Scenario: A kept answer that is not a PDF
- **WHEN** the last kept answer for a document is a maintenance page
- **THEN** that document is counted as waiting and is not requested

### Requirement: The plan of the text step can be printed without a request
With `--dry-run`, for either scope, the command SHALL print how many documents are to be obtained and how many are
already current. It SHALL also print how many would be requested from the site, how many are in the archive, how
many are listed over the size limit and how many have no file, and the estimated duration of the requests. It SHALL
make no request and write nothing. For the scope `adopted` the count SHALL follow the run: the same dossiers in the
same order, the same dossiers with a case file left alone, and the same limit of dossiers. With `--archive-only` the
number to be requested SHALL equal the number of documents a run with the switch leaves waiting, and the command
SHALL say that none of them is requested.

#### Scenario: Dry run before a rebuild
- **WHEN** three documents have a PDF in the archive and three have no copy, and the command runs with `--archive-only --dry-run`
- **THEN** it prints 3 to be requested and 3 in the archive and writes nothing, and the run that follows reads 3 and leaves 3 waiting
