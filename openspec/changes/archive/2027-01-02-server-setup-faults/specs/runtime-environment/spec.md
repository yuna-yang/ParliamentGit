## ADDED Requirements
### Requirement: A failing page leaves its cause in the log
With debug mode off the application SHALL write the path and the traceback of a request that fails to its error stream, once, and SHALL NOT write the reader's address, request headers or form content. A page that is not found and a request for a foreign host SHALL write nothing there.

#### Scenario: A page fails in public mode
- **WHEN** a page raises an error
- **THEN** the reader gets the error page and the error stream holds the path and the traceback
