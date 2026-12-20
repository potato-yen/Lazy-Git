import subprocess
from pathlib import Path

import pytest

import cache as ca


def git(cwd: Path, *args: str) -> str:
    output = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return output.stdout.strip()


def make_commit(cwd: Path, name: str) -> None:
    (cwd / f"{name}.txt").write_text(name)
    git(cwd, "add", ".")
    git(cwd, "commit", "-m", name)


@pytest.fixture(autouse=True)
def isolated_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # keep user's own git config (hooks, signing...) out of the tests
    config = tmp_path / "gitconfig"
    config.write_text(
        "[user]\n"
        "    name = tester\n"
        "    email = tester@example.com\n"
        "[init]\n"
        "    defaultBranch = main\n"
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.setenv("LC_ALL", "C")  # english git messages

    # shared cache would leak results between test repos
    ca.clear()


@pytest.fixture
def remote_repo(tmp_path: Path) -> Path:
    remote = tmp_path / "remote.git"
    remote.mkdir()
    git(remote, "init", "--bare")
    return remote


@pytest.fixture
def repo(tmp_path: Path, remote_repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    work repo with:
      main:    first -> second -> third
      feature: branched from main
      origin:  has main + feature, origin/HEAD -> main
    """
    work = tmp_path / "work"
    work.mkdir()
    git(work, "init")

    for name in ("first", "second", "third"):
        make_commit(work, name)
    git(work, "branch", "feature")

    git(work, "remote", "add", "origin", str(remote_repo))
    git(work, "push", "-u", "origin", "main", "feature")
    git(work, "remote", "set-head", "origin", "main")

    monkeypatch.chdir(work)
    return work


@pytest.fixture
def not_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(empty)
    return empty
