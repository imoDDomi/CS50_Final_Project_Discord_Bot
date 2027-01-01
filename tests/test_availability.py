# SPDX-License-Identifier: MIT

import asyncio
import socket
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from movies import availability, catalog
from movies.availability import Availability, german_audio
from movies.catalog import Catalog, Keys

DAY = date(2027, 1, 1)


def offer(name="Kino", language="deu", **extra):
    return {
        "service": {"name": name},
        "type": "subscription",
        "audios": [{"language": language}],
        **extra,
    }


def show(mid, **regions):
    return {"showType": "movie", "tmdbId": f"movie/{mid}", "streamingOptions": regions}


def film(mid, **regions):
    return {
        "id": mid,
        "title": f"Film {mid}",
        "videos": {
            "results": [
                {"type": "Trailer", "site": "YouTube", "iso_639_1": "de", "key": "abcdefghijk"}
            ]
        },
        "release_dates": {
            "results": [
                {"iso_3166_1": code, "release_dates": [{"type": 4, "release_date": day}]}
                for code, day in regions.items()
            ]
        },
        "watch/providers": {"results": {}},
    }


def test_audio_must_be_live_and_specific_to_the_service_and_country():
    options = {
        "us": [
            offer("English", "eng", subtitles=[{"locale": {"language": "deu"}}]),
            offer("Future", availableSince=1235),
            offer("Expired", expiresOn=1234),
            offer("No audio", audios=[]),
            offer("Unknown", audios=None),
            offer("Filmclub", "de-DE", type="addon", addon={"name": "Kino+"}),
            offer("Shop", "ger", type="rent", expiresOn=1250),
            offer("Shop", type="buy"),
            offer("Unclear", type="addon"),
        ],
        "ca": [offer("Stream", "DE")],
        "at": [offer("Abo", "deu")],
        "de": [offer("German provider")],
        "fr": [offer("Not monitored")],
    }
    groups, expiry = german_audio(options, now=1234)
    assert groups == (
        ("AT", ("Abo",)),
        ("US", ("Kino+ (über Filmclub)", "Shop")),
        ("CA", ("Stream",)),
    )
    assert expiry == 1235


async def test_live_http_regional_discovery_audio_and_domestic_fallback(monkeypatch):
    calls = []
    us = DAY.isoformat()
    details = {
        1: film(1, DE=us),
        2: film(2, US=us),
        3: film(3, US=us),
        4: film(4, US=us),
        5: film(5, US=us, AT=us),
        6: film(6, US="2027-01-02"),
        7: film(7, US="2026-04-04"),
        8: film(8, DE=us, US=us),
        9: film(9, US=us),
    }
    for mid in (1, 8):
        details[mid]["watch/providers"]["results"]["DE"] = {"buy": [{"provider_name": "Shop DE"}]}
    details[7]["release_dates"]["results"][0]["release_dates"].append(
        {"type": 4, "release_date": us}
    )
    options = {
        1: {},
        2: {"us": [offer("US Filmclub")]},
        3: {"us": [offer("Subs", "eng", subtitles=[{"language": "deu"}])]},
        4: {"ca": [offer()]},
        5: {"us": [offer("USA")], "at": [offer("Österreich")]},
        8: {"us": [offer()]},
    }

    async def serve(request):
        path = request.path
        if path.startswith("/shows/"):
            assert request.headers["X-API-Key"] == "audio-only"
            assert (
                "X-RapidAPI-Key" not in request.headers and "Authorization" not in request.headers
            )
            assert not request.query
            calls.append(path)
            mid = int(path.split("/")[-1])
            return web.json_response(show(mid, **options[mid]))
        assert request.headers["Authorization"] == "Bearer tmdb-only"
        assert "X-API-Key" not in request.headers
        if path == "/discover/movie":
            region = request.query["region"]
            calls.append(region)
            assert request.query["with_release_type"] == "4"
            if region == "DE":
                assert request.query["watch_region"] == region
                ids = [1, 8]
            else:
                assert "watch_region" not in request.query
                ids = {"US": list(range(2, 10)), "AT": [5]}.get(region, [])
            return web.json_response({"total_pages": 1, "results": [{"id": i} for i in ids]})
        calls.append(path)
        return web.json_response(details[int(path.split("/")[-1])])

    app = web.Application()
    app.router.add_get("/{path:.*}", serve)
    async with TestServer(app) as server, aiohttp.ClientSession() as session:
        base = str(server.make_url("/")).rstrip("/")
        monkeypatch.setattr(catalog, "TMDB", base)
        monkeypatch.setattr(availability, "DIRECT", base)
        api = Catalog(session, Keys("tmdb-only", "", "", "audio-only", "unused"))
        results = await api.releases(DAY, DAY, exclude={9})
        assert [(m.id, m.region) for m in results] == [(1, "DE"), (2, "US"), (5, "AT"), (8, "DE")]
        assert results[1].platforms == () and results[1].audio == (("US", ("US Filmclub",)),)
        assert len(results[2].audio) == 2
        assert not results[0].audio and results[0].platforms == (("Kauf", ("Shop DE",)),)
        assert set(calls[:7]) == {"DE", "AT", "CH", "US", "GB", "CA", "AU"}
        assert "/movie/9" not in calls
        assert "/shows/movie/6" not in calls and "/shows/movie/7" not in calls
        assert calls.count("/movie/5") == calls.count("/shows/movie/5") == 1


