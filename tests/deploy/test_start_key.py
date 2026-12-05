"""`make start` prints the account key only where a person reads it (ADR-0136 §6, DEC-0245).

`deploy/docker/start.py` asks `taktusctl first start` for the key only where its own output is
a terminal or `--show-key` asks for it. Where it is not shown, no line of the key reaches the
output, even if the command printed one."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
KEY = "tka_secret_shown_once"


def start() -> Any:
    spec = importlib.util.spec_from_file_location(
        "taktus_start", ROOT / "deploy" / "docker" / "start.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def answering(asked: list[tuple[str, ...]]) -> Any:
    def taktusctl(*arguments: str) -> subprocess.CompletedProcess[str]:
        asked.append(arguments)
        out = f"tenant tnt_first\n{start().KEY_LINE}{KEY}\nOpen the app and sign in with it.\n"
        return subprocess.CompletedProcess(list(arguments), 0, out, "")

    return taktusctl


@pytest.mark.parametrize("shown", [True, False])
def test_the_key_is_asked_for_and_printed_only_where_it_is_shown(shown: bool) -> None:
    asked: list[tuple[str, ...]] = []
    made, tenant, lines = start().first_start(
        answering(asked), "N4 GmbH", "http://localhost:8080/app/", show_key=shown
    )
    assert made.returncode == 0 and tenant == "tnt_first"
    assert ("--show-key" in asked[0]) is shown
    assert any(KEY in line for line in lines) is shown
    assert lines[-1] == "Open the app and sign in with it."


def test_the_key_is_shown_where_asked_or_on_a_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    module = start()
    monkeypatch.setattr(module.sys.stdout, "isatty", lambda: False)
    assert module.shows_key(True) and not module.shows_key(False)
    monkeypatch.setattr(module.sys.stdout, "isatty", lambda: True)
    assert module.shows_key(False)
