from dataclasses import dataclass
from typing import Callable

import add_picker as ap
import git_adapter as ga
import ui_picker as ui
import setting as st


@dataclass(frozen=True)
class Command:
    name: str
    usage: str
    summary: str
    handler: Callable[[list[str]], bool | None]  # return False to quit
    needs_repo: bool = True


# single source of truth for help / completion / dispatch
COMMANDS: dict[str, Command] = {}


def command(name: str, usage: str, summary: str, needs_repo: bool = True):
    def register(fn):
        COMMANDS[name] = Command(name, usage, summary, fn, needs_repo)
        return fn
    return register


def _print_result(result: tuple[int, str, str]) -> None:
    # git writes progress / "Switched to branch" to stderr even on success,
    # and conflicts to stdout on failure, so show both (stderr first, like a terminal)
    _, out, err = result
    for text in (err, out):
        if text.strip():
            print(text.rstrip())


def _one_arg_or_pick(args: list[str], usage: str, pick: Callable[[], str | None]) -> str | None:
    if len(args) == 0:
        return pick()

    if len(args) == 1 and args[0].strip():
        return args[0].strip()

    print(f"usage: {usage}")
    return None


def _remote_and_branch(args: list[str], mode: str) -> tuple[str, str] | None:
    if len(args) == 2 and args[0].strip() and args[1].strip():
        return args[0].strip(), args[1].strip()

    print(f"usage: {mode} [<remote> <branch>]")
    return None


def _default_remote(mode: str) -> str | None:
    names = ga.list_remote_names()
    if not names:
        print("No remote configured.")
        return None

    if "origin" in names:
        return "origin"
    if len(names) == 1:
        return names[0]
    return ui.pick_remote_name(mode)


def _push_current() -> None:
    branch = ga.current_branch()
    if branch is None:
        print("Not on a branch (detached HEAD).")
        return

    if ga.upstream() is not None:
        _print_result(ga.push_upstream())
        return

    # first push of a new branch: create it on remote and set upstream
    remote = _default_remote("push")
    if remote is None:
        return
    _print_result(ga.push_set_upstream(remote, branch))


def _pull_current() -> None:
    if ga.current_branch() is None:
        print("Not on a branch (detached HEAD).")
        return

    if ga.upstream() is None:
        print("no upstream, use: pull <remote> <branch>")
        return

    _print_result(ga.pull_upstream())


@command("help", usage="help", summary="Show this help", needs_repo=False)
def cmd_help(args: list[str]) -> None:
    lines = ["Lazy-Git (REPL) commands:"]
    for c in COMMANDS.values():
        lines.append(f"  {c.usage:<29}{c.summary}")

    lines += [
        "",
        f"  {'!<shell command>':<29}Run a shell command, output goes straight to the terminal",
        "",
        "Notes:",
        "  - Empty input is ignored.",
        "  - Unknown command prints a hint to use 'help'.",
        "  - If not in a git repository, git-related commands will print: Not a git repository.",
        "",
    ]
    print("\n".join(lines))


@command("quit", usage="quit", summary="Exit Lazy-Git", needs_repo=False)
def cmd_quit(args: list[str]) -> bool:
    return False


@command("clear", usage="clear", summary="Clear the screen", needs_repo=False)
def cmd_clear(args: list[str]) -> None:
    try:
        print("\033[2J\033[H", end="", flush=True)
    except Exception:
        import os
        os.system("cls" if os.name == "nt" else "clear")


@command("remotes", usage="remotes", summary="List remote names")
def cmd_remotes(args: list[str]) -> None:
    names = ga.list_remote_names()
    for name in names:
        print(name)


@command("branches", usage="branches", summary="List local and remote branches")
def cmd_branches(args: list[str]) -> None:
    local_branches = ga.list_local_branches()
    remote_branches = ga.list_remote_branches()

    # separator as wide as the longest line
    width = max(len(line) for line in ["Remote branches:", *local_branches, *remote_branches])

    print("Local branches:")
    for local_branch in local_branches:
        print(local_branch)

    print(f"{st.SEPARATOR_COLOR}{'=' * width}{st.COLOR_RESET}")

    print("Remote branches:")
    for remote_branch in remote_branches:
        print(remote_branch)


