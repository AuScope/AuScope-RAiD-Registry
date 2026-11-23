# syntax=docker/dockerfile:1
ARG CKAN_BASE_IMAGE=ckan/ckan-dev:2.12.1
FROM ckan/ckan-dev:2.12.1 AS wheels

USER root
COPY raid/requirements.txt /tmp/raid-requirements.txt
COPY --from=core_source /pyproject.toml /setup.py /setup.cfg /MANIFEST.in /README.md /requirements.txt /tmp/core-source/
COPY --from=core_source /ckanext /tmp/core-source/ckanext
RUN --mount=type=bind,from=composite_git,target=/mnt/composite-git \
    mkdir /tmp/composite && \
    git --git-dir=/mnt/composite-git archive 6975c935d0134ca10f05af3fd696f690b045ec0b -o /tmp/composite.tar && \
    tar -xf /tmp/composite.tar -C /tmp/composite && \
    python -m pip wheel --no-cache-dir --no-deps --wheel-dir /wheels \
        -r /tmp/raid-requirements.txt /tmp/composite /tmp/core-source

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