@pytest.mark.parametrize("rapid", [True, False])
async def test_credentials_cache_and_quota(monkeypatch, rapid):
    received = []

    async def serve(request):
        received.append(request.path)
        key = "X-RapidAPI-Key" if rapid else "X-API-Key"
        assert request.headers[key] == "audio-only"
        assert ("X-API-Key" in request.headers) is not rapid
        assert "Authorization" not in request.headers
        assert not request.query
        mid = int(request.path.split("/")[-1])
        return web.json_response(
            show(mid, gb=[offer()]),
            headers={
                "X-Quota-Granted": "2",
                "X-Quota-Used": str(len(received)),
                "X-Quota-Reset": "2099-01-01T00:00:00Z",
            },
        )

    app = web.Application()
    app.router.add_get("/shows/movie/{mid}", serve)
    async with TestServer(app) as server, aiohttp.ClientSession() as session:
        monkeypatch.setattr(
            availability, "RAPID" if rapid else "DIRECT", str(server.make_url("/")).rstrip("/")
        )
        audio = (
            Availability(session, "", "audio-only")
            if rapid
            else Availability(session, "audio-only", "")
        )
        first, again = await asyncio.gather(audio.lookup(25), audio.lookup(25))
        assert first == again == (("GB", ("Kino",)),)
        assert "1 Abruf" in audio.status
        assert await audio.lookup(26) == first
        assert "Kontingent" in audio.status
        assert not await audio.lookup(27)
        assert await audio.lookup(25) == first
        assert received == ["/shows/movie/25", "/shows/movie/26"]


def fake_session(status, payload=None):
    session = Mock()
    response = Mock(status=status, headers={}, json=AsyncMock(return_value=payload))
    session.get.return_value = AsyncMock(__aenter__=AsyncMock(return_value=response))
    return session


@pytest.mark.parametrize("status", [401, 403, 429])
async def test_failed_or_misidentified_audio_never_breaks_german_release_or_leaks_key(
    status, caplog
):
    session = fake_session(status, show(999, us=[offer()]))
    api = Catalog(session, Keys("tmdb", "", "", "private-value"))
    data = film(2, DE=DAY.isoformat())
    data["watch/providers"]["results"]["DE"] = {"buy": [{"provider_name": "Shop"}]}
    api._get = AsyncMock(return_value=data)
    movie = await api._details(2, (DAY, DAY))
    assert movie.region == "DE" and movie.platforms and not movie.audio
    assert not await api.availability.lookup(3)
    assert api.warning and "private-value" not in api.warning + repr(api.keys) + caplog.text
    session.get.assert_called_once()
    assert not session.get.call_args.kwargs["allow_redirects"]


