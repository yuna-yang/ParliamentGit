## ADDED Requirements

### Requirement: The overview says when the page was last compared and what changed
When the scheduled refresh compared a dossier's page with the official site after the stored copy was taken, the overview SHALL give the date of that comparison and say that the page was found unchanged. The overview SHALL list the dossier's most recent recorded changes, newest first, with a link to all of them, and SHALL show nothing of the kind for a dossier without recorded changes.

#### Scenario: Unchanged at the last comparison
- **WHEN** a dossier's stored copy was taken on one day and the refresh found the page unchanged on a later day
- **THEN** the overview gives the first day as the retrieval date and says the page was compared with the official site and found unchanged on the later day

#### Scenario: Dossier with recorded changes
- **WHEN** a change of status was recorded for a dossier
- **THEN** its overview shows that change under "Recent changes" with the status before and after

#### Scenario: Dossier without recorded changes
- **WHEN** no change was recorded for a dossier
- **THEN** its overview has no "Recent changes" block
