## ADDED Requirements

### Requirement: The refresh settings are validated at startup
`REFRESH_MAX_REQUESTS` SHALL be a whole number of at least 1. `REFRESH_CHECKIN_URL` SHALL be empty or an `https://` address on the default port, without credentials, whose host is not one that sources are fetched from. Any other value SHALL stop startup with a message that names the setting.

#### Scenario: Check-in address without https
- **WHEN** `REFRESH_CHECKIN_URL` is `http://example.org/ping/abc`
- **THEN** startup stops and names the setting

#### Scenario: Settings left out
- **WHEN** neither setting is given
- **THEN** the application starts, a run may make 600 requests and no check-in is sent
