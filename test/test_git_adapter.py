from conftest import git, make_commit

import git_adapter as ga


def test_is_git_repo(repo):
    assert ga.is_git_repo() is True


def test_is_git_repo_outside(not_repo):
    assert ga.is_git_repo() is False


def test_list_remote_names(repo):
    assert ga.list_remote_names() == ["origin"]


def test_list_local_branches(repo):
    assert ga.list_local_branches() == ["feature", "main"]


def test_list_remote_branches_skips_head(repo):
    assert ga.list_remote_branches() == ["origin/feature", "origin/main"]


def test_list_branches(repo):
    assert ga.list_branches() == ["feature", "main", "origin/feature", "origin/main"]


def test_list_commits(repo):
    commits = ga.list_commits(10)
    subjects = [subject for _, subject in commits]
    assert subjects == ["third", "second", "first"]

    head = git(repo, "rev-parse", "--short", "HEAD")
    assert commits[0][0] == head


def test_list_commits_limit(repo):
    assert len(ga.list_commits(2)) == 2
    assert ga.list_commits(0) == []


def test_checkout(repo):
    code, _, _ = ga.checkout("feature")
    assert code == 0
    assert git(repo, "branch", "--show-current") == "feature"


def test_checkout_unknown_branch(repo):
    code, _, err = ga.checkout("nope")
    assert code != 0
    assert err


def test_reset(repo):
    target = git(repo, "rev-parse", "HEAD~1")
    code, _, _ = ga.reset(target)
    assert code == 0
    assert git(repo, "rev-parse", "HEAD") == target


def test_status(repo):
    code, out, _ = ga.status()
    assert code == 0
    assert out.startswith("## main...origin/main")


def test_fetch(repo):
    code, _, _ = ga.fetch()
    assert code == 0


def test_push(repo, remote_repo):
    make_commit(repo, "fourth")
    code, _, _ = ga.push("origin", "main")
    assert code == 0
    assert git(remote_repo, "log", "-1", "--format=%s", "main") == "fourth"


def test_pull(repo):
    git(repo, "reset", "--hard", "HEAD~1")
    code, _, _ = ga.pull("origin", "main")
    assert code == 0
    assert git(repo, "log", "-1", "--format=%s") == "third"


def test_not_repo_returns(not_repo):
    assert ga.list_remote_names() == []
    assert ga.list_local_branches() == []
    assert ga.list_remote_branches() == []
    assert ga.list_branches() == []
    assert ga.list_commits(10) == []

    for result in (ga.checkout("main"), ga.reset("HEAD"), ga.status(), ga.fetch(),
                   ga.push("origin", "main"), ga.pull("origin", "main")):
        assert result == (1, "", "Not a git repository.")


def test_checkout_track(repo):
    git(repo, "branch", "-D", "feature")
    code, _, _ = ga.checkout_track("origin/feature")
    assert code == 0
    assert git(repo, "branch", "--show-current") == "feature"


def test_new_branch(repo):
    code, _, _ = ga.new_branch("feat-x")
    assert code == 0
    assert git(repo, "branch", "--show-current") == "feat-x"


def test_new_branch_exists(repo):
    code, _, err = ga.new_branch("feature")
    assert code != 0
    assert "already exists" in err


def test_commit(repo):
    (repo / "new.txt").write_text("hi")
    git(repo, "add", "new.txt")

    code, _, _ = ga.commit("add new")
    assert code == 0
    assert git(repo, "log", "-1", "--format=%s") == "add new"


def test_commit_nothing(repo):
    code, out, _ = ga.commit("empty")
    assert code != 0
    assert "nothing to commit" in out
