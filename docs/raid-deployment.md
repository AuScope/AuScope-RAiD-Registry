# Deploy AuScope RAiD

## Build a production image

Use Docker Buildx on a clean application checkout. The build fetches Core and Composite at pinned commits and packages RAiD from this checkout. Development and production use the same wheel build. The runtime base selects CKAN's development server or the production uWSGI server.

```sh
docker buildx build --load --build-arg CKAN_BASE_IMAGE=ckan/ckan-base:2.12.1 \
  -f ckan/raid/Dockerfile -t auscope-raid-ckan:2.12.1-production ckan
```

Core is pinned to `fb16f262c8ed3c21c61ce0d686d01c8c9117d16d`, Composite to `2b62536825580ff6a49fc1364d13719710e8a688`, and [Scheming and its additional requirements](../ckan/raid/requirements.txt) are pinned separately. The development build can replace the Core source with a local named context.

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

Pin the production image to a published SHA tag or digest in your deployment configuration. Provision PostgreSQL, Solr and Redis, and configure CKAN with its public HTTPS URL, service connections, stable secrets and persistent upload storage. See [.env.prod.example](../.env.prod.example) for example settings. Back up PostgreSQL and CKAN uploads before upgrades, and test recovery and Solr reindexing during staging.

## Configure the HTTPS entry point

Forward HTTP to the CKAN host listener. Preserve the original `Host` and set `X-Forwarded-Proto` from the client connection scheme. CKAN trusts that protocol header from the immediate proxy and uses secure session and remember-me cookies. For an AWS ALB, bind to the host's private interface, allow the listener port only from the ALB security group, and configure the target to use HTTP on that port. The ALB target health path is `/api/3/action/status_show`. For a same-host reverse proxy, bind the CKAN host listener to loopback.

After startup, check `/api/3/action/status_show` for CKAN 2.12.1 and the expected plugins, `/api/3/action/package_search` for search, and `/api/3/action/scheming_dataset_schema_list` for the regular RAiD schema. Verify sign-in and an authenticated form submission through the HTTPS endpoint in staging.

The local RAiD stack uses `docker-compose.yml` and `.env.raid`.
