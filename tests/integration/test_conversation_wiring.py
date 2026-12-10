"""The daemon's run engine holds every run of the conversation process its operator names to
the person who started it, whatever the process's version declares (ADR-0339 §6).

An instance that registered S-09 version 1, which declares nothing, keeps it until a person
registers version 2. The daemon is wired here from its settings, as `taktusd` wires it, with
`TAKTUS_CONVERSATION_PROCESS` naming a process whose bundle declares no `visibility`: its run is
created as its starter's alone, and a run of any other process as before.
"""

from __future__ import annotations

import os
from pathlib import Path

from taktus.adapters.driven.configuration import EnvironmentConfiguration
from taktus.composition.daemon import wire

from .test_daemon_scaling import rule_only_bundle, settings, submit


async def test_the_daemon_holds_the_named_conversation_process_s_runs_to_their_starter(
    postgres_url: str, tmp_path: Path
) -> None:
    talk = rule_only_bundle(1)
    talk["id"] = f"talk-{os.getpid()}"
    assert "visibility" not in talk, "the bundle declares nothing, as S-09 version 1"
    other = rule_only_bundle(2)
    configured = settings(postgres_url, tmp_path, TAKTUS_CONVERSATION_PROCESS=talk["id"])
    async with wire(configured, EnvironmentConfiguration({})) as wired:
        turn = await submit(wired, talk)
        plain = await submit(wired, other)
    assert turn.visibility == "starter" and turn.private_to == "idn_test"
    assert plain.visibility == "process" and plain.private_to is None
