## ADDED Requirements

### Requirement: The readiness command names the discussion of the articles as a step it does not look at
After the line that says ready, the readiness command SHALL name the reading of the discussion of the articles as a step it does not look at: that the reading command asks nothing of the source site, that the report command asks it once per 5 seconds, and the command that prints the plan of it without a request. The line that says ready SHALL NOT mention it.

#### Scenario: Named
- **WHEN** every check holds
- **THEN** the line that starts with "Not looked at:" names `read_discussion` and `import_reports <legislature> --dry-run`
