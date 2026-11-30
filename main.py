#!/bin/python3
"""Wi-Fi Speed Test for VioletOS. Requires the net capability in manifest.txt."""

import http.client
import queue
import socket
import threading
from time import monotonic
from urllib.parse import urljoin, urlsplit

import violet
from violet import ACCENT, BACKGROUND, MUTED, PANEL

# Debian and Ubuntu package mirrors serve binary files over plain HTTP
# for APT clients. Read a bounded sample of the compressed indexes.
SERVERS = (
    "http://deb.debian.org/debian/dists/stable/main/binary-arm64/Packages.xz",
    "http://archive.ubuntu.com/ubuntu/dists/noble/universe/binary-amd64/Packages.xz",
    "http://cachefly.cachefly.net/10mb.test",
)
REDIRECTS = {301, 302, 303, 307, 308}
MAX_REDIRECTS = 4
BYTE_LIMIT = 10_000_000
SAMPLE_SECONDS = 5
RUN = (44, 1160, 632, 160)


def download(url):
    parts = urlsplit(url)
    host = parts.hostname
    if not host or parts.username is not None or parts.password is not None:
        raise ValueError("Invalid test server address")
    if parts.scheme == "http":
        connect = http.client.HTTPConnection
    elif parts.scheme == "https":
        connect = getattr(http.client, "HTTPSConnection", None)
        if connect is None:
            raise ValueError("HTTPS redirect on this server")
    else:
        raise ValueError("Unsupported redirect address")

    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    # VioletOS supplies a deadline for blocking connects.
    conn = connect(host, port=parts.port, timeout=None if parts.scheme == "http" else 5)
    try:
        conn.connect()
        conn.sock.settimeout(5)
        started = monotonic()
        conn.request("GET", path, headers={
            "Accept-Encoding": "identity",
            "Cache-Control": "no-cache",
            "Connection": "close",
        })
        with conn.getresponse() as response:
            if response.status in REDIRECTS:
                location = response.getheader("Location")
                if not location or not location.strip():
                    raise ValueError("Redirect missing a destination")
                return urljoin(url, location)
            if response.status != 200:
                raise ValueError(f"Test server returned HTTP {response.status}")
            kind = response.getheader("Content-Type", "").lower()
            if kind.startswith(("text/", "application/json")):
                raise ValueError("Test server sent a web page")
            first = response.read1(1)
            if not first:
                raise ValueError("Test server sent no data")
            body_started = monotonic()
            received = 0
            while received < BYTE_LIMIT - 1:
                chunk = response.read1(min(32768, BYTE_LIMIT - 1 - received))
                if not chunk:
                    break
                received += len(chunk)
                if monotonic() - body_started >= SAMPLE_SECONDS:
                    break
            if received < 65536:
                raise ValueError("Test server sent too little data")
            elapsed = max(monotonic() - body_started, 0.001)
            return received * 8 / elapsed / 1_000_000, (body_started - started) * 1000, host
    finally:
        conn.close()


def sample(url):
    for _ in range(MAX_REDIRECTS + 1):
        result = download(url)
        if not isinstance(result, str):
            return result
        url = result
    raise ValueError("Too many test server redirects")


def measure(results):
    if violet.FAKE:
        results.put((None, None, "Network test requires the phone"))
        return
    try:
        if not violet.ask("net"):
            results.put((None, None, "Network access was denied"))
            return
    except OSError:
        results.put((None, None, "Could not check network access"))
        return

    errors = set()
    for url in SERVERS:
        try:
            mbps, latency, host = sample(url)
        except PermissionError:
            message = "Connection blocked"
        except socket.gaierror:
            message = "Could not resolve test servers"
        except TimeoutError:
            message = "Test server timed out"
        except ValueError as error:
            message = str(error)
        except http.client.HTTPException:
            message = "Invalid response from test server"
        except OSError as error:
            message = f"Connection failed (error {error.errno})" if error.errno else "Connection failed"
        else:
            results.put((mbps, latency, host))
            return
        errors.add(message)
    message = errors.pop() if len(errors) == 1 else "No test server could be reached"
    results.put((None, None, message))


def draw(screen, mbps, latency, message, button, busy):
    screen.fill(BACKGROUND)
    screen.header("Wi-Fi Speed Test")
    values = (
        (240, "Download · Mbps", "-" if mbps is None else f"{mbps:.1f}"),
        (550, "Server response · ms", "-" if latency is None else f"{latency:.0f}"),
    )
    for top, label, number in values:
        screen.rect(44, top, 632, 280, PANEL, radius=32)
        screen.text(80, top + 28, label, size=40, bold=True, color=MUTED, bg=PANEL)
        screen.text(80, top + 118, number, size=88, bold=True, bg=PANEL)
    screen.text_center(0, 942, 720, message, size=40, color=MUTED)
    screen.button(*RUN, button, bg=PANEL if busy else ACCENT,
                  ink=MUTED if busy else BACKGROUND, size=40)
    screen.show()


def main():
    screen = violet.Screen()
    results = queue.SimpleQueue()
    mbps, latency, message = None, None, "Uses up to 10 MB per server"
    button, busy = "Start test", False
    draw(screen, mbps, latency, message, button, busy)
    for event in violet.events(timeout=0.2):
        changed = event is not None and event.focus
        if busy:
            try:
                mbps, latency, message = results.get_nowait()
            except queue.Empty:
                pass
            else:
                button = "Retry" if mbps is None else "Test again"
                busy, changed = False, True
        if event is not None and event.down and event.inside(*RUN) and not busy:
            mbps, latency, message = None, None, "Measuring your connection…"
            button, busy, changed = "Testing…", True, True
            if violet.FAKE:
                measure(results)
            else:
                threading.Thread(target=measure, args=(results,), daemon=True).start()
        if changed:
            draw(screen, mbps, latency, message, button, busy)


if __name__ == "__main__":
    main()
