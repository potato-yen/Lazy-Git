import subprocess


def command_run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True)


def is_git_repo() -> bool:
    output = command_run(["git", "rev-parse", "--is-inside-work-tree"])
    return output.returncode == 0 and output.stdout.strip() == "true"


def _git(*args: str) -> tuple[int, str, str]:
    if not is_git_repo():
        return (1, "", "Not a git repository.")
    output = command_run(["git", *args])
    return output.returncode, output.stdout, output.stderr


def _git_lines(*args: str) -> list[str]:
    code, out, _ = _git(*args)
    if code != 0:
        return []

    lines = []
    for line in out.splitlines():
        line = line.strip()
        if line:
            lines.append(line)
    return lines


def list_remote_names() -> list[str]:
    return _git_lines("remote")


def list_local_branches() -> list[str]:
    return _git_lines("for-each-ref", "--format=%(refname:short)", "refs/heads")


def list_remote_branches() -> list[str]:
    remote_names = list_remote_names()

    branches = []
    for name in _git_lines("for-each-ref", "--format=%(refname:short)", "refs/remotes"):
        # <remote>/HEAD shows up as "<remote>/HEAD" or just "<remote>" depending on git version
        if name.endswith("/HEAD"):
            continue

        if name in remote_names:
            continue

        branches.append(name)

    return branches


def _status_entries(*args: str) -> list[tuple[str, str]]:
    # -z: no quoting for spaces / unicode, NUL separated
    code, out, _ = _git("status", "--porcelain=v1", "-z", *args)
    if code != 0:
        return []

    entries = []
    tokens = out.split("\0")
    i = 0
    while i < len(tokens):
        token = tokens[i]
        i += 1
        if len(token) < 4:
            continue

        xy, path = token[:2], token[3:]
        entries.append((xy, path))

        # rename / copy: "R  new\0old\0", skip the old path
        if "R" in xy or "C" in xy:
            i += 1
    return entries


def list_changed_files() -> list[tuple[str, str]]:
    """(XY, path) for every changed file, untracked dirs expanded. paths are relative to repo root"""
    return _status_entries("--untracked-files=all")


def list_untracked_dirs() -> list[str]:
    """top-level dirs whose content is all untracked, e.g. "new_dir/" """
    entries = _status_entries("--untracked-files=normal")
    return [path for xy, path in entries if xy == "??" and path.endswith("/")]


def list_staged_files() -> list[tuple[str, str]]:
    """(XY, path) for files with staged changes. renames split into delete + add, so both sides can be unstaged"""
    entries = _status_entries("--untracked-files=no", "--no-renames")
    return [(xy, path) for xy, path in entries if xy[0] not in " ?"]


def list_branches() -> list[str]:
    return list_local_branches() + list_remote_branches()


def list_commits(limit: int) -> list[tuple[str, str]]:
    if limit <= 0:
        return []

    commits = []
    for line in _git_lines("log", "--oneline", "-n", str(limit)):
        sha, _, msg = line.partition(" ")
        commits.append((sha.strip(), msg.strip()))
    return commits


def checkout(branch: str) -> tuple[int, str, str]:
    return _git("checkout", branch)


def checkout_track(remote_branch: str) -> tuple[int, str, str]:
    return _git("checkout", "--track", remote_branch)


def new_branch(name: str) -> tuple[int, str, str]:
    return _git("switch", "-c", name)


def add(paths: list[str], from_root: bool = False) -> tuple[int, str, str]:
    if from_root:
        # paths from git status are relative to repo root, not cwd
        paths = [f":(top,literal){p}" for p in paths]
    return _git("add", "--", *paths)


def unstage(paths: list[str], from_root: bool = False) -> tuple[int, str, str]:
    if from_root:
        paths = [f":(top,literal){p}" for p in paths]
    # reset instead of restore --staged: also works before the first commit
    return _git("reset", "-q", "--", *paths)


def commit(message: str) -> tuple[int, str, str]:
    return _git("commit", "-m", message)


def reset(sha: str) -> tuple[int, str, str]:
    return _git("reset", sha)


def status() -> tuple[int, str, str]:
    return _git("status", "-sb")


def fetch() -> tuple[int, str, str]:
    return _git("fetch", "--all", "--prune")


def current_branch() -> str | None:
    """None on detached HEAD"""
    lines = _git_lines("branch", "--show-current")
    return lines[0] if lines else None


def head_label() -> str | None:
    """branch name, short sha on detached HEAD, None outside a repo"""
    branch = current_branch()
    if branch is not None:
        return branch

    lines = _git_lines("rev-parse", "--short", "HEAD")
    return lines[0] if lines else None


def upstream() -> str | None:
    """upstream of current branch, e.g. "origin/main", None if not set"""
    lines = _git_lines("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    return lines[0] if lines else None


def push_upstream() -> tuple[int, str, str]:
    return _git("push")


def push_set_upstream(remote_name: str, branch: str) -> tuple[int, str, str]:
    return _git("push", "-u", remote_name, branch)


def pull_upstream() -> tuple[int, str, str]:
    return _git("pull")


def push(remote_name: str, branch: str) -> tuple[int, str, str]:
    return _git("push", remote_name, branch)


def pull(remote_name: str, branch: str) -> tuple[int, str, str]:
    return _git("pull", remote_name, branch)
