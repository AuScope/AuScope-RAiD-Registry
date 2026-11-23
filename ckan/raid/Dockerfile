FROM ckan/ckan-dev:2.12.1

USER root
COPY requirements.txt /tmp/raid-requirements.txt
RUN pip install --no-cache-dir -r /tmp/raid-requirements.txt

# Omit the blank cookie domain so clients receive a host-only cookie.
# The inherited startup script updates test-core.ini as the ckan user.
RUN sed -i '/^SESSION_COOKIE_DOMAIN[[:space:]]*=/d' "$CKAN_INI" && \
    chown ckan:ckan-sys "$CKAN_INI" "$SRC_DIR/ckan/test-core.ini"

USER ckan
RUN ckan config-tool "$CKAN_INI" \
    "SESSION_COOKIE_NAME = auscope_raid" \
    "REMEMBER_COOKIE_NAME = auscope_raid_remember"
