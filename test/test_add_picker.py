import pytest

from conftest import git

import add_picker as ap
import git_adapter as ga
import lazygit as lg


@pytest.fixture
def messy_repo(repo):
    """
    first.txt          modified
    second.txt         deleted
    third.txt          modified + staged (nothing left to add)
    my file ü.txt      untracked, space + unicode
    new_dir/a.py       untracked dir
    new_dir/sub/b.py
    """
    (repo / "first.txt").write_text("changed")
    (repo / "second.txt").unlink()
    (repo / "third.txt").write_text("staged")
    git(repo, "add", "third.txt")
    (repo / "my file ü.txt").write_text("x")
    (repo / "new_dir" / "sub").mkdir(parents=True)
    (repo / "new_dir" / "a.py").write_text("a")
    (repo / "new_dir" / "sub" / "b.py").write_text("b")
    return repo


def staged(repo) -> list[str]:
    return git(repo, "-c", "core.quotePath=false", "diff", "--cached", "--name-only").splitlines()


# --- status parsing ---

@pytest.mark.parametrize("xy, letter", [
    ("??", "U"),
    (" M", "M"),
    ("MM", "M"),
    (" T", "M"),
    (" D", "D"),
    (" A", "U"),
    ("UU", "C"),
    ("AA", "C"),
    ("DU", "C"),
    ("M ", None),
    ("A ", None),
    ("D ", None),
    ("R ", None),
])
def test_status_letter(xy, letter):
    assert ap.status_letter(xy) == letter


def test_list_changed_files(messy_repo):
    assert sorted(ga.list_changed_files()) == sorted([
        (" M", "first.txt"),
        (" D", "second.txt"),
        ("M ", "third.txt"),
        ("??", "my file ü.txt"),
        ("??", "new_dir/a.py"),
        ("??", "new_dir/sub/b.py"),
    ])


def test_list_changed_files_rename(repo):
    git(repo, "mv", "first.txt", "renamed.txt")
    (repo / "renamed.txt").write_text("changed after rename")
    assert ga.list_changed_files() == [("RM", "renamed.txt")]


def test_list_untracked_dirs(messy_repo):
    assert ga.list_untracked_dirs() == ["new_dir/"]


def test_list_untracked_dirs_ignores_user_config(messy_repo):
    git(messy_repo, "config", "status.showUntrackedFiles", "all")
    assert ga.list_untracked_dirs() == ["new_dir/"]


# --- rows ---

def test_build_rows(messy_repo):
    rows = ap.load_rows()
    assert rows == [
        ap.Row("first.txt", "M"),
        ap.Row("my file ü.txt", "U"),
        ap.Row("new_dir/", "U", is_dir=True),
        ap.Row("new_dir/a.py", "U", indent=1),
        ap.Row("new_dir/sub/b.py", "U", indent=1),
        ap.Row("second.txt", "D"),
    ]


def test_build_rows_keeps_neighbours_out_of_dir():
    rows = ap.build_rows(
        [("??", "new_dir/a.py"), ("??", "new_dir-x.py"), ("??", "new_dir2/c.py")],
        ["new_dir/", "new_dir2/"],
    )
    assert [(r.path, r.indent, r.is_dir) for r in rows] == [
        ("new_dir-x.py", 0, False),
        ("new_dir/", 0, True),
        ("new_dir/a.py", 1, False),
        ("new_dir2/", 0, True),
        ("new_dir2/c.py", 1, False),
    ]


def test_build_rows_nested_repo_has_no_dir_row():
    # an embedded git repo shows up as "sub/" in both modes, with no files under it
    rows = ap.build_rows([("??", "sub/")], ["sub/"])
    assert rows == [ap.Row("sub/", "U")]


# --- picker state ---

def make_picker() -> ap.AddPicker:
    return ap.AddPicker([
        ap.Row("a.py", "M"),
        ap.Row("new_dir/", "U", is_dir=True),
        ap.Row("new_dir/x.py", "U", indent=1),
        ap.Row("new_dir/y.py", "U", indent=1),
        ap.Row("z.py", "D"),
    ])


def test_move_stays_in_bounds():
    p = make_picker()
    p.move(-1)
    assert p.cursor == 0
    p.move(10)
    assert p.cursor == 4


def test_toggle_file():
    p = make_picker()
    p.toggle()
    assert p.selected == {"a.py"}
    p.toggle()
    assert p.selected == set()


