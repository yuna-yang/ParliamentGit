## ADDED Requirements

### Requirement: No nearest name when two are close
The nearest name of the register SHALL be shown and used only when the name of no other person is as near or one letter further.

#### Scenario: Two names one letter apart
- **WHEN** a sheet prints "Ann Tester" and the register has "Ana Tester" and "Anna Testes"
- **THEN** no nearest name is shown
