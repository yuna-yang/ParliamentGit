## Why
The launch review of 2 January 2027 compared the pages with the stored documents and found true data with misleading silence around it. A withdrawn or rejected bill looks like an open one. Twenty-three bills are said to print no text in their main document, when that file was never read. No page says on what day the data was read, or how many documents have no text here. A document that a second program read differently says so only on the checks page. The report form does not mention the copies in the backups.

## What Changes
- The dossier page opens with the status the Chamber prints, with its meaning in English.
- "No version was found" and "the text is not stored" are told apart, on the dossier page and in the coverage.
- The start page, About, the overview and the downloads say when the dossier pages were read.
- The coverage counts documents without a stored text, and those too large to read.
- A document read differently by the second program says so on its page and beside the versions taken from it.
- The report form names the backups; names of commands are gone from the pages; the interface says which roll calls its editors' list covers.

## Impact
- Specs: dossier-reader, change-overview, document-text, corrections
- Code: `reader/`, templates of `releases/` and `corrections/`, `docs/API.md`. No stored data and no reader of documents changes.
