# RAiD extension

The [RAiD extension](../ckan/src/ckanext-auscope-raid) contains the Scheming
schema, validation, templates, assets, tests and metadata mapping. The CKAN
image installs a wheel built from this directory. Rebuild the RAiD CKAN service
to pick up edits.

```powershell
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml build ckan
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml up -d --no-build --no-deps --wait ckan
```

## Production-base image

From the application repository root, build with the production runtime base.
The Dockerfile packages the RAiD source from the application checkout and reads
the pinned Composite revision from the external Git context. Set that context
to the location of your Composite Git directory.

```sh
docker build --build-arg CKAN_BASE_IMAGE=ckan/ckan-base:2.12.1 \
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
