# Deploy AuScope RAiD

## Build a production image

Use Docker Buildx on a clean application checkout. The build fetches Core and Composite at pinned commits and packages RAiD from this checkout. Development and production use the same wheel build. The runtime base selects CKAN's development server or the production uWSGI server.

```sh
docker buildx build --load --build-arg CKAN_BASE_IMAGE=ckan/ckan-base:2.12.1 \
  -f ckan/raid/Dockerfile -t auscope-raid-ckan:2.12.1-production ckan
```

The [RAiD Dockerfile](../ckan/raid/Dockerfile) pins Core and Composite. [Scheming and its additional requirements](../ckan/raid/requirements.txt) are pinned separately. The development build can replace the Core source using [docker-compose.local-core.yml](../docker-compose.local-core.yml). Set `RAID_CORE_BUILD_CONTEXT` to the local Core source directory when it differs from the sibling checkout.

## Configure GitHub Actions and GHCR

1. In GitHub Actions, disable any active inherited **Build - Dev and Prod Images**, **Release - Tag Based**, **Release - CKAN Batch**, and **Cleanup GHCR Untagged Images** workflows and cancel any queued or running jobs from those definitions before enabling publishing. Remove this repository's access to the legacy PIDINST publishing secret `TOKEN` and any write or admin Actions access it has to the PIDINST package. This also covers older refs that still contain the inherited workflows. The repository preserves the definitions under `.github/workflows` with a `.disabled` suffix. The RAiD workflow takes over `build.yml`, so enable **Build RAiD Production Image** if GitHub carried the disabled state over after the update.
2. Allow the Actions used by [the build workflow](../.github/workflows/build.yml). GitHub supplies `GITHUB_TOKEN` automatically. The workflow requests `contents: read` for checkout and the default-branch check, and `packages: write` for GHCR. Ensure the AuScope organization allows package creation. If the package already exists, give `AuScope/AuScope-RAiD-Registry` **Write** access under the package's **Manage Actions access** settings. [GitHub Packages access settings](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility)

## Publish and pull the first image

Once the workflow and its production Docker build inputs are on the default branch (currently `master`), a push there starts the build. To start it manually, choose **Actions → Build RAiD Production Image → Run workflow**, select the default branch, and enable `no_cache` if needed. The job publishes `sha-<full-commit-sha>`. It promotes that digest to `latest` when the run's commit is still the default-branch head. Manual builds of other refs publish their SHA tag.

Find the tags under [AuScope Packages → auscope-ckan-raid](https://github.com/orgs/AuScope/packages/container/package/auscope-ckan-raid). For a private package, use a separate classic PAT with `read:packages` and an account with package read access. Authorize the token for SSO if required. Public packages support anonymous pulls. [GitHub Container registry authentication](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry#authenticating-to-the-container-registry)

```sh
# For a private package, set GHCR_READ_TOKEN and GHCR_USERNAME in the shell.
printf '%s' "$GHCR_READ_TOKEN" | docker login ghcr.io -u "$GHCR_USERNAME" --password-stdin

docker pull ghcr.io/auscope/auscope-ckan-raid:latest
```

## Configure the production runtime

Provision PostgreSQL, Solr and Redis for each deployment. Use the standalone
[production Compose file](../docker-compose.prod.yml) for staging and production
and set `RAID_CKAN_IMAGE` to a published SHA tag or digest. The image starts
CKAN through `/srv/app/start_ckan.sh` and runs uWSGI on container port 5000.

From the repository root in PowerShell, copy the template and fill in the public
HTTPS URL, service URLs and deployment secrets before starting CKAN.

```powershell
if (-not (Test-Path .env.prod)) { Copy-Item .env.prod.example .env.prod }
# Set the service URLs, image pin and secrets in .env.prod before running these.
docker compose --env-file .env.prod -f docker-compose.prod.yml config --quiet
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --pull always --wait --wait-timeout 240
```

For staging on the same Docker host, supply a separate env file, Compose project
name and host listener port. Give staging its own database, Solr core, Redis
database and CKAN storage volume.

Set both `CKAN___API_TOKEN__JWT__ENCODE__SECRET` and
`CKAN___API_TOKEN__JWT__DECODE__SECRET` to the same stable `string:<secret>` for
symmetric signing. If you already use a signing key from `RAID_JWT_SECRET`,
copy its full value to both settings to keep existing API tokens valid. Use the
same session, CSRF and signing keys across replicas of a deployment.

The Compose project stores uploads in its `ckan_storage` volume. Back up
PostgreSQL and CKAN uploads before upgrades, and test recovery and Solr
reindexing in staging.

## Enable Calibre fonts

Use a RAiD image built with a Core revision that includes the Calibre Webassets
bundle. Once that revision has been pushed, update the Core pin in
[ckan/raid/Dockerfile](../ckan/raid/Dockerfile). For local testing, select the
Calibre revision using the local Core build override.

Populate the Compose project's `calibre_fonts` volume with licensed copies
of `CalibreWeb-Light.woff` and `CalibreWeb-Medium.woff` from the deployment's
approved asset source. The standard Compose files mount the volume read-only
inside CKAN's public directory. CKAN serves both files under `/base/fonts/`.

For example, after pulling the deployment image, use PowerShell on the Docker
host to provision the volume. Use the same Compose project name when starting
the service. Replace the source directory and image with the deployment values.

```powershell
$project = 'auscope-raid-production'
$fontSource = (Resolve-Path './approved-fonts').Path
$image = 'ghcr.io/auscope/auscope-ckan-raid:<tag>'
docker compose -p $project --env-file .env.prod -f docker-compose.prod.yml create ckan
docker run --rm --user root --entrypoint /bin/sh `
  --mount "type=bind,source=$fontSource,target=/approved,readonly" `
  --mount "type=volume,source=${project}_calibre_fonts,target=/fonts" `
  $image -ec 'test -s /approved/CalibreWeb-Light.woff && test -s /approved/CalibreWeb-Medium.woff && install -m 0644 /approved/CalibreWeb-Light.woff /approved/CalibreWeb-Medium.woff /fonts/'
```

Set `CKANEXT__AUSCOPE_CORE__CALIBRE__ENABLED=true` in the deployment environment
and recreate CKAN. Check both font URLs for HTTP 200 and inspect the rendered
fonts in Chrome. The default setting preserves Core's fallback font stacks.

For local development, use the same volume name suffix with your development
project and `docker-compose.yml`. A development project has its own
`calibre_fonts` volume. If the stylesheet loads but the WOFFs return 404,
check that both files were installed in that project's volume.

The RAiD image serves the existing AuScope NCRIS acknowledgement artwork at
`/base/images/auscope_ncris@2x.png`. The RAiD footer supplies it through Core's
funding branding block.

## Configure the HTTPS entry point

Forward HTTP to the CKAN host listener. Preserve the original `Host` and set `X-Forwarded-Proto` from the client connection scheme. CKAN trusts that protocol header from the immediate proxy and uses secure session and remember-me cookies. For an AWS ALB, bind to the host's private interface, allow the listener port only from the ALB security group, and configure the target to use HTTP on that port. The ALB target health path is `/api/3/action/status_show`. For a same-host reverse proxy, bind the CKAN host listener to loopback.

After startup, check `/api/3/action/status_show` for CKAN 2.12.1 and the expected plugins, `/api/3/action/package_search` for search, and `/api/3/action/scheming_dataset_schema_list` for the regular RAiD schema. Verify sign-in and an authenticated form submission through the HTTPS endpoint in staging.

The local RAiD stack uses `docker-compose.yml` and `.env.dev`.
