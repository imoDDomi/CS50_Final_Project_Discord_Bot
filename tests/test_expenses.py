# SPDX-License-Identifier: MIT
import asyncio
from contextlib import nullcontext
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
import pytest
from discord.ext import commands
from redbot.core import Config, errors

import expenses
from expenses.data import Period
from expenses.expenses import CACHED_PAGES, Expenses, ReportView, collect
from scripts.examples import example


@pytest.fixture
def cog(config_fr, monkeypatch):
    # Use Red's test JSON driver rather than a mock for nested guild settings.
    monkeypatch.setattr(Config, "get_conf", Mock(return_value=config_fr))
    return Expenses(Mock())


@pytest.fixture
def context(empty_guild):
    channel = Mock(spec=discord.TextChannel, id=44, guild=empty_guild)
    channel.permissions_for.return_value = discord.Permissions.all()
    return Mock(
        guild=empty_guild,
        channel=channel,
        author=Mock(id=42),
        message=Mock(delete=AsyncMock()),
        send=AsyncMock(),
        tick=AsyncMock(),
        typing=Mock(side_effect=nullcontext),
    )


def message(uid, text, *, bot=False, webhook=None):
    return SimpleNamespace(
        author=SimpleNamespace(bot=bot, id=uid, display_name=f"Player{uid}"),
        webhook_id=webhook,
        content=text,
        created_at=datetime(2026, 1, 1, 23, 50, tzinfo=UTC),
    )


async def history(*messages):
    for msg in messages:
        yield msg


def click(uid=7):
    return Mock(
        user=Mock(id=uid),
        channel_id=44,
        response=AsyncMock(),
        edit_original_response=AsyncMock(),
        permissions=discord.Permissions(view_channel=True, read_message_history=True),
    )


async def test_setup_and_unload(cog):
    async with commands.Bot(command_prefix="!", intents=discord.Intents.all()) as bot:
        await expenses.setup(bot)
        assert all(bot.get_command(n) for n in ("gamealias", "compare", "broke"))
        await bot.remove_cog("Expenses")
        assert bot.get_command("compare") is None
    with pytest.raises(errors.CogLoadError):
        await expenses.setup(Mock(intents=discord.Intents.none()))


async def test_collect_uses_full_range_member_and_local_time(context):
    channel = context.channel
    period = Period(date(2026, 1, 1), date(2026, 1, 2))
    channel.history.return_value = history(
        message(1, "10€ Fortnite", bot=True),
        message(1, "12€ Fortnite", webhook=4),
        message(3, "5€ Other"),
        *[message(1, "chat") for _ in range(1001)],
        message(1, "2,90€ Fortnite\ninvalid\n10€ Clash of Clans"),
    )
    entries = await collect(channel, period, 1)
    assert [e.cents for e in entries] == [290, 1000]
    assert all(e.day == date(2026, 1, 2) for e in entries)
    channel.history.assert_called_once_with(
        limit=None, after=period.after, before=period.before, oldest_first=False
    )


async def test_uses_invoked_channel_and_requires_history_permissions(cog, context):
    context.channel.permissions_for.return_value.read_message_history = False
    await cog.show(context, None, "alltime")
    context.channel.history.assert_not_called()
    assert all("file" not in call.kwargs for call in context.send.call_args_list)


async def test_explicit_alias_persists_and_can_be_removed(cog, context):
    await cog.gamealias.callback(cog, context, "C.o.C", game="Clash of Clans")
    assert await cog.config.guild(context.guild).aliases() == {"coc": "Clash of Clans"}
    await cog.gamealias.callback(cog, context, "CoC", game="-")
    assert await cog.config.guild(context.guild).aliases() == {}


async def test_compare_shared_in_channel_for_fixed_half_hour(cog, context):
    context.channel.history.return_value = history(
        message(2, "10€ Fortnite"), message(1, "4,20€ FORT NITE")
    )
    loop = asyncio.get_running_loop()
    before = loop.time()
    await cog.compare.callback(cog, context)
    context.send.assert_awaited_once()
    kwargs = context.send.call_args.kwargs
    assert kwargs["delete_after"] == 1800
    assert "14,20 €" in kwargs["file"].description
    assert kwargs["allowed_mentions"].to_dict() == {"parse": []}
    view = kwargs["view"]
    deadline = view._expiry.when()
    assert before + 1800 <= deadline <= loop.time() + 1800
    interaction = click()
    assert interaction.user.id != context.author.id
    assert not interaction.permissions.send_messages
    assert await view.interaction_check(interaction)
    await view.matrix.callback(interaction)
    assert view.mode == "matrix" and view.page == 0
    interaction.edit_original_response.assert_awaited_once()
    matrix = interaction.edit_original_response.call_args.kwargs["attachments"][0]
    assert "Fortnite · 10 € / 4,20 €" in matrix.description
    assert view._expiry.when() == deadline
    context.send.assert_awaited_once()
    context.channel.history.assert_called_once()
    interaction.channel_id = 45
    assert not await view.interaction_check(interaction)
    assert not cog.active
    view.stop()


@pytest.mark.parametrize("permission", ["view_channel", "read_message_history"])
async def test_navigation_rechecks_permissions_on_every_click(permission):
    view = ReportView(example(), 44)
    interaction = click()
    assert await view.interaction_check(interaction)
    setattr(interaction.permissions, permission, False)
    assert not await view.interaction_check(interaction)
    assert interaction.response.send_message.call_args.kwargs["ephemeral"]
    interaction.edit_original_response.assert_not_awaited()


