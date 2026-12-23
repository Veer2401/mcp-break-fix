import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (port, command) for the two local helper servers the fetch attacks need.
HELPERS = [
    (9999, [str(ROOT / "scripts" / "slow_server.py"), "30"]),
    (9998, [str(ROOT / "scripts" / "fast_server.py")]),
]


def port_open(port: int) -> bool:
    # True if something on this machine is already listening on the port.
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


@contextmanager
def helper_servers():
    # Use as:  with helper_servers(): ...
    # Starts any helper that isn't already running, and stops only the ones we started.
    started = []
    try:
        for port, args in HELPERS:
            if port_open(port):
                continue  # already running, maybe started by hand
            started.append(subprocess.Popen(
                [sys.executable, *args],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ))
        # Wait up to 5 seconds for both ports to accept connections.
        deadline = time.time() + 5
        for port, _ in HELPERS:
            while not port_open(port) and time.time() < deadline:
                time.sleep(0.1)
        yield
    finally:
        for p in started:
            p.terminate()
        for p in started:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()