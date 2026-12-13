from pathlib import Path

from hermes_agent_manager.dashboard_expose import (
    clear_expose_marker,
    is_exposed,
    publish_host,
    write_expose_marker,
)


def test_publish_host_and_marker(tmp_path: Path) -> None:
    assert publish_host(False) == "127.0.0.1"
    assert publish_host(True) == "0.0.0.0"
    assert is_exposed(tmp_path) is False
    write_expose_marker(tmp_path)
    assert is_exposed(tmp_path) is True
    assert (tmp_path / ".dashboard_expose").read_text() == "1\n"
    clear_expose_marker(tmp_path)
    assert is_exposed(tmp_path) is False
