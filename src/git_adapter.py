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


def commit(message: str) -> tuple[int, str, str]:
    return _git("commit", "-m", message)


def reset(sha: str) -> tuple[int, str, str]:
    return _git("reset", sha)


def status() -> tuple[int, str, str]:
    return _git("status", "-sb")


def fetch() -> tuple[int, str, str]:
    return _git("fetch", "--all", "--prune")


def push(remote_name: str, branch: str) -> tuple[int, str, str]:
    return _git("push", remote_name, branch)


def pull(remote_name: str, branch: str) -> tuple[int, str, str]:
    return _git("pull", remote_name, branch)
