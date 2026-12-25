## ADDED Requirements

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
