## MODIFIED Requirements

### Requirement: Unsettled points become review items
When an import made from a case file cannot settle a point, it SHALL open a review item identified by dossier, kind and key, with a message a person can act on. Re-import SHALL refresh the item rather than duplicate it, SHALL NOT change an item an editor resolved or dismissed, and SHALL mark an open item as gone when the point no longer arises. Review items SHALL NOT be deleted by import. An import made by the bulk import, and the bulk text step, SHALL NOT open review items: no editor is assigned to those dossiers.

#### Scenario: Editor's decision survives
- **WHEN** an editor dismisses an item and the case is imported again with the same sources
- **THEN** the item stays dismissed

#### Scenario: Issue disappears
- **WHEN** a later import no longer raises an open item
- **THEN** the item is marked as gone and kept

#### Scenario: Bulk reading
- **WHEN** the page of a dossier read in bulk is refreshed and one of its texts holds a reference that cannot be opened
- **THEN** no review item is opened
