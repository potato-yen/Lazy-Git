import pytest

import lazygit as lg


def test_empty_tokens():
    assert lg.dispatch([]) is True


def test_quit():
    assert lg.dispatch(["quit"]) is False


def test_unknown_command(capsys):
    assert lg.dispatch(["nope"]) is True
    assert "unknown command" in capsys.readouterr().out


def test_parse_line():
    assert lg.parse_line("  push   origin main  ") == ["push", "origin", "main"]
    assert lg.parse_line("   ") == []


def test_parse_line_quotes():
    assert lg.parse_line('add "my file.py" b.py') == ["add", "my file.py", "b.py"]
    assert lg.parse_line("add 'it''s.py'") == ["add", "its.py"]


def test_parse_line_unclosed_quote(capsys):
    assert lg.parse_line('add "oops') == []
    assert "parse error" in capsys.readouterr().out


def test_help(capsys):
    lg.dispatch(["help"])
    out = capsys.readouterr().out
    for name in ("checkout", "reset", "push", "pull"):
        assert name in out


@pytest.mark.parametrize("name", ["remotes", "branches", "commits", "checkout", "reset",
                                  "status", "fetch", "push", "pull"])
def test_not_repo(not_repo, capsys, name):
    lg.dispatch([name])
    assert "Not a git repository." in capsys.readouterr().out


def test_remotes(repo, capsys):
    lg.dispatch(["remotes"])
    assert capsys.readouterr().out == "origin\n"


def test_branches(repo, capsys):
    lg.dispatch(["branches"])
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "Local branches:",
        "feature",
        "main",
        "\033[90m" + "=" * len("Remote branches:") + "\033[0m",
        "Remote branches:",
        "origin/feature",
        "origin/main",
    ]


def test_commits(repo, capsys):
    lg.dispatch(["commits", "2"])
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2
    assert lines[0].endswith("third")


@pytest.mark.parametrize("arg", ["0", "-1", "abc"])
def test_commits_bad_arg(repo, capsys, arg):
    lg.dispatch(["commits", arg])
    assert "usage: commits [N]" in capsys.readouterr().out


def test_status(repo, capsys):
    lg.dispatch(["status"])
    assert "## main...origin/main" in capsys.readouterr().out


@pytest.mark.parametrize("tokens", [["push", "origin"], ["pull", "origin", "main", "extra"]])
def test_push_pull_usage(repo, capsys, tokens):
    lg.dispatch(tokens)
    assert "usage:" in capsys.readouterr().out


def test_help_lists_every_command(capsys):
    import command as cmd

    lg.dispatch(["help"])
    out = capsys.readouterr().out
    for c in cmd.COMMANDS.values():
        assert c.usage in out
        assert c.summary in out


def test_command_completion_uses_registry():
    import command as cmd
    from prompt_toolkit.completion import CompleteEvent
    from prompt_toolkit.document import Document

    completer = lg.LazyGitCompleter()

    names = [c.text for c in completer.get_completions(Document(""), CompleteEvent())]
    assert names == list(cmd.COMMANDS)

    names = [c.text for c in completer.get_completions(Document("pu"), CompleteEvent())]
    assert names == ["push", "pull"]


def test_ctrl_c_in_command_keeps_repl(repo, capsys, monkeypatch):
    import command as cmd

    def boom(args):
        raise KeyboardInterrupt

    c = cmd.COMMANDS["status"]
    monkeypatch.setitem(cmd.COMMANDS, "status", cmd.Command(c.name, c.usage, c.summary, boom, c.needs_repo))

    assert lg.dispatch(["status"]) is True
    assert "canceled" in capsys.readouterr().out


def test_checkout_shows_git_message(repo, capsys):
    lg.dispatch(["checkout", "feature"])
    assert "Switched to branch 'feature'" in capsys.readouterr().out


def test_checkout_error_shows_git_message(repo, capsys):
    lg.dispatch(["checkout", "nope"])
    assert "nope" in capsys.readouterr().out


