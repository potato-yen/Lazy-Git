from conftest import git, make_commit

import git_adapter as ga
import lazygit as lg
import ui_picker as ui


def remote_log(remote_repo, branch: str) -> str:
    return git(remote_repo, "log", "-1", "--format=%s", branch)


# --- adapter ---

def test_current_branch(repo):
    assert ga.current_branch() == "main"
    git(repo, "checkout", "--detach")
    assert ga.current_branch() is None


def test_upstream(repo):
    assert ga.upstream() == "origin/main"
    git(repo, "switch", "-c", "no-up")
    assert ga.upstream() is None


# --- push ---

def test_push_with_upstream(repo, remote_repo, capsys):
    make_commit(repo, "fourth")
    lg.dispatch(["push"])
    assert remote_log(remote_repo, "main") == "fourth"
    assert "main -> main" in capsys.readouterr().out


def test_push_new_branch_sets_upstream(repo, remote_repo):
    git(repo, "switch", "-c", "feat-x")
    make_commit(repo, "on feat-x")

    lg.dispatch(["push"])
    assert remote_log(remote_repo, "feat-x") == "on feat-x"
    assert ga.upstream() == "origin/feat-x"


def test_push_single_non_origin_remote(repo, remote_repo, monkeypatch):
    git(repo, "remote", "rename", "origin", "mine")
    git(repo, "switch", "-c", "feat-x")

    def no_picker(mode):
        raise AssertionError("picker should not open")

    monkeypatch.setattr(ui, "pick_remote_name", no_picker)
    lg.dispatch(["push"])
    assert ga.upstream() == "mine/feat-x"


def test_push_many_remotes_no_origin_opens_picker(repo, tmp_path, monkeypatch):
    other = tmp_path / "other.git"
    other.mkdir()
    git(other, "init", "--bare")
    git(repo, "remote", "rename", "origin", "aaa")
    git(repo, "remote", "add", "bbb", str(other))
    git(repo, "switch", "-c", "feat-x")

    monkeypatch.setattr(ui, "pick_remote_name", lambda mode: "bbb")
    lg.dispatch(["push"])
    assert ga.upstream() == "bbb/feat-x"
    assert git(other, "branch", "--list", "feat-x") != ""


def test_push_many_remotes_picker_canceled(repo, tmp_path, monkeypatch):
    git(repo, "remote", "rename", "origin", "aaa")
    git(repo, "remote", "add", "bbb", str(tmp_path / "nowhere"))
    git(repo, "switch", "-c", "feat-x")

    monkeypatch.setattr(ui, "pick_remote_name", lambda mode: None)
    lg.dispatch(["push"])
    assert ga.upstream() is None


def test_push_no_remote(repo, capsys):
    git(repo, "remote", "remove", "origin")
    lg.dispatch(["push"])
    assert "No remote configured." in capsys.readouterr().out


def test_push_detached(repo, capsys):
    git(repo, "checkout", "--detach")
    lg.dispatch(["push"])
    assert "detached HEAD" in capsys.readouterr().out


def test_push_explicit_still_works(repo, remote_repo):
    git(repo, "switch", "-c", "feat-y")
    make_commit(repo, "on feat-y")
    lg.dispatch(["push", "origin", "feat-y"])
    assert remote_log(remote_repo, "feat-y") == "on feat-y"


# --- pull ---

def test_pull_with_upstream(repo):
    git(repo, "reset", "--hard", "HEAD~1")
    lg.dispatch(["pull"])
    assert git(repo, "log", "-1", "--format=%s") == "third"


def test_pull_no_upstream(repo, capsys):
    git(repo, "switch", "-c", "no-up")
    lg.dispatch(["pull"])
    assert "no upstream, use: pull <remote> <branch>" in capsys.readouterr().out


def test_pull_detached(repo, capsys):
    git(repo, "checkout", "--detach")
    lg.dispatch(["pull"])
    assert "detached HEAD" in capsys.readouterr().out
