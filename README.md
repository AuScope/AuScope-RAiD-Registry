# AuScope RAiD Registry

The RAiD development stack runs CKAN 2.12.1 on Python 3.14 with PostgreSQL, Solr and Redis.

- The application repository owns the CKAN infrastructure and the RAiD-specific plugin, schema, validation, templates, assets and tests. The extension lives at [ckan/src/ckanext-auscope-raid](ckan/src/ckanext-auscope-raid).
- AuScope Core supplies shared branding, UI, validators, vocabularies and the ROR picker. The application sets the registry title through CKAN's `ckan.site_title`. [AuScope Core](https://github.com/AuScope/ckanext-auscope-core)
- AuScope Composite supplies generic repeating and composite fields. [Composite integration](docs/raid-composite.md)

## Run locally

Install Docker Desktop with Compose V2. From the repository root in PowerShell,
create the local environment file if needed. The default build fetches Core and
Composite at pinned revisions and uses the RAiD extension from this checkout.

```powershell
if (-not (Test-Path .env.dev)) { Copy-Item .env.dev.example .env.dev }
docker compose --env-file .env.dev up -d --build --wait --wait-timeout 240
```

Open <http://localhost:5012/>. Sign in at `/user/login` with the configured
`CKAN_SYSADMIN_*` account. Create or select a CKAN organization, then use
`/raid/new` to create a research activity or `/raid` to search RAiD records.
Set `RAID_CKAN_PORT` in `.env.dev` to change the host port.

### Migrate an existing local stack

Keep your existing env file as a backup. Use `.env.raid` as the source for the
values below, or `.env` if you previously stored the RAiD settings there. If you
have a PIDINST-era `.env.dev`, save it under a separate local filename first
(for example, `.env.legacy.dev`). Start from `.env.dev.example` and copy the
values into `.env.dev` using these names.

| Old setting | Setting in `.env.dev` |
| --- | --- |
| `RAID_DB_PASSWORD` | `CKAN_DB_PASSWORD` |
| `RAID_POSTGRES_PASSWORD` | `POSTGRES_PASSWORD` |
| `RAID_ADMIN_NAME` | `CKAN_SYSADMIN_NAME` |
| `RAID_ADMIN_EMAIL` | `CKAN_SYSADMIN_EMAIL` |
| `RAID_ADMIN_PASSWORD` | `CKAN_SYSADMIN_PASSWORD` |
| `RAID_CKAN_PORT`, `AUSCOPE_ORCID_*`, `CKANEXT__AUSCOPE_CORE__*`, and source overrides | Copy as-is |

Keep the PostgreSQL passwords already configured in your existing database.
The template uses `CKAN_DB_PASSWORD` in `CKAN_SQLALCHEMY_URL`. If you manually
configured a password with URL-reserved characters, keep the raw password in
`CKAN_DB_PASSWORD` and set the URL explicitly with the percent-encoded password.
PostgreSQL creates the accounts only when its volume is empty. The initial CKAN
sysadmin settings also apply at account creation. Keep your existing login
credentials for accounts already in the database.

Compose defaults to the existing project name `auscope-raid-bootstrap` and
reuses its `ckan_storage`, `pg_data` and `solr_data` volumes. If you previously
used another project name, pass the same `-p <name>` when starting the stack.
Use `down` without `--volumes` when stopping a stack whose data you want to keep.
The real `.env.dev` and `.env.prod` files are ignored by Git.

## Development workflow

### Edit Core, Composite and RAiD together

Place Core and Composite in sibling directories named `ckanext-auscope-core`
and `ckanext-auscope-composite`, or set `RAID_CORE_SOURCE_DIR` and
`RAID_COMPOSITE_SOURCE_DIR` in `.env.dev`. The override mounts both checkouts
and the in-repository RAiD extension, installs them in editable mode and runs
the CKAN development startup script.

```powershell
docker compose --env-file .env.dev -f docker-compose.yml -f docker-compose.dev.yml up -d --build --wait --wait-timeout 240
```

