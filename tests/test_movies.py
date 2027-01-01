# SPDX-License-Identifier: MIT

import asyncio
from contextlib import nullcontext
from dataclasses import replace
from datetime import date, time, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import aiohttp
import discord
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from movies import catalog, movies
from movies.catalog import Catalog, CatalogError, Keys, Movie, parse_movie, trailer
from movies.display import credits, film_list

DAY = date(2026, 12, 31)
MOVIE = Movie(42, "Sternenwind", "2026", DAY, (("Abo", ("Filmclub",)),))
VIDEO = {"site": "YouTube", "type": "Trailer", "key": "abcd1234XYZ", "iso_639_1": "de"}


def films(count):
    return tuple(
        replace(
            MOVIE,
            id=i,
            title=f"Sternenwind {i:03}",
            runtime=123,
            genres=("Drama", "Abenteuer"),
            fsk="12",
            poster="/film.jpg",
            imdb_id=f"tt{i:07}",
            rating="7.5",
            trailer=("DE", VIDEO["key"]),
        )
        for i in range(1, count + 1)
    )


def assert_one_post(payload):
    assert not payload.get("view") and "Seite" not in payload["content"]
    assert payload["allowed_mentions"].to_dict() == {"parse": []}
    embeds = payload.get("embeds", [])
    assert len(embeds) <= 10
    urls = [e.url for e in embeds if e.url]
    assert len(urls) == len(set(urls))
    texts = []
    for embed in embeds:
        assert len((embed.title or "").encode("utf-16-le")) // 2 <= 256
        assert len(embed.description.encode("utf-16-le")) // 2 <= 4096
        texts.extend((embed.title or "", embed.description, embed.footer.text or ""))
    assert len("".join(texts).encode("utf-16-le")) // 2 <= 6000
    assert len(payload["content"]) <= 2000
    return "\n".join(texts)


def details(mid=42):
    return {
        "id": mid,
        "title": "Sternenwind",
        "original_language": "fr",
        "spoken_languages": [{"iso_639_1": "fr"}],
        "release_date": "2025-11-18",
        "imdb_id": "tt1000001",
        "runtime": 128,
        "poster_path": "/film.jpg",
        "genres": [{"name": "Drama"}, {"name": "Abenteuer"}],
        "videos": {"results": [VIDEO]},
        "release_dates": {
            "results": [
                {"iso_3166_1": "US", "release_dates": [{"type": 4, "release_date": "2025-11-18"}]},
                {
                    "iso_3166_1": "DE",
                    "release_dates": [
                        {"type": 3, "release_date": "2026-03-01", "certification": "12"},
                        {"type": 4, "release_date": "2027-01-08"},
                        {"type": 4, "release_date": "2026-12-31T00:00:00.000Z"},
                    ],
                },
            ]
        },
        "watch/providers": {
            "results": {
                "US": {"flatrate": [{"provider_name": "US only"}]},
                "DE": {
                    "free": [{"provider_name": "Mediathek"}],
                    "ads": [{"provider_name": "WerbeTV"}],
                    "flatrate": [{"provider_name": "Filmclub"}] * 2,
                    "buy": [
                        {"provider_name": "Shop", "price": "12,99 €"},
                        {"provider_name": "Kaufhaus"},
                    ],
                    "rent": [{"provider_name": "Shop"}, {"provider_name": "Verleih"}],
                },
            }
        },
    }


def test_german_catalogue_with_all_access_types_without_price_or_language_filter():
    movie = parse_movie(details())
    assert movie.digital == DAY
    assert movie.platforms == (
        ("Abo", ("Filmclub",)),
        ("Kostenlos", ("Mediathek",)),
        ("Mit Werbung", ("WerbeTV",)),
        ("Leihe", ("Verleih",)),
        ("Kauf", ("Kaufhaus",)),
        ("Leihe & Kauf", ("Shop",)),
    )
    (card,) = film_list("Test", (replace(movie, rating="7.5"),), attach_files=False)["embeds"]
    assert card.thumbnail.url == "https://image.tmdb.org/t/p/w185/film.jpg"
    for value in (
        "Filmclub",
        "Shop",
        "Verleih",
        "Mediathek",
        "Kaufhaus",
        "WerbeTV",
        "IMDb 7,5/10",
        "Drama · Abenteuer",
        "FSK 12",
        "2 Std. 08 Min.",
        "Trailer DE",
        "31.12.2026",
    ):
        assert card.description.count(value) == 1
    assert not any(term in card.description for term in ("US only", "12,99", "€", "Tonspur"))
    assert "JustWatch" in card.footer.text and "OMDb" in card.footer.text
    assert "not endorsed or certified by TMDB" in credits().description


