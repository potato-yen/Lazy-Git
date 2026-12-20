import pytest

import ui_picker as ui


@pytest.mark.parametrize("error", [KeyboardInterrupt, EOFError])
def test_pick_value_cancel(monkeypatch, error):
    def fake_prompt(self, *args, **kwargs):
        raise error

    monkeypatch.setattr(ui.PromptSession, "prompt", fake_prompt)
    assert ui.pick_value([("main", "main", "")], "checkout") is None


def test_pick_value_returns_input(monkeypatch):
    monkeypatch.setattr(ui.PromptSession, "prompt", lambda self, *a, **k: "  main  ")
    assert ui.pick_value([("main", "main", "")], "checkout") == "main"


def test_pick_value_no_choices():
    assert ui.pick_value([], "checkout") is None
