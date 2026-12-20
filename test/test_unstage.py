import pytest

from conftest import git

import add_picker as ap
import git_adapter as ga
import lazygit as lg


@pytest.fixture
def staged_repo(repo):
    """
    first.txt          modified, staged
    second.txt         deleted, staged
    third.txt          renamed to moved.txt, staged
    my file ü.txt      new, staged
    dir/a*.txt         new, staged (glob char)
    dir/abc.txt        new, staged
    extra.txt          untracked, not staged
    """
    (repo / "first.txt").write_text("changed")
    git(repo, "rm", "-q", "second.txt")
    git(repo, "mv", "third.txt", "moved.txt")
    (repo / "my file ü.txt").write_text("x")
    (repo / "dir").mkdir()
    (repo / "dir" / "a*.txt").write_text("star")
    (repo / "dir" / "abc.txt").write_text("abc")
    git(repo, "add", "first.txt", "my file ü.txt", "dir")
    (repo / "extra.txt").write_text("extra")
    return repo


def staged(repo) -> list[str]:
    return sorted(git(repo, "-c", "core.quotePath=false", "diff", "--cached", "--no-renames", "--name-only").splitlines())


@pytest.mark.parametrize("xy, letter", [
    ("A ", "A"),
    ("AM", "A"),
    ("M ", "M"),
    ("MM", "M"),
    ("T ", "M"),
    ("D ", "D"),
    (" M", None),
    ("??", None),
    ("UU", None),
    ("AA", None),
])
def test_staged_letter(xy, letter):
    assert ap.staged_letter(xy) == letter


def test_load_staged_rows(staged_repo):
    rows = ap.load_staged_rows()
    assert [(r.path, r.status) for r in rows] == [
        ("dir/a*.txt", "A"),
        ("dir/abc.txt", "A"),
        ("first.txt", "M"),
        ("moved.txt", "A"),
        ("my file ü.txt", "A"),
        ("second.txt", "D"),
        ("third.txt", "D"),
    ]


def test_unstage_message_uses_verb():
    picker = ap.AddPicker([ap.Row("a.py", "A")], verb="unstage")
    picker.toggle()
    picker.press_enter()
    assert picker.message == "Press enter again to unstage: a.py"


def test_unstage_with_picker(staged_repo, monkeypatch, capsys):
    monkeypatch.setattr(ap, "run_picker", lambda picker, legend: ["first.txt", "second.txt", "my file ü.txt"])
    lg.dispatch(["unstage"])
    assert staged(staged_repo) == ["dir/a*.txt", "dir/abc.txt", "moved.txt", "third.txt"]
    assert "unstaged: first.txt second.txt my file ü.txt" in capsys.readouterr().out

    # worktree untouched
    assert (staged_repo / "first.txt").read_text() == "changed"
    assert not (staged_repo / "second.txt").exists()


def test_unstage_rename_both_sides(staged_repo, monkeypatch):
    monkeypatch.setattr(ap, "run_picker", lambda picker, legend: ["moved.txt", "third.txt"])
    lg.dispatch(["unstage"])
    assert "moved.txt" not in staged(staged_repo)
    assert "third.txt" not in staged(staged_repo)


def test_unstage_picker_paths_are_literal_from_subdir(staged_repo, monkeypatch):
    monkeypatch.chdir(staged_repo / "dir")
    monkeypatch.setattr(ap, "run_picker", lambda picker, legend: ["dir/a*.txt"])
    lg.dispatch(["unstage"])
    assert "dir/a*.txt" not in staged(staged_repo)
    assert "dir/abc.txt" in staged(staged_repo)


def test_unstage_with_args(staged_repo, capsys):
    lg.dispatch(["unstage", "first.txt"])
    assert "first.txt" not in staged(staged_repo)
    assert "unstaged: first.txt" in capsys.readouterr().out


def test_unstage_canceled(staged_repo, monkeypatch, capsys):
    before = staged(staged_repo)
    monkeypatch.setattr(ap, "run_picker", lambda picker, legend: None)
    lg.dispatch(["unstage"])
    assert staged(staged_repo) == before
    assert "unstaged" not in capsys.readouterr().out


def test_unstage_nothing(repo, capsys):
    (repo / "first.txt").write_text("not staged")
    lg.dispatch(["unstage"])
    assert "Nothing to unstage." in capsys.readouterr().out


def test_unstage_before_first_commit(tmp_path, monkeypatch):
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    git(fresh, "init")
    (fresh / "a.txt").write_text("a")
    git(fresh, "add", "a.txt")
    monkeypatch.chdir(fresh)

    code, _, _ = ga.unstage(["a.txt"], from_root=True)
    assert code == 0
    assert staged(fresh) == []