async def test_expiry_stops_navigation_and_releases_data(cog, context, monkeypatch):
    monkeypatch.setattr("expenses.expenses.LIFETIME", 0)
    context.channel.history.return_value = history(message(2, "10€ Fortnite"))
    await cog.compare.callback(cog, context)
    view = context.send.call_args.kwargs["view"]
    await asyncio.wait_for(view.wait(), timeout=1)
    assert view.is_finished() and not view._cache and view.report is None
    assert not await view.interaction_check(click())


async def test_revisiting_a_page_reuses_png_and_alt_text_with_a_fresh_stream(monkeypatch):
    view = ReportView(example(), 44)
    first = await view.attachment("overview", 0)
    data = first.fp.read()
    first.close()
    first.fp.close()
    await view.matrix.callback(click())
    render = Mock(side_effect=AssertionError("unexpected render"))
    monkeypatch.setattr("expenses.expenses._render_page", render)
    interaction = click(8)
    await view.overview.callback(interaction)
    interaction.response.defer.assert_not_awaited()
    interaction.response.edit_message.assert_awaited_once()
    cached = interaction.response.edit_message.call_args.kwargs["attachments"][0]
    assert cached is not first and cached.fp.read() == data
    assert cached.description == first.description
    assert view.mode == "overview" and view.overview.disabled


async def test_cache_is_bounded_and_specific_to_one_report(monkeypatch):
    monkeypatch.setattr("expenses.expenses._render_page", lambda *_: (b"png", "alt"))
    view = ReportView(example(), 44)
    for page in range(CACHED_PAGES):
        await view.attachment("entries", page)
    await view.attachment("entries", 0)
    await view.attachment("entries", CACHED_PAGES)
    assert len(view._cache) == CACHED_PAGES
    assert ("entries", 0) in view._cache and ("entries", 1) not in view._cache
    assert not ReportView(example(single=True), 44)._cache


async def test_concurrent_clicks_skip_obsolete_uploads_and_respect_page_limits():
    report = example()
    report.entries *= 2  # 28 entries = 4 pages
    view = ReportView(report, 44)
    started, resume = asyncio.Event(), asyncio.Event()

    async def slow_defer():
        started.set()
        await resume.wait()

    first = click()
    first.response.defer.side_effect = slow_defer
    pending = asyncio.create_task(view.entries.callback(first))
    await asyncio.wait_for(started.wait(), timeout=1)
    for uid in range(8, 12):
        other = click(uid)
        await view.forward.callback(other)
        other.response.defer.assert_awaited_once()
        other.edit_original_response.assert_not_awaited()
    resume.set()
    await pending
    first.edit_original_response.assert_awaited_once()
    assert (view.mode, view.page) == ("entries", 3)
    assert view.forward.disabled and not view.back.disabled
    assert list(view._cache) == [("entries", 3)]


async def test_click_during_cached_upload_updates_the_same_message_in_order():
    view = ReportView(example(), 44)
    await view.attachment("entries", 0)
    first, other = click(), click(8)

    async def upload(**kwargs):
        assert kwargs["view"] is view
        await view.forward.callback(other)

    first.response.edit_message.side_effect = upload
    await view.entries.callback(first)
    first.response.edit_message.assert_awaited_once()
    other.response.defer.assert_awaited_once()
    other.edit_original_response.assert_not_awaited()
    first.edit_original_response.assert_awaited_once()
    assert (view.mode, view.page) == ("entries", 1)
    assert view.forward.disabled and not view.back.disabled


async def test_expiry_during_render_discards_late_result(monkeypatch):
    view = ReportView(example(), 44)
    interaction = click()

    async def expire_while_rendering(*args):
        view.stop()
        return b"png", "alt"

    monkeypatch.setattr("expenses.expenses.asyncio.to_thread", expire_while_rendering)
    await view.entries.callback(interaction)
    interaction.edit_original_response.assert_not_awaited()
    assert view.is_finished() and not view._cache


async def test_failed_edit_keeps_visible_page_and_allows_retry():
    view = ReportView(example(), 44)
    failed = click()
    failed.edit_original_response.side_effect = discord.Forbidden(Mock(status=403), "missing")
    with pytest.raises(discord.Forbidden):
        await view.entries.callback(failed)
    assert view.mode == "overview" and view.overview.disabled
    assert not view.entries.disabled
    await view.entries.callback(click())
    assert view.mode == "entries" and view.entries.disabled


async def test_single_member_and_no_manage_messages(cog, context):
    context.channel.permissions_for.return_value.manage_messages = False
    context.channel.history.return_value = history(
        message(2, "10€ Fortnite"), message(1, "4,20€ Rocket League")
    )
    await cog.broke.callback(cog, context, Mock(id=1))
    view = context.send.call_args.kwargs["view"]
    assert context.send.call_args.kwargs["delete_after"] == 1800
    assert await view.interaction_check(click())
    assert view.report.users == {1: 420} and view.matrix not in view.children
    context.message.delete.assert_not_awaited()
    view.stop()


async def test_no_history_for_invalid_input_and_partial_results_never_sent(cog, context):
    await cog.show(context, None, "-1")
    context.channel.history.assert_not_called()

    async def disrupted(**kwargs):
        yield message(1, "10€ Fortnite")
        raise discord.Forbidden(Mock(status=403), "missing permissions")

    context.channel.history.side_effect = disrupted
    await cog.show(context, None, "alltime")
    assert "file" not in context.send.call_args.kwargs
    assert not cog.active
