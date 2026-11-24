# AuScope Composite in the RAiD Registry

The registry installs `ckanext-auscope-composite` 0.1.0 and enables its
`auscope_composite` CKAN plugin alongside `auscope_core` and `scheming_datasets`.

| Dependency | Revision or version |
| --- | --- |
| AuScope Composite | `6975c935d0134ca10f05af3fd696f690b045ec0b` |
| AuScope Core | `085ebf36b8d7e89cbbf09b33f67fb7e675fe859c` |
| CKAN Scheming 3.1.0 | `de22cc4ecf091ef50cd473be2b6baa767c7ff2d4` |
| CKAN and Python verified | CKAN 2.12.1, Python 3.14.10 |

## Build and configuration

Clone the standalone Composite repository as a sibling of the registry. The
Docker build reads the pinned commit from that clone's Git directory. The
checked-out branch and working files can vary. Set `RAID_COMPOSITE_GIT_DIR` in
the shell or in `.env.raid` to point Compose at another Git directory containing
the commit. The builder creates wheels, and the runtime image installs them.
The Git directories for Composite and Core stay on the build side. The stack
also needs the sibling Core clone described in the [RAiD setup](../README.md#run-locally).

```sh
git clone https://github.com/AuScope/ckanext-auscope-composite.git ../ckanext-auscope-composite
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml up -d --build --wait --wait-timeout 240
```

The same Dockerfile and Composite Git context are used in the
[local production-base build](raid-extension.md#production-base-image).

Enable `auscope_composite` before `scheming_datasets` in `ckan.plugins`
(`CKAN__PLUGINS` for the official Docker startup scripts). The image supplies both
preset resources in its CKAN configuration.

```ini
scheming.presets = ckanext.scheming:presets.json ckanext.auscope_composite:presets.json
```

## Scheming contract

Use the `composite_repeating` preset and define the row's `subfields`.
`show_if` controls visibility. Use `composite_rules` to enforce conditional
requirements on the server and `validators` for constraints or transformations.

```yaml
- field_name: test_labels
  label: Labels
  row_label: Label
  preset: composite_repeating
  required: true
  subfields:
    - field_name: text
      label: Label text
      required: true
      validators: strip_value
```

The Action API accepts a list of mappings or a JSON string. Forms submit fields
named `<parent>-<row index>-<subfield>`. Flattened input takes precedence when
both representations are supplied. Rows are stored in order as a JSON string.
Empty rows are discarded, and a cleared optional field returns an empty string.
An omitted field in `package_patch` retains its stored value. Composite reports
errors under the parent field, with the subfield label and one-based row number
in the message.

## Integration fixture

The default stack loads the `raid` schema. The
[Composite test fixture](../tests/raid/composite.yaml) is enabled only by the
[test Compose override](../docker-compose.raid.composite-test.yml), which adds
the fixture schema and enables CKAN's staged resource creation for this test
stack. It exercises
a repeating text field and a multi-subfield link field with a select, conditional
visibility and server-side URL validation.

Use a separate Compose project for the tests. The commands below use PowerShell,
uv and Microsoft Edge. For another Chromium installation, set
`PLAYWRIGHT_BROWSER_PATH` to its executable.

```powershell
$env:RAID_CKAN_PORT = '5013'
$stack = @('-p', 'auscope-raid-composite-test', '--env-file', '.env.raid', '-f', 'docker-compose.raid.yml', '-f', 'docker-compose.raid.composite-test.yml')
docker compose @stack up -d --build --wait --wait-timeout 240
$env:RAID_TEST_URL = 'http://localhost:5013'
$env:PLAYWRIGHT_BROWSER_PATH = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
$env:RAID_TEST_ADMIN_NAME = docker compose @stack exec -T ckan printenv CKAN_SYSADMIN_NAME
$env:RAID_TEST_ADMIN_PASSWORD = docker compose @stack exec -T ckan printenv CKAN_SYSADMIN_PASSWORD
$env:RAID_TEST_TOKEN = docker compose @stack exec -T ckan ckan user token add --quiet $env:RAID_TEST_ADMIN_NAME phase-2a-smoke
uv run --python 3.12 --with pytest==8.3.5 --with playwright==1.64.1 pytest -q -p no:cacheprovider tests/raid/test_composite.py
docker compose @stack down
```

Composite's existing test suite includes database and Solr reset fixtures. Run it
using the [standalone test harness](https://github.com/AuScope/ckanext-auscope-composite/blob/6975c935d0134ca10f05af3fd696f690b045ec0b/docs/functional-testing.md)
or a dedicated test project with separate PostgreSQL, Solr and Redis services.

## Verification on 2026-11-23

| Check | Result |
| --- | --- |
| RAiD development stack on port 5012 | Healthy. CKAN 2.12.1, Python 3.14.10, all three plugins registered, Core header visible, catalogue search successful, and schema list empty. |
| Production-base image | Built locally. Package metadata confirmed CKAN 2.12.1, Composite 0.1.0, its plugin entry point, and Scheming 3.1.0. |
| Composite Python and CKAN suite | 64 passed in 8.94 s on separate PostgreSQL, Solr and Redis services. The 165 warnings were dependency deprecations. |
| Composite Playwright suite | 2 passed in 8.47 s with headless Edge. |
| RAiD fixture smoke suite | 5 passed in 8.12 s, including four API/startup checks and one headless Edge test. |

The RAiD fixtures covered row ordering, validation, conflicting input formats,
full update, patch omission and clearing, public and private reads, and denial
of anonymous writes. The browser covered create, publish, display, edit, row
removal, required indicators, keyboard focus and conditional validation. The
test override turns off CKAN's debug mode after startup setup because the
debug toolbar can cover form controls in headless browsers.

## Consumer validation

Consumer schemas own their domain validators, choice constraints and any Solr
projections. Composite's conditional visibility retains values when a control
hides a subfield. Decide during schema design whether individual hidden values
should persist. The generic widget supports keyboard add and remove, with
drag-to-reorder and screen-reader verification outside this phase.
