# RAiD Registry: requirements and architecture assessment

- Status: draft for stakeholder review. Planning only; no code, configuration, Git or GitHub changes were made.
- Date: 24 November 2026
- Scope: AuScope RAiD Registry (embedded `ckanext-auscope-raid`), AuScope Core, AuScope Composite, PIDINST (embedded mirror), Codex review `docs/AUSCOPE_CORE_RAID_CURRENT_STATE_REVIEW.md`, ARDC and RAiD public documentation.
- Next step: approve or amend the scope in sections 8 and 9. Detailed feature specifications (section 10) are outlines until then.

## 1. Evidence base and limits

| Source | How it was reviewed | Limit |
| --- | --- | --- |
| Registry repo, embedded RAiD extension | Read `raid.yaml`, `plugin.py`, `validators.py`, README, Dockerfile, Compose files, docs, workflows, `ckan_batch` | No stack run, no tests executed |
| Core, Composite, sibling RAiD | Read selected docs and schema with the file reader | The shell sandbox denied access outside the workspace, so Git state, branches and tests of the siblings were not checked |
| Schema Mapping and ANSIR workbooks | Not parsed. The attachments arrived as compressed binary and the shell could not open `../Doc`. No Python was available | All workbook row counts and ANSIR statistics below come from Codex and are **unverified** |
| PIDINST | Embedded mirror in `ckan/src/ckanext-pidinst-theme`, `ckan_batch` | Standalone repo not available |
| Data and Sample | Not available | Same gap as Codex |
| External | RAiD `latest` titles page, ARDC client-credentials guide | Deployed OpenAPI, sandbox and vocabulary release not checked |

Status labels used in this document: **Verified** (read in current source or official documentation today), **Codex-reported** (taken from the Codex review without independent check), **Proposed** (my recommendation, needs approval), **Open** (needs a stakeholder decision).

## 2. Independent review of the Codex findings

Codex is broadly accurate on the local implementation. I agree with its schema coverage, the absence of any ARDC integration, and its dependency findings. The discrepancies and additions below change planning.

### 2.1 Discrepancies

| # | Codex statement | What I found | Consequence |
| --- | --- | --- | --- |
| D-1 | Registry is on `feature/0-raid-bootstrap`, seven commits ahead of `origin/master` at `beb088e`, tracked tree clean | **Verified:** current branch is `master`; `master`, `origin/master` and `feature/0-raid-bootstrap` all resolve to `57682b7`. The RAiD commits are already on `master` locally and in the local remote ref | Codex baseline is stale. Confirm whether `origin/master` on GitHub really contains the RAiD work, since this repo's history also carries PIDINST releases |
| D-2 | Tracked tree clean | `git status` reports all 22 embedded extension files as deleted (` D`), yet the files read normally and `Test-Path` is true. Likely a sandbox artifact of the shell, not a real deletion | **Open:** please run `git status` outside the sandbox to confirm nothing was deleted |
| D-3 | The review document is part of the baseline | `docs/AUSCOPE_CORE_RAID_CURRENT_STATE_REVIEW.md` is untracked, as is `ckan/src/ckanext-doi/` | The review is not yet under version control |
| D-4 | Sibling `../ckanext-auscope-raid` has no lineage; Dockerfile builds the embedded copy | **Verified** that the Dockerfile copies `src/ckanext-auscope-raid/`. The sibling README tells users that Compose builds from the sibling via `RAID_EXTENSION_SOURCE`, which no Compose file uses. The sibling schema is older: no `form_groups`, no title history, no languages | Two divergent copies with conflicting install instructions. This is a release and onboarding risk Codex understated. Needs a decision (Q-01) |
| D-5 | Title type IDs `5/157/156/4` differ from v1.6.4 and must be pinned | **Verified:** RAiD `latest` uses exactly `5/157/156/4` with scheme `/376`, and states previous primary titles are managed by dates with the type unchanged. The local model ("Historical primary" = type 5 with closed dates) matches `latest` | The risk is only that the deployed ARDC service runs an older schema. Reduce this item to "confirm deployed schema version" |
| D-6 | Keep plugin order `auscope_core auscope_composite auscope_raid scheming_datasets` (registry Phase 2F) | Core ADR-010 requires consumer plugins **before** `auscope_core` so consumer templates take priority. The registry inverts that | Today RAiD overrides templates Core does not override, so nothing breaks. Any future Core override of `package/*` would silently win over RAiD. Needs an agreed rule and a regression test |
| D-7 | Embargo: active embargo requires a full date | **Verified:** `embargo_date` checks format only. A past expiry date is accepted | Add "expiry in the future" and "within 18 months of registration" to the access requirements |
| D-8 | Owner, agency and service point are per-record design decisions | **Verified (ARDC guide):** a client credential belongs to one service point; the access token carries `service_point_group_id`; the API returns every RAiD that service point owns. Environments are demo, stage and prod with separate credentials; tokens have no refresh token; at most 10 active credentials | Registered ownership is fixed by the credential, not chosen per record. CKAN organisations cannot map to different owners unless AuScope holds several service points and credentials. This simplifies the model and turns Q-03 into a governance question |
| D-9 | Backlog lists Core (C1–C6) and RAiD (R1–R15) only | R1 depends on a Composite release containing `2b62536`, but there is no Composite backlog item | Add a Composite release issue (CP-1) |
| D-10 | Reuse list | Codex does not mention `ckan_batch`, the existing PIDINST spreadsheet importer (openpyxl, ckanapi, created/failed/skipped result model, notebooks) | Reuse its structure for the ANSIR importer instead of writing a new one from scratch |
| D-11 | Docs describe Composite row preservation | `docs/raid-extension.md` Phase 2F describes browser preservation of API-only keys as current behaviour; the pinned Composite `6975c93` predates the fix | Documentation overstates the default image. Fix when the pin moves |

