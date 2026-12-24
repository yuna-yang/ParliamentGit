## ADDED Requirements

### Requirement: Public mode
When public mode is enabled the application SHALL redirect to HTTPS, send HSTS, mark cookies secure, and SHALL refuse to start with debug mode on or with a placeholder or short secret. Every response SHALL carry a content security policy limited to the site itself. Database URL options SHALL be passed to the driver or refused by name, never dropped.

#### Scenario: Placeholder secret
- **WHEN** public mode is on and the secret is "change-me"
- **THEN** startup fails naming the secret setting

#### Scenario: Unsupported database option
- **WHEN** the database URL carries an option the application does not pass on
- **THEN** startup fails naming the option

### Requirement: Verified container path
The repository SHALL pin the Python minor version for local, CI and container use, and CI SHALL build the image, start the compose stack and request the health endpoint, and SHALL run the framework's deployment checks with public-mode settings. In the compose stack the web process SHALL have read-only access to the source archive.

#### Scenario: Image does not start
- **WHEN** the built image fails to answer the health endpoint
- **THEN** the CI job fails