def test_dir_check_mark():
    p = make_picker()
    dir_row = p.rows[1]
    assert p.check_mark(dir_row) == " "

    p.cursor = 2
    p.toggle()
    assert p.check_mark(dir_row) == "-"

    p.cursor = 3
    p.toggle()
    assert p.check_mark(dir_row) == "x"


def test_toggle_dir_selects_all_then_none():
    p = make_picker()
    p.cursor = 1
    p.toggle()
    assert p.selected == {"new_dir/x.py", "new_dir/y.py"}
    p.toggle()
    assert p.selected == set()


def test_toggle_partial_dir_selects_all():
    p = make_picker()
    p.cursor = 2
    p.toggle()
    p.cursor = 1
    p.toggle()
    assert p.selected == {"new_dir/x.py", "new_dir/y.py"}


def test_chosen_collapses_full_dir():
    p = make_picker()
    p.selected = {"a.py", "new_dir/x.py", "new_dir/y.py"}
    assert p.chosen() == ["a.py", "new_dir/"]

    p.selected = {"new_dir/x.py", "z.py"}
    assert p.chosen() == ["new_dir/x.py", "z.py"]


def test_enter_twice_to_confirm():
    p = make_picker()
    p.toggle()

    assert p.press_enter() is None
    assert p.message == "Press enter again to add: a.py"
    assert p.press_enter() == ["a.py"]


def test_enter_nothing_selected():
    p = make_picker()
    assert p.press_enter() is None
    assert p.message == "No files selected"
    assert p.press_enter() is None


@pytest.mark.parametrize("action", ["move", "toggle"])
def test_change_after_first_enter_resets_confirm(action):
    p = make_picker()
    p.selected = {"a.py", "z.py"}
    p.press_enter()

    if action == "move":
        p.move(1)
    else:
        p.toggle()

    assert p.message == ""
    assert p.press_enter() is None  # needs two enters again


def test_list_fragments_text():
    p = make_picker()
    p.selected = {"new_dir/x.py"}
    text = "".join(t for _, t in p.list_fragments())
    assert text.splitlines() == [
        "> [ ] (M) a.py",
        "  [-] (U) new_dir/",
        "    [x] (U) new_dir/x.py",
        "    [ ] (U) new_dir/y.py",
        "  [ ] (D) z.py",
    ]


# --- add command ---

def test_add_with_args(messy_repo, capsys):
    lg.dispatch(["add", "first.txt", "my file ü.txt"])
    assert sorted(staged(messy_repo)) == ["first.txt", "my file ü.txt", "third.txt"]
    assert "added: first.txt my file ü.txt" in capsys.readouterr().out


def test_add_with_picker(messy_repo, monkeypatch, capsys):
    monkeypatch.setattr(ap, "run_picker", lambda picker: ["second.txt", "new_dir/"])
    lg.dispatch(["add"])
    assert sorted(staged(messy_repo)) == ["new_dir/a.py", "new_dir/sub/b.py", "second.txt", "third.txt"]


def test_add_with_picker_from_subdir(messy_repo, monkeypatch):
    # picker paths are repo-root relative, must still work when cwd is a subdir
    monkeypatch.chdir(messy_repo / "new_dir")
    monkeypatch.setattr(ap, "run_picker", lambda picker: ["first.txt", "new_dir/sub/b.py"])
    lg.dispatch(["add"])
    assert sorted(staged(messy_repo)) == ["first.txt", "new_dir/sub/b.py", "third.txt"]


def test_add_picker_paths_are_literal(repo, monkeypatch):
    (repo / "a*.txt").write_text("star")
    (repo / "abc.txt").write_text("abc")
    monkeypatch.setattr(ap, "run_picker", lambda picker: ["a*.txt"])
    lg.dispatch(["add"])
    assert staged(repo) == ["a*.txt"]


def test_add_picker_canceled(messy_repo, monkeypatch, capsys):
    monkeypatch.setattr(ap, "run_picker", lambda picker: None)
    lg.dispatch(["add"])
    assert staged(messy_repo) == ["third.txt"]
    assert "added" not in capsys.readouterr().out


def test_add_nothing_to_add(repo, capsys):
    lg.dispatch(["add"])
    assert "Nothing to add." in capsys.readouterr().out
