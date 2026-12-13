from pathlib import Path

MARKER = ".dashboard_expose"


def is_exposed(directory: Path) -> bool:
    return (directory / MARKER).is_file()


def write_expose_marker(directory: Path) -> None:
    (directory / MARKER).write_text("1\n")


def clear_expose_marker(directory: Path) -> None:
    path = directory / MARKER
    if path.is_file():
        path.unlink()


def publish_host(expose: bool) -> str:
    return "0.0.0.0" if expose else "127.0.0.1"
