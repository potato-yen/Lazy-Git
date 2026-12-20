from typing import Iterable

import cache as ca
import setting as st
import utils as ut

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.shortcuts import CompleteStyle


class SimpleCompleter(Completer):
    def __init__(
        self,
        choices: list[tuple[str, str, str]],
        min_chars: int = 0,
        empty_limit: int = st.BRANCHES_EMPTY_LIMIT,
        fuzzy: bool = False,
        meta_max: int = 0,
    ) -> None:
        self.choices = list(choices)
        self.min_chars = int(min_chars)
        self.empty_limit = int(empty_limit)
        self.fuzzy = bool(fuzzy)
        self.meta_max = int(meta_max)

    def get_completions(self, document: Document, complete_event: CompleteEvent) -> Iterable[Completion]:
        text = document.text.strip()

        if text == "":
            if self.min_chars > 0:
                return
            subset = self.choices[: self.empty_limit]
            for value, label, meta in subset:
                meta_out = ut._truncate(meta, self.meta_max) if self.meta_max > 0 else meta
                yield Completion(
                    text=value,
                    start_position=0,
                    display=label,
                    display_meta=meta_out,
                )
            return

        if len(text) < self.min_chars:
            return

        q = text.lower()
        for value, label, meta in self.choices:
            hay = (str(value) + " " + str(label) + " " + str(meta)).lower()

            ok = ut._fuzzy_in_order(q, hay) if self.fuzzy else (q in hay)
            if ok:
                meta_out = ut._truncate(meta, self.meta_max) if self.meta_max > 0 else meta
                yield Completion(
                    text=value,
                    start_position=-len(document.text),
                    display=label,
                    display_meta=meta_out,
                )


def reserve_menu_on_typing(session: PromptSession) -> None:
    # menu can only draw inside reserved lines. reserving all the time makes the
    # idle prompt float mid-screen, so reserve only once something is typed
    def _reserve(buffer) -> None:
        session.reserve_space_for_menu = st.MENU_RESERVE_LINES if buffer.text else 0

    session.reserve_space_for_menu = 0
    session.default_buffer.on_text_changed += _reserve


def _prompt(title: str, completer: Completer | None = None) -> str | None:
    """one-line input. esc / ctrl-c / ctrl-d / empty -> None"""
    canceled = {"v": False}
    kb = KeyBindings()

    @kb.add("escape", eager=True)
    def _cancel(event):
        canceled["v"] = True
        event.app.exit(result="")

    session = PromptSession(key_bindings=kb)
    reserve_menu_on_typing(session)
    # don't wait 0.5s to tell esc apart from escape sequences
    session.app.ttimeoutlen = st.ESC_TIMEOUT_SEC

    try:
        v = session.prompt(
            f"{title}> ",
            completer=completer,
            complete_while_typing=completer is not None,
            complete_style=CompleteStyle.COLUMN,
        ).strip()
    except (KeyboardInterrupt, EOFError):
        # ctrl-c / ctrl-d behaves like esc
        return None

    if canceled["v"]:
        return None
    return v if v else None


def ask_text(title: str) -> str | None:
    return _prompt(title)


def pick_value(
    choices: list[tuple[str, str, str]],
    title: str,
    min_chars: int = 0,
    empty_limit: int = 50,
    fuzzy: bool = False,
    meta_max: int = 0,
) -> str | None:
    if not choices:
        return None

    completer = SimpleCompleter(
        choices,
        min_chars=min_chars,
        empty_limit=empty_limit,
        fuzzy=fuzzy,
        meta_max=meta_max,
    )
    return _prompt(title, completer)


def pick_remote_name(mode: str) -> str | None:
    remote_names = ca.remote_names()
    choices = [(n, n, "") for n in remote_names]
    return pick_value(
        choices,
        mode,
        min_chars=0,
        empty_limit=st.REMOTE_NAMES_EMPTY_LIMIT,
        fuzzy=True,
        meta_max=0,
    )


def pick_labeled_branch(mode: str) -> str | None:
    branches = ca.labeled_branches()
    choices = [(b, b, "") for b in branches]
    return pick_value(
        choices,
        mode,
        min_chars=0,
        empty_limit=st.BRANCHES_EMPTY_LIMIT,
        fuzzy=True,
        meta_max=0,
    )


def pick_commit(limit: int = st.COMMITS_LIMIT) -> str | None:
    commits = ca.commits(limit)
    choices = [(sha, sha, ut._truncate(subject, st.COMMIT_SUBJECT_MAX)) for sha, subject in commits]

    return pick_value(
        choices,
        "reset",
        min_chars=0,
        empty_limit=st.COMMITS_EMPTY_LIMIT_PICKER,
        fuzzy=True,
        meta_max=st.COMMIT_SUBJECT_MAX,
    )