async def test_real_disconnect_retries_once_on_fresh_verified_client(monkeypatch, caplog):
    calls = []

    async def serve(request):
        calls.append(request.path)
        assert request.headers["X-API-Key"] == "private-key"
        assert not request.query
        if len(calls) == 1:
            request.transport.close()
            return web.Response()
        return web.json_response(show(22, us=[offer()]))

    app = web.Application()
    app.router.add_get("/shows/movie/{mid}", serve)
    async with TestServer(app) as server, aiohttp.ClientSession() as session:
        monkeypatch.setattr(availability, "DIRECT", str(server.make_url("/")).rstrip("/"))
        audio = Availability(session, "private-key", "")
        with caplog.at_level("INFO", logger="red.movies"):
            assert await audio.lookup(22) == (("US", ("Kino",)),)
        assert not audio.warning and not audio.blocked
        assert await audio.lookup(22) == (("US", ("Kino",)),)
        assert calls == ["/shows/movie/22", "/shows/movie/22"]
        assert "Zweiter Versuch" in caplog.text and "private-key" not in caplog.text


@pytest.mark.parametrize("status, attempts", [(302, 1), (503, 2)])
async def test_one_failed_request_does_not_block_or_cache_other_releases(status, attempts):
    session = fake_session(status)
    audio = Availability(session, "audio-only", "")
    assert not await audio.lookup(11, unlisted_release=True)
    assert session.get.call_count == attempts
    assert not session.get.call_args.kwargs["allow_redirects"]
    assert f"HTTP {status}" in audio.warning and not audio.blocked
    assert not audio._misses and not audio._cache
    session.get = fake_session(200, show(12, us=[offer()])).get
    assert await audio.lookup(12) == (("US", ("Kino",)),)
    session.get = fake_session(200, show(11, ca=[offer()])).get
    async with audio.release_cache():
        assert await audio.lookup(11) == (("CA", ("Kino",)),)
    assert not audio.warning


async def test_network_failure_does_not_cache_empty_day_or_expose_raw_details(monkeypatch, caplog):
    monkeypatch.setattr(availability.asyncio, "sleep", AsyncMock())
    api = Catalog(Mock(), Keys("tmdb", "", "", "secret-value"))
    api._discover = AsyncMock(return_value=[2])
    api._get = AsyncMock(return_value=film(2, US=DAY.isoformat()))
    failure = TimeoutError("https://example.test/a?token=secret-value")
    fetch = AsyncMock(side_effect=[failure, failure, {"us": [offer()]}])
    api.availability._fetch = fetch
    with caplog.at_level("INFO", logger="red.movies"):
        assert not await api.releases(DAY, DAY)
        assert "Zeitüberschreitung" in api.warning
        assert "secret-value" not in api.warning + caplog.text
        assert "https://" not in caplog.text
        assert fetch.await_args.kwargs["session"].closed
        (film_again,) = await api.releases(DAY, DAY)
    assert film_again.id == 2 and not api.warning
    assert fetch.await_count == 3


async def test_repeated_outage_backs_off_briefly_and_preserves_tls_checks(monkeypatch):
    clock = 1800000000
    monkeypatch.setattr(availability, "time", lambda: clock)
    monkeypatch.setattr(availability.asyncio, "sleep", AsyncMock())
    audio = Availability(Mock(), "audio-only", "")
    dns = aiohttp.ClientConnectorError(SimpleNamespace(), socket.gaierror())
    audio._fetch = AsyncMock(side_effect=dns)
    for mid in (11, 12, 13, 14):
        assert not await audio.lookup(mid)
    assert "DNS" in audio.blocked and "45 s" in audio.blocked
    assert audio._fetch.await_count == 6
    clock += 50
    assert not audio.blocked
    cert = aiohttp.ClientConnectorCertificateError(SimpleNamespace(), ValueError())
    audio._fetch = AsyncMock(side_effect=cert)
    assert not await audio.lookup(11)
    assert "TLS-Zertifikat" in audio.blocked
    audio._fetch.assert_awaited_once_with(11)