See [Develop Core, Composite and RAiD together](docs/raid-extension.md#develop-core-composite-and-raid-together)
for restart and import checks.

### Build with a local Core checkout

To package Core from a local checkout, add `docker-compose.local-core.yml`.
It uses `RAID_CORE_BUILD_CONTEXT`, then `RAID_CORE_SOURCE_DIR`, and defaults
to `../ckanext-auscope-core`.

```powershell
docker compose --env-file .env.dev -f docker-compose.yml -f docker-compose.local-core.yml up -d --build --wait --wait-timeout 240
```

### Manage the stack

```powershell
docker compose --env-file .env.dev ps
docker compose --env-file .env.dev logs -f ckan
docker compose --env-file .env.dev down
```

For the standard stack, rerun the startup command after editing the in-repository
RAiD extension or updating a build pin. Use the configured host port for API checks.

```powershell
Invoke-RestMethod http://localhost:5012/api/3/action/status_show
Invoke-RestMethod http://localhost:5012/api/3/action/package_search
Invoke-RestMethod http://localhost:5012/api/3/action/scheming_dataset_schema_list
```

Expect CKAN version `2.12.1`, enabled `auscope_core`, `auscope_composite`,
`auscope_raid` and `scheming_datasets` extensions, successful dataset search,
and `raid` in the Scheming schema list. A fresh database starts with an empty
catalogue.

## Dependencies and configuration

| Component | Pin |
| --- | --- |
| CKAN development base | `ckan/ckan-dev:2.12.1` |
| PostgreSQL | `postgres:17.10-alpine` |
| Solr | `ckan/ckan-solr:2.12-solr9.9` |
| Redis | `redis:7.4.12-alpine` |
| AuScope Core | `fb16f262c8ed3c21c61ce0d686d01c8c9117d16d` |
| AuScope Composite 0.1.0 | `2b62536825580ff6a49fc1364d13719710e8a688` |
| CKAN Scheming 3.1.0 | `de22cc4ecf091ef50cd473be2b6baa767c7ff2d4` |
| Python dependencies added by Scheming | `ckanapi==4.11`, `docopt==0.6.2` |

The CKAN image builds wheels from the Core and Composite commits in [ckan/raid/Dockerfile](ckan/raid/Dockerfile), the Scheming commit in [ckan/raid/requirements.txt](ckan/raid/requirements.txt), and `ckan/src/ckanext-auscope-raid`. Compose enables `auscope_core`, `auscope_composite`, `auscope_raid`, `scheming_datasets`, `image_view`, `text_view` and `envvars`. Scheming loads its built-in and Composite presets and the packaged RAiD schema. The official CKAN image supplies initialization and the development server. RAiD uses its own session and remember-me cookie names so it can share the localhost hostname with the legacy stack. The PostgreSQL image reuses the repository's CKAN database initialization script and normalizes its line endings during the build.

See the [RAiD extension guide](docs/raid-extension.md) for testing and pinned image builds and [Composite integration](docs/raid-composite.md) for the optional regression schema.

## Registry scope

For building and publishing the RAiD production image, see [Deploy AuScope RAiD](docs/raid-deployment.md).

- Local authentication, dataset permissions and search follow standard CKAN behavior. Review AAF/OIDC, case-insensitive email login, organization roles, private record access and publication transitions before adopting a production workflow. The legacy PIDINST theme overrode authentication, action authorization, DOI publication rules and search filters.
- DataStore and DataPusher are outside the Phase 1 service set. The legacy DataPusher image is `0.0.20`. If tabular ingestion becomes a requirement, validate it with CKAN 2.12.1, DataStore permissions and a scoped CKAN API token before enabling it.
- The `raid` type stores local research activity metadata. Registration and minting belong to a later phase.

## License

The inherited CKAN Docker setup is copyright 2006–2023 Open Knowledge Foundation and contributors. It is licensed under the [GNU Affero General Public License v3.0](https://www.gnu.org/licenses/agpl-3.0.html).
