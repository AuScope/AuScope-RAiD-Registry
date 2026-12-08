# AuScope RAiD Registry

The RAiD development stack runs CKAN 2.12.1 on Python 3.14 with PostgreSQL, Solr and Redis.

- The application repository owns the CKAN infrastructure and the RAiD-specific plugin, schema, validation, templates, assets and tests. The extension lives at [ckan/src/ckanext-auscope-raid](ckan/src/ckanext-auscope-raid).
- AuScope Core supplies shared branding, UI, validators, vocabularies and the ROR picker. The application sets the registry title through CKAN's `ckan.site_title`. [AuScope Core](https://github.com/AuScope/ckanext-auscope-core)
- AuScope Composite supplies generic repeating and composite fields. [Composite integration](docs/raid-composite.md)

## Run locally

Install Docker with the Compose V2 plugin and place a compatible Core checkout at `../ckanext-auscope-core`. For image builds, set `GIT_AUTH_TOKEN` in your shell to a GitHub token with read access to the private AuScope Composite repository. Compose passes it to BuildKit as a build secret. From the repository root, copy the environment template if you haven't already. Keep the development values local.

```sh
cp .env.raid.example .env.raid
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml up -d --build --wait --wait-timeout 240
```

Open <http://localhost:5012/>. The image creates a local CKAN sysadmin on first startup. Use the credentials in `.env.raid` to sign in at `/user/login`. Create or select a CKAN organization, then open `/raid/new` to create a research activity or `/raid` to search RAiD records.

| Variable | Purpose |
| --- | --- |
| `RAID_DB_PASSWORD` | Required PostgreSQL application password. Use letters, digits, hyphens or underscores so it can be embedded in the database URL. |
| `RAID_POSTGRES_PASSWORD` | Required PostgreSQL bootstrap administrator password. |
| `RAID_ADMIN_PASSWORD` | Required initial CKAN sysadmin password. |
| `RAID_ADMIN_NAME` | Initial CKAN sysadmin username. Defaults to `raid_admin`. |
| `RAID_ADMIN_EMAIL` | Initial CKAN sysadmin email. Defaults to `raid-admin@example.test`. |
| `RAID_CKAN_PORT` | Loopback port for CKAN. Defaults to `5012`. |
| `GIT_AUTH_TOKEN` | Build secret with read access to `AuScope/ckanext-auscope-composite`. Set it through your shell or CI secret store. |
| `RAID_CORE_SOURCE_DIR` | Core checkout for image builds and the optional development mount. Defaults to `../ckanext-auscope-core`. |
| `RAID_CORE_BUILD_CONTEXT` | Optional Core build context override, such as a Git URL pinned to a compatible commit. |
| `RAID_COMPOSITE_SOURCE_DIR` | Composite checkout for the same override. Defaults to `../ckanext-auscope-composite`. |

Set database passwords before the first startup. PostgreSQL creates its accounts when the development volume is empty. The commands specify the RAiD project and environment file so the legacy `.env`, containers and volumes can be used independently. The RAiD project owns its CKAN storage, PostgreSQL data and Solr index. Backend services are reachable over the Compose network.

## Development workflow

See [Develop Core against RAiD](docs/raid-extension.md#develop-core-against-raid) for the opt-in bind mount, import check, and restart, reinstall and rebuild commands.

```sh
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml ps
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml logs -f ckan
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml down
```

With the base Compose file, run the startup command again after editing the in-repository RAiD extension or updating an image or package pin. If you enabled the Core override, use the rebuild command in the Core guide to keep it enabled. `down` preserves the development volumes. If the host port changes, use that port in the URLs below.

```sh
curl -fsS http://localhost:5012/api/3/action/status_show
curl -fsS http://localhost:5012/api/3/action/package_search
curl -fsS http://localhost:5012/api/3/action/scheming_dataset_schema_list
```

Expect CKAN version `2.12.1`, enabled `auscope_core`, `auscope_composite`, `auscope_raid` and `scheming_datasets` extensions, successful dataset search, and `raid` in the Scheming schema list. A fresh database starts with an empty catalogue.

## Dependencies and configuration

| Component | Pin |
| --- | --- |
| CKAN development base | `ckan/ckan-dev:2.12.1` |
| PostgreSQL | `postgres:17.10-alpine` |
| Solr | `ckan/ckan-solr:2.12-solr9.9` |
| Redis | `redis:7.4.12-alpine` |
| AuScope Core | Named build context containing the shared PID lookup |
| AuScope Composite 0.1.0 | `2b62536825580ff6a49fc1364d13719710e8a688` |
| CKAN Scheming 3.1.0 | `de22cc4ecf091ef50cd473be2b6baa767c7ff2d4` |
| Python dependencies added by Scheming | `ckanapi==4.11`, `docopt==0.6.2` |

The CKAN image builds wheels from the named Core context, the Scheming commit in [ckan/raid/requirements.txt](ckan/raid/requirements.txt), the Composite commit in [ckan/raid/Dockerfile](ckan/raid/Dockerfile), and `ckan/src/ckanext-auscope-raid`. Compose enables `auscope_core`, `auscope_composite`, `auscope_raid`, `scheming_datasets`, `image_view`, `text_view` and `envvars`. Scheming loads its built-in and Composite presets and the packaged RAiD schema. The official CKAN image supplies initialization and the development server. RAiD uses its own session and remember-me cookie names so it can share the localhost hostname with the legacy stack. The PostgreSQL image reuses the repository's CKAN database initialization script and normalizes its line endings during the build.

See the [RAiD extension guide](docs/raid-extension.md) for testing and pinned image builds and [Composite integration](docs/raid-composite.md) for the optional regression schema.

## Registry scope

- Local authentication, dataset permissions and search follow standard CKAN behavior. Review AAF/OIDC, case-insensitive email login, organization roles, private record access and publication transitions before adopting a production workflow. The legacy PIDINST theme overrode authentication, action authorization, DOI publication rules and search filters.
- DataStore and DataPusher are outside the Phase 1 service set. The legacy DataPusher image is `0.0.20`. If tabular ingestion becomes a requirement, validate it with CKAN 2.12.1, DataStore permissions and a scoped CKAN API token before enabling it.
- The `raid` type stores local research activity metadata. Registration and minting belong to a later phase.
- The inherited PIDINST Compose files, deployment workflows, extension source and startup overrides serve the legacy setup. Phase 1 uses `docker-compose.raid.yml` and starts with its own data.

## License

The inherited CKAN Docker setup is copyright 2006–2023 Open Knowledge Foundation and contributors. It is licensed under the [GNU Affero General Public License v3.0](https://www.gnu.org/licenses/agpl-3.0.html).


if (-not (Test-Path .env.raid)) {
    Copy-Item .env.raid.example .env.raid
}

$raidCore = @(
    '-p', 'auscope-raid-bootstrap',
    '--env-file', '.env.raid',
    '-f', 'docker-compose.raid.yml',
    '-f', 'docker-compose.raid.core-dev.yml'
)

docker compose @raidCore up -d --build --wait --wait-timeout 240
