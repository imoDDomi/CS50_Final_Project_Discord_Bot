# SPDX-License-Identifier: MIT
"""Run in the temporary deployment directory, with no login and isolated module paths."""

import asyncio
from pathlib import Path

import discord
from redbot.core import _downloader, data_manager
from redbot.core._cli import parse_cli_flags
from redbot.core.bot import Red
from redbot.core.core_commands import Core


async def run():
    data_manager.basic_config = dict(
        data_manager.basic_config_default, DATA_PATH=str(Path.cwd()), STORAGE_TYPE="JSON"
    )
    flags = parse_cli_flags(["integration"])
    async with Red(cli_flags=flags, intents=discord.Intents.all()) as bot:
        await bot.rpc._pre_login()
        await _downloader._init(bot)
        await bot._cog_mgr.add_path(Path.cwd() / "live")
        core = Core(bot)
        packages = ["expenses", "memes"]
        initial = await core._load(packages)
        assert initial["loaded_packages"] == packages, initial
        # Exercise Red's actual service storage and events without making an API request.
        memes = bot.get_cog("Memes")
        assert memes.reddit is None
        await bot.set_shared_api_tokens("example", api_key="fixture")
        await bot.set_shared_api_tokens(
            "reddit", client_id="sample", client_secret="fixture", user_agent="u/demo"
        )
        async with asyncio.timeout(3):
            while memes.reddit is None:
                await asyncio.sleep(0.01)
        assert memes.daily_post.is_running()
        assert memes.reddit.config.user_agent.endswith(" (by /u/demo)")
        old = bot.get_cog("Expenses")
        await old.config.guild_from_id(42).aliases.set({"coc": "Clash of Clans"})
        reload_result = await core._reload(packages)
        assert reload_result["loaded_packages"] == packages, reload_result
        assert memes.reddit is None and not memes.daily_post.is_running()
        memes = bot.get_cog("Memes")
        assert memes.reddit is not None
        await bot.remove_shared_api_services("reddit")
        async with asyncio.timeout(3):
            while memes.reddit is not None or memes.daily_post.is_running():
                await asyncio.sleep(0.01)
        assert await bot.get_shared_api_tokens("example") == {"api_key": "fixture"}
        assert bot.get_cog("Expenses") is not old
        assert await bot.get_cog("Expenses").config.guild_from_id(42).aliases() == {
            "coc": "Clash of Clans"
        }
        assert all(
            bot.get_command(name)
            for name in ("broke", "compare", "post", "memechannel", "memedelete", "memeapi")
        )
        await core._unload(packages)
        assert not bot.get_command("broke") and not bot.get_command("post")


if __name__ == "__main__":
    asyncio.run(run())
