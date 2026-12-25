# editorial-review Specification

## Purpose
TBD - created by archiving change add-amendments-and-review. Update Purpose after archive.

## Requirements

### Requirement: Unsettled points become review items
When an import made from a case file cannot settle a point, it SHALL open a review item identified by dossier, kind and key, with a message a person can act on. Re-import SHALL refresh the item rather than duplicate it, SHALL NOT change an item an editor resolved or dismissed, and SHALL mark an open item as gone when the point no longer arises. Review items SHALL NOT be deleted by import. An import made by the bulk import, and the bulk text step, SHALL NOT open review items: no editor is assigned to those dossiers. The scheduled refresh is the exception: it SHALL open a review item for a step that failed, and an import of the dossier's page SHALL NOT mark such an item as gone; only the refresh does, when the step succeeds. Such an item reports a failed step of a run, not a point an editor must read: it SHALL be listed on the review desk and SHALL NOT appear in the public data of the dossier, block the publication of a release, or be counted or listed in one.

#### Scenario: Editor's decision survives
- **WHEN** an editor dismisses an item and the case is imported again with the same sources
- **THEN** the item stays dismissed

#### Scenario: Issue disappears
- **WHEN** a later import no longer raises an open item
- **THEN** the item is marked as gone and kept

#### Scenario: Bulk reading
- **WHEN** the page of a dossier read in bulk is refreshed and one of its texts holds a reference that cannot be opened
- **THEN** no review item is opened

#### Scenario: Refresh item outlives a page import
- **WHEN** the refresh opened an item because a document's text could not be read, and the dossier's page is imported again
- **THEN** the item is still open

#### Scenario: Refresh item is not published
- **WHEN** the request for a stored dossier's page failed during a refresh
- **THEN** the dossier's public data lists no open review item

### Requirement: Review desk
The system SHALL provide a login-protected desk where an editor resolves or dismisses review items, a note being required. Source snapshots and imported records SHALL be read-only there.

#### Scenario: Not logged in
- **WHEN** an anonymous visitor opens the desk
- **THEN** they are sent to the login page

#### Scenario: Evidence cannot be edited
- **WHEN** a logged-in editor tries to add or delete a source snapshot at the desk
- **THEN** the request is refused

### Requirement: Readers are told about open points
A reader page that shows records with open review items SHALL say that points await an editor.

#### Scenario: Unmatched sponsor
- **WHEN** an amendment has an open review item
- **THEN** the amendments page says how many points wait for an editor

### Requirement: A review item can concern a number that is not stored
A review item opened by the scheduled refresh for a dossier number that has no stored dossier SHALL be kept without a dossier, identified by its kind and the dossier code, and SHALL NOT be duplicated when the same step fails again.

#### Scenario: Unreadable page of a new number
- **WHEN** the page of a number that is not stored cannot be parsed in two runs
- **THEN** one review item names that code, and no dossier is stored
