"""Exclude repository housekeeping files from the source distribution."""

import os
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class CustomBuildHook(BuildHookInterface):
    """Keep hatchling from force-including the repository .gitignore in the sdist."""

    PLUGIN_NAME = "custom"

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        force_include = build_data.get("force_include")
        if isinstance(force_include, dict):
            for source in list(force_include):
                if os.path.basename(source) == ".gitignore":
                    force_include.pop(source)
