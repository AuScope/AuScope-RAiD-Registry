# RAiD extension

The [RAiD extension](../ckan/src/ckanext-auscope-raid) contains the Scheming
schema, validation, templates, assets, tests and metadata mapping. The CKAN
image installs a wheel built from this directory. Rebuild the RAiD CKAN service
to pick up edits.

```powershell
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml build ckan
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml up -d --no-build --no-deps --wait ckan
```

## Develop Core, Composite and RAiD together

From the RAiD repository root, use the existing `.env.raid` and the sibling
Core and Composite checkouts. Set `RAID_CORE_SOURCE_DIR` or
`RAID_COMPOSITE_SOURCE_DIR` in `.env.raid` or your shell if either checkout is
elsewhere. The development override installs Core, Composite and the RAiD
extension in editable mode and verifies all three import paths. Setuptools
writes generated package metadata to the mounted checkouts during startup.

In PowerShell, start a fresh stack with the override:

```powershell
$raid = @('-p', 'auscope-raid-bootstrap', '--env-file', '.env.raid', '-f', 'docker-compose.raid.yml')
$raidCore = $raid + @('-f', 'docker-compose.raid.core-dev.yml')
docker compose @raidCore up -d --build --wait --wait-timeout 240
```

If the RAiD stack is already running and its image is built, enable the
override by recreating just CKAN:

```powershell
docker compose @raidCore up -d --no-build --no-deps --wait --wait-timeout 240 ckan
```

Verify the import and visit `http://localhost:5012/raid` (or your `RAID_CKAN_PORT`):

```powershell
docker compose @raidCore logs ckan | Select-String 'RAiD (core|composite|raid) source:'
```

All three paths should start with `/srv/app/src_extensions/`.

| What changed | What to run |
| --- | --- |
| Extension Python, schemas, templates or assets | `docker compose @raidCore restart ckan`, then refresh the browser. The bind mounts already contain the edits. |
| Extension entry points, package metadata or added dependencies | `docker compose @raidCore restart ckan`. Startup re-runs the editable installs. |
| Removed or rolled-back dependencies, or a different mount path | `docker compose @raidCore up -d --no-build --no-deps --force-recreate --wait --wait-timeout 240 ckan` to start CKAN with a fresh container layer. |
| Dockerfile, CKAN base, build tooling or image dependency pins | `docker compose @raidCore build ckan`, then `docker compose @raidCore up -d --no-build --no-deps --wait --wait-timeout 240 ckan`. |

Check readiness after a restart with `docker compose @raidCore ps ckan` and
inspect startup with `docker compose @raidCore logs --tail 60 ckan`. Return to
the pinned wheel with
`docker compose @raid up -d --no-build --no-deps --wait --wait-timeout 240 ckan`.
These commands use the existing RAiD project and its named volumes. PIDINST
uses its own Compose files and `.env`.

### Enable geographic search locally

Start with the Core development override above. For live search, set
the approved Nominatim service root in the ignored `.env.raid` file, along with an
identifying User-Agent. Include a path prefix if the service has one. The
Core client appends `/search`.

```dotenv
CKANEXT__AUSCOPE_CORE__GEOGRAPHY__BASE_URL=https://nominatim.example.org
CKANEXT__AUSCOPE_CORE__GEOGRAPHY__USER_AGENT="AuScope RAiD development (https://catalogue.example.org/contact)"
CKANEXT__AUSCOPE_CORE__GEOGRAPHY__ALLOW_PUBLIC_NOMINATIM=false
CKANEXT__AUSCOPE_CORE__GEOGRAPHY__MIN_INTERVAL_MS=1000
CKANEXT__AUSCOPE_CORE__GEOGRAPHY__CACHE_SLOTS=512
CKANEXT__AUSCOPE_CORE__GEOGRAPHY__CACHE_TTL_SECONDS=900
```

The normal `$raidCore` command reads `.env.raid` and the Core development
override passes these settings to CKAN. Use a separate environment file without
these settings for test stacks that should run without live search. Recreate CKAN
to apply changes. Clear the base URL and recreate CKAN to disable
lookup. The existing Compose Redis service supplies the shared cache and rate
limit. Point all CKAN workers and replicas of the application at that same Redis
database. Sign in, open **Geographic coverage**, select **Add Location** and use
**Search** or Enter. The picker explains when search is unconfigured and provides
**Use an OpenStreetMap link** separately.

```powershell
docker compose @raidCore up -d --no-build --no-deps --wait --wait-timeout 240 ckan
```