### 2.2 Points where I agree and would raise priority

- Release dependencies come from a Core commit on a feature branch (`085ebf3`, `feature/0-ror-lookup`) and an unreleased Composite commit, fetched from sibling `.git` directories at build time. No clean runner can build the image. This blocks everything else.
- The only GitHub workflows are inherited PIDINST image and batch release workflows. There is no RAiD CI.
- Contributor rows require a unique ID and hold one position, so a person's position history cannot be recorded. RAiD models positions as a list with dates per contributor.

## 3. Completed versus remaining work

| Area | State | Evidence |
| --- | --- | --- |
| CKAN 2.12.1 stack, separate DB/Solr/Redis, RAiD-only dataset type, legacy route redirects | Done locally | Compose, `plugin.py` |
| Local capture and validation: titles with history and language, descriptions, dates, contributors (ORCID/ISNI checksum, CRediT, leader/contact), organisations (ROR, role periods, lead rules), related objects (DOI/Handle/RRID/Wayback), open/embargo access | Done locally, not checked against ARDC | `raid.yaml`, `validators.py` |
| Grouped form sections and form page | Done, but only with an editable Core checkout; default image falls back | Docs, Dockerfile pin |
| API-only row metadata preservation | Done in Composite, not in the image | Composite `2b62536` |
| Reproducible release, RAiD CI | Not started | Dockerfile, workflows |
| ARDC client, minting, identifier store, update/sync, error recovery | Not started | No code |
| Payload serialiser (CKAN to RAiD JSON) | Not started | No code |
| Subjects, spatial coverage, alternate IDs/URLs, related RAiDs | Not started | Schema |
| Embargo clock and expiry, archive/closure | Not started | Validators |
| ANSIR import | Not started; PIDINST importer exists for reuse | `ckan_batch` |
| Production identity (OIDC/AAF), TLS, backup, monitoring | Not started for RAiD | README "Registry scope" |

## 4. Requirements classification

### 4.1 Standard RAiD requirements (set by the RAiD schema and ARDC service)

Verified against official documentation where marked; the rest is Codex-reported and must be confirmed against the deployed API.

