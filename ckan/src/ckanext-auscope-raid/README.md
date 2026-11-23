# AuScope RAiD extension

This CKAN 2.12.1 extension provides local research activity records through the
`auscope_raid` plugin and the `raid` dataset type. It uses AuScope Composite
for repeating metadata and CKAN Scheming for forms, display and persistence.

## Installation

This directory is part of the application repository. The application's
`docker-compose.raid.yml` builds a wheel from this source. Rebuild the CKAN
service after changing Python, assets or the schema. See the
[application README](../../../README.md) for the Compose project and pinned
Core, Composite and Scheming dependencies.

For an existing CKAN 2.12.1 installation with those dependencies, use CKAN's
Python environment and run `python -m pip install ./ckan/src/ckanext-auscope-raid`
from the application root. Merge these settings into the existing CKAN
configuration and restart CKAN.

```ini
ckan.plugins = auscope_core auscope_composite auscope_raid scheming_datasets
scheming.presets = ckanext.scheming:presets.json ckanext.auscope_composite:presets.json
scheming.dataset_schemas = ckanext.auscope_raid:raid.yaml
ckan.dataset.create_on_ui_requires_resources = false
```

The last setting applies across the CKAN instance. It allows a record to be
created without uploading a resource. See the
[extension guide](../../../docs/raid-extension.md#production-base-image) for
the production-base Docker build.

## Metadata mapping

The fields use the [RAiD core metadata documentation](https://metadata.raid.org/en/latest/core/core.html)
as their reference. The vocabulary values are stored as URIs. The schema stores
CKAN Action API data in CKAN's shape.

| RAiD property | CKAN field | Local scope |
| --- | --- | --- |
| [`title[]`](https://metadata.raid.org/en/latest/core/titles.html) | `title`, `raid_title_start`, `raid_titles[]` | The native title is the current primary title. Composite stores other titles with the controlled short, acronym and alternative types and optional dates. |
| [`description[]`](https://metadata.raid.org/en/latest/core/descriptions.html) | `notes`, `raid_descriptions[]` | Native notes supply the primary description when any description is supplied. Composite stores typed supplementary descriptions. |
| [`date`](https://metadata.raid.org/en/latest/core/dates.html) | `raid_start_date`, `raid_end_date` | Start is required for an active record. End is optional. Date precision is preserved. |
| [`contributor[]`](https://metadata.raid.org/en/latest/core/contributors.html) | `raid_contributors[]` | One row per contributor, identified by an ORCID or ISNI URI. Includes one administrative position, optional position dates, leader/contact flags and zero or more official CRediT roles. The identifier scheme is inferred from the URI. |
| [`access`](https://metadata.raid.org/en/latest/core/access.html) | `raid_access_type`, `raid_embargo_expiry`, `raid_access_statement` | Open by default. Embargoed access requires private CKAN visibility. Active embargoed records require a full expiry date and statement. |
| [`identifier`](https://metadata.raid.org/en/latest/core/identifier.html) and [`metadata`](https://metadata.raid.org/en/latest/core/metadata.html) | CKAN `id`, `name`, `owner_org`, and timestamps serve local catalogue operations | RAiD identifiers, registration agency, registered owner/service point, licence and service-managed registration data belong to a future registration workflow. |

Repeating fields accept lists of mappings or JSON strings. CKAN returns the
groups as JSON strings through the Action API. Use `package_patch` to retain
omitted values and an empty list to remove the rows of an optional group.
Within a contributor row, submit the ORCID or ISNI URL as `id`, the
administrative position URI as `position`, and the CRediT URIs in `roles`.
Set `leader` and `contact` to the string `"yes"` when applicable. Omit those
keys when they do not apply.

## Validation and publication

- CKAN requires a primary title and slug. An active record requires a research
  start date, at least one contributor, a project leader and a project contact.
  One contributor may serve both functions. Supplied Composite rows require
  their identifying fields.
- Titles allow 100 characters. Descriptions and access statements allow
  1,000 characters. Types, positions and CRediT roles use controlled lists.
  Contributor identifiers pass local syntax and check-digit checks.
- Activity, title and position dates accept `YYYY`, `YYYY-MM` or
  `YYYY-MM-DD`. Date range validation rejects an end date when it is
  unambiguously before the corresponding start date.
- Embargoed records require explicit private CKAN visibility. Open access
  clears any supplied or stored embargo fields. Changing RAiD access to open
  leaves CKAN visibility under the editor's control.
- A CKAN Action API draft can omit activity start, contributors, leader/contact,
  and the embargo expiry and statement. Supplied rows and values must pass
  validation. Activation checks the complete record. The browser's one-step
  create form creates an active record.
- CKAN title and description are searchable through standard catalogue search.
  CKAN organization membership, privacy and draft state govern local access.

## Decisions for registration

Confirm the RAiD API version and pin the metadata and vocabulary versions used
for export. Agree on language capture, historical primary titles, contributor
position history, title and position start-date defaults, and when to verify
ORCID and ISNI against their registries. Review which additional RAiD metadata
blocks the registry needs and map CKAN organizations to registered owners and
service points. The official maximum embargo is 18 months from RAiD
registration. Enforcing that interval requires a trusted registration date.
Release at expiry requires an agreed publication workflow. Locally, access
remains private until an authorized editor changes the visibility.

## Tests

Run the validator suite from the extension in the CKAN Python environment with
`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and `python -m pytest tests/test_validators.py`.
The integration suite in `tests/test_registry.py` uses pytest and Playwright.
The application guide gives the disposable Compose commands.
