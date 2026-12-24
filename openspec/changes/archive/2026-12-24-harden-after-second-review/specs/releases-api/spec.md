## ADDED Requirements

### Requirement: Complete conditional answers
A "not modified" answer for a release SHALL carry the ETag, caching and cross-origin headers of the full answer, and SHALL be given for a matching tag in a list, a weak tag, or `*`.

#### Scenario: Weak tag
- **WHEN** a client sends the release's tag in weak form
- **THEN** the answer is "not modified" with the same headers

### Requirement: Release page is safe against its own stored data
The release page SHALL link only to official hosts, as the working pages do, and SHALL show a fallback pointing to the JSON when the stored layout cannot be displayed.

#### Scenario: Unknown layout
- **WHEN** a release's stored data lacks parts the page needs
- **THEN** the page says so and links to the JSON of the release instead of failing