| ID | Requirement | Source |
| --- | --- | --- |
| S-01 | Mandatory blocks: identifier, metadata, date, title, contributor, access | RAiD schema |
| S-02 | Exactly one current primary title; previous primaries managed by dates, type unchanged; title ≤ 100 characters | **Verified** (`latest` titles) |
| S-03 | Title, description and statement language as ISO 639-3 with scheme `https://www.iso.org/standard/74575.html` | **Verified** |
| S-04 | Contributor identifier, position with dates, leader and contact flags, CRediT roles | RAiD schema |
| S-05 | If organisations are supplied, ROR IDs with dated roles and a lead | RAiD schema |
| S-06 | Embargo needs expiry within 18 months of registration and a statement | RAiD schema |
| S-07 | `identifier.*` and `metadata.*` are service-assigned and read-only; version increments on update | RAiD schema |
| S-08 | Integration authenticates as a service point with client credentials per environment (demo, stage, prod) | **Verified** (ARDC guide) |
| S-09 | Optional extended blocks: subject, spatialCoverage, alternateIdentifier, alternateUrl, relatedRaid | RAiD schema |

### 4.2 AuScope-specific requirements

| ID | Requirement | Status |
| --- | --- | --- |
| A-01 | Run on CKAN 2.12.1 using Core branding and UI, Composite for repeatable rows | Verified in source |
| A-02 | CKAN organisations and roles control local editing; separate from RAiD participation and registered ownership | Verified in source; mapping open |
| A-03 | Local records can exist before or without registration (drafts, curation) | Implemented; confirm it is intended |
| A-04 | Local validation is at least as strict as the service, so failed registrations are rare | Proposed |
| A-05 | ANSIR projects imported through a curated, repeatable process with a stable source key | Open (Q-08) |
| A-06 | Fields outside the RAiD schema (methods, instruments, sites, sensitivity) are either local metadata, links to other systems, or excluded | Proposed (section 6) |
| A-07 | Do not break PIDINST, Data or Sample; RAiD adopts shared releases independently | Verified as policy (Core ADR-020) |
| A-08 | Subject capture with ANZSRC FoR via the Core picker | Open (Q-10) |
| A-09 | Geographic coverage and footprints | Open (Q-11) |
| A-10 | Link ANSIR instruments to PIDINST DOIs as related objects of type Instrument | Proposed; reuses an existing AuScope PID system |

## 5. Ownership boundaries (proposed)

| Concern | Core | Composite | RAiD extension | Other |
| --- | --- | --- | --- | --- |
| Branding, layout, form page, form groups, facet UI | Owns | | Consumes via adapters | |
| Vocabulary lookups (FoR, EPSG, ROR; future SEO, GCMD, ORCID) | Owns provider and picker | | Owns field mapping and stored shape | |
| Geographic validation primitives | Owns | | Owns spatial policy | `ckanext-spatial` if search is needed |
| Repeatable row parsing, storage, browser widget | | Owns | Owns domain rules | |
| RAiD schema, domain validators, vocabularies pinned to a RAiD version | | | Owns | |
| Payload serialiser, ARDC client, registration state, sync, reconciliation | | | Owns | Infrastructure owns secrets |
| ANSIR importer | | | Owns mapping rules | Proposed new `ckan_batch` reader, not a CKAN plugin |
| Instrument and station inventories | | | Links only | PIDINST and domain repositories |
| DOI/DataCite (PIDINST) | | | Not shared | Different contract; share patterns, not code |

Decisions embedded in this table:

- **No new shared "PID" extension.** The ARDC client has one consumer. Keep it in the RAiD extension (YAGNI). Revisit only if a second application needs RAiD.
- **Registration state lives outside Scheming fields.** Store RAiD identifier, version, service timestamps, sync status and last error in a dedicated table owned by the RAiD extension, following the `ckanext-doi` pattern PIDINST already uses (`minted`/`published` state in its own table). Editors cannot overwrite it through `package_update`, and it survives schema changes. Display it read-only on the record. (Proposed; Q-05.)
- **Core gains nothing RAiD-specific.** New Core providers (SEO, GCMD, ORCID) only when a confirmed second consumer exists or the RAiD pilot requires them.

## 6. ANSIR workbook: what becomes RAiD metadata

The workbook should not be mapped column-for-column into RAiD. Proposed classification, based on Codex's column inventory (unverified):

