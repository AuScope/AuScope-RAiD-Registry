# AuScope RAiD Registry

The Phase 1 development stack runs CKAN 2.12.1 on Python 3.14 with PostgreSQL, Solr and Redis. This repository owns the Docker images, service configuration and startup wiring. [AuScope Core](https://github.com/AuScope/ckanext-auscope-core/tree/102a5d90781f55d5fed775eddee26cb8a7e43da7) supplies the shared header, footer, homepage, stylesheet and logos. The application sets the registry title through CKAN's `ckan.site_title`.

## Run locally

Install Docker with the Compose V2 plugin. From the repository root, copy the environment template. Keep the development values local.

```sh
cp .env.raid.example .env.raid
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml up -d --build --wait --wait-timeout 240
```

Open <http://localhost:5012/>. The image creates a local CKAN sysadmin on first startup. Use the credentials in `.env.raid` to sign in at `/user/login` and open `/dataset` to search the catalogue.

| Variable | Purpose |
| --- | --- |
| `RAID_DB_PASSWORD` | Required PostgreSQL application password. Use letters, digits, hyphens or underscores so it can be embedded in the database URL. |
| `RAID_POSTGRES_PASSWORD` | Required PostgreSQL bootstrap administrator password. |
| `RAID_ADMIN_PASSWORD` | Required initial CKAN sysadmin password. |
| `RAID_ADMIN_NAME` | Initial CKAN sysadmin username. Defaults to `raid_admin`. |
| `RAID_ADMIN_EMAIL` | Initial CKAN sysadmin email. Defaults to `raid-admin@example.test`. |
| `RAID_CKAN_PORT` | Loopback port for CKAN. Defaults to `5012`. |

Set database passwords before the first startup. PostgreSQL creates its accounts when the development volume is empty. The commands specify the RAiD project and environment file so the legacy `.env`, containers and volumes can be used independently. The RAiD project owns its CKAN storage, PostgreSQL data and Solr index. Backend services are reachable over the Compose network.

## Development workflow

```sh
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml ps
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml logs -f ckan
docker compose -p auscope-raid-bootstrap --env-file .env.raid -f docker-compose.raid.yml down
```

Run the startup command again after updating an image or package pin. `down` preserves the development volumes. If the host port changes, use that port in the URLs below.

```sh
curl -fsS http://localhost:5012/api/3/action/status_show
curl -fsS http://localhost:5012/api/3/action/package_search
curl -fsS http://localhost:5012/api/3/action/scheming_dataset_schema_list
```

Expect CKAN version `2.12.1`, an enabled `auscope_core` extension, successful dataset search, and an empty Scheming schema list. A fresh database starts with an empty catalogue.

## Dependencies and configuration

| Component | Pin |
| --- | --- |
| CKAN development base | `ckan/ckan-dev:2.12.1` |
| PostgreSQL | `postgres:17.10-alpine` |
| Solr | `ckan/ckan-solr:2.12-solr9.9` |
| Redis | `redis:7.4.12-alpine` |
| AuScope Core | `102a5d90781f55d5fed775eddee26cb8a7e43da7` |
| CKAN Scheming 3.1.0 | `de22cc4ecf091ef50cd473be2b6baa767c7ff2d4` |
| Python dependencies added by Scheming | `ckanapi==4.11`, `docopt==0.6.2` |

The CKAN image installs Core and Scheming from the Git revisions in [ckan/raid/requirements.txt](ckan/raid/requirements.txt). Compose enables `auscope_core`, `scheming_datasets`, `image_view`, `text_view` and `envvars`. Scheming loads its built-in presets and CKAN uses its standard dataset, organization and group forms until the registry defines its schema. The official CKAN image supplies initialization and the development server. RAiD uses its own session and remember-me cookie names so it can share the localhost hostname with the legacy stack. The PostgreSQL image reuses the repository's CKAN database initialization script and normalizes its line endings during the build.

## Phase 1 scope

- Local authentication, dataset permissions and search follow standard CKAN behavior. Review AAF/OIDC, case-insensitive email login, organization roles, private record access and publication transitions before adopting a production workflow. The legacy PIDINST theme overrode authentication, action authorization, DOI publication rules and search filters.
- DataStore and DataPusher are outside the Phase 1 service set. The legacy DataPusher image is `0.0.20`. If tabular ingestion becomes a requirement, validate it with CKAN 2.12.1, DataStore permissions and a scoped CKAN API token before enabling it.
- Phase 2 can integrate a pinned AuScope Composite revision, define the RAiD dataset schema in `ckanext-auscope-raid` and test composite field round-trips, indexing and record permissions. ARDC API calls and RAiD minting remain future work.
- The inherited PIDINST Compose files, deployment workflows, extension source and startup overrides serve the legacy setup. Phase 1 uses `docker-compose.raid.yml` and starts with its own data.

## License

The inherited CKAN Docker setup is copyright 2006–2023 Open Knowledge Foundation and contributors. It is licensed under the [GNU Affero General Public License v3.0](https://www.gnu.org/licenses/agpl-3.0.html).
