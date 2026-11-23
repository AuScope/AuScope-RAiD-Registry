"""Keep the debug toolbar from covering registry controls."""

import os
import subprocess

subprocess.run(
    ["ckan", "config-tool", os.environ["CKAN_INI"], "-s", "DEFAULT", "debug = false"],
    check=True,
)
