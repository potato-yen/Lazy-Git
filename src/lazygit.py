import os
import shlex
import subprocess
from typing import Callable, Iterable

import cache as ca
import command as cmd
import setting as st
import ui_picker as ui
import utils as ut

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.shortcuts import CompleteStyle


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
            for name, c in cmd.COMMANDS.items():
                yield Completion(text=name, start_position=0, display=name, display_meta=c.summary)
            return

        # shell mode, nothing to complete
        if stripped.startswith("!"):
            return

        parts = stripped.split()
        first = parts[0]

        # command completion
        if len(parts) == 1 and not stripped.endswith(" "):
            word = parts[0]
            for name, c in cmd.COMMANDS.items():
                if name.startswith(word):
                    yield Completion(text=name, start_position=-len(word), display=name, display_meta=c.summary)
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

    command = cmd.COMMANDS.get(name)
    if command is None:
        print("unknown command. type 'help'")
        return True

    if command.needs_repo and not ca.is_git_repo():
        print("Not a git repository.")
        return True

    try:
        keep_going = command.handler(args)
    except KeyboardInterrupt:
        # ctrl-c stops the running command, not the whole REPL
        print("canceled")
        keep_going = True
    finally:
        # any command may change repo state
        ca.clear()
    return keep_going is not False


def run_shell(command_line: str) -> None:
    command_line = command_line.strip()
    if not command_line:
        return

    # no capture: colors, pager, vim... all work like a normal terminal
    shell = os.environ.get("SHELL") or "/bin/sh"
    try:
        subprocess.run([shell, "-c", command_line])
    except KeyboardInterrupt:
        print("canceled")
    finally:
        ca.clear()


def handle_line(line: str) -> bool:
    stripped = line.strip()
    if stripped.startswith("!"):
        run_shell(stripped[1:])
        return True

    # commit message is free text, can't / don't should not hit shlex
    parts = stripped.split(maxsplit=1)
    if len(parts) == 2 and parts[0] == "commit":
        return dispatch(["commit", unquote(parts[1])])

    return dispatch(parse_line(line))


def unquote(text: str) -> str:
    # commit "fix bug" -> fix bug, like it used to be with shlex
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def prompt_message(text: str) -> ANSI:
    if text.lstrip().startswith("!"):
        return ANSI(f"{st.SHELL_PROMPT_COLOR}shell>{st.COLOR_RESET} ")
    branch = ca.head_label()
    if branch is None:
        return ANSI(f"{st.PROMPT_COLOR}lazy-git>{st.COLOR_RESET} ")

    # lazy-git (main)>, long names cut so the prompt stays short
    branch = ut._truncate(branch, st.BRANCH_PROMPT_MAX)
    output = f"{st.PROMPT_COLOR}lazy-git{st.COLOR_RESET} "
    output += f"{st.BRANCH_COLOR}({branch}){st.COLOR_RESET}"
    output += f"{st.PROMPT_COLOR}>{st.COLOR_RESET} "
    return ANSI(output)


def parse_line(line: str) -> list[str]:
    # shell-like split, so "my file.py" stays one arg
    try:
        return shlex.split(line)
    except ValueError as e:
        print(f"parse error: {e}")
        return []


def repl_loop() -> int:
    completer = LazyGitCompleter()
    session = PromptSession(
        completer=completer,
        complete_while_typing=True,
        complete_style=CompleteStyle.COLUMN,
    )

    ui.reserve_menu_on_typing(session)

    while True:
        session.reserve_space_for_menu = 0
        try:
            # re-evaluated on every keystroke, so typing "!" flips it to shell>
            line = session.prompt(lambda: prompt_message(session.default_buffer.text))
        except (EOFError, KeyboardInterrupt):
            return 0

        if handle_line(line) is False:
            return 0


if __name__ == "__main__":
    raise SystemExit(repl_loop())
