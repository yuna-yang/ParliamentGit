# search-engines Specification

## Purpose
Decide whether search engines may list the site, and let them find each dossier under one address and a title that says what it is about.

## Requirements

### Requirement: One setting decides whether search engines may list the site
The setting `SEARCH_ENGINES` SHALL be off unless the deployment sets it to 1. While it is off every answer SHALL carry `X-Robots-Tag: noindex`, `robots.txt` SHALL block nothing and name no sitemap, and `/sitemap.xml` SHALL answer 404. The deployment guide SHALL say who switches it on and when, and the smoke test of a deployment SHALL fail when the header is missing while the site is to be kept out.

#### Scenario: Before the owner opens the site to search engines
- **WHEN** any page, file, feed, data answer, redirect or unknown address is asked for
- **THEN** the answer carries `X-Robots-Tag: noindex`

#### Scenario: The setting is on
- **WHEN** the page of a dossier is asked for
- **THEN** the answer does not carry that header

### Requirement: What stays out of search results
With the setting on, search results, filtered lists of dossiers, the report form and the pages for citing a paragraph SHALL carry `noindex`, and `robots.txt` SHALL block the pages of a single change.

#### Scenario: A filtered list
- **WHEN** `/?compared=1` is asked for
- **THEN** the answer carries `noindex`

### Requirement: A sitemap of the dossiers
With the setting on and `SITE_URL` set, `/sitemap.xml` SHALL name the start page, the About page and the main page of every stored dossier, and `robots.txt` SHALL name the sitemap.

#### Scenario: A dossier is imported
- **WHEN** a new dossier is stored
- **THEN** the sitemap names its main page

### Requirement: Each page names one main address
A page that may be listed SHALL name one canonical address, built from `SITE_URL`: without leading zeros in a dossier's number, without options of the page, with the page number only for a later page of a list, and with the number that is shown. A page of a release SHALL name the page of its dossier. An unknown address SHALL name none, and neither SHALL a later page of a list that is opened with other options.

#### Scenario: A number past the end of the list
- **WHEN** `/?page=999` shows the last page
- **THEN** the canonical address has the number of the last page

### Requirement: Titles say what the bill is about
The title of a dossier's pages SHALL start with the title of the bill in its own words, at most 70 characters, cut between words with an ellipsis where words are left out, followed by the kind of page and the code. Where a longer title states a purpose, that purpose SHALL be kept rather than the name of the law that is changed.

#### Scenario: A bill that changes a law
- **WHEN** the title is "Wetsvoorstel tot wijziging van de wet van ..., teneinde een algemeen omgangsverbod in te voeren met minderjarigen ..."
- **THEN** the page title starts with "Wetsvoorstel … teneinde een algemeen omgangsverbod in te voeren…"
