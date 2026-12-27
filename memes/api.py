# SPDX-License-Identifier: MIT
"""Service-specific credentials from Red or a private container configuration."""

import asyncio
import os
from collections.abc import Mapping
from dataclasses import dataclass

from dotenv import dotenv_values


@dataclass(frozen=True)
class ApiService:
    """Keep each service in its own Red namespace and environment prefix."""

    name: str
    fields: tuple[str, ...]
    legacy_env: bool = False

    async def resolve(self, tokens: Mapping[str, str]) -> tuple[str | None, dict[str, str]]:
        # A partial configuration must never borrow a secret from a different source.
        if tokens:
            return "Red", {key: (tokens.get(key) or "").strip() for key in self.fields}

        values = await asyncio.to_thread(dotenv_values, ".env", interpolate=False)
        prefix = self.name.upper() + "_"
        namespaces = (prefix, "") if self.legacy_env else (prefix,)
        for namespace in namespaces:
            names = {field: namespace + field.upper() for field in self.fields}
            if any(name in os.environ or name in values for name in names.values()):
                return (namespace + "*" if namespace else "alte Umgebungsvariablen"), {
                    key: (os.getenv(name, values.get(name)) or "").strip()
                    for key, name in names.items()
                }
        return None, {}