def test_trailers_prefer_german_and_official_and_reject_untrusted_links():
    videos = [
        dict(VIDEO, official=True, iso_639_1="en"),
        VIDEO,
        dict(VIDEO, key="defg4567ABC", official=True),
    ]
    assert trailer({"results": videos}) == ("DE", "defg4567ABC")
    assert trailer({"results": videos[:2]}) == ("DE", VIDEO["key"])
    assert (
        trailer({"results": [dict(VIDEO, type="Teaser"), dict(VIDEO, key="xxx](https://bad)")]})
        is None
    )
    data = dict(details(), imdb_id="tt0000000/a", poster_path="https://invalid/", title="@everyone")
    (card,) = film_list("Test", (parse_movie(data),), attach_files=False)["embeds"]
    assert not card.thumbnail.url and "imdb.com" not in card.description
    assert "@everyone" not in card.title


def test_provider_lists_fit_discord_limits_and_keep_all_entries():
    services = tuple(f"anbieter-{index:04}-" + "X" * 90 for index in range(90))
    movie = replace(MOVIE, platforms=(("Abo", services),), title="X" * 400)
    payload = film_list("Test", (movie,), attach_files=True)
    assert movie.title in assert_one_post(payload)
    text = payload["file"].fp.read().decode("utf-8")
    assert all(name in text for name in services)


async def test_real_http_filters_and_paging_caches_ratings_and_isolates_credentials(monkeypatch):
    calls = []

    async def serve(request):
        calls.append(request.path)
        if request.path == "/omdb":
            assert "Authorization" not in request.headers
            assert dict(request.query) == {"i": "tt1000001", "apikey": "rating-only"}
            return web.json_response({"Response": "True", "imdbRating": "8.3"})
        assert request.headers["Authorization"] == "Bearer movie-only"
        assert "apikey" not in request.query and "api_key" not in request.query
        if request.path == "/discover/movie":
            assert request.query["region"] == request.query["watch_region"] == "DE"
            assert request.query["with_release_type"] == "4"
            assert request.query["release_date.gte"] == "2026-12-25"
            assert request.query["release_date.lte"] == DAY.isoformat()
            assert set(request.query["with_watch_monetization_types"].split("|")) == set(
                catalog.OFFERS
            )
            assert request.query["include_adult"] == "false"
            ids = [42, 43, 44] if request.query["page"] == "1" else [43, 45, 46, 47]
            return web.json_response({"total_pages": 2, "results": [{"id": i} for i in ids]})
        if request.path == "/movie/42/videos":
            assert request.query["language"] == "en-US"
            return web.json_response({"results": [dict(VIDEO, iso_639_1="en")]})
        assert request.query["language"] == "de-DE"
        assert "watch/providers" in request.query["append_to_response"]
        mid = int(request.path.split("/")[-1])
        data = details(mid)
        de = data["release_dates"]["results"][1]["release_dates"]
        if mid == 42:
            data["videos"] = {"results": []}
        if mid == 43:
            del data["watch/providers"]["results"]["DE"]
        if mid == 44:
            de.append({"type": 4, "release_date": "2024-06-11"})
        if mid == 45:
            de.pop()  # Future digital release, despite an earlier cinema release.
        if mid == 46:
            data["adult"] = True
        if mid == 47:
            del de[1:]  # Only US digital release.
        return web.json_response(data)

    app = web.Application()
    app.router.add_get("/{path:.*}", serve)
    async with TestServer(app) as server, aiohttp.ClientSession() as session:
        monkeypatch.setattr(catalog, "TMDB", str(server.make_url("/")).rstrip("/"))
        monkeypatch.setattr(catalog, "OMDB", str(server.make_url("/omdb")))
        api = Catalog(session, Keys("movie-only", "ignored", "rating-only"))
        first = DAY - timedelta(days=6)
        result, again = await asyncio.gather(api.releases(first, DAY), api.releases(first, DAY))
        assert again == result == await api.releases(DAY, DAY)
        (movie,) = result
        assert movie.id == 42 and movie.rating == "8.3" and movie.trailer == ("EN", VIDEO["key"])
        assert calls.count("/discover/movie") == 2 and calls.count("/movie/43") == 1
        await api.releases(first, DAY, force=True)
        assert calls.count("/omdb") == 1 and calls.count("/discover/movie") == 4
        assert not await api.releases(first, DAY, exclude=frozenset({42}))
        assert not await api.releases(first, DAY, force=True, exclude=frozenset({42}))
        assert calls.count("/movie/42") == 2  # Skip the already announced film.
        assert await api.releases(first, DAY) == result  # Manual week still includes it.
        assert calls.count("/movie/42") == 3