| ANSIR columns (Codex) | Destination | Rationale |
| --- | --- | --- |
| Title, acronym, dates, descriptions, objectives | RAiD title, date, description | Standard blocks; overlength text needs curation, not truncation |
| Contributors, positions, CRediT, leader/contact | RAiD contributor | Missing or shared ORCIDs need stewardship before export |
| Organisations, roles | RAiD organisation | Deduplicate; resolve conflicting roles |
| Internal ID / project code | RAiD alternateIdentifier (if approved) and importer upsert key | Needed for repeatable import |
| Funding with grant PID | RAiD relatedObject type Funding; funder as organisation role Funder | Bare award codes stay local |
| Keywords, field methods | RAiD subject (FoR) plus keywords, or local metadata | Technique names ("passive seismic") are methods, not subjects |
| Instruments | relatedObject type Instrument linking PIDINST DOIs | Counts and serials belong in PIDINST |
| Region, coordinates, polygons | RAiD spatialCoverage with place URIs; optional local footprint | Raw geometry is not a RAiD field |
| Sites, stations, altitudes, timings | Linked dataset or network DOI | Station inventories do not belong in RAiD |
| Related outputs | relatedObject | Needs type and category crosswalk |
| CARE, sensitivity, community material | Excluded from export; drives visibility decisions | Governance first |
| Access labels | Local visibility plus RAiD access | Meaning of "restricted" and blanks must be defined |
| Updated by, updated at | Import provenance, local only | Protect personal audit data |

## 7. Architectural risks

| # | Risk | Likelihood / impact | Mitigation |
| --- | --- | --- | --- |
| K-1 | Image cannot be built from a clean checkout; depends on sibling `.git` and feature-branch commits | High / high | Release Core and Composite artifacts; pin by version and hash (C1, CP-1, R1) |
| K-2 | Two copies of the RAiD extension diverge | High / medium | Single source of truth (Q-01) |
| K-3 | Deployed ARDC schema differs from `latest` docs (title types, contributor and organisation cardinality) | Medium / high | Contract fixtures from the demo/stage API before writing the serialiser (R2) |
| K-4 | Ambiguous create on timeout produces duplicate RAiDs | Medium / high | Persist an outbound request record before calling; reconcile by listing the service point's RAiDs before retrying (R5) |
| K-5 | Local edits after registration drift from the registered record | High / medium | Explicit sync state, version check, operator queue (R6) |
| K-6 | Registered metadata becomes public while CKAN record is private, or the reverse | Medium / high | Publication policy and a preflight that blocks registration of private records unless embargoed (R7, Q-06) |
| K-7 | Plugin order lets a future Core template override RAiD templates | Low / medium | Agree order rule and add a rendered-template test (D-6) |
| K-8 | Credentials leaked in logs or payloads with personal data logged | Medium / high | Secrets from environment or vault; redact request logging; separate credentials per environment |
| K-9 | Migration of contributor rows when position history is added | Medium / medium | Additive schema change; migration script with dry run; keep old shape readable |
| K-10 | Legacy consumers break when Core changes | Low for RAiD / high for PIDINST | RAiD pins Core versions; C2 compatibility track runs separately |

## 8. Questions requiring stakeholder confirmation

| ID | Question | Owner | Blocks |
| --- | --- | --- | --- |
| Q-01 | Which RAiD extension is authoritative: embedded or sibling? Should it move to its own repository? | Dev lead | R1 |
| Q-02 | Which ARDC environment, API and schema version will AuScope target, and when is stage access available? | ARDC, AuScope | R2–R6 |
| Q-03 | One AuScope service point for all records, or several (for example per facility such as ANSIR)? Who is the registered legal owner? | AuScope governance, ARDC | R2, R5 |
| Q-04 | Does minting happen on user action, on activation, or after curator approval? Who may trigger it? | Product owner | R5 |
| Q-05 | Agree registration state stored in a dedicated table, read-only to editors | Dev lead | R5 |
| Q-06 | Publication rules: may a private CKAN record be registered? What happens at embargo expiry (automatic release or approval)? Who approves? | Stewards | R7 |
| Q-07 | Are contributor IDs mandatory for every contributor, and is ISNI acceptable to the deployed service? Is ORCID authentication by contributors required? | ARDC, stewards | R3, R8 |
| Q-08 | ANSIR pilot scope: which projects, who curates, which source key, one-off or repeatable import? | ANSIR, AuScope | R8, R9 |
| Q-09 | Default start dates for titles and positions when the source has none (creation date, activity start, or reject) | Stewards | R4 |
| Q-10 | Subjects in pilot: FoR only, FoR plus SEO, GCMD? Code depth? | ANSIR | R10, C3, C4 |
| Q-11 | Geography: named places only, or a local footprint? Public precision? Map search needed? | ANSIR, stewards | R11, R12 |
| Q-12 | Production identity: CKAN local accounts, OIDC/AAF as in PIDINST, or both? | AuScope ops | R15 |
| Q-13 | Contributor position history and multiple positions: needed for pilot? | Stewards | R4 |
| Q-14 | Plugin order rule for consumers (Core ADR-010 versus registry Phase 2F) | Core and RAiD leads | R1 |

