"""Disable CKAN's debug toolbar after development startup configures debug mode."""

import os
import subprocess

subprocess.run(
    ["ckan", "config-tool", os.environ["CKAN_INI"], "-s", "DEFAULT", "debug = false"],
    check=True,
)
