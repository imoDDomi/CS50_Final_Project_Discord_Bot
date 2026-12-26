# SPDX-License-Identifier: MIT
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
from expenses.expenses import Expenses, collect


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


async def test_compare_updates_one_message_only_for_invoker(cog, context):
    context.channel.history.return_value = history(
        message(2, "10€ Fortnite"), message(1, "4,20€ FORT NITE")
    )
    await cog.compare.callback(cog, context)
    context.send.assert_awaited_once()
    kwargs = context.send.call_args.kwargs
    assert kwargs["delete_after"] == 120
    assert "14,20 €" in kwargs["file"].description
    assert kwargs["allowed_mentions"].to_dict() == {"parse": []}
    view = kwargs["view"]
    interaction = Mock(
        user=Mock(id=7),
        channel_id=44,
        response=AsyncMock(),
        edit_original_response=AsyncMock(),
        permissions=discord.Permissions.all(),
    )
    assert not await view.interaction_check(interaction)
    interaction.user.id = context.author.id
    assert await view.interaction_check(interaction)
    await view.matrix.callback(interaction)
    assert view.mode == "matrix" and view.page == 0
    interaction.edit_original_response.assert_awaited_once()
    matrix = interaction.edit_original_response.call_args.kwargs["attachments"][0]
    assert "Fortnite · 10 € / 4,20 €" in matrix.description
    interaction.channel_id = 45
    assert not await view.interaction_check(interaction)
    assert not cog.active


async def test_single_member_and_no_manage_messages(cog, context):
    context.channel.permissions_for.return_value.manage_messages = False
    context.channel.history.return_value = history(
        message(2, "10€ Fortnite"), message(1, "4,20€ Rocket League")
    )
    await cog.broke.callback(cog, context, Mock(id=1))
    view = context.send.call_args.kwargs["view"]
    assert view.report.users == {1: 420} and view.matrix not in view.children
    context.message.delete.assert_not_awaited()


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
