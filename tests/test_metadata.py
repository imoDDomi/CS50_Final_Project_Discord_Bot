# SPDX-License-Identifier: MIT
from pathlib import Path

import pytest
from redbot.core._downloader.installable import Installable, InstallableType
from redbot.core.utils import get_end_user_data_statement_or_raise

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name", ["expenses", "memes", "movies"])
def test_cog_installation_metadata(name):
    folder = ROOT / name
    cog = Installable(folder)
    assert cog.type == InstallableType.COG
    assert cog.author == ("Dominik Polo",)
    assert cog.required_privileged_intents is not None
    assert cog.end_user_data_statement == get_end_user_data_statement_or_raise(
        folder / "__init__.py"
    )
    dependencies = (ROOT / "requirements.txt").read_text().splitlines()
    assert set(cog.requirements).issubset(dependencies)
    assert (folder / "LICENSE.MD").read_bytes() == (ROOT / "LICENSE.MD").read_bytes()
