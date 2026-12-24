## ADDED Requirements

### Requirement: The JSON says who located each text version
Each text version in the working copy and in a release SHALL state its origin (declared by an editor, or detected by software) and, for a detected one, the finder version.

#### Scenario: Working copy of a bulk dossier
- **WHEN** the working copy of a dossier with detected versions is requested
- **THEN** each of its text versions has origin "detected" and names the finder
