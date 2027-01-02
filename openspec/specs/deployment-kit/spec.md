# deployment-kit Specification

## Purpose
Everything needed to put the site on one small server and keep it running there: the production stack, backups and their restore, a check that says whether the site is ready, a smoke test, and the documents that carry the first deployment and the weekly care. It covers what the repository holds; it does not claim that a deployment exists.

## Requirements

### Requirement: A production stack for one server
The repository SHALL define a production stack with the web application, PostgreSQL 16, a one-shot migration step, the tool container for commands that write, and a reverse proxy that obtains and renews the TLS certificate for the host of `SITE_URL` without an operator. In that stack only the proxy SHALL publish ports; the database and the web process SHALL be reachable from the other containers alone. The database files, the source archive, the run logs and the proxy's certificates SHALL each be on a named volume. Every long-running service SHALL have a health check and SHALL be restarted after a failure or a reboot. The database password and the site address SHALL come from the environment file only, and the stack SHALL refuse to start, naming the variable, when either is missing or empty. The web process SHALL have read-only access to the source archive. The web process, the migration step and the tool container SHALL run one image, built by a service that every start of the stack runs, so that starting the stack with a rebuild renews the code of all three; that image SHALL NOT be requested from a registry.

#### Scenario: After an update
- **WHEN** the checkout changes and the stack is started again with a rebuild
- **THEN** a command run in the tool container runs the new code, as the web process does

#### Scenario: Password left out
- **WHEN** the production stack is started and `POSTGRES_PASSWORD` is not set
- **THEN** nothing starts and the message names `POSTGRES_PASSWORD`

#### Scenario: Ports
- **WHEN** the production stack definition is read
- **THEN** the proxy is the only service that publishes a port, and it publishes the HTTP and HTTPS ports

#### Scenario: After a reboot
- **WHEN** the server restarts
- **THEN** the database, the web process and the proxy start again without an operator

### Requirement: No reader's network address is kept, and logs end after 14 days
The proxy SHALL NOT write an access log, SHALL NOT log at debug level, and the fields of its own log that hold a client's address or request headers SHALL be removed before a line is written. Container logs SHALL go to the server's journal, and the repository SHALL carry the journal configuration that deletes entries older than 14 days. The proxy SHALL pass the scheme of the reader's request to the application and SHALL NOT replace the security headers the application sets.

#### Scenario: Access log
- **WHEN** the proxy configuration is read
- **THEN** it enables no access log

#### Scenario: Headers through the proxy
- **WHEN** a page is requested through the proxy in public mode
- **THEN** the answer carries one `Strict-Transport-Security`, one `X-Content-Type-Options`, one `Content-Security-Policy` and one `Referrer-Policy` header, each with the value the application sets

### Requirement: Nightly encrypted backups off the server
A backup run SHALL store a dump of the database and then the files of the source archive, together with the environment file, in a repository on S3-compatible storage, encrypted before anything leaves the server. The database SHALL be dumped before the archive is read, so that every file a stored snapshot row names is in the same or a later copy. After storing, the run SHALL keep the newest copy of each of the last 30 days and of each of the last 12 months that have one, remove the others, and verify the repository. A run SHALL end with an error, and SHALL say which step failed, when the dump fails, when a file cannot be read, when the storage cannot be reached, or when a required setting is missing or empty; a failed dump SHALL NOT leave a copy that looks complete. When a check-in address is configured the run SHALL report its start, its success or its failure there. A timer SHALL start the run every night, and once after a start-up if the server was off at that hour.

#### Scenario: Dump fails
- **WHEN** the database cannot be dumped
- **THEN** the run ends with an error, no database copy of that night exists in the repository, and the failure is reported to the check-in address

#### Scenario: Setting missing
- **WHEN** the repository address or its password is not set
- **THEN** the run stops before it contacts anything and names the setting

#### Scenario: Retention
- **WHEN** 40 nightly runs have completed over 40 days
- **THEN** the repository holds the copies of the last 30 days and the newest copy of each earlier month, for the database and for the archive

