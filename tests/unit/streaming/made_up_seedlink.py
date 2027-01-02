"""Not a test: a made-up SeedLink server on this computer, for a rehearsal of the trial with the
real command line. It speaks as much of SeedLink 3 as ObsPy asks for, and answers on 127.0.0.1 only.

    python made_up_seedlink.py PORT [--slow N] [--without NET.STA] [--lag SECONDS]

It has the twelve streams of `scripts/chain_trial.sh`. **All signal is synthetic.** The length of
the records is about what the four hours of `reports/live_reception/summary.json` saw, 512 bytes
each, and each is sent LAG seconds after its last sample. With `--slow 2` a record lasts twice as
long, so that half as many come. Three streams carry a slow swing on which the detector stub fires
every five minutes; the others carry noise. It can send again all that it has sent in the last day.
Whoever stops it with SIGSTOP has a server that is silent, and with SIGKILL one that is gone.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import socketserver
import time
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np

HOST = "127.0.0.1"
KEPT_S = 86_400.0
SWINGS = ("KR.ARLS.00.HHZ", "TJ.MANEM.00.HHZ", "II.NIL.10.BHZ")
RATES = {  # of each stream, samples a second and samples in a record
    "NK.KKN..BHZ": (40, 400),
    "IO.EVN..HHZ": (100, 500),
    "IN.SHL..HHZ": (100, 410),
    "II.NIL.10.BHZ": (40, 416),
    "II.AAK.00.BHZ": (20, 404),
    "KR.FRU1..BHZ": (40, 220),
    "KR.ARLS.00.HHZ": (100, 410),
    "KR.BOOM..BHZ": (20, 280),
    "KR.DRK.00.HHZ": (100, 410),
    "TJ.MANEM.00.HHZ": (100, 410),
    "TJ.MURGB.00.HHZ": (100, 410),
    "QZ.SHLS.00.HHZ": (100, 410),
}


CAPABILITIES = (
    b'<?xml version="1.0"?><seedlink software="made up"><capability name="multistation"/>'
    b'<capability name="window-extraction"/></seedlink>'
)


def capabilities() -> bytes:
    """ObsPy asks for them before anything else, and gets them as text in a record of its own."""
    from obspy import Trace

    out = io.BytesIO()
    text = Trace(np.frombuffer(CAPABILITIES, dtype="S1"), {"station": "INFO", "channel": "INF"})
    text.write(out, format="MSEED", reclen=512, encoding="ASCII")
    return b"SLINFO  " + out.getvalue()


@dataclass(frozen=True)
class Made:
    """One stream. Record `n` covers the same time for whoever asks, and has the same samples."""

    key: str
    rate: float
    npts: int

    @property
    def length_s(self) -> float:
        return self.npts / self.rate

    def record(self, n: int) -> bytes:
        from obspy import Trace, UTCDateTime

        index = np.arange(n * self.npts, (n + 1) * self.npts, dtype=np.float64)
        noise = np.random.default_rng([n, *self.key.encode()]).integers(-1, 2, self.npts)
        swing = 300.0 * np.sin(2 * np.pi * 0.05 * index / self.rate) if self.key in SWINGS else 0.0
        network, station, location, channel = self.key.split(".")
        header = {"network": network, "station": station, "location": location}
        header |= {"channel": channel, "sampling_rate": self.rate}
        header |= {"starttime": UTCDateTime(ns=round(n * self.length_s * 1e9))}
        out = io.BytesIO()
        data = np.round(swing + noise).astype(np.int32)
        Trace(data, header).write(out, format="MSEED", reclen=512, encoding="STEIM2")
        assert len(out.getvalue()) == 512, self.key
        return out.getvalue()


def streams(slow: int = 1) -> dict[tuple[str, str], Made]:
    """By network and station."""
    return {
        (key.split(".")[0], key.split(".")[1]): Made(key, rate / slow, npts)
        for key, (rate, npts) in RATES.items()
    }


class Talk:
    """One client: what it asked for, and from which record on each stream goes on."""

    def __init__(self, have: dict[tuple[str, str], Made], lag_s: float, now: float) -> None:
        self.have = have
        self.lag_s = lag_s
        self.began = now
        self.station: tuple[str, str] | None = None
        self.next: dict[tuple[str, str], int] = {}

    def _due(self, made: Made, now: float) -> int:
        """The first record that is not yet to be sent."""
        return int((now - self.lag_s) // made.length_s)

    def answer(self, line: str) -> bytes:
        """What is sent back for one command. Nothing for END."""
        word, *rest = line.split()
        if word == "HELLO":
            return b"SeedLink v3.1 (made up)\r\nmade up for a rehearsal\r\n"
        if word == "INFO":
            return capabilities() if rest == ["CAPABILITIES"] else b"ERROR\r\n"
        if word == "STATION":
            station = (rest[1], rest[0])
            self.station = station if station in self.have else None
            return b"OK\r\n" if self.station else b"ERROR\r\n"
        if word == "END":
            return b""
        if self.station is None:
            return b"ERROR\r\n"
        made = self.have[self.station]
        if word == "SELECT":
            _, _, location, channel = made.key.split(".")
            return b"OK\r\n" if rest == [location + channel] else b"ERROR\r\n"
        if word not in ("DATA", "TIME"):
            return b"ERROR\r\n"
        first = self._due(made, self.began)
        if word == "TIME":
            since = datetime(*map(int, rest[0].split(",")), tzinfo=UTC)  # type: ignore[misc,arg-type]
            first = int(max(since.timestamp(), self.began - KEPT_S) // made.length_s)
        elif rest:
            first = self._from_number(first, int(rest[0], 16))
        self.next[self.station] = first
        return b"OK\r\n"

    @staticmethod
    def _from_number(due: int, number: int) -> int:
        """The newest record that has this number; numbers begin anew after FFFFFF."""
        found = due - (due - number) % 0x1000000
        return found if due - found < 100_000 else due

    def ready(self, now: float) -> list[bytes]:
        """The packets that are due, oldest first, at most one of each stream."""
        found = []
        for station, n in self.next.items():
            made = self.have[station]
            if n < self._due(made, now):
                found.append((n * made.length_s, station, n))
                self.next[station] = n + 1
        return [
            b"SL%06X" % (n % 0x1000000) + self.have[station].record(n)
            for _, station, n in sorted(found)
        ]


class _Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        server = self.server
        assert isinstance(server, Server)
        talk = Talk(server.have, server.lag_s, time.time())
        with contextlib.suppress(OSError):  # the client is gone
            while line := self._line():
                if answer := talk.answer(line):
                    self.wfile.write(answer)
                elif line == "END":
                    break
            else:
                return
            while True:
                packets = talk.ready(time.time())
                for packet in packets:
                    self.wfile.write(packet)
                if not packets:
                    time.sleep(0.2)

    def _line(self) -> str:
        """Commands end with a carriage return and no line feed."""
        got = bytearray()
        while byte := self.rfile.read(1):
            if byte == b"\r":
                return got.decode("ascii").strip()
            got += byte
        return ""


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, port: int, have: dict[tuple[str, str], Made], lag_s: float) -> None:
        self.have, self.lag_s = have, lag_s
        super().__init__((HOST, port), _Handler)


def main() -> None:
    options = argparse.ArgumentParser()
    options.add_argument("port", type=int)
    options.add_argument("--slow", type=int, default=1)
    options.add_argument("--without", action="append", default=[])
    options.add_argument("--lag", type=float, default=10.0)
    given = options.parse_args()
    have = streams(given.slow)
    for name in given.without:
        network, _, station = name.partition(".")
        del have[network, station]
    with Server(given.port, have, given.lag) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