async def test_unlisted_release_cache_survives_reload_and_new_provider_bypasses_it(monkeypatch):
    clock = 1800000000
    monkeypatch.setattr(availability, "time", lambda: clock)
    values = {}
    storage = AsyncMock(side_effect=values.copy)

    def save(misses):
        values.clear()
        values.update(misses)

    storage.set = AsyncMock(side_effect=save)
    data = film(3, CH=DAY.isoformat())

    def create(session):
        api = Catalog(session, Keys("tmdb", "", "", "secret"), audio_misses=storage)
        api._discover = AsyncMock(return_value=[3])
        api._get = AsyncMock(return_value=data)
        return api

    api = create(fake_session(200, show(3, ch=[offer("Cinema", "eng")])))
    tomorrow = DAY + timedelta(days=1)
    assert not await api.releases(DAY, DAY)
    assert not values
    clock += 86400
    assert not await api.releases(DAY, tomorrow)
    assert values == {"3": clock + availability.MISS_TTL}
    session = fake_session(200, show(3, ch=[offer("Cinema")]))
    reloaded = create(session)
    assert not await reloaded.releases(DAY, tomorrow)
    session.get.assert_not_called()
    data["watch/providers"]["results"]["CH"] = {"rent": [{"provider_name": "Cinema"}]}
    (movie,) = await reloaded.releases(DAY, tomorrow, force=True)
    assert movie.region == "CH" and movie.audio == (("CH", ("Cinema",)),)
    session.get.assert_called_once()
    assert not values


async def test_unindexed_movie_does_not_block_next_title_or_persist():
    session = fake_session(404)
    audio = Availability(session, "secret", "")
    assert not await audio.lookup(11, unlisted_release=True)
    assert not audio.warning and not audio._misses
    session.get = fake_session(200, show(12, au=[offer()])).get
    assert await audio.lookup(12) == (("AU", ("Kino",)),)


async def test_bad_match_or_detail_failure_does_not_silence_the_other_films():
    session = fake_session(200, show(999, us=[offer()]))
    audio = Availability(session, "audio-only", "")
    assert not await audio.lookup(11)
    assert audio.warning and not audio.blocked
    session.get = fake_session(200, show(12, us=[offer()])).get
    assert await audio.lookup(12) == (("US", ("Kino",)),)

    api = Catalog(session, Keys("tmdb", "", ""))
    data = film(12, DE=DAY.isoformat())
    data["watch/providers"]["results"]["DE"] = {"buy": [{"provider_name": "Shop DE"}]}
    api._discover = AsyncMock(return_value=[11, 12])
    api._get = AsyncMock(side_effect=[catalog.CatalogError("Unavailable"), data])
    (movie,) = await api.releases(DAY, DAY)
    assert movie.id == 12 and "Einzelne Filme" in api.warning


async def test_cached_day_respects_expiring_and_future_offers(monkeypatch):
    clock = 1800000000
    monkeypatch.setattr(availability, "time", lambda: clock)
    monkeypatch.setattr(catalog, "monotonic", lambda: clock)
    offers = [offer("Old", expiresOn=clock + 70), offer("New", availableSince=clock + 110)]
    session = fake_session(200, show(2, us=offers))
    api = Catalog(session, Keys("tmdb", "", "", "api"))
    api._discover = AsyncMock(return_value=[2])
    api._get = AsyncMock(return_value=film(2, US=DAY.isoformat()))
    (first,) = await api.releases(DAY, DAY)
    assert first.audio == (("US", ("Old",)),)
    clock += 80
    assert not await api.releases(DAY, DAY)
    clock += 31
    (latest,) = await api.releases(DAY, DAY)
    assert latest.audio == (("US", ("New",)),)


async def test_search_uses_film_id_and_never_saves_a_search_in_the_release_cache():
    session = fake_session(200, show(12, us=[offer("Cinema")], ca=[offer("Cinema")]))
    store = AsyncMock()
    api = Catalog(session, Keys("tmdb", "", "", "access"), audio_misses=store)
    api._get = AsyncMock(side_effect=[{"results": [{"id": 12}]}, film(12)])
    (movie,) = await api.search("Mein Suchtext")
    assert movie.audio == (("US", ("Cinema",)), ("CA", ("Cinema",)))
    assert session.get.call_args.args[0] == "https://api.movieofthenight.com/v4/shows/movie/12"
    assert "Mein Suchtext" not in str(session.get.call_args)
    store.assert_not_awaited()
    store.set.assert_not_awaited()
