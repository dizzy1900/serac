"""Online: does serac's client get a record from a configured SeedLink server?

It skips only when no server can be reached with a plain socket. Until 2026-12-31 it skipped on
every error, and so hid that the client could connect to no server at all (gaps 58 and 193).
"""

from __future__ import annotations

import socket

import pytest

from serac.adapters.seismic.seedlink import SeedLinkFeed, SeedLinkFeedError, server_list
from serac.domain.seismic import SeismicTrace, Sncl, TraceSource
from serac.settings import get_settings

pytestmark = pytest.mark.online

# On both servers of the default setting, so that one quiet station does not decide. If all are
# silent for two minutes at a server that answers, this fails and a person has to look.
STREAMS = ("IO.EVN..HHZ", "GE.WLF..HHZ", "IU.ANMO.10.HHZ")


def _answers(server: str) -> bool:
    host, _, port = server.partition(":")
    try:
        with socket.create_connection((host, int(port or 18000)), timeout=10):
            return True
    except OSError:
        return False


def test_a_seedlink_server_streams_one_record() -> None:
    servers = server_list(get_settings().serac_seedlink_server)
    server = next((name for name in servers if _answers(name)), None)
    if server is None:
        pytest.skip(f"none of {servers} can be reached")
    feed = SeedLinkFeed(server, max_reconnects=0)
    feed.subscribe([Sncl.from_key(key) for key in STREAMS])
    got: list[SeismicTrace] = []
    try:
        delivered = feed.run(got.append, max_chunks=1)
    except SeedLinkFeedError:
        if _answers(server):
            raise
        pytest.skip(f"{server} can no longer be reached")
    assert delivered == 1
    assert got[0].provenance.source == TraceSource.seedlink
    assert got[0].provenance.server == server