async def test_search_shows_unknown_availability_and_handles_omdb_outage():
    data = details()
    del data["watch/providers"]["results"]["DE"]
    api = Catalog(Mock(), Keys("", "key", "secret"))
    api._get = AsyncMock(
        side_effect=[
            {"results": [{"id": 42}, {"id": 43, "adult": True}]},
            data,
            CatalogError("Limit"),
        ]
    )
    result = await api.search("Sternenwind")
    (movie,) = result
    assert movie.title == "Sternenwind" and not movie.rating and not movie.platforms
    assert "kein Anbieter" in film_list("Test", result, attach_files=False)["embeds"][0].description
    assert api.omdb_failed
    assert await api._rating("tt1234567") == ""
    assert api._get.await_count == 3


async def test_credentials_and_query_never_exposed_in_failure(caplog):
    session = Mock()
    session.get.side_effect = aiohttp.ClientError("url?api_key=key-value&query=my-search")
    api = Catalog(session, Keys("", "key-value", ""))
    with pytest.raises(CatalogError) as caught:
        await api.search("my-search")
    assert session.get.call_args.kwargs["allow_redirects"] is False
    assert "key-value" not in repr(api.keys) + str(caught.value) + caplog.text
    assert "my-search" not in str(caught.value) + caplog.text


async def test_partial_details_retry_only_missing_providers_and_no_omdb_key_needed():
    data = details()
    providers = data.pop("watch/providers")
    api = Catalog(Mock(), Keys("movie-only", "", ""))
    api._get = AsyncMock(side_effect=[{"results": [{"id": 42}]}, data, providers])
    (movie,) = await api.search("Sternenwind")
    assert movie.platforms and not movie.rating
    api._get.assert_awaited_with("/movie/42/watch/providers")
    assert api._get.await_count == 3


@pytest.mark.parametrize("count", [1, 4, 7, 10, 11, 20])
def test_one_post_keeps_all_titles_links_and_offers_without_buttons(count):
    movies = films(count)
    payload = film_list("Digitalstarts", movies, attach_files=False)
    text = assert_one_post(payload)
    assert "file" not in payload
    assert "JustWatch" in text
    assert text.count("Filmclub") == text.count("IMDb 7,5/10") == text.count("Trailer DE") == count
    assert text.count("Drama") == text.count("FSK 12") == text.count("31.12.2026") == count
    for m in movies:
        assert text.count(m.title) == 1
        assert f"/movie/{m.id}/watch?locale=DE" in text and m.imdb_id in text
    if count <= 10:
        assert len(payload["embeds"]) == count
        assert all(e.thumbnail.url for e in payload["embeds"])


