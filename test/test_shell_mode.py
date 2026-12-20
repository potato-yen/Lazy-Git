import pytest
from prompt_toolkit.completion import CompleteEvent
from prompt_toolkit.document import Document

import cache as ca
import lazygit as lg


@pytest.fixture(autouse=True)
def plain_shell(monkeypatch):
    monkeypatch.setenv("SHELL", "/bin/sh")


def test_shell_runs_command(repo, capfd):
    assert lg.handle_line("!echo hello") is True
    assert "hello" in capfd.readouterr().out


def test_shell_with_spaces_and_quotes(repo, capfd):
    lg.handle_line("  ! echo \"it's fine\"  ")
    assert "it's fine" in capfd.readouterr().out


def test_shell_works_outside_repo(not_repo, capfd):
    lg.handle_line("!echo outside")
    assert "outside" in capfd.readouterr().out


def test_shell_empty_does_nothing(repo, capfd):
    assert lg.handle_line("!") is True
    assert capfd.readouterr().out == ""


def test_shell_clears_cache(repo):
    assert ca.local_branches() == ["feature", "main"]
    lg.handle_line("!git branch from-shell")
    assert "from-shell" in ca.local_branches()


def test_handle_line_normal_command(repo, capsys):
    assert lg.handle_line("quit") is False
    assert lg.handle_line("remotes") is True
    assert capsys.readouterr().out == "origin\n"


def _plain(message) -> str:
    from prompt_toolkit.formatted_text import fragment_list_to_text, to_formatted_text
    return fragment_list_to_text(to_formatted_text(message))


def test_prompt_message(not_repo):
    assert _plain(lg.prompt_message("")) == "lazy-git> "
    assert _plain(lg.prompt_message("status")) == "lazy-git> "
    assert _plain(lg.prompt_message("!")) == "shell> "
    assert _plain(lg.prompt_message("  !git log")) == "shell> "


def test_prompt_message_color(not_repo):
    from prompt_toolkit.formatted_text import to_formatted_text

    fragments = to_formatted_text(lg.prompt_message(""))
    styles = {style for style, text in fragments if text.strip() == "l" or "lazy-git" in text}
    assert any("bold" in style and "#afafff" in style for style in styles)  # 256-color 147


def test_prompt_shows_branch(repo):
    assert _plain(lg.prompt_message("")) == "lazy-git (main)> "
    assert _plain(lg.prompt_message("!")) == "shell> "


def test_prompt_branch_follows_checkout(repo):
    assert _plain(lg.prompt_message("")) == "lazy-git (main)> "
    lg.handle_line("checkout feature")
    assert _plain(lg.prompt_message("")) == "lazy-git (feature)> "


def test_prompt_long_branch_truncated(repo):
    import setting as st

    lg.handle_line("new feat/add-login-page-with-oauth")
    output = _plain(lg.prompt_message(""))
    assert output == "lazy-git (feat/add-login-page-wit…)> "
    assert len("feat/add-login-page-wit…") == st.BRANCH_PROMPT_MAX


def test_prompt_detached_shows_sha(repo):
    from conftest import git

    sha = git(repo, "rev-parse", "--short", "HEAD~1")
    lg.handle_line("checkout " + sha)
    assert _plain(lg.prompt_message("")) == f"lazy-git ({sha})> "


def test_prompt_before_first_commit(tmp_path, monkeypatch):
    from conftest import git

    fresh = tmp_path / "fresh"
    fresh.mkdir()
    git(fresh, "init")
    monkeypatch.chdir(fresh)
    assert _plain(lg.prompt_message("")) == "lazy-git (main)> "


def test_no_completion_in_shell_mode():
    completer = lg.LazyGitCompleter()
    for text in ("!", "!git ", "!checkout "):
        assert list(completer.get_completions(Document(text), CompleteEvent())) == []


def test_shell_prompt_color():
    from prompt_toolkit.formatted_text import to_formatted_text

    fragments = to_formatted_text(lg.prompt_message("!"))
    styles = {style for style, text in fragments if text == "s"}
    assert any("bold" in style and "#ff8787" in style for style in styles)  # 256-color 210
