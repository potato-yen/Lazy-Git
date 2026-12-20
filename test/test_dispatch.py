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
    out = capsys.readouterr().out
    assert "Local branches:" in out
    assert "Remote branches:" in out
    assert "origin/feature" in out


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