def test_long_week_keeps_a_chat_overview_and_one_complete_attachment():
    movies = films(100)
    payload = film_list("Wochenliste", movies, attach_files=True)
    text = assert_one_post(payload)
    assert "100 Filme" in payload["content"]
    assert payload["file"].filename == "Filmliste.txt"
    full = payload["file"].fp.read().decode("utf-8")
    assert "JustWatch" in full and "OMDb" in full and "TMDB" in full
    for movie in movies:
        assert text.count(movie.title) == full.count(movie.title) == 1
        assert movie.imdb_id in full and f"/movie/{movie.id}/watch?locale=DE" in full
    for token in ("Filmclub", "IMDb 7,5/10", "123 Min.", "Drama", "Trailer DE", VIDEO["key"]):
        assert full.count(token) == len(movies)


def test_long_list_without_file_permission_still_shows_all_titles():
    movies = films(100)
    payload = film_list("Test", movies, attach_files=False)
    assert "file" not in payload and "Dateien anhängen" in payload["content"]
    text = assert_one_post(payload)
    assert all(m.title in text for m in movies)


def test_compact_list_prioritizes_clickable_trailers_when_full_links_do_not_fit():
    movies = films(30)
    payload = film_list("Test", movies, attach_files=True)
    text = assert_one_post(payload)
    assert text.count("▶ Trailer DE") == len(movies)
    assert text.count("Filmclub") == text.count("IMDb 7,5/10") == len(movies)
    assert all(m.title in text for m in movies)
    assert "file" in payload


def test_even_an_oversized_title_index_is_delivered_as_one_file():
    movies = films(450)
    payload = film_list("Test", movies, attach_files=True)
    assert_one_post(payload)
    assert "JustWatch" in payload["content"]
    text = payload["file"].fp.read().decode("utf-8")
    assert text.count("Sternenwind") == len(movies) and movies[-1].title in text


def test_unusual_titles_and_duplicate_urls_switch_to_grouped_text():
    first = replace(MOVIE, title="🎬" * 150)
    second = replace(MOVIE, title="Ein anderer Titel")
    text = assert_one_post(film_list("Test", (first, second), attach_files=False))
    assert first.title in text and second.title in text


@pytest.fixture
def bot_setup(monkeypatch):
    fields = {"started": None, "history": {}, "message_id": None, "channel_id": None}
    state = fields.copy()
    config = Mock()
    config.all = AsyncMock(side_effect=state.copy)
    config.channel_id = AsyncMock(side_effect=lambda: state["channel_id"])
    config.set = AsyncMock(side_effect=state.update)
    config.clear = AsyncMock(side_effect=lambda: state.update(fields))
    config.history.set = AsyncMock(side_effect=lambda h: state.update(history=h))
    monkeypatch.setattr(
        movies.Config, "get_conf", Mock(return_value=Mock(guild=Mock(return_value=config)))
    )
    monkeypatch.setattr(movies, "today", lambda: DAY)
    bot = Mock(
        cog_disabled_in_guild=AsyncMock(return_value=False),
        get_shared_api_tokens=AsyncMock(return_value={}),
    )
    guild = Mock(id=125)
    channel = Mock(spec=discord.TextChannel, id=15, guild=guild, mention="#bot")
    channel.permissions_for.return_value = discord.Permissions.all()
    channel.send = AsyncMock(return_value=Mock(id=876))
    guild.get_channel.side_effect = lambda cid: channel if cid == channel.id else None
    ctx = Mock(guild=guild, channel=channel, send=AsyncMock(), typing=nullcontext)
    cog = movies.Movies(bot)
    api = Mock(releases=AsyncMock(return_value=(MOVIE,)), warning="")
    api.availability.warning = ""
    return SimpleNamespace(cog=cog, ctx=ctx, channel=channel, api=api, state=state)


async def activate(setup):
    setup.cog._api = AsyncMock(return_value=setup.api)
    await setup.cog.movies_setchannel.callback(setup.cog, setup.ctx, setup.channel)


async def test_setchannel_and_manual_check_only_report_the_schedule(bot_setup):
    s = bot_setup
    await activate(s)
    assert "15:00 Uhr Berliner Zeit" in s.ctx.send.await_args.args[0]
    await s.cog.movies_check.callback(s.cog, s.ctx)
    assert "15:00 Uhr Berliner Zeit" in s.ctx.send.await_args.args[0]
    s.api.releases.assert_not_awaited()
    s.channel.send.assert_not_awaited()
    assert not s.state["history"]


