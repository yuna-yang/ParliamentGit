## ADDED Requirements

### Requirement: A shared address opens with the marks of other sites
The marks that other sites and mailing programs add to an address (`fbclid`, `gclid`, names starting with `utm_` and the others listed in `reader.views`) SHALL be left aside on every address that checks its parameters, and SHALL NOT change what is shown. Every other unknown name SHALL still be refused.

#### Scenario: Comparison shared on a social network
- **WHEN** a comparison is opened with `fbclid` added to its address
- **THEN** the same comparison is shown
