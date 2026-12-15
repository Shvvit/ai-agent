from __future__ import annotations

import pytest

from agents.base import BaseAgent


class FakeModel:
    def __init__(self):
        self.seen = []

    def generate(self, messages):
        self.seen.append(messages)
        return "OK"


def test_agent_history_is_bounded_and_keeps_recent_pairs(tmp_path):
    history = []
    for index in range(60):
        history.extend([
            {"role": "user", "content": f"u{index}"},
            {"role": "assistant", "content": f"a{index}"},
        ])
    model = FakeModel()
    agent = BaseAgent(
        model=model,
        history=history,
        max_history_messages=10,
    )
    assert len(agent.history) == 10
    assert agent.history[0]["content"] == "u55"
    assert agent.history[-1]["content"] == "a59"

    agent.run("now")
    assert len(agent.history) == 10
    assert model.seen[0][-1] == {"role": "user", "content": "now"}


def test_agent_trims_odd_history_to_complete_pairs():
    model = FakeModel()
    agent = BaseAgent(
        model=model,
        history=[
            {"role": "user", "content": "old"},
            {"role": "assistant", "content": "old answer"},
            {"role": "user", "content": "incomplete"},
        ],
    )
    assert agent.history == [
        {"role": "assistant", "content": "old answer"},
        {"role": "user", "content": "incomplete"},
    ]


@pytest.mark.parametrize("value", [0, -1, 33, True])
def test_agent_rejects_invalid_tool_call_limit(value):
    with pytest.raises(ValueError):
        BaseAgent(model=FakeModel(), max_tool_calls=value)


@pytest.mark.parametrize("value", [1, 101, True])
def test_agent_rejects_invalid_history_limit(value):
    with pytest.raises(ValueError):
        BaseAgent(model=FakeModel(), max_history_messages=value)


def test_agent_rejects_oversized_or_non_text_task():
    agent = BaseAgent(model=FakeModel())
    with pytest.raises(ValueError, match="musi być tekstem"):
        agent.run(None)
    with pytest.raises(ValueError, match="256 KiB"):
        agent.run("x" * (262_144 + 1))