**Public Nominatim requires explicit approval from the application developer.**
Review the OSMF policy before setting `BASE_URL` to
`https://nominatim.openstreetmap.org` and `ALLOW_PUBLIC_NOMINATIM` to `"true"`.
Use HTTPS, an identifying User-Agent and `MIN_INTERVAL_MS` of at least `1000`.
The public ceiling is one upstream request per second across the whole
application. Use moderate, user-triggered search with caching and visible
OpenStreetMap attribution. Keep the endpoint switchable and keep confidential
search terms out of the service. The public policy prohibits autocomplete and
systematic queries. [OSMF public Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/)

## Shared dataset form sections

Open [Create Research Activity](http://localhost:5012/raid/new) after signing
in. Use the Core development override above to exercise local Core changes.
The standard image includes the shared form groups. The RAiD adapter checks
for the shared helper and delegates to Scheming when the helper or group
configuration is absent.

RAiD's `raid.yaml` supplies the section IDs, display order, field membership
and opening states. Title and alternative titles, Description and objectives,
Research activity dates, and Contributors start open.
Research organisations, Related research outputs and inputs, and Ownership
and access start closed and open on relevant validation errors. The access
section includes the existing companion controls rendered by the visibility
and access snippets. Those controls keep their original submission names.

The adapter lives in
`templates/scheming/package/snippets/package_form.html` in the RAiD extension.
Its field loop follows the installed Scheming 3.1.0 template at
`de22cc4ecf091ef50cd473be2b6baa767c7ff2d4`. The installed form template,
field renderer, schema helpers and plugin file matched the pinned source by
SHA-256. Core's `docs/form-groups.md` documents the shared contract and how
to adapt a legacy `groupBy` schema.

The sections affect presentation on create and edit. The existing Scheming
and Composite validation paths still produce and store the same metadata.
The adapter preserves the existing form stages, action buttons, phase inputs,
and resource-free creation setting.

### Phase 2C verification

The isolated test project ran CKAN 2.12.1 with its own database and search
index. Core integration tests used the guarded `ckan_test` database and a
dedicated Solr instance.

| Check | Result |
| --- | --- |
| Core guarded integration suite | 258 passed |
| Core vocabulary picker JavaScript | 9 passed |
| Core Ruff | Passed |
| RAiD validator unit tests | 67 passed |
| RAiD Action API and Edge suite | 39 passed |
| Composite fixture, including ungrouped create and edit in Edge | 5 passed |
| RAiD create with the prior pinned Core wheel | Confirmed the standard Scheming layout in Edge |
| Local RAiD development create form | Confirmed in Edge at 1200 px and 390 px |

The browser suite covers create and edit, keyboard disclosure and focus,
reopening a section for server and browser validation, repeatable editing and
removal, ROR lookup and outage behavior, embargo fields, and stored API
values. This phase verifies CKAN 2.12.1. Legacy Data, Sample and PIDINST
adapters still need their own stack and browser parity checks.

## Phase 2D shared form page UI

RAiD opts in on create and edit when the installed Core exposes
`auscope_core_form_page_available`. Create shows one research activity
metadata stage. Edit shows the existing management links and actions.
RAiD uses the CKAN form action blocks for the buttons, their submit values and
the delete permission check. The Phase 2C sections, form instructions,
resource-free submission and Scheming validation use the existing paths.

Open [Create Research Activity](http://localhost:5012/raid/new) on the local
RAiD stack after signing in. For edit, open an existing activity from
[Research Activities](http://localhost:5012/raid/) and select **Manage**. The
edit route is `/raid/edit/<name>`. The pinned Core wheel enables both the
shared form groups and the shared form page in the standard stack.

RAiD's create and metadata edit templates set `auscope_full_width_form`.
With a Core build that supports this flag, CKAN renders the metadata form
across the full content area and omits the sidebar. The existing section,
breadcrumb, validation and action templates still supply the form content.
Use the Core development override above to test the layout from local source.

### Reference implementations

| Repository | Presentation carried into Core | Workflow owned by the repository |
| --- | --- | --- |
| Data | Royal-blue active stage, CKAN form shell and right-aligned primary action | Scheming page selection, draft navigation and Add Data |
| Sample | Single-stage indicator, metadata navigation and final action row | Collection and collaborator checks, Finish, Save & add another |
| PIDINST | Single-stage strip and wrapping lifecycle and save action groups | Cancel destination, instrument lifecycle, save and attachment return paths |

The review used the current public Data and Sample sources in
[AuScope/ckan-docker](https://github.com/AuScope/ckan-docker/tree/b841641eddf943ea34001982475111de29aa678b/ckan/src).
The [PIDINST form sources](https://github.com/AuScope/AuScope-instrument-registry/tree/beb088ed1887967794315196a9f7dcb1f835c619/ckan/src/ckanext-pidinst-theme/ckanext/pidinst_theme)
matched the local mirror for the stage snippet, action template, edit
navigation and both relevant CSS files. The reference templates and
styles use CKAN columns and stage classes, plus native links and submit
buttons. Data and Sample omit the sidebar in their page templates and use a
12-column primary area for create and edit. PIDINST follows the same pattern.
Core makes the layout a per-template opt-in. Field and workflow scripts stay
in the consumer extensions.

### Files changed

| Checkout | Files |
| --- | --- |
| Core | `templates/snippets/auscope_core/form_page.html`, `assets/css/form-page.css`, `assets/webassets.yml`, `plugin.py`, `tests/test_form_page.py` and `tests/test_plugin.py` under `ckanext/auscope_core`. Usage and adoption are in `docs/form-page.md`, with references from `README.md`, `docs/architecture.md` and `docs/decisions.md`. |
| RAiD | `templates/package/base_form_page.html`, `templates/package/edit.html` and `templates/scheming/package/snippets/package_form.html` under the RAiD extension, plus `tests/test_registry.py` in the extension, `tests/raid/test_composite.py` and this document. |

### Verification

| Check | Result |
| --- | --- |
| Core guarded CKAN integration suite | 263 passed |
| Core vocabulary picker JavaScript | 9 passed |
| Core Ruff | Passed |
| RAiD validator unit tests | 67 passed |
| RAiD Action API and Edge suite | 39 passed |
| Composite fixture with the standard CKAN form | 5 passed |
| RAiD with the pinned Core wheel | Standard Scheming create form verified in Edge |
| RAiD create and edit in Edge | 1200, 390 and 320 px, with no horizontal overflow |
| Separate Core multi-stage browser fixture | Stage states, focus, tab order and native stage submission verified at all three widths |

The Core suite used `ckan_test` and its dedicated Solr service. The RAiD
submission tests and Composite fixture ran against separate disposable
Compose projects. At the time, the grouping and form page tests used
`docker-compose.raid.core-dev.yml` to load the candidate Core revision.

The Edge before-and-after screenshots for create and edit are in
`%TEMP%\raid-phase-2d` at 1200 and 390 px. The edit comparison used the
same disposable activity in both builds. Its
[edit page](http://localhost:5014/raid/edit/raid-1e355814af40) is available
while the Phase 2D test project is running.

The compatibility baseline is CKAN 2.12.1 with Scheming 3.1.0. Data and
Sample on CKAN 2.10.1 and PIDINST on 2.11.4 still need their own template,
asset and browser checks before adoption. Keyboard verification used Edge
with native links, buttons and disclosures.

## Phase 2F compatibility

Keep `auscope_core auscope_composite auscope_raid scheming_datasets` in this
order for the integrated RAiD stack. The picker loads CKAN's `base/main`, which
also loads Select2. Composite can run with Scheming on its own. RAiD's groups
use Scheming's existing field snippet and native form actions. The grouped
adapter still selects fields and supplies defaults and CKAN phase inputs,
and the edit header still sets the current navigation link. Recheck those
template blocks when CKAN or Scheming changes.

Composite's browser form retains API-only keys on surviving dataset rows.
Remove the row to remove its attached metadata. If the stored row changes
while its form is open, a stale row reference is rejected. The form should be
reloaded before editing the current values. Deployment should use a stable
CKAN secret across its workers.

## Production-base image

From the application repository root, build with the production runtime base.
The Dockerfile packages RAiD from the application checkout and fetches Core
and Composite at their pinned GitHub commits. Set `GIT_AUTH_TOKEN` in your
shell to a GitHub token with read access to the Composite repository.

```sh
docker build --build-arg CKAN_BASE_IMAGE=ckan/ckan-base:2.12.1 \
  --build-context auscope-core-source=../ckanext-auscope-core \
  --secret id=GIT_AUTH_TOKEN \
  -f ckan/raid/Dockerfile -t auscope-raid-ckan:2.12.1-production ckan
```

Use the same plugin order, Scheming configuration and in-image schema as the
development stack. Add `auscope_raid` before `scheming_datasets` in the
production environment's `CKAN__PLUGINS`.

Core must contain the shared PID lookup. Build against the local Core checkout
while testing this change. For a reproducible release, set the context to a Git
URL with a full compatible Core commit SHA once that revision is available.

## Disposable test stack

From the application repo, use the following PowerShell commands with
installed Docker, uv and Edge. The test project has its own database and
search index. Set `PLAYWRIGHT_BROWSER_PATH` to another Chromium executable
when appropriate. Set the build secret as described above before building.

```powershell
$env:RAID_CKAN_PORT = '5014'
$raidTestStack = @('-p', 'auscope-raid-phase2b-test', '--env-file', '.env.raid', '-f', 'docker-compose.raid.yml')
docker compose @raidTestStack up -d --build --wait --wait-timeout 240
$env:RAID_TEST_URL = 'http://localhost:5014'
$env:PLAYWRIGHT_BROWSER_PATH = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
$env:RAID_TEST_ADMIN_NAME = docker compose @raidTestStack exec -T ckan printenv CKAN_SYSADMIN_NAME
$env:RAID_TEST_ADMIN_PASSWORD = docker compose @raidTestStack exec -T ckan printenv CKAN_SYSADMIN_PASSWORD
$env:RAID_TEST_TOKEN = docker compose @raidTestStack exec -T ckan ckan user token add --quiet $env:RAID_TEST_ADMIN_NAME phase-2b-smoke
uv run --python 3.12 --with pytest==8.3.5 --with playwright==1.64.1 pytest -q -p no:cacheprovider ckan/src/ckanext-auscope-raid/tests/test_registry.py
$raidTests = (Resolve-Path ckan/src/ckanext-auscope-raid/tests).Path
docker run --rm --env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 --mount "type=bind,source=$raidTests,target=/raid-tests,readonly" --entrypoint python auscope-raid-ckan:2.12.1-dev -m pytest -q -p no:cacheprovider /raid-tests/test_validators.py
docker compose @raidTestStack down
```

For the separate Composite fixture tests, use the
[Composite test stack](raid-composite.md#integration-fixture).

## Shared pin verification on 2026-11-24

Both pins matched their GitHub `main` branches. Core adds shared form groups
and the form page layout. Composite preserves API-only metadata attached to
retained rows during browser edits and uses CKAN's NAVL validator dispatch.
Both extensions still declare Python 3.10 or later and no package dependencies.

The CKAN 2.12.1 development image ran on Python 3.14.10 with Core, Composite
and RAiD imported from `site-packages`. The authenticated Docker and Compose
builds and the production-base build passed. `pip check` passed on both bases.
A separate Compose rebuild used an exported RAiD tree with no sibling
repositories. The installed Core, Composite and Scheming source and asset
hashes matched the first build.

| Check | Result |
| --- | --- |
| RAiD Action API and headless Edge | 40 passed, including grouped create and edit, repeating fields, permissions and API-only metadata preservation |
| RAiD validator tests | 68 passed in the standard image |
| Composite fixture API and headless Edge | 5 passed after narrowing the conditional URL test selector to the visible control |
| ROR lookup | Live search returned Curtin University. The browser suite also exercised selection and outage handling. |

An anonymous build stopped at the private Composite repository. BuildKit
needs a token with repository read access. The independent builds produced
different image and wheel digests. Base image tags and build tooling are
still resolved at build time.

## Phase 2B verification

| Check | Result |
| --- | --- |
| RAiD validators in the CKAN 2.12.1 image | 27 passed in 0.68 s |
| RAiD Action API and headless Edge | 7 passed in 7.10 s on the final Compose configuration |
| Existing Composite fixture and Core smoke tests | 5 passed in 7.95 s |
| Production-base image from local extension source | Built successfully |

## Phase 3B.1 integration

The isolated RAiD image used CKAN 2.12.1 and Python 3.14.10. The source
revisions were:

| Component | Source |
| --- | --- |
| RAiD application | `261e260176609c4cfb87d7c95ed057243b5949e8` plus the Phase 3B.1 working-tree changes |
| AuScope Core | `102a5d90781f55d5fed775eddee26cb8a7e43da7` plus the ROR working-tree changes on `feature/0-ror-lookup` |
| AuScope Composite | `6975c935d0134ca10f05af3fd696f690b045ec0b` |
| CKAN Scheming | `de22cc4ecf091ef50cd473be2b6baa767c7ff2d4` |

The RAiD organisation mapping, role vocabulary snapshot, date rules and
remaining questions for the deployed ARDC API are in
[Participating organisations](../ckan/src/ckanext-auscope-raid/README.md#participating-organisations).

| Verification | Final result |
| --- | --- |
| Core guarded CKAN suite, including mocked ROR upstream | 243 passed in 31.03 s |
| Core picker JavaScript | 9 passed |
| Core Ruff | All checks passed |
| RAiD validator unit tests | 29 passed in 0.71 s |
| RAiD Action API and Edge | 16 passed in 15.70 s |
| Composite guarded Python and CKAN suite | 64 passed in 7.07 s, with 165 dependency deprecation warnings |
| Standalone Composite Edge suite | 2 passed in 8.05 s |
| RAiD Composite and Core smoke fixture | 5 passed in 6.24 s |

The new RAiD browser test adds and reindexes organisation rows, chooses a ROR
result by keyboard, saves through an upstream outage, and clears the field.
The API tests cover canonicalisation, omission versus explicit clear, role
history, chronology, validation and access regression checks.
