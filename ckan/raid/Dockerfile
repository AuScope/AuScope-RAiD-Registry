# syntax=docker/dockerfile:1
ARG CKAN_BASE_IMAGE=ckan/ckan-dev:2.12.1

# The dev Compose build can replace this stage with its named checkout context.
FROM scratch AS auscope-core-source
ADD https://github.com/AuScope/ckanext-auscope-core.git#fb16f262c8ed3c21c61ce0d686d01c8c9117d16d /

FROM ckan/ckan-dev:2.12.1 AS wheels

USER root
COPY raid/requirements.txt /tmp/raid-requirements.txt
COPY --from=auscope-core-source / /tmp/core/
# Fetch Composite from its pinned public revision.
ADD https://github.com/AuScope/ckanext-auscope-composite.git#2b62536825580ff6a49fc1364d13719710e8a688 /tmp/composite/
RUN python -m pip wheel --no-cache-dir --no-deps --wheel-dir /wheels \
    -r /tmp/raid-requirements.txt /tmp/core /tmp/composite

COPY src/ckanext-auscope-raid/ /tmp/raid-source/
RUN python -m pip wheel --no-cache-dir --no-deps --wheel-dir /wheels /tmp/raid-source

FROM ${CKAN_BASE_IMAGE}

USER root
COPY raid/disable_debug.py /docker-entrypoint.d/disable_debug.py
RUN --mount=type=bind,from=wheels,source=/wheels,target=/wheels \
    python -m pip install --no-cache-dir /wheels/*.whl

# Omit the blank cookie domain so clients receive a host-only cookie.
RUN sed -i '/^SESSION_COOKIE_DOMAIN[[:space:]]*=/d' "$CKAN_INI" && \
    chown ckan:ckan-sys "$CKAN_INI" && \
    if [ -f "$SRC_DIR/ckan/test-core.ini" ]; then \
        chown ckan:ckan-sys "$SRC_DIR/ckan/test-core.ini"; \
    fi

# The production server reads wsgi.py. CKAN's development server uses its CLI.
RUN mv /srv/app/wsgi.py /srv/app/ckan_wsgi.py
COPY raid/proxy_wsgi.py /srv/app/wsgi.py

USER ckan
ENV CKAN__PLUGINS="auscope_core auscope_composite auscope_raid scheming_datasets image_view text_view envvars"

# CKAN's production prerun can initialize the database before updating plugins.
RUN ckan config-tool "$CKAN_INI" \
    "ckan.plugins = $CKAN__PLUGINS" \
    "SESSION_COOKIE_NAME = auscope_raid" \
    "REMEMBER_COOKIE_NAME = auscope_raid_remember" \
    "scheming.presets = ckanext.scheming:presets.json ckanext.auscope_composite:presets.json" \
    "scheming.dataset_schemas = ckanext.auscope_raid:raid.yaml" \
    "ckan.dataset.create_on_ui_requires_resources = false"