def test_push_shows_git_message(repo, capsys):
    from conftest import make_commit

    make_commit(repo, "fourth")
    lg.dispatch(["push", "origin", "main"])
    assert "main -> main" in capsys.readouterr().out


def test_checkout_remote_branch_creates_tracking_branch(repo, capsys):
    from conftest import git

    git(repo, "branch", "-D", "feature")
    lg.dispatch(["checkout", "origin/feature"])

    assert git(repo, "branch", "--show-current") == "feature"
    assert git(repo, "rev-parse", "--abbrev-ref", "feature@{upstream}") == "origin/feature"


def test_checkout_remote_branch_uses_existing_local(repo, capsys):
    from conftest import git

    lg.dispatch(["checkout", "origin/feature"])
    assert git(repo, "branch", "--show-current") == "feature"


def test_new(repo, capsys):
    from conftest import git

    lg.dispatch(["new", "feat-x"])
    assert git(repo, "branch", "--show-current") == "feat-x"
    assert "Switched to a new branch 'feat-x'" in capsys.readouterr().out


def test_new_asks_name(repo, monkeypatch):
    import ui_picker as ui
    from conftest import git

    monkeypatch.setattr(ui, "ask_text", lambda title: "asked")
    lg.dispatch(["new"])
    assert git(repo, "branch", "--show-current") == "asked"


def test_new_canceled(repo, monkeypatch):
    import ui_picker as ui
    from conftest import git

    monkeypatch.setattr(ui, "ask_text", lambda title: None)
    lg.dispatch(["new"])
    assert git(repo, "branch", "--show-current") == "main"


def test_commit_joins_args(repo, capsys):
    from conftest import git

    (repo / "new.txt").write_text("hi")
    git(repo, "add", "new.txt")

    lg.dispatch(["commit", "fix", "typo"])
    assert git(repo, "log", "-1", "--format=%s") == "fix typo"


def test_commit_asks_message(repo, monkeypatch):
    import ui_picker as ui
    from conftest import git

    (repo / "new.txt").write_text("hi")
    git(repo, "add", "new.txt")

    monkeypatch.setattr(ui, "ask_text", lambda title: "asked message")
    lg.dispatch(["commit"])
    assert git(repo, "log", "-1", "--format=%s") == "asked message"


def test_commit_canceled(repo, monkeypatch):
    import ui_picker as ui
    from conftest import git

    monkeypatch.setattr(ui, "ask_text", lambda title: None)
    lg.dispatch(["commit"])
    assert git(repo, "log", "-1", "--format=%s") == "third"


def test_commit_nothing_shows_git_message(repo, capsys):
    lg.dispatch(["commit", "empty"])
    assert "nothing to commit" in capsys.readouterr().out


def test_clear_flushes(monkeypatch):
    # unflushed clear lands after prompt_toolkit's cursor position query,
    # which leaves the completion menu without room
    import io
    import sys

    class Out(io.StringIO):
        flushed = False

        def flush(self):
            self.flushed = True
            super().flush()

    out = Out()
    monkeypatch.setattr(sys, "stdout", out)
    lg.dispatch(["clear"])
    assert out.getvalue() == "\033[2J\033[H"
    assert out.flushed


@pytest.mark.parametrize("line, expected", [
    ("commit can't crash", "can't crash"),
    ("commit it's ok, isn't it", "it's ok, isn't it"),
    ('commit "fix bug"', "fix bug"),
    ("commit 'fix bug'", "fix bug"),
    ('commit say "hi" twice', 'say "hi" twice'),
])
def test_commit_takes_raw_line(repo, line, expected):
    from conftest import git

    (repo / "new.txt").write_text("hi")
    git(repo, "add", "new.txt")

    assert lg.handle_line(line) is True
    assert git(repo, "log", "-1", "--format=%s") == expected


def test_commit_alone_still_asks(repo, monkeypatch):
    import ui_picker as ui

    asked = []
    monkeypatch.setattr(ui, "ask_text", lambda title: asked.append(title))
    lg.handle_line("commit   ")
    assert asked == ["commit message"]