async def test_single_daily_fetch_and_post_even_on_concurrent_runs_or_reload(bot_setup):
    s = bot_setup
    await activate(s)
    await asyncio.gather(s.cog._daily(s.ctx.guild), s.cog._daily(s.ctx.guild))
    s.api.releases.assert_awaited_once_with(DAY, DAY, force=True, exclude=frozenset())
    assert s.state["history"] == {DAY.isoformat(): [42]}
    assert s.state["message_id"] == 876
    s.channel.send.assert_awaited_once()
    assert_one_post(s.channel.send.await_args.kwargs)
    s.api.releases.return_value = (replace(MOVIE, platforms=(("Abo", ("Filmclub", "Filmplus")),)),)
    await activate(s)
    await s.cog.movies_check.callback(s.cog, s.ctx)
    await s.cog._daily(s.ctx.guild)
    s.api.releases.assert_awaited_once()
    s.channel.send.assert_awaited_once()
    s.channel.get_partial_message.assert_not_called()
    s.channel.send.return_value.edit.assert_not_called()


async def test_late_listings_are_sent_once_without_initial_backlog_or_empty_posts(
    bot_setup, monkeypatch
):
    s = bot_setup
    s.api.releases.return_value = ()
    await activate(s)
    await s.cog._daily(s.ctx.guild)
    s.api.releases.return_value = (MOVIE,)
    await s.cog._daily(s.ctx.guild)
    s.api.releases.assert_awaited_once()
    s.channel.send.assert_not_awaited()
    monkeypatch.setattr(movies, "today", lambda: DAY + timedelta(days=1))
    await s.cog._daily(s.ctx.guild)
    s.channel.send.assert_awaited_once()
    monkeypatch.setattr(movies, "today", lambda: DAY + timedelta(days=2))
    s.api.releases.return_value = (replace(MOVIE, id=77, digital=movies.today()),)
    await s.cog._daily(s.ctx.guild)
    assert s.api.releases.await_args.kwargs["exclude"] == {MOVIE.id}
    assert s.channel.send.await_count == 2 and len(s.channel.send.await_args.kwargs["embeds"]) == 1
    monkeypatch.setattr(movies, "today", lambda: DAY + timedelta(days=10))
    s.api.releases.return_value = ()
    await s.cog._daily(s.ctx.guild)
    assert s.state["history"] == {movies.today().isoformat(): []}
    s.api.releases.assert_awaited_with(
        DAY + timedelta(days=4), DAY + timedelta(days=10), force=True, exclude=frozenset()
    )


async def test_missing_keys_disabled_channel_and_inflight_cancellation(bot_setup):
    s = bot_setup
    await s.cog.movies_setchannel.callback(s.cog, s.ctx, s.channel)
    assert "TMDB fehlt" in s.ctx.send.await_args.args[0]
    assert not s.state["channel_id"]
    s.channel.permissions_for.return_value = discord.Permissions.none()
    await activate(s)
    s.api.releases.assert_not_awaited()
    s.channel.permissions_for.return_value = discord.Permissions.all()

    async def disable_during_fetch(*args, **kwargs):
        await s.cog.movies_setchannel.callback(s.cog, s.ctx, "off")
        return (MOVIE,)

    s.api.releases.side_effect = disable_during_fetch
    await activate(s)
    await s.cog._daily(s.ctx.guild)
    assert not s.state["channel_id"]
    s.channel.send.assert_not_awaited()


async def test_manual_search_and_preview_stay_in_invoking_channel(bot_setup):
    s = bot_setup
    s.cog._api = AsyncMock(return_value=s.api)
    s.api.search = AsyncMock(return_value=(MOVIE,))
    await s.cog.movies_search.callback(s.cog, s.ctx, title="Sternenwind")
    assert s.ctx.send.await_args.kwargs["embeds"][0].title.startswith("Sternenwind")
    s.api.releases.return_value = films(12)
    await s.cog.movies_test.callback(s.cog, s.ctx)
    assert "Vorschau" in s.ctx.send.await_args.kwargs["content"]
    assert "Sternenwind 012" in assert_one_post(s.ctx.send.await_args.kwargs)
    s.channel.send.assert_not_awaited()
    assert s.state["message_id"] is None


