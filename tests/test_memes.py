# SPDX-License-Identifier: MIT

from datetime import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
import pytest
from asyncprawcore.exceptions import AsyncPrawcoreException
from discord.ext import commands

import memes as package
from memes import memes

pytestmark = pytest.mark.asyncio
LINK = "Meme · Reddit · `u/test_author` · <https://www.reddit.com/comments/abc/>"


async def items(*values):
    for value in values:
        yield value


@pytest.fixture
def cog(monkeypatch):
    monkeypatch.setattr(memes.Config, "get_conf", Mock(return_value=Mock()))
    bot = Mock(
        wait_until_red_ready=AsyncMock(), cog_disabled_in_guild=AsyncMock(return_value=False)
    )
    return memes.Memes(bot)


@pytest.fixture
def ctx():
    return Mock(send=AsyncMock(), channel=Mock(send=AsyncMock()))


def submission(ident, **overrides):
    data = {
        "id": ident,
        "post_hint": "image",
        "over_18": False,
        "author": SimpleNamespace(name="test_author"),
    }
    return SimpleNamespace(**(data | overrides))


async def test_register_and_unload_without_network(monkeypatch):
    monkeypatch.setattr(memes.Config, "get_conf", Mock(return_value=Mock()))
    monkeypatch.setattr(memes, "_reddit_client", lambda: None)
    async with commands.Bot(command_prefix="!", intents=discord.Intents.none()) as bot:
        await package.setup(bot)
        assert all(bot.get_command(name) for name in ("post", "memedelete", "memechannel"))
        await bot.remove_cog("Memes")
        assert bot.get_command("post") is None


async def test_returns_only_safe_post_permalink(cog, ctx):
    posts = items(
        submission("abc"),
        submission("nsfw", over_18=True),
        submission("spoiler", spoiler=True),
        submission("gone", removed_by_category="moderator"),
        submission("deleted", author=None),
        submission("bad", author=SimpleNamespace(name="@everyone")),
        submission("external", post_hint="link"),
        submission("123/> @everyone"),
    )
    subreddit = Mock(over18=False, subreddit_type="public", hot=Mock(return_value=posts))
    cog.reddit = Mock(subreddit=AsyncMock(return_value=subreddit))
    await cog.post.callback(cog, ctx, "memes")
    cog.reddit.subreddit.assert_awaited_once_with("memes", fetch=True)
    ctx.channel.send.assert_awaited_once()
    args, kwargs = ctx.channel.send.await_args
    assert args == (LINK,)
    assert kwargs["suppress_embeds"]
    assert kwargs["delete_after"] == 86400
    assert not kwargs["allowed_mentions"].everyone


@pytest.mark.parametrize("nsfw,kind", [(True, "public"), (False, "private")])
async def test_no_listing_for_nsfw_or_private_subreddits(nsfw, kind):
    subreddit = Mock(over18=nsfw, subreddit_type=kind)
    reddit = Mock(subreddit=AsyncMock(return_value=subreddit))
    assert await memes._pick_post(reddit, "memes") is None
    subreddit.hot.assert_not_called()


async def test_bad_input_and_reddit_errors_do_not_leak_data(cog, ctx, caplog):
    cog.reddit = Mock(subreddit=AsyncMock(side_effect=AsyncPrawcoreException("private-value")))
    await cog.post.callback(cog, ctx, "../bad+name")
    cog.reddit.subreddit.assert_not_called()
    await cog.post.callback(cog, ctx, "memes")
    assert "private-value" not in caplog.text
    assert "private-value" not in str(ctx.send.await_args_list)
    ctx.channel.send.assert_not_awaited()


async def test_legacy_env_reload_and_unload(cog, monkeypatch, tmp_path, caplog):
    monkeypatch.chdir(tmp_path)
    for key in ("CLIENT_ID", "CLIENT_SECRET", "USER_AGENT"):
        monkeypatch.delenv(key, raising=False)
    reddit = Mock(close=AsyncMock())
    create = Mock(return_value=reddit)
    monkeypatch.setattr(memes.asyncpraw, "Reddit", create)
    await cog.cog_load()
    create.assert_not_called()
    assert not cog.daily_post.is_running()
    await cog.cog_unload()

    (tmp_path / ".env").write_text(
        "CLIENT_ID=example\nCLIENT_SECRET=private-value\nUSER_AGENT=file\n"
    )
    monkeypatch.setenv("USER_AGENT", "container")
    await cog.cog_load()
    create.assert_called_once_with(
        client_id="example", client_secret="private-value", user_agent="container"
    )
    assert cog.daily_post.is_running()
    assert cog.daily_post.time == [time(21, tzinfo=memes.BERLIN)]
    await cog.cog_unload()
    assert not cog.daily_post.is_running()
    reddit.close.assert_awaited_once()
    assert "private-value" not in caplog.text


async def test_daily_must_be_explicitly_configured_and_can_be_cleared(cog, ctx):
    assert cog.memechannel.requires.user_perms.manage_guild
    cog.config.register_guild.assert_called_once_with(channel_id=None)
    settings = cog.config.guild.return_value
    settings.channel_id.set = AsyncMock()
    settings.clear = AsyncMock()
    target = Mock(spec=discord.TextChannel, id=44, guild=ctx.guild)
    cog.reddit = Mock()
    target.permissions_for.return_value = discord.Permissions(view_channel=True)
    await cog.memechannel.callback(cog, ctx, target)
    settings.channel_id.set.assert_not_awaited()
    target.permissions_for.return_value.send_messages = True
    await cog.memechannel.callback(cog, ctx, target)
    settings.channel_id.set.assert_awaited_once_with(44)
    cog.reddit = None
    await cog.memechannel.callback(cog, ctx, "off")
    settings.clear.assert_awaited_once()


async def test_daily_skips_disabled_and_continues_after_failure(cog, monkeypatch):
    channels = [Mock(spec=discord.TextChannel, id=i, send=AsyncMock()) for i in (1, 2, 3)]
    guilds = [Mock(get_channel=Mock(return_value=channel)) for channel in channels]
    cog.config.all_guilds = AsyncMock(return_value={i: {"channel_id": i} for i in (1, 2, 3)})
    cog.bot.get_guild.side_effect = guilds
    cog.bot.cog_disabled_in_guild.side_effect = [True, False, False]
    cog.config.guild.return_value.channel_id = AsyncMock(return_value=3)
    monkeypatch.setattr(memes, "_pick_post", AsyncMock(side_effect=[TimeoutError(), LINK]))
    await cog.daily_post()
    channels[0].send.assert_not_awaited()
    channels[1].send.assert_not_awaited()
    channels[2].send.assert_awaited_once()


async def test_delete_is_moderated_and_only_removes_own_meme_links(cog, ctx):
    assert cog.memedelete.requires.user_perms.manage_messages
    ctx.me.id = 42
    own = Mock(author=ctx.me, content=LINK, delete=AsyncMock())
    other_user = Mock(author=Mock(id=5), content=LINK, delete=AsyncMock())
    other_cog = Mock(author=ctx.me, content="https://example.org", delete=AsyncMock())
    ctx.channel.history.return_value = items(own, other_user, other_cog)
    await cog.memedelete.callback(cog, ctx)
    own.delete.assert_awaited_once()
    other_user.delete.assert_not_awaited()
    other_cog.delete.assert_not_awaited()
    midnight = ctx.channel.history.call_args.kwargs["after"]
    assert midnight.time() == time() and midnight.tzinfo == memes.BERLIN