## 9. Proposed release scope

### 9.1 Foundation (prerequisite, no ARDC dependency)

Reproducible, tested catalogue on released dependencies.

- Single source of truth for the RAiD extension (Q-01).
- Core and Composite released as versioned artifacts, including the form helpers and the Composite preservation fix.
- RAiD CI: build image on a clean runner, validator tests, Action API tests, browser smoke test.
- Plugin order decision with a test.
- Embargo expiry must be a future date (small validation fix).

### 9.2 MVP: register and maintain RAiDs in ARDC stage

Smallest product that proves the registry works end to end with ARDC.

- Contract fixtures from the target ARDC environment (Q-02).
- Serialiser for the blocks already captured: title, date, description, contributor, organisation, related object, access. No new metadata blocks.
- Client-credential authentication, one service point, secrets from environment.
- Mint from a complete, active record on an authorised user action; persist identifier, version and timestamps in the registration table; display read-only.
- Update registered records with version handling; visible sync status and last error; safe retry without duplicate mints.
- Preflight that reports every blocking problem before any call.
- Embargo rules: future expiry, within 18 months of registration date.

Out of MVP: production minting, import, new metadata blocks, automatic embargo release, facets.

### 9.3 ANSIR pilot: production registration for a curated subset

- Production go-live gates: identity profile, TLS, backups and restore, monitoring, credential rotation, rollback (R15).
- Curated ANSIR importer with dry run, reject report and stable key, reusing `ckan_batch` structure.
- Alternate identifier for the ANSIR project ID (if Q-08 confirms).
- FoR subjects with optional keywords via the Core picker (if Q-10 confirms).
- Instrument links to PIDINST DOIs as related objects (if instruments have DOIs).
- Contributor position history only if Q-13 confirms it is needed.

### 9.4 Later enhancements

Spatial coverage and footprints, related RAiDs and alternate URLs, catalogue facets, SEO and GCMD providers, ORCID lookup, automatic embargo release, CARE and Local Contexts, legacy consumer adoption of Core and Composite.

## 10. Proposed feature specifications (outlines)

Each would become a Kiro spec with requirements, design and tasks after scope approval. Acceptance criteria shown are headline criteria only.

| Spec | Repo | Purpose | Headline acceptance criteria | Depends on |
| --- | --- | --- | --- | --- |
| F-01 Release and CI | Core, Composite, Registry | Build from released artifacts on a clean runner | Image builds with no sibling checkouts; pins recorded; tests run in CI; grouped form and row preservation present in default image | Q-01, Q-14 |
| F-02 ARDC contract baseline | Registry | Capture the deployed API as fixtures | Recorded request/response fixtures for mint, read, update, validation error, auth failure from stage; schema and vocabulary versions documented | Q-02, Q-03 |
| F-03 Payload serialiser | RAiD | CKAN record to RAiD JSON and back | Round-trip tests for every implemented block; service-managed fields never written; incomplete records produce a preflight report, not a call | F-02 |
| F-04 Registration and identifier store | RAiD | Mint and persist | Stage mint stores ID, version, timestamps; read-only display; timeouts reconciled without duplicates; no secrets or personal data in logs | F-03, Q-04, Q-05 |
| F-05 Sync and recovery | RAiD | Keep registered records current | Edit then sync updates the remote version; conflicts and validation failures shown to the operator; restart-safe retry | F-04 |
| F-06 Access and embargo lifecycle | RAiD | Local and remote visibility rules | Future expiry and 18-month limit enforced; allowed transitions documented and tested; search respects permissions | Q-06 |
| F-07 Dates and history | RAiD, maybe Composite | Defaults and position history | Agreed defaults applied and auditable; existing records still load and save; overlap tests | Q-09, Q-13 |
| F-08 ANSIR importer | `ckan_batch` or new tool | Curated repeatable import | Dry run reports create, update, skip and reject per row with reasons; no silent truncation; idempotent re-run | Q-08 |
| F-09 Alternate identifiers | RAiD | Stable external identity | Unique per issuing namespace; round trip; export | Q-08 |
| F-10 Subjects | RAiD, Core picker | FoR subjects and keywords | Canonical FoR URI stored and exported; keywords nested under subject | Q-10 |
| F-11 Geography | RAiD, maybe Core | Places and footprints | Defined after Q-11 | Q-11 |
| F-12 Production operations | Registry | Go-live readiness | Identity, TLS, backup and restore, reindex, credential rotation, rollback rehearsed in staging | Q-12, F-01 |