async def test_daily_and_week_deliver_all_movies_in_one_message_each(bot_setup):
    s = bot_setup
    s.api.releases.return_value = films(80)
    await activate(s)
    await s.cog._daily(s.ctx.guild)
    s.channel.send.assert_awaited_once()
    daily = s.channel.send.await_args.kwargs
    assert "Sternenwind 080" in assert_one_post(daily)
    assert s.state["history"][DAY.isoformat()] == list(range(1, 81))
    s.ctx.send.reset_mock()
    await s.cog.movies_week.callback(s.cog, s.ctx)
    s.ctx.send.assert_awaited_once()
    week = s.ctx.send.await_args.kwargs
    assert "Sternenwind 080" in assert_one_post(week)
    assert week["file"] is not daily["file"]
    s.channel.send.assert_awaited_once()


async def test_missing_attachment_permission_never_marks_unshown_movies_as_announced(bot_setup):
    s = bot_setup
    perms = discord.Permissions.all()
    perms.attach_files = False
    s.channel.permissions_for.return_value = perms
    s.api.releases.return_value = films(450)
    await activate(s)
    assert "Dateien anhängen" in await s.cog._check(s.ctx.guild)
    s.channel.send.assert_not_awaited()
    assert s.state["history"][DAY.isoformat()] == []
    await s.cog.movies_week.callback(s.cog, s.ctx)
    assert "Dateien anhängen" in s.ctx.send.await_args.args[0]


async def test_berlin_scheduler_skips_inactive_servers_and_waits_until_tomorrow_on_failure(
    bot_setup, monkeypatch
):
    s = bot_setup
    await activate(s)
    assert s.cog.poll.time == [time(15, tzinfo=movies.BERLIN)]
    assert s.cog.poll.time[0].tzinfo.key == "Europe/Berlin"
    s.cog.config.all_guilds = AsyncMock(
        return_value={
            125: {"channel_id": 15},
            126: {"channel_id": 16},
            127: {"channel_id": None},
        }
    )
    s.cog.bot.get_guild.side_effect = lambda gid: s.ctx.guild if gid == 125 else Mock(id=gid)
    s.cog.bot.cog_disabled_in_guild.side_effect = lambda cog, guild: guild.id == 126
    s.api.releases.side_effect = [CatalogError("API-Limit erreicht."), (MOVIE,)]
    await s.cog.poll()
    assert "API-Limit erreicht" in s.cog._status[125]
    await s.cog.poll()
    s.api.releases.assert_awaited_once()
    s.channel.send.assert_not_awaited()
    monkeypatch.setattr(movies, "today", lambda: DAY + timedelta(days=1))
    await s.cog.poll()
    assert set(s.cog._status) == {125} and "gesendet" in s.cog._status[125]
    assert s.api.releases.await_count == 2
    s.channel.send.assert_awaited_once()


async def test_existing_post_from_hourly_version_is_never_replaced(bot_setup):
    s = bot_setup
    await activate(s)
    s.state.update(history={DAY.isoformat(): [42]}, message_id=876)
    await s.cog._daily(s.ctx.guild)
    s.api.releases.assert_not_awaited()
    s.channel.send.assert_not_awaited()
    s.channel.get_partial_message.assert_not_called()


async def test_daily_preview_refreshes_without_claiming_a_post_or_losing_history(bot_setup):
    s = bot_setup
    await activate(s)
    first = DAY - timedelta(days=2)
    s.state.update(started=first.isoformat(), history={first.isoformat(): [22]})
    s.cog._status[s.ctx.guild.id] = "Vorheriger Lauf"
    await s.cog.movies_preview.callback(s.cog, s.ctx)
    assert "15:00" in s.ctx.send.await_args.kwargs["content"]
    s.api.releases.assert_awaited_once_with(first, DAY, force=True, exclude=frozenset({22}))
    assert s.state["history"] == {first.isoformat(): [22]} and not s.state["message_id"]
    assert s.cog._status[s.ctx.guild.id] == "Vorheriger Lauf"
    s.channel.send.assert_not_awaited()
    await s.cog._daily(s.ctx.guild)
    s.channel.send.assert_awaited_once()
    assert s.api.releases.await_args_list[0] == s.api.releases.await_args_list[1]
    s.api.releases.return_value = ()
    await s.cog.movies_preview.callback(s.cog, s.ctx)
    s.api.releases.assert_awaited_with(first, DAY, force=True, exclude=frozenset({22, 42}))
    assert "keine neuen" in s.ctx.send.await_args.args[0]
    assert s.state["history"][DAY.isoformat()] == [42]
    s.channel.send.assert_awaited_once()


