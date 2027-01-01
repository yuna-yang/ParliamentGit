## ADDED Requirements

### Requirement: The site opens last
The steps of a first deployment and of a restore on a new server SHALL start the database alone, load and check the data, and start the application and the proxy only after that. In a first deployment that last step SHALL wait for the owner's explicit yes. The automatic checks SHALL run the closed start on the production stack and SHALL fail when anything but the database runs after it.

#### Scenario: Data being loaded
- **WHEN** the steps before the opening have been followed
- **THEN** only the database runs and nothing answers on the ports of the site

#### Scenario: The owner has not said yes
- **WHEN** the data is loaded and checked
- **THEN** the steps stop before the command that starts the application and the proxy
