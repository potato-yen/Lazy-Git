from typing import Callable, Iterable

import cache as ca
import command as cmd
import setting as st
import utils as ut

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document
from prompt_toolkit.shortcuts import CompleteStyle


_COMMAND_META = {
    "help": "Show help",
    "quit": "Exit LazyGit",
    "clear": "Clear the screen",
    "remotes": "List remote names",
    "branches": "List all branches",
    "commits": "List commits (commits [N])",
    "checkout": "git checkout [branch] (picker if no arg)",
    "reset": "git reset [sha] (picker if no arg)",
    "status": "git status -sb",
    "fetch": "git fetch --all --prune",
    "push": "git push <remote> <branch> (picker if no arg)",
    "pull": "git pull <remote> <branch> (picker if no arg)",
}


def _yield_items(
    *,
    items: list[tuple[str, str, str]],  # (text, display, meta)
    query: str,
    empty_limit: int,
    fuzzy_fn: Callable[[str, str], bool],
) -> Iterable[Completion]:
    if query == "":
        for text, disp, meta in items[:empty_limit]:
            yield Completion(text=text, start_position=0, display=disp, display_meta=meta)
        return

    q = query.lower()
    for text, disp, meta in items:
        hay = f"{disp} {text} {meta}"
        if fuzzy_fn(q, hay):
            yield Completion(text=text, start_position=-len(query), display=disp, display_meta=meta)


def _arg_index(parts: list[str], stripped: str) -> int:
    if len(parts) <= 1:
        return 0
    return (len(parts) - 1) if stripped.endswith(" ") else (len(parts) - 2)


class LazyGitCompleter(Completer):
    def get_completions(self, document: Document, complete_event: CompleteEvent) -> Iterable[Completion]:
        text = document.text_before_cursor
        stripped = text.lstrip()

        if stripped == "":
            for name, meta in _COMMAND_META.items():
                yield Completion(text=name, start_position=0, display=name, display_meta=meta)
            return

        parts = stripped.split()
        first = parts[0]

        # command completion
        if len(parts) == 1 and not stripped.endswith(" "):
            word = parts[0]
            for name, meta in _COMMAND_META.items():
                if name.startswith(word):
                    yield Completion(text=name, start_position=-len(word), display=name, display_meta=meta)
            return

        # checkout:
        if first == "checkout":
            if not ca.is_git_repo():
                return

            query = document.get_word_before_cursor(WORD=True)
            locals_ = ca.local_branches()
            remotes = ca.remote_branches()

            items: list[tuple[str, str, str]] = [(b, b, "local") for b in locals_]
            for full in remotes:
                if "/" not in full:
                    continue
                remote, name = full.split("/", 1)
                items.append((full, name, remote))

            yield from _yield_items(
                items=items,
                query=query,
                empty_limit=st.BRANCHES_EMPTY_LIMIT,
                fuzzy_fn=ut._fuzzy_in_order,
            )
            return

        # reset
        if first == "reset":
            if not ca.is_git_repo():
                return

            query = document.get_word_before_cursor(WORD=True)
            commits = ca.commits(st.COMMITS_LIMIT)

            items: list[tuple[str, str, str]] = [
                (sha, sha, ut._truncate(subject, st.COMMIT_SUBJECT_MAX))
                for sha, subject in commits
            ]

            yield from _yield_items(
                items=items,
                query=query,
                empty_limit=st.COMMITS_EMPTY_LIMIT_REPL,
                fuzzy_fn=ut._fuzzy_in_order,
            )
            return

        # push / pull
        if first in ("push", "pull"):
            if not ca.is_git_repo():
                return

            if len(parts) > 3:
                return

            arg_i = _arg_index(parts, stripped)
            query = document.get_word_before_cursor(WORD=True)

            # arg0: remote
            if arg_i == 0:
                names = ca.remote_names()
                items = [(n, n, "remote") for n in names]
                yield from _yield_items(
                    items=items,
                    query=query,
                    empty_limit=st.REMOTE_NAMES_EMPTY_LIMIT,
                    fuzzy_fn=ut._fuzzy_in_order,
                )
                return

            # arg1: branch (depends on remote)
            if arg_i == 1:
                remote = parts[1] if len(parts) >= 2 else ""
                by_remote = ca.unlabeled_branches()
                branches = by_remote.get(remote, [])
                items = [(b, b, remote) for b in branches]
                yield from _yield_items(
                    items=items,
                    query=query,
                    empty_limit=st.BRANCHES_EMPTY_LIMIT,
                    fuzzy_fn=ut._fuzzy_in_order,
                )
                return


def dispatch(tokens: list[str]) -> bool:
    if not tokens:
        return True

    name, args = tokens[0], tokens[1:]

    if name == "quit":
        return False

    table = {
        "help": cmd.cmd_help,
        "remotes": cmd.cmd_remotes,
        "branches": cmd.cmd_branches,
        "commits": cmd.cmd_commits,
        "checkout": cmd.cmd_checkout,
        "reset": cmd.cmd_reset,
        "clear": cmd.cmd_clear,
        "status": cmd.cmd_status,
        "fetch": cmd.cmd_fetch,
        "push": cmd.cmd_push,
        "pull": cmd.cmd_pull,
    }

    handler = table.get(name)
    if handler is None:
        print("unknown command. type 'help'")
        return True

    handler(args)
    # any command may change repo state
    ca.clear()
    return True


def parse_line(line: str) -> list[str]:
    return line.strip().split()


def repl_loop() -> int:
    completer = LazyGitCompleter()
    session = PromptSession(
        completer=completer,
        complete_while_typing=True,
        complete_style=CompleteStyle.COLUMN,
    )

    while True:
        try:
            line = session.prompt("lazygit> ")
        except (EOFError, KeyboardInterrupt):
            return 0

        tokens = parse_line(line)
        if dispatch(tokens) is False:
            return 0


if __name__ == "__main__":
    raise SystemExit(repl_loop())