### Requirement: A restore that is tried, and guards on everything that deletes
A restore drill SHALL fetch the newest copies into a scratch folder, load the dump into a scratch database, verify that each restored archive file has the SHA-256 digest it is named after and that every snapshot row of the restored database has its file, print the counts, and remove the scratch folder and the scratch database. The drill SHALL NOT read from or write to the live database's tables or the live archive. Replacing the live database from a backup SHALL require an explicit flag. The step SHALL load the dump into a new database beside the live one before anything live is touched, and only after a complete load SHALL it stop the web process and exchange the two names in one transaction, keeping the database as it was under a dated name. When the load or the exchange fails, the live database SHALL be unchanged, the incomplete copy SHALL be removed, a web process the step stopped SHALL be started again or the command that starts it printed, and the step SHALL end with an error that says in which state things are. Restoring the archive SHALL only add files that are missing and SHALL never delete or overwrite one. Before a script deletes or writes into a folder named by a setting, it SHALL resolve the path, links and `..` included, and accept it only when it lies strictly below the allowed root; an empty setting, the root itself and a path outside it SHALL be refused with a message naming the value. Every step SHALL take the allowed root from the settings file when the file names one. A refusal SHALL end the script whichever shell runs it (`sh`, or bash started under its own name). The default root SHALL NOT lie below a folder the system clears by age.

#### Scenario: Scratch folder outside the allowed root
- **WHEN** the scratch folder is set to a path that resolves outside the allowed root, through `..` or a link
- **THEN** the script stops before it creates or deletes anything and names the path

#### Scenario: Empty setting
- **WHEN** the scratch folder or the allowed root is set to nothing
- **THEN** the script stops and names the setting

#### Scenario: Root named in the settings file
- **WHEN** the settings file names the allowed root and the environment does not
- **THEN** the drill, the fetch, the database step, the archive step and the clean-up all accept folders below that root and no other

#### Scenario: Started with bash and a root that does not exist
- **WHEN** the script is started with bash under its own name, the allowed root does not exist, and a folder is named for deletion
- **THEN** the script ends with an error and the folder is not deleted

#### Scenario: The load fails
- **WHEN** the database step cannot load the dump completely
- **THEN** the web process was not stopped, the live database is unchanged, the incomplete copy is removed and the step ends with an error

#### Scenario: Live database without the flag
- **WHEN** the database step is started without the flag that says the live database may be replaced
- **THEN** it stops and the live database is unchanged

#### Scenario: A damaged file in the backup
- **WHEN** a restored archive file does not have the digest it is named after
- **THEN** the drill ends with an error and names the file

### Requirement: The site is called ready only when it is
A command SHALL run the framework's deployment checks and the site's own readiness checks against the database, and SHALL end with an error when any of them fails or when the framework's checks give a warning. It SHALL fail when public mode is off; when the host of `SITE_URL` is not among the allowed hosts; when the database is not PostgreSQL; when a migration is not applied; when no dossier is stored; when any stored snapshot has no file in the archive; when the content of one of the newest or the oldest stored snapshots does not match its digest; when a stored text is not in the search index; when a comparison waits for its paragraph count; when no refresh run has completed within the configured number of days (2 unless set); and when no check-in address is set for the refresh. Each failure SHALL be reported with what is missing and the command that provides it. While a migration is not applied, the checks that read the site's tables SHALL NOT run, and the failure SHALL say that they were left out. The line printed on success SHALL say what was looked at and no more: that every stored snapshot has its file, of how many the content was compared, and which command reads every file. After it the command SHALL name the optional cross-check of the extraction as a step it did not look at, with the command that runs it. It SHALL name there as well the optional reading of the votes of the plenary, say that this step asks the source site and at what pace, and give the command that prints its plan without a request. Choices the owner has not made and that the application works without (the contact address sent to the source site, the contact shown on the report form) SHALL be printed as notes and SHALL NOT fail the command. The framework's deployment check run without a database SHALL behave as before this change.

#### Scenario: Site name not among the allowed hosts
- **WHEN** the host of `SITE_URL` is not in the list of allowed hosts
- **THEN** the command fails and names the host and the setting to change

#### Scenario: A warning of the framework
- **WHEN** the framework's deployment checks give a warning and the site's own checks find nothing
- **THEN** the command fails and prints the warning

#### Scenario: A database without tables
- **WHEN** the command runs on a database to which no migration was applied
- **THEN** it fails with the unapplied migrations and the command that applies them, and without an error of the database

#### Scenario: A file missing among many
- **WHEN** one stored snapshot that is neither among the oldest nor among the newest has no file in the archive
- **THEN** the command fails, says how many files are missing and names a digest

#### Scenario: Search index not built
- **WHEN** the database holds stored texts that are not in the search index
- **THEN** the command fails, says how many, and names `build_search_index`