@command("commits", usage="commits [N]", summary=f"List latest N commits (default: {st.COMMITS_PRINT_DEFAULT})")
def cmd_commits(args: list[str]) -> None:
    n = st.COMMITS_PRINT_DEFAULT
    if len(args) >= 1:
        try:
            n = int(args[0])
            if n <= 0:
                raise ValueError
        except ValueError:
            print("usage: commits [N]")
            return

    for sha, subject in ga.list_commits(n):
        print(f"{sha} {subject}")


@command("fetch", usage="fetch", summary="git fetch --all --prune")
def cmd_fetch(args: list[str]) -> None:
    _print_result(ga.fetch())


@command("status", usage="status", summary="git status -sb")
def cmd_status(args: list[str]) -> None:
    _print_result(ga.status())


@command("checkout", usage="checkout [branch]", summary="git checkout <branch> (no arg opens picker)")
def cmd_checkout(args: list[str]) -> None:
    target = _one_arg_or_pick(args, "checkout [branch]", lambda: ui.pick_labeled_branch("checkout"))
    if target is None:
        return

    # origin/foo -> local foo, instead of a detached HEAD
    if target not in ga.list_local_branches() and target in ga.list_remote_branches():
        _, _, name = target.partition("/")
        if name in ga.list_local_branches():
            target = name
        else:
            _print_result(ga.checkout_track(target))
            return

    _print_result(ga.checkout(target))


@command("new", usage="new [name]", summary="git switch -c <name> (no arg asks for name)")
def cmd_new(args: list[str]) -> None:
    name = _one_arg_or_pick(args, "new [name]", lambda: ui.ask_text("new branch"))
    if name is None:
        return

    _print_result(ga.new_branch(name))


@command("add", usage="add [path...]", summary="git add <path...> (no arg opens file picker)")
def cmd_add(args: list[str]) -> None:
    if len(args) > 0:
        paths = args
        result = ga.add(paths)
    else:
        rows = ap.load_rows()
        if not rows:
            print("Nothing to add.")
            return

        paths = ap.run_picker(ap.AddPicker(rows))
        if paths is None:
            return
        result = ga.add(paths, from_root=True)

    _print_result(result)
    if result[0] == 0:
        # git add is silent on success
        print("added: " + " ".join(paths))


@command("unstage", usage="unstage [path...]", summary="git reset -- <path...> (no arg opens file picker)")
def cmd_unstage(args: list[str]) -> None:
    if len(args) > 0:
        paths = args
        result = ga.unstage(paths, from_root=False)
    else:
        rows = ap.load_staged_rows()
        if not rows:
            print("Nothing to unstage.")
            return

        paths = ap.run_picker(ap.AddPicker(rows, verb="unstage"), legend=ap.STAGED_LEGEND)
        if paths is None:
            return
        result = ga.unstage(paths, from_root=True)

    _print_result(result)
    if result[0] == 0:
        # reset -q is silent on success
        print("unstaged: " + " ".join(paths))


@command("commit", usage="commit [message]", summary="git commit -m <message> (no arg asks for message)")
def cmd_commit(args: list[str]) -> None:
    if len(args) == 0:
        message = ui.ask_text("commit message")
        if message is None:
            return
    else:
        # commit fix typo  ->  "fix typo", no quotes needed
        message = " ".join(args)

    _print_result(ga.commit(message))


@command("reset", usage="reset [sha]", summary="git reset <sha> (no arg opens picker)")
def cmd_reset(args: list[str]) -> None:
    target = _one_arg_or_pick(args, "reset [sha]", ui.pick_commit)
    if target is None:
        return

    _print_result(ga.reset(target))


@command("push", usage="push [remote branch]", summary="git push <remote> <branch> (no arg: current branch, sets upstream if missing)")
def cmd_push(args: list[str]) -> None:
    if len(args) == 0:
        _push_current()
        return

    picked = _remote_and_branch(args, "push")
    if picked is None:
        return

    remote, branch = picked
    _print_result(ga.push(remote, branch))


@command("pull", usage="pull [remote branch]", summary="git pull <remote> <branch> (no arg: current branch from upstream)")
def cmd_pull(args: list[str]) -> None:
    if len(args) == 0:
        _pull_current()
        return

    picked = _remote_and_branch(args, "pull")
    if picked is None:
        return

    remote, branch = picked
    _print_result(ga.pull(remote, branch))
