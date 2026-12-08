# syntax=docker/dockerfile:1
ARG CKAN_BASE_IMAGE=ckan/ckan-dev:2.12.1
FROM ckan/ckan-dev:2.12.1 AS wheels

USER root
COPY raid/requirements.txt /tmp/raid-requirements.txt
COPY --from=auscope-core-source / /tmp/core/
# BuildKit uses GIT_AUTH_TOKEN for the private Composite checkout.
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

USER ckan
RUN ckan config-tool "$CKAN_INI" \
    "SESSION_COOKIE_NAME = auscope_raid" \
    "REMEMBER_COOKIE_NAME = auscope_raid_remember" \
    "scheming.presets = ckanext.scheming:presets.json ckanext.auscope_composite:presets.json" \
    "scheming.dataset_schemas = ckanext.auscope_raid:raid.yaml" \
    "ckan.dataset.create_on_ui_requires_resources = false"
