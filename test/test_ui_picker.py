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


def test_ask_text(monkeypatch):
    monkeypatch.setattr(ui.PromptSession, "prompt", lambda self, *a, **k: " feat-x ")
    assert ui.ask_text("new branch") == "feat-x"


@pytest.mark.parametrize("answer", ["", "   "])
def test_ask_text_empty(monkeypatch, answer):
    monkeypatch.setattr(ui.PromptSession, "prompt", lambda self, *a, **k: answer)
    assert ui.ask_text("new branch") is None


def test_reserve_menu_on_typing():
    from types import SimpleNamespace

    from prompt_toolkit.buffer import Buffer

    import setting as st

    # real PromptSession buffers need a running app, a bare buffer is enough here
    session = SimpleNamespace(reserve_space_for_menu=8, default_buffer=Buffer())
    ui.reserve_menu_on_typing(session)
    assert session.reserve_space_for_menu == 0

    session.default_buffer.text = "ma"
    assert session.reserve_space_for_menu == st.MENU_RESERVE_LINES

    session.default_buffer.text = ""
    assert session.reserve_space_for_menu == 0
