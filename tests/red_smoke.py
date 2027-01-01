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
        packages = ["expenses", "memes", "movies"]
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
        movies = bot.get_cog("Movies")
        assert movies.poll.is_running()
        await bot.set_shared_api_tokens("tmdb", token="test-token")
        await bot.set_shared_api_tokens("omdb", api_key="fixture")
        await bot.set_shared_api_tokens("movieofthenight", api_key="audio-only")
        catalog = await movies._api()
        assert catalog.keys.token == "test-token" and catalog.keys.omdb == "fixture"
        assert catalog.keys.movieofthenight == "audio-only"
        await movies.config.audio_misses.set({"124": 1896134400})
        await movies.config.guild_from_id(42).set(
            {
                "started": "2026-01-03",
                "channel_id": 121,
                "history": {"2026-01-03": [124]},
                "message_id": 593,
            }
        )
        reload_result = await core._reload(packages)
        assert reload_result["loaded_packages"] == packages, reload_result
        assert movies.session.closed and not movies.poll.is_running()
        current = bot.get_cog("Movies")
        assert current.poll.is_running()
        assert await current.config.audio_misses() == {"124": 1896134400}
        assert (await current._api()).availability.enabled
        await bot.remove_shared_api_services("movieofthenight")
        assert not (await current._api()).availability.enabled
        assert await current.config.guild_from_id(42).history() == {"2026-01-03": [124]}
        assert await current.config.guild_from_id(42).message_id() == 593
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
            for name in (
                "broke",
                "compare",
                "post",
                "memechannel",
                "memedelete",
                "memeapi",
                "movies",
                "movies search",
                "movies setchannel",
                "movies week",
                "movies test",
                "movies preview",
                "movies check",
                "movies credits",
                "movies status",
            )
        )
        await core._unload(packages)
        assert not bot.get_command("movies") and current.session.closed
        assert not bot.get_command("broke") and not bot.get_command("post")


if __name__ == "__main__":
    asyncio.run(run())
