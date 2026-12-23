# Centralizes every user-facing message, so the product's "voice" lives in
# one place instead of scattered print() calls using internal terminology.

def banner(title: str) -> None:
    print(f"\n{'─' * 50}\n  {title}\n{'─' * 50}")


def info(msg: str) -> None:
    print(f"  {msg}")


def step(msg: str) -> None:
    print(f"→ {msg}")


def success(msg: str) -> None:
    print(f"✓ {msg}")


def warn(msg: str) -> None:
    print(f"⚠ {msg}")


def error(msg: str) -> None:
    print(f"✗ {msg}")