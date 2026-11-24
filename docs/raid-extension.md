# RAiD extension

The [RAiD extension](../ckan/src/ckanext-auscope-raid) contains the Scheming
schema, validation, templates, assets, tests and metadata mapping. The CKAN
image installs a wheel built from this directory. Rebuild the RAiD CKAN service
to pick up edits.

```powershell
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml build ckan
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml up -d --no-build --no-deps --wait ckan
```

## Develop Core against RAiD

From the RAiD repository root, use your existing `.env.raid` and the sibling
`../ckanext-auscope-core` checkout. Set `RAID_CORE_SOURCE_DIR` in `.env.raid`
or your shell if the checkout is elsewhere. The development override mounts
the checkout read-write because setuptools writes generated package metadata
there. The startup command installs Core in editable mode, checks the plugin's
import path, then runs CKAN as `ckan`.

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
docker compose @raidCore exec -T --user ckan ckan python -c "import ckanext.auscope_core.plugin as plugin; print(plugin.__file__)"
```

Expect `/srv/app/src_extensions/ckanext-auscope-core/ckanext/auscope_core/plugin.py`.
The startup logs also report the path as `RAiD Core source`.

| What changed | What to run |
| --- | --- |
| Core Python, templates, or assets | `docker compose @raidCore restart ckan` for a deterministic reload, then refresh the browser. The bind mount already has the edits. |
| Core entry points, package metadata, or added runtime dependencies | `docker compose @raidCore restart ckan`. Startup re-runs the editable install and reads `requirements.txt` and package metadata. |
| Removed or rolled-back dependencies, or a different Core mount path | `docker compose @raidCore up -d --no-build --no-deps --force-recreate --wait --wait-timeout 240 ckan` to start CKAN with a fresh container layer. |
| RAiD extension source, Dockerfile, CKAN base, build tooling, or image dependency pins | `docker compose @raidCore build ckan`, then `docker compose @raidCore up -d --no-build --no-deps --wait --wait-timeout 240 ckan`. |

Check readiness after a restart with `docker compose @raidCore ps ckan` and
inspect startup with `docker compose @raidCore logs --tail 60 ckan`. Return to
the pinned wheel with
`docker compose @raid up -d --no-build --no-deps --wait --wait-timeout 240 ckan`.
These commands use the existing RAiD project and its named volumes. PIDINST
uses its own Compose files and `.env`.

## Production-base image

From the application repository root, build with the production runtime base.
The Dockerfile packages RAiD from the application checkout and archives the
exact Core and Composite commits from their Git directories. The Core pin is
`085ebf36b8d7e89cbbf09b33f67fb7e675fe859c`, which contains the ROR implementation.
To move the pin, update the commit in `ckan/raid/Dockerfile` and make sure the
build's Core Git directory contains it.

```sh
docker build --build-arg CKAN_BASE_IMAGE=ckan/ckan-base:2.12.1 \
  --build-context core_git=../ckanext-auscope-core/.git \
  --build-context composite_git=../ckanext-auscope-composite/.git \
  -f ckan/raid/Dockerfile -t auscope-raid-ckan:2.12.1-production ckan
```

Use the same plugin order, Scheming configuration and in-image schema as the
development stack. Add `auscope_raid` before `scheming_datasets` in the
production environment's `CKAN__PLUGINS`.

## Disposable test stack

From the application repo, use the following PowerShell commands with
installed Docker, uv and Edge. The test project has its own database and
search index. Set `PLAYWRIGHT_BROWSER_PATH` to another Chromium executable
when appropriate.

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