#### Scenario: Refresh stopped
- **WHEN** the newest completed refresh run ended more than the configured number of days ago
- **THEN** the command fails and says when the last one ended

#### Scenario: Archive not copied
- **WHEN** the database names snapshots whose files are not in the archive folder
- **THEN** the command fails and names a missing digest

#### Scenario: Open choice
- **WHEN** everything required is present and no contact address for the source site is set
- **THEN** the command succeeds and prints a note that requests are sent without a contact address

#### Scenario: The optional steps are named after the line that says ready
- **WHEN** every check holds and the command has printed the line that starts with "Ready:"
- **THEN** a line that starts with "Not looked at:" names the cross-check of the extraction as optional and making no request, and the reading of the votes as optional and asking the source site once per 5 seconds, with the dry run that prints its plan

### Requirement: A smoke test of the running site
A script SHALL request the health endpoint, the start page, the search, topic, change, download, member and correction pages, the JSON interface, the login page of the review desk and one static file named by the start page, and SHALL fail, naming the address, when an answer does not have the expected status or does not contain the expected text. When the address is `https` it SHALL also fail when a security header the application sets in public mode is missing or sent twice. An address that gives no answer SHALL be reported in those words for each check. It SHALL make only GET requests to the address it is given.

#### Scenario: A page answers with an error
- **WHEN** the start page answers with status 500
- **THEN** the script ends with an error that names the page and the status

#### Scenario: Static files not served
- **WHEN** the style sheet named by the start page answers "not found"
- **THEN** the script ends with an error that names the file

#### Scenario: Nothing answers
- **WHEN** nothing listens at the address
- **THEN** every check fails with the words "no answer" and no other message is printed

#### Scenario: All well
- **WHEN** every address answers as expected
- **THEN** the script prints one line per check and ends without an error

### Requirement: Documents for the first deployment and for running the site
The repository SHALL hold a first-run runbook as numbered commands, each check with its expected output, from an empty server to a public site: the account, the container runtime, the checkout, every environment variable with its meaning, the migrations, the two ways to bring the stored data in with their measured cost, the search index, the paragraph counts, the timers for the refresh, the backup and the report purge, the check-in monitor, the readiness check and the smoke test. It SHALL hold a page for the owner in plain language: what to look at each week, what each alarm means, how to stop the refresh, how to restore, how to update and roll back, and how much disk the site needs now and per year, with the measurements those figures come from. Both SHALL say what has been executed and where, and that nothing was run on a real server until that is no longer true.

#### Scenario: A step that was never run
- **WHEN** a reader looks up a step of the runbook
- **THEN** the document says whether that step was executed, and on what

### Requirement: The readiness command names the discussion of the articles as a step it does not look at
After the line that says ready, the readiness command SHALL name the reading of the discussion of the articles as a step it does not look at: that the reading command asks nothing of the source site, that the report command asks it once per 5 seconds, and the command that prints the plan of it without a request. The line that says ready SHALL NOT mention it.

#### Scenario: Named
- **WHEN** every check holds
- **THEN** the line that starts with "Not looked at:" names `read_discussion` and `import_reports <legislature> --dry-run`

### Requirement: The site opens last
The steps of a first deployment and of a restore on a new server SHALL start the database alone, load and check the data, and start the application and the proxy only after that. In a first deployment that last step SHALL wait for the owner's explicit yes. The automatic checks SHALL run the closed start on the production stack and SHALL fail when anything but the database runs after it.

#### Scenario: Data being loaded
- **WHEN** the steps before the opening have been followed
- **THEN** only the database runs and nothing answers on the ports of the site

#### Scenario: The owner has not said yes
- **WHEN** the data is loaded and checked
- **THEN** the steps stop before the command that starts the application and the proxy

### Requirement: Slow and large uploads stop at the proxy
The proxy SHALL receive the whole body of a request before it passes the request to the application, and SHALL refuse a body larger than 1 MB. It SHALL NOT limit the time an answer may take.

#### Scenario: Many unfinished forms
- **WHEN** more senders than the application has threads each send a form without finishing it
- **THEN** a page is still answered

#### Scenario: A large body
- **WHEN** a body of 2 MB is sent
- **THEN** the answer is 413

### Requirement: A server runs the code its data was made with
The first-run runbook SHALL check out a named commit, SHALL have it recorded outside the server, and the steps of a restore SHALL use the recorded commit.

#### Scenario: Main has moved on
- **WHEN** the code on the main branch is newer than the exported data
- **THEN** the commands of the runbook install the commit chosen for the server
