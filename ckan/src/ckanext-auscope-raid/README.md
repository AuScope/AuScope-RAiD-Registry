# AuScope RAiD extension

This CKAN 2.12.1 extension provides local research activity records through the
`auscope_raid` plugin and the `raid` dataset type. It uses AuScope Composite
for repeating metadata and CKAN Scheming for forms, display and persistence.

## Installation

This directory is part of the application repository. The application's
`docker-compose.raid.yml` builds a wheel from this source. Rebuild the CKAN
service after changing Python, assets or the schema. See the
[application README](../../../README.md) for the Core source checkout, the
Compose project, and the pinned Composite and Scheming dependencies. Core
must include the ROR service and picker described below.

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

The registry's Research Activities navigation opens `/raid/`. Users with CKAN
creation permission can open the Scheming form at `/raid/new`. When `raid` is
the sole registered package type, legacy search and create links under
`/dataset` redirect to their RAiD equivalents. The legacy create URL rejects
submissions. Action API clients can use `package_create` with `type: raid` or
omit `type`. Requests for other types are rejected in a RAiD-only registry.

## Metadata mapping

The fields use the [RAiD core metadata documentation](https://metadata.raid.org/en/latest/core/core.html)
as their reference. The vocabulary values are stored as URIs. The schema stores
CKAN Action API data in CKAN's shape.

| RAiD property | CKAN field | Local scope |
| --- | --- | --- |
| [`title[]`](https://metadata.raid.org/en/latest/core/titles.html) | `title`, `raid_title_start`, `raid_title_language`, `raid_titles[]` | The native title is the current primary title and CKAN's catalogue/search title. Composite stores dated historical primary titles and typed short, acronym and alternative titles. |
| [`description[]`](https://metadata.raid.org/en/latest/core/descriptions.html) | `notes`, `raid_description_language`, `raid_descriptions[]` | Native notes supply the primary description when any description is supplied. Composite stores typed supplementary descriptions with optional language per row. |
| [`date`](https://metadata.raid.org/en/latest/core/dates.html) | `raid_start_date`, `raid_end_date` | Start is required for an active record. End is optional. Date precision is preserved. |
| [`contributor[]`](https://metadata.raid.org/en/latest/core/contributors.html) | `raid_contributors[]` | One row per ORCID or ISNI URI, with dated administrative position history, leader/contact flags and zero or more CRediT roles. |
| [`organisation[]`](https://metadata.raid.org/en/v1.6/core/organisations.html) | `raid_organisations[]` | Optional. Each local row contains one organisation and role period. Rows with the same ROR identify the same organisation over time. |
| [`relatedObject[]`](https://metadata.raid.org/en/latest/core/relatedObjects.html) | `raid_related_objects[]` | Optional. Each row records one persistent identifier, its scheme, a resource type and one or more categories. |
| [`alternateIdentifier[]`](https://metadata.raid.org/en/latest/core/alternateIdentifiers.html) | `raid_alternate_identifiers[]` | Optional identifier and free-text type pairs for the same activity. |
| [`alternateUrl[]`](https://metadata.raid.org/en/latest/core/alternateUrls.html) | `raid_alternate_urls[]` | Optional HTTP or HTTPS project websites. |
| [`relatedRaid[]`](https://metadata.raid.org/en/latest/core/relatedRaids.html) | `raid_related_raids[]` | Optional RAiD identifiers with a directed relationship type. |
| [`spatialCoverage[]`](https://metadata.raid.org/en/latest/extended/spatialCoverages.html) | `raid_spatial_coverages[]` | Optional ordered list of named locations, with a canonical OpenStreetMap URI and optional place descriptions. |
| [`access`](https://metadata.raid.org/en/latest/core/access.html) | `raid_access_type`, `raid_embargo_expiry`, `raid_access_statement`, `raid_access_statement_language` | Open by default. Embargoed access requires private CKAN visibility. Active embargoed records require a full expiry date and statement. The statement language is optional. |
| [`identifier`](https://metadata.raid.org/en/latest/core/identifier.html) and [`metadata`](https://metadata.raid.org/en/latest/core/metadata.html) | CKAN `id`, `name`, `owner_org`, and timestamps serve local catalogue operations | RAiD identifiers, registration agency, registered owner/service point, licence and service-managed registration data belong to a future registration workflow. |

Repeating fields accept lists of mappings or JSON strings. CKAN returns the
groups as JSON strings through the Action API. Use `package_patch` to retain
omitted values and an empty list to remove the rows of an optional group.

### Titles, descriptions and language

The current title uses the Primary type implicitly. Each Composite title row
stores `text`, `type`, `start`, `end` and optional `language`. The date keys
map to RAiD `startDate` and `endDate`. The types are under
`https://vocabulary.raid.org/title.type.schema/` with IDs `5` (Primary),
`157` (Short), `156` (Acronym) and `4` (Alternative). The shared type
`schemaUri` is `https://vocabulary.raid.org/title.type.schema/376`. These
IDs follow the existing project mapping and the official
[metadata documentation at revision `f696c2f`](https://github.com/au-research/raid-metadata/tree/f696c2fa53b1c8cfa79966283cb83f2851bd39f4/rtd/docs/source/core).
The published v1.6.4 [title](https://metadata.raid.org/en/v1.6.4/core/titles.html)
and [description](https://metadata.raid.org/en/v1.6.4/core/descriptions.html)
specifications use different type IDs.

The form promotes one current acronym and one Objectives description to
dedicated fields. Additional acronyms and Objectives remain in the repeating
lists. Any description requires exactly one Primary description, stored in
CKAN's Markdown-enabled `notes` field.

Use **Title dates and history** to record a replacement. Add the outgoing
primary title with its start and end, then update the current primary title
and its start in the same save. Ordinary edits are corrections. Historical
primary periods require both dates and must end before today. Partial dates
are checked as inclusive calendar ranges and stored at the precision entered.
The current primary title and supplementary titles default to the record's
creation date when saved without a start.

Title and description language defaults to `eng` in both the form and the
Action API. Set `ckanext.auscope_raid.default_language` in the CKAN configuration
to use another assigned ISO 639-3 code. CKAN stores the language code in
the established fields and retains supplied codes on edit. The title and
description wire mapping in `title_description.serialize_title_description`
adds the fixed ISO schema URI and uses the registry's established vocabulary
IDs and type schema URIs. Access statement language remains optional.

Title text is limited to 100 characters and descriptions to 1,000. The form
displays existing over-limit text and its count and requires a correction
before saving. The supplied ANSIR workbook has the following over-limit
cells. Each entry gives the worksheet row and character count after trimming.

| Column | Worksheet row (characters) |
| --- | --- |
| `title_primary` | 28 (117), 31 (108), 33 (130), 56 (103), 91 (121) |
| `description_primary` | 16 (1,071), 53 (1,064), 55 (1,141) |
| `description_objectives` | 2 (1,338), 4 (1,544), 16 (1,349), 20 (1,071), 22 (1,072), 41 (1,164), 61 (1,099), 81–83 (1,075 each), 86 (1,313), 89 (1,365), 90 (1,670), 91 (2,029) |

### Contributor position history

The [RAiD contributor specification](https://metadata.raid.org/en/latest/core/contributors.html)
shows `position` as an array and describes its occurrence as one position at
any given time. Each contributor has one or more position periods. Position
titles come from the controlled vocabulary.

| CKAN key within `raid_contributors[]` | RAiD property | Value |
| --- | --- | --- |
| `id` | `contributor[].id` and `contributor[].schemaUri` | ORCID or ISNI URL. The identifier scheme is inferred as `https://orcid.org/` or `https://isni.org/`. |
| `position[].id` | `contributor[].position[].id` | A URI under `https://vocabulary.raid.org/contributor.position.schema/` ending in `307` (Principal or Chief Investigator), `308` (Co-investigator or Collaborator), `309` (Partner Investigator), `310` (Consultant) or `311` (Other Participant). |
| `position[].schemaUri` | `contributor[].position[].schemaUri` | Fixed at `https://vocabulary.raid.org/contributor.position.schema/305`. CKAN fills this in if omitted. |
| `position[].startDate` | `contributor[].position[].startDate` | Required for new position objects. |
| `position[].endDate` | `contributor[].position[].endDate` | Optional. An omitted end marks an open period. |
| `roles[]` | `contributor[].role[]` | Each CRediT URI maps to `role[].id` with `schemaUri` equal to `https://credit.niso.org/`. |
| `leader`, `contact` | `contributor[].leader`, `contributor[].contact` | CKAN's `"yes"` maps to true. An empty or absent flag is unset. An active record requires at least one leader and one contact. |

The browser form uses a Composite card for each contributor. Add dated positions,
choose CRediT roles and set the leader/contact flags inside that card. Position
periods follow the card when it moves or its identifier is corrected.
In the Action API, send the history inline as `position: [{...}, {...}]`.
Supply the complete contributor field for `package_update` and whenever
`package_patch` replaces it. A patch that omits the field retains its data.

Dates retain their supplied precision in `YYYY`, `YYYY-MM` or `YYYY-MM-DD`.
Validation rejects inverted ranges, exact duplicate position periods and
overlap established by the supplied dates. Two open periods with known starts
overlap. The specification leaves the meaning of a shared end/start date and
overlap at partial precision unspecified. A same-day handover and overlap
that depends on unknown months or days are accepted. Gaps are accepted because
the specification gives no continuity rule for periods outside participation.

Existing scalar `position`, `position_start` and `position_end` records
display and edit without a bulk migration. The next successful write converts
them to the position array, preserving dates and other contributor fields.
Legacy scalar submissions are still accepted. New positions need a supplied
start date. An existing undated period retains its unknown start until an
editor supplies it.
Overlap involving that period cannot be established from a missing start.

### AuScope contributor details

The contributor card accepts the optional example fields
`contributor_honoury_title`, `contributor_name` and `contributor_email`.
The example's `contributor_id` maps to the existing `raid_contributors[].id`.
Enter an honorific manually. When selecting an ORCID researcher, the picker
prefers the published name and uses the given and family names when needed.
The name is saved locally, so it remains visible when ORCID is unavailable.
An editor can correct it while keeping the PID. The card shows whether the
name came from ORCID or was entered manually.

The current visibility assumption is that a saved title and name can appear
on a public activity. Email is visible only to users with CKAN permission to
edit that activity. The authorised Action API represents email inside the
contributor object. CKAN keeps the address itself in private per-dataset
plugin data and stores an opaque reference in `raid_contributors`. Public
pages and API responses, and the search index for every user, exclude the
address and reference. Responses containing contact data are marked private
and no-store. Set `contributor_email` to an empty string to clear it.
An update omitting the email keeps the existing value for the same PID.

An editor can explicitly import a public, verified ORCID email when ORCID
provides one. Search results and public lookup responses omit addresses.
The imported address is editable and follows the same local visibility
rules as a manually entered address. Changing the PID clears the previous
person's title, name and email in the form while retaining the card's project
positions, roles and flags.

Confirm public display of titles and names, who may correct a name, and
whether importing public ORCID email is appropriate before wider rollout.
Treat the name source as an editing aid. The standard ARDC contributor
mapping uses only the PID, scheme, positions, roles and flags. AuScope titles,
names, source labels and email are excluded from that mapping. This
extension currently does not send an ARDC payload.
[ORCID email visibility](https://info.orcid.org/ufaqs/why-cant-i-read-all-email-addresses/)

The Registry's bundled extension is the source used by the Dockerfile. Apply
RAiD changes there. The separate local RAiD source copy predates the bundled
position-history implementation.

Use the Core development override to try the new ORCID picker before a Core
release is pinned. Set `AUSCOPE_ORCID_ENVIRONMENT` to `sandbox` or
`production` and provide `AUSCOPE_ORCID_CLIENT_ID` and
`AUSCOPE_ORCID_CLIENT_SECRET` to the CKAN process using environment secrets.
The current pinned Core build and periods of provider unavailability permit
direct PID entry. Researcher names and affiliations are display information.

Confirm with ORCID how delegated collection and its provenance will be handled
in production. Confirm the accepted ISNI path, ORCID environment, role
omission rules and contributor authentication status with the target ARDC
member API before enabling export. The CKAN mapping above is a proposed
translation. [ORCID collection guidance](https://info.orcid.org/documentation/collecting-and-sharing-orcid-ids/)
· [ARDC reference OpenAPI](https://github.com/au-research/raid-au/blob/main/api-svc/idl-raid-v2/src/raido-openapi-3.0.yaml)
The specification describes first-contributor and record-creation defaults.
The history form and position-array API require the editor or caller to
supply the position and start explicitly.

### Participating organisations

The local baseline for this block is the published RAiD metadata schema
**v1.6**. The controlled organisation-role snapshot is the v1.6 list of URI
values `https://vocabulary.raid.org/organisation.role.schema/182` through
`/188`, from role scheme `https://vocabulary.raid.org/organisation.role.schema/359`.
The pinned documentation supplies the term set. A separate deployed vocabulary
release identifier was unavailable.

| Local row key | RAiD property |
| --- | --- |
| `id` | `organisation.id`. Canonical HTTPS ROR URL, with `https://ror.org/` as the implicit identifier `schemaUri`. |
| `name` | Optional display snapshot. It is local metadata. |
| `role` | `organisation.role.id`. Stored as a controlled URI with role `schemaUri` implicit in the schema. |
| `role_start` | Required `organisation.role.startDate`. |
| `role_end` | Optional `organisation.role.endDate`. |

Use the picker to select an active ROR record. Existing selections render from
the saved name or ROR URL when lookup is unavailable. The Action API validates
syntax and the ROR check digits locally, so it can accept a validly formed
historical ID without a network request. Browser searches use the read-only
Core endpoint. The CKAN `owner_org` field continues to control catalogue
ownership and permissions separately from participation.

Each supplied row requires its identifier, explicit role and start date.
Partial dates retain their precision. Role periods are inclusive. For
chronology and overlap, partial starts use the earliest possible day and
partial ends the latest possible day. Roles for one ROR and lead periods across
all RORs must be disjoint. Active records with current participation require a
current lead on the server calendar date. Records with only historic or future
participation require a lead somewhere in the recorded periods. Drafts defer
lead presence until activation. This local model allows lead handovers without
overlap and does not assign a lead automatically.

Before export, confirm the deployed ARDC API version and vocabulary revision,
the wire cardinality of `organisation.role`, support for historical rows,
partial date handling and boundary rules, and any additional lead or registry
status checks. These local records have no ARDC registration payload mapping.

### Related objects

This block uses RAiD Metadata Schema **1.0**, section 8, from the `latest`
documentation reviewed on 8 December 2026. Vocabulary choices come from
**RAiD-CL v1.7.2**, released on 11 August 2026. The local form offers the four
schemes listed in ARDC's service guide. ARK and ISBN are published vocabulary
terms. The RAiD schema appendix lists both as pending service support.
[Metadata specification](https://metadata.raid.org/en/latest/core/relatedObjects.html)
[Pinned metadata source](https://github.com/au-research/raid-metadata/blob/f696c2fa53b1c8cfa79966283cb83f2851bd39f4/rtd/docs/source/core/relatedObjects.rst)
[Versioned vocabulary](https://vocabs.ardc.edu.au/registry/api/resource/downloads/5685/raid-cl-v1_7_2.ttl)
[ARDC service guide](https://documentation.ardc.edu.au/raid/identifiers-accepted-for-raid-relationships)
[Schema appendix](https://metadata.raid.org/en/latest/appendix-not-implemented.html)

| Local row key | RAiD property | Values |
| --- | --- | --- |
| `id` | `relatedObject.id` | DOI, Handle, RRID or Wayback snapshot. Recognized aliases and bare identifiers are normalized to HTTPS resolver URLs. |
| `scheme` | `relatedObject.schemaUri` | `https://doi.org/`, `https://hdl.handle.net/`, `https://scicrunch.org/resolver/` or `https://web.archive.org/`. |
| `type` | `relatedObject.type.id` | One of the 28 RAiD type URIs. The type `schemaUri` is implicit and fixed at `https://vocabulary.raid.org/relatedObject.type.schema/329`. |
| `categories` | `relatedObject.category[].id` | A list of distinct category URIs with prefix `https://vocabulary.raid.org/relatedObject.category.id/`. Input is `191`, Output is `190`, and Internal Process Document is `192`. Each category `schemaUri` is implicit and fixed at `https://vocabulary.raid.org/relatedObject.category.schemaUri/386`. |

The server checks the format against the selected scheme, including numeric
Handle prefixes, namespaced RRIDs and a 14-digit Wayback timestamp followed by
the original absolute HTTP or HTTPS URL. Each row needs an identifier, a type
and one to three categories. CKAN detects the identifier scheme when omitted.
Use a single row for each identifier and select all
applicable categories. DOI duplicate checks compare both resolver aliases and
ignore DOI name case. DOI and Handle duplicate checks also compare decoded
identifier names. Local validation checks syntax. Resolver availability,
identifier existence, and whether a Wayback capture exists remain service-side
checks.

The CKAN Action API accepts a list of row objects or a JSON string containing
that list. It returns the group as a JSON string when populated. Use
`package_patch` without the field to retain it, or send
`"raid_related_objects": []` to clear it. With `package_update`, send the full
record including the related objects to retain them. The related object form
uses Composite to add, edit, and remove rows. Removing the last row and saving
clears the group. CKAN file and link resources are managed independently.

**Look up DOI** asks DataCite and then Crossref when needed. **Apply suggestion**
copies the proposed title and mapped type into the editable row. The optional
title is stored locally. Core supplies identifier syntax, the reusable lookup
control, and a worker-wide provider client with fixed hosts, redirects disabled,
and connection and read timeouts. RAiD's existing endpoint checks editor
permissions and maps provider types to the RAiD vocabulary. Categories,
duplicate validation and serialization remain in the RAiD extension.

### Alternate identifiers, websites and related RAiDs

The three new repeating fields use the same CKAN list/JSON and patch conventions
as related objects. Alternate identifiers require free-text `id` and `type`.
Identifier type suggestions are editable. Website rows require `url`, and
related RAiD rows require the target `id` and a relationship `type` URI.
Relationship directions are stated from the current activity's perspective.

An importer can populate `raid_id` with an already minted RAiD name. This
optional Action API field is carried through browser edits. The picker searches
local activities that the viewer can read, including drafts, by partial title,
acronym or RAiD identifier. Drafts and activities without a valid RAiD appear
as unregistered and cannot be selected. An external RAiD can also be entered manually.
CKAN keeps the selected activity's resolved title in the editor session and
retrieves it on demand when the card is opened again.
[RAiD name format](https://metadata.raid.org/en/latest/core/identifier.html)
[ARDC member and federation API overview](https://documentation.ardc.edu.au/raid/using-the-raid-api)

`ckanext.auscope_raid.relationships.serialize_relationships(record)` produces
the four canonical RAiD blocks for validated local metadata. It supplies the
type, category and relationship schema URIs and excludes local display labels.
Resolve retained legacy vocabulary values before registration.
The four blocks match the S08–S11 fields and required children published in
the ARDC Demo and Production OpenAPI 3.1 descriptors. Live acceptance of a
complete registration payload remains to be verified against the selected
service point. [Demo OpenAPI](https://api.demo.raid.org.au/docs)
[Production OpenAPI](https://api.prod.raid.org.au/docs)

The registry currently runs
without a Schema.org publishing profile. A future profile can map alternate
identifiers to `identifier` with `PropertyValue` and can evaluate `sameAs`
for URLs known to identify the same activity. S08 categories and all eight
S11 directions need an explicit crosswalk before publication; a generic
`relatedLink` would discard relationship meaning.

## Validation and publication

- CKAN requires a primary title and slug. An active record requires a research
  start date, at least one contributor, a project leader and a project contact.
  One contributor may serve both functions. Supplied Composite rows require
  their identifying fields.
- Titles allow 100 characters. Descriptions and access statements allow
  1,000 characters. Types, positions and CRediT roles use controlled lists.
  Contributor identifiers pass local syntax and check-digit checks.
- Activity, title, contributor position and organisation role dates accept
  `YYYY`, `YYYY-MM` or `YYYY-MM-DD` through the shared Core partial-date
  picker. Enter a date directly or choose Year, Month or Full date in the
  calendar. The editor reopens with the precision that was saved.
  Date range validation rejects an end date when it is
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

## Geographic coverage

Use the local Core Compose override described in the [registry development guide](../../../docs/raid-extension.md#develop-core-composite-and-raid-together). The picker requires the current Core checkout. With search configured, open **Geographic coverage**, add a location, and search by place name. You can always paste a node, way or relation URL. Saved records display the last selected label or the URI.

Write `raid_spatial_coverages` as a list of objects or a JSON string containing that list. Each object takes `id`, optional `label`, and optional `place` entries with `text` and `language`. The server derives `schema_uri` from the identifier, rejects duplicate canonical identifiers, and fills omitted description languages with `eng`. The edit form has no language selector and preserves existing language codes. CKAN returns populated location lists as JSON strings. Omit the field in `package_patch` to retain its value or send `[]` to clear it.

`ckanext.auscope_raid.spatial_coverage.serialize_spatial_coverage(dataset)` maps the saved CKAN field to the RAiD `spatialCoverage` fragment. It adds the ISO 639 language scheme, omits empty optional fields, and leaves display labels in CKAN. Registration with an agency remains a separate workflow.

## Decisions for registration

Confirm the RAiD API version and pin the metadata and vocabulary versions used
for export. Agree on language capture, historical primary titles, title
start-date defaults, and when to verify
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