async def test_status_shows_movie_of_the_night_without_sending_a_request_or_leaking_tokens(
    bot_setup,
):
    s = bot_setup
    tokens = {"tmdb": {"token": "private-tmdb"}, "movieofthenight": {"api_key": "private-audio"}}
    s.cog.bot.get_shared_api_tokens.side_effect = lambda name: tokens.get(name, {})
    s.cog.session = Mock()
    await s.cog._api()
    await s.cog.movies_status.callback(s.cog, s.ctx)
    text = s.ctx.send.await_args.args[0]
    assert "Movie of the Night** · eingerichtet" in text
    assert "private" not in text
    del tokens["movieofthenight"]
    await s.cog.movies_status.callback(s.cog, s.ctx)
    assert "nur Deutschland" in s.ctx.send.await_args.args[0]
    s.cog.session.get.assert_not_called()


async def test_preview_requires_enabled_schedule_and_partial_results_are_visible(bot_setup):
    s = bot_setup
    s.cog._api = AsyncMock(return_value=s.api)
    await s.cog.movies_preview.callback(s.cog, s.ctx)
    assert "Kein Tagespost" in s.ctx.send.await_args.args[0]
    s.api.releases.assert_not_awaited()
    await activate(s)
    s.api.warning = "Ausland unvollständig"
    s.api.releases.return_value = ()
    await s.cog.movies_preview.callback(s.cog, s.ctx)
    reason = s.ctx.send.await_args.args[0]
    assert "Bisher" in reason and s.api.warning in reason
    assert "Aktuell keine" not in reason
    s.api.releases.return_value = (MOVIE,)
    await s.cog.movies_preview.callback(s.cog, s.ctx)
    assert s.api.warning in s.ctx.send.await_args.kwargs["content"]
    await s.cog._check(s.ctx.guild)
    s.channel.send.assert_awaited_once()
    assert s.api.warning in s.cog._status[s.ctx.guild.id]


def test_search_and_long_lists_display_audio_country_on_matching_offers_only():
    audio = (("US", ("Testdienst", "Kino (über Filmclub)")), ("AT", ("Mediathek",)))
    international = replace(MOVIE, region="US", platforms=(), audio=audio)
    payload = film_list("Test", (international,), attach_files=True)
    text = assert_one_post(payload)
    assert "Ausland" in payload["content"]
    assert "Digitalstart · USA · 31.12.2026" in text
    assert "🇺🇸 **USA**  Testdienst · Kino (über Filmclub)" in text
    assert "🇦🇹 **Österreich**  Mediathek" in text
    assert "Kein Anbieter bei TMDB" in text and "locale=US" in text
    assert "Deutsche Tonspur bestätigt" in text and "Movie of the Night" in text
    combined = tuple(replace(movie, audio=audio) for movie in films(45))
    payload = film_list("Test", combined, attach_files=True)
    assert "🇺🇸" in assert_one_post(payload)
    full = payload["file"].fp.read().decode("utf-8")
    assert full.count("Deutsche Tonspur bestätigt") == 45
    assert full.count("USA  Testdienst") == 45 and full.count("Österreich  Mediathek") == 45
    assert "Movie of the Night" in full and "Movie of the Night" in credits().description
    shared = replace(international, audio=(("US", ("Filmclub",)), ("CA", ("Filmclub",))))
    text = assert_one_post(film_list("Test", (shared,), attach_files=False))
    assert "🇺🇸 **USA** · 🇨🇦 **Kanada**" in text
    assert text.count("Filmclub") == 1
