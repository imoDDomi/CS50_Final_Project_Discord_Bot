# SPDX-License-Identifier: MIT

import asyncio
from datetime import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
import pytest
from asyncprawcore.exceptions import AsyncPrawcoreException
from discord.ext import commands
from redbot.core.commands import PrivilegeLevel
from redbot.core.utils.views import SetApiModal

import memes as package
from memes import memes
from memes.api import ApiService
from memes.reddit_api import REDDIT, ApiSetup, RedditForm, user_agent

pytestmark = pytest.mark.asyncio
LINK = "Meme · Reddit · `u/test_author` · <https://www.reddit.com/comments/abc/>"
TOKENS = {"client_id": "sample", "client_secret": "private-value", "user_agent": "test user agent"}


async def items(*values):
    for value in values:
        yield value


@pytest.fixture(autouse=True)
def isolate_credentials(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for key in REDDIT.fields:
        monkeypatch.delenv(key.upper(), raising=False)
        monkeypatch.delenv(f"REDDIT_{key.upper()}", raising=False)


@pytest.fixture
def cog(monkeypatch):
    monkeypatch.setattr(memes.Config, "get_conf", Mock(return_value=Mock()))
    bot = Mock(
        get_shared_api_tokens=AsyncMock(return_value={}),
        wait_until_red_ready=AsyncMock(),
        cog_disabled_in_guild=AsyncMock(return_value=False),
    )
    return memes.Memes(bot)


@pytest.fixture
def ctx():
    return Mock(send=AsyncMock(), channel=Mock(send=AsyncMock()), clean_prefix="!")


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
    async with commands.Bot(command_prefix="!", intents=discord.Intents.none()) as bot:
        bot.get_shared_api_tokens = AsyncMock(return_value={})
        await package.setup(bot)
        bot.get_shared_api_tokens.assert_awaited_once_with("reddit")
        for name in ("post", "memedelete", "memechannel", "memeapi"):
            assert bot.get_command(name)
        await bot.remove_cog("Memes")
        assert bot.get_command("post") is None and bot.get_command("memeapi") is None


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


async def test_shared_tokens_take_priority_and_other_services_are_ignored(cog, ctx, monkeypatch):
    monkeypatch.setenv("REDDIT_CLIENT_SECRET", "unused")
    cog.bot.get_shared_api_tokens.return_value = {**TOKENS, "password": "unrelated"}
    create = Mock(return_value=Mock(close=AsyncMock()))
    monkeypatch.setattr(memes.asyncpraw, "Reddit", create)
    await cog.cog_load()
    await cog.on_red_api_tokens_update("spotify", {"client_id": "other"})
    create.assert_called_once_with(**TOKENS)
    await cog.memeapi.callback(cog, ctx)
    assert "aus Red geladen" in ctx.send.call_args.args[0]
    assert "private-value" not in str(ctx.send.call_args)
    await cog.cog_unload()


async def test_prefixed_env_isolated_from_legacy_and_other_apis(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(
        "REDDIT_CLIENT_ID=reddit\nREDDIT_CLIENT_SECRET=local\nREDDIT_USER_AGENT=agent\n"
        "CLIENT_ID=legacy\nCLIENT_SECRET=unrelated\nUSER_AGENT=legacy\n"
    )
    monkeypatch.setenv("REDDIT_CLIENT_SECRET", "docker")
    source, values = await REDDIT.resolve({})
    assert source == "REDDIT_*"
    assert values == {"client_id": "reddit", "client_secret": "docker", "user_agent": "agent"}
    other = ApiService("example", ("client_id", "client_secret"))
    assert await other.resolve({}) == (None, {})
    monkeypatch.setenv("EXAMPLE_CLIENT_ID", "separate")
    assert (await other.resolve({}))[1] == {"client_id": "separate", "client_secret": ""}


async def test_incomplete_settings_never_mix_secrets(cog, ctx, monkeypatch, caplog):
    for key, value in TOKENS.items():
        monkeypatch.setenv(key.upper(), value)
    monkeypatch.setenv("REDDIT_CLIENT_SECRET", "different")
    create = Mock()
    monkeypatch.setattr(memes.asyncpraw, "Reddit", create)
    await cog.cog_load()
    await cog.on_red_api_tokens_update("reddit", {"client_id": "only-id", "user_agent": "ua"})
    create.assert_not_called()
    assert not cog.daily_post.is_running()
    await cog.memeapi.callback(cog, ctx)
    assert "client_secret" in ctx.send.call_args.args[0]
    assert "only-id" not in str(ctx.send.call_args)
    assert "private-value" not in caplog.text


async def test_updates_restart_only_the_client_and_stop_on_removal(cog, monkeypatch):
    first, second = Mock(close=AsyncMock()), Mock(close=AsyncMock())
    create = Mock(side_effect=[first, second])
    monkeypatch.setattr(memes.asyncpraw, "Reddit", create)
    await cog.cog_load()
    assert not cog.daily_post.is_running()
    await cog.on_red_api_tokens_update("reddit", TOKENS)
    task = cog.daily_post.get_task()
    assert task and cog.daily_post.is_running()
    await cog.on_red_api_tokens_update("reddit", {**TOKENS, "user_agent": "u/demo"})
    first.close.assert_awaited_once()
    assert cog.reddit is second and cog.daily_post.get_task() is task
    assert create.call_args.kwargs["user_agent"] == user_agent("demo")
    await cog.on_red_api_tokens_update("reddit", {})
    second.close.assert_awaited_once()
    assert cog.reddit is None and not cog.daily_post.is_running()
    await cog.cog_unload()
    await cog.on_red_api_tokens_update("reddit", TOKENS)
    assert create.call_count == 2


async def test_removing_red_keys_reactivates_configured_container(cog, monkeypatch):
    for key, value in TOKENS.items():
        monkeypatch.setenv("REDDIT_" + key.upper(), value)
    create = Mock(side_effect=lambda **kwargs: Mock(close=AsyncMock()))
    monkeypatch.setattr(memes.asyncpraw, "Reddit", create)
    await cog.on_red_api_tokens_update("reddit", {**TOKENS, "client_id": "in-red"})
    await cog.on_red_api_tokens_update("reddit", {})
    assert create.call_args.kwargs == TOKENS
    assert cog.reddit and cog.daily_post.is_running()
    await cog.cog_unload()


async def test_rotation_during_request_waits_for_old_client(cog, monkeypatch):
    first, second = Mock(close=AsyncMock()), Mock(close=AsyncMock())
    monkeypatch.setattr(memes.asyncpraw, "Reddit", Mock(side_effect=[first, second]))
    started, resume = asyncio.Event(), asyncio.Event()

    async def delayed(client, subreddit):
        assert client is first
        started.set()
        await resume.wait()
        return LINK

    monkeypatch.setattr(memes, "_pick_post", delayed)
    await cog.on_red_api_tokens_update("reddit", TOKENS)
    request = asyncio.create_task(cog._fetch("memes"))
    await asyncio.wait_for(started.wait(), timeout=1)
    rotation = asyncio.create_task(cog.on_red_api_tokens_update("reddit", TOKENS))
    await asyncio.sleep(0)
    assert cog.reddit is second
    first.close.assert_not_awaited()
    resume.set()
    assert await request is None
    await rotation
    first.close.assert_awaited_once()
    await cog.cog_unload()


async def test_setup_errors_do_not_reveal_credentials(cog, ctx, monkeypatch, caplog):
    create = Mock(side_effect=ValueError("private-value"))
    monkeypatch.setattr(memes.asyncpraw, "Reddit", create)
    await cog.on_red_api_tokens_update("reddit", TOKENS)
    assert cog.reddit is None
    await cog.memeapi.callback(cog, ctx)
    assert "private-value" not in caplog.text
    assert "private-value" not in str(ctx.send.call_args)


def interaction(owner=True):
    return Mock(
        client=Mock(is_owner=AsyncMock(return_value=owner), set_shared_api_tokens=AsyncMock()),
        response=AsyncMock(),
    )


async def test_setup_requires_bot_owner_at_each_step(cog, ctx):
    assert cog.memeapi.requires.privilege_level == PrivilegeLevel.BOT_OWNER
    await cog.memeapi.callback(cog, ctx)
    view = ctx.send.call_args.kwargs["view"]
    denied = interaction(owner=False)
    await view.setup_reddit.callback(denied)
    await view.setup_other.callback(denied)
    denied.response.send_modal.assert_not_awaited()
    await RedditForm("!").on_submit(denied)
    denied.client.set_shared_api_tokens.assert_not_awaited()
    assert denied.response.send_message.await_count == 3
    assert all(call.kwargs["ephemeral"] for call in denied.response.send_message.call_args_list)


async def test_owner_setup_uses_shared_storage_and_native_form_for_other_services(caplog):
    view = ApiSetup("!")
    owner = interaction()
    await view.setup_reddit.callback(owner)
    form = owner.response.send_modal.call_args.args[0]
    assert isinstance(form, RedditForm) and len(form.children) == 3
    assert not form.client_secret.default
    form.client_id._value = TOKENS["client_id"]
    form.client_secret._value = TOKENS["client_secret"]
    form.username._value = "/u/demo"
    await form.on_submit(owner)
    owner.client.set_shared_api_tokens.assert_awaited_once_with(
        "reddit", client_id="sample", client_secret="private-value", user_agent=user_agent("demo")
    )
    assert user_agent("demo").endswith(" (by /u/demo)")
    assert owner.response.send_message.call_args.kwargs["ephemeral"]
    assert "private-value" not in str(owner.response.send_message.call_args)
    assert "private-value" not in caplog.text
    await view.setup_other.callback(owner)
    other = owner.response.send_modal.call_args.args[0]
    assert isinstance(other, SetApiModal) and other.default_service is None
    service = getattr(other.service_input, "component", other.service_input)
    keys = getattr(other.token_input, "component", other.token_input)
    service._value = "example"
    keys._value = "api_key fixture"
    await other.on_submit(owner)
    owner.client.set_shared_api_tokens.assert_awaited_with("example", api_key="fixture")


async def test_form_errors_never_log_or_return_submitted_values(caplog):
    owner = interaction()
    owner.response.is_done = Mock(return_value=False)
    await RedditForm("!").on_error(owner, ValueError("private-value"))
    assert owner.response.send_message.call_args.kwargs["ephemeral"]
    assert "private-value" not in str(owner.response.send_message.call_args)
    assert "private-value" not in caplog.text


async def test_empty_or_invalid_form_does_not_replace_credentials():
    form = RedditForm("!")
    form.client_id._value = "sample"
    form.client_secret._value = "private-value"
    form.username._value = "@everyone"
    owner = interaction()
    await form.on_submit(owner)
    owner.client.set_shared_api_tokens.assert_not_awaited()
    assert owner.response.send_message.call_args.kwargs["ephemeral"]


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
    cog.reddit = Mock()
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
