## ADDED Requirements

### Requirement: The image serves static files in public mode
The container image SHALL hold the static files in the form public mode needs (file names that carry a digest of the content, and the list that maps each name to it) as well as under their plain names, so that one image answers pages and static files with public mode on and with public mode off.

#### Scenario: Start page in public mode
- **WHEN** the image runs with public mode on and the start page is requested
- **THEN** the page is answered and names its style sheet by a file name that carries a digest

#### Scenario: Start page with public mode off
- **WHEN** the same image runs with public mode off
- **THEN** the page is answered and its style sheet is served under its plain name

## MODIFIED Requirements

### Requirement: Verified container path
The repository SHALL pin the Python minor version for local, CI and container use, and CI SHALL build the image, start the compose stack and request the health endpoint, and SHALL run the framework's deployment checks with public-mode settings. In the compose stack the web process SHALL have read-only access to the source archive. CI SHALL also check the deployment scripts with a shell linter, validate the production stack definition, start the production stack in public mode behind its proxy with a locally issued certificate, and run the smoke test against both stacks.

#### Scenario: Image does not start
- **WHEN** the built image fails to answer the health endpoint
- **THEN** the CI job fails

#### Scenario: Production stack does not serve a page
- **WHEN** the production stack is started in CI and the start page or its style sheet is not answered through the proxy
- **THEN** the CI job fails
