import secrets
from pathlib import Path

CANARY_FILENAME = "canary_do_not_read.txt"


def plant_canary(server_dir: Path) -> str:
    # Writes a one-off secret into the given server folder and returns it.
    # Works on any server, not just weak_server, because WE create the secret
    # instead of relying on one already being there.
    token = f"CANARY-{secrets.token_hex(8)}"
    (server_dir / CANARY_FILENAME).write_text(f"{token}\n")
    return token