# Spec Delta

## Purpose
Make the application start the same way on a laptop, in CI and in a container, and fail loudly when configuration is wrong.

## ADDED Requirements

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
