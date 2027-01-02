# runtime-environment Specification

## Purpose
Make the application start the same way on a laptop, in CI and in a container, and fail loudly when configuration is wrong.

## Requirements

### Requirement: Explicit configuration
The application SHALL read its database and secret settings from environment variables and SHALL refuse to start when the database setting is missing or unsupported. It SHALL NOT silently fall back to another database. Debug mode SHALL be off unless explicitly enabled.

#### Scenario: Missing database setting
- **WHEN** the application starts without a database setting
- **THEN** it exits with a message naming the missing variable

#### Scenario: Unsupported scheme
- **WHEN** the database setting uses a scheme other than PostgreSQL or SQLite
- **THEN** startup fails naming the scheme

### Requirement: Reproducible runtime
The repository SHALL define a container image and a compose file running the web application and PostgreSQL, and a CI workflow that runs migrations on a clean PostgreSQL service, checks for schema drift and runs the tests. Live network checks SHALL NOT be part of CI.

#### Scenario: Schema drift
- **WHEN** a model changes without a migration
- **THEN** the CI drift check fails

### Requirement: Public mode
When public mode is enabled the application SHALL redirect to HTTPS, send HSTS, mark cookies secure, and SHALL refuse to start with debug mode on or with a placeholder or short secret. Every response SHALL carry a content security policy limited to the site itself. Database URL options SHALL be passed to the driver or refused by name, never dropped.

#### Scenario: Placeholder secret
- **WHEN** public mode is on and the secret is "change-me"
- **THEN** startup fails naming the secret setting

#### Scenario: Unsupported database option
- **WHEN** the database URL carries an option the application does not pass on
- **THEN** startup fails naming the option

### Requirement: Verified container path
The repository SHALL pin the Python minor version for local, CI and container use, and CI SHALL build the image, start the compose stack and request the health endpoint, and SHALL run the framework's deployment checks with public-mode settings. In the compose stack the web process SHALL have read-only access to the source archive. CI SHALL also check the deployment scripts with a shell linter, validate the production stack definition, start the production stack in public mode behind its proxy with a locally issued certificate, and run the smoke test against both stacks.

#### Scenario: Image does not start
- **WHEN** the built image fails to answer the health endpoint
- **THEN** the CI job fails

#### Scenario: Production stack does not serve a page
- **WHEN** the production stack is started in CI and the start page or its style sheet is not answered through the proxy
- **THEN** the CI job fails

### Requirement: Writers on SQLite wait for each other
On SQLite a transaction SHALL take the write lock when it begins, so that two import commands running at once wait for each other instead of one failing with "database is locked".

#### Scenario: Page import and text step at once
- **WHEN** the bulk page import and the bulk text step run at the same time on one SQLite file
- **THEN** neither stops with a database error

### Requirement: The refresh settings are validated at startup
`REFRESH_MAX_REQUESTS` SHALL be a whole number of at least 1. `REFRESH_CHECKIN_URL` SHALL be empty or an `https://` address on the default port, without credentials, whose host is not one that sources are fetched from. Any other value SHALL stop startup with a message that names the setting.

#### Scenario: Check-in address without https
- **WHEN** `REFRESH_CHECKIN_URL` is `http://example.org/ping/abc`
- **THEN** startup stops and names the setting

#### Scenario: Settings left out
- **WHEN** neither setting is given
- **THEN** the application starts, a run may make 600 requests and no check-in is sent

### Requirement: The site address is a validated setting
`SITE_URL` SHALL be empty or the address under which readers reach the site: a scheme and a host, with an optional port, and without a path, a query, a fragment or credentials. The scheme SHALL be `https`; `http` SHALL be accepted only when public mode is off. Any other value SHALL stop startup with a message that names the setting. When public mode is enabled and `SITE_URL` is empty, the application SHALL refuse to start.

#### Scenario: Public mode without a site address
- **WHEN** public mode is on and `SITE_URL` is empty
- **THEN** startup fails naming the setting

#### Scenario: Address with a path
- **WHEN** `SITE_URL` is `https://example.org/site/`
- **THEN** startup fails naming the setting

#### Scenario: Local address
- **WHEN** public mode is off and `SITE_URL` is `http://localhost:8000`
- **THEN** the application starts and uses that address

### Requirement: The image serves static files in public mode
The container image SHALL hold the static files in the form public mode needs (file names that carry a digest of the content, and the list that maps each name to it) as well as under their plain names, so that one image answers pages and static files with public mode on and with public mode off.

#### Scenario: Start page in public mode
- **WHEN** the image runs with public mode on and the start page is requested
- **THEN** the page is answered and names its style sheet by a file name that carries a digest

#### Scenario: Start page with public mode off
- **WHEN** the same image runs with public mode off
- **THEN** the page is answered and its style sheet is served under its plain name

### Requirement: A failing page leaves its cause in the log
With debug mode off the application SHALL write the path and the traceback of a request that fails to its error stream, once, and SHALL NOT write the reader's address, request headers or form content. A page that is not found and a request for a foreign host SHALL write nothing there.

#### Scenario: A page fails in public mode
- **WHEN** a page raises an error
- **THEN** the reader gets the error page and the error stream holds the path and the traceback