## 11. Milestones and backlog mapping

Codex IDs are kept so the two documents can be cross-referenced. New items are marked **new**.

| Milestone | Items | Repos | Cross-repo dependencies |
| --- | --- | --- | --- |
| M0 Source of truth and baseline | **new R0** choose authoritative RAiD extension, archive or remove the other, fix sibling README; **new R0b** confirm Git state (D-1, D-2); commit the review documents | Registry | None |
| M1 Reproducible catalogue | C1 Core release; **new CP-1** Composite release with `2b62536`; R1 pin artifacts and RAiD CI; **new R1b** plugin order rule and test; **new R1c** embargo expiry must be future | Core, Composite, Registry | R1 needs C1 and CP-1 |
| M2 Contract and policy (parallel with M1) | R2 ARDC contract; R7 policy part; R11 geography discovery; R8 pilot profiling | Registry, stakeholders | Q-02, Q-03, Q-06, Q-08 |
| M3 MVP on stage | R3 serialiser; R4 only where contract requires; R5 registration; R6 sync; R7 enforcement | Registry | M1, M2 |
| M4 Pilot | R15 operations; R8 importer; R9 alternate IDs; R10 subjects; **new R16** PIDINST instrument links | Registry, Core (FoR picker already exists) | M3; R10 uses existing Core FoR |
| M5 Expansion | R12, R13, R14, C3–C6 | Registry, Core | Gated by demonstrated need |
| Independent track | C2 legacy compatibility (PIDINST 2.11.4, Data and Sample 2.10.1) | Core, legacy repos | Does not block RAiD |

Priorities: M0 and M1 are P0 and can start now. M2 is P0 but blocked on stakeholders. M3 items are P0 for the MVP. M4 items are P1 unless the pilot scope makes them mandatory.

## 12. Regression tests to keep or add

- Existing: RAiD validator suite, Action API and Edge suite (`tests/test_registry.py`), Composite fixture (`tests/raid/test_composite.py`), Core guarded suite and picker JS tests, Composite functional and browser suites.
- Add with M1: clean-runner image build; rendered template source check for plugin order; grouped form present in the default image; API-only row preservation in the default image.
- Add with M3: serialiser round trip per block against recorded fixtures; mint timeout reconciliation; no secrets in logs; permission checks on mint and sync actions.
- PIDINST protection: any Core or Composite release used by RAiD must not change the PIDINST embedded mirror; run its existing tests if its pins move.

## 13. Items I could not verify

- Workbook contents and counts (103 active rows, three deferred; 92 ANSIR rows, 68 columns and the per-column statistics).
- Core, Composite and sibling RAiD branches, commits and test results.
- Data and Sample current source.
- Deployed ARDC OpenAPI, schema version, contributor and organisation wire cardinality, ISNI acceptance.
- Whether the 22 "deleted" files in `git status` are a sandbox artifact.

Sources: [RAiD titles (latest)](https://metadata.raid.org/en/latest/core/titles.html) · [ARDC member API client credentials](https://documentation.ardc.edu.au/raid/connect-to-the-member-api-with-client-credentials). Content from these pages was paraphrased.
