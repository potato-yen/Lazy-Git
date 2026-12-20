from dataclasses import dataclass

from prompt_toolkit.application import Application
from prompt_toolkit.data_structures import Point
from prompt_toolkit.filters import Condition
from prompt_toolkit.formatted_text import StyleAndTextTuples
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import ConditionalContainer, HSplit, Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.styles import Style

import git_adapter as ga
import setting as st


LEGEND = [("U", "untracked"), ("M", "modified"), ("D", "deleted"), ("C", "conflict")]
STAGED_LEGEND = [("A", "added"), ("M", "modified"), ("D", "deleted")]
HELP_TEXT = " ↑/↓ move · space select · enter confirm · esc cancel"

_CONFLICTS = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}

_STYLE = Style.from_dict({
    "cursor": "reverse",
    "status.u": "ansigreen",
    "status.a": "ansigreen",
    "status.m": "ansiyellow",
    "status.d": "ansired",
    "status.c": "ansimagenta",
    "message": "bold",
    "help": "ansibrightblack",
})


def status_letter(xy: str) -> str | None:
    """porcelain XY -> letter shown in picker, None = nothing left to add"""
    if xy == "??":
        return "U"
    if xy in _CONFLICTS:
        return "C"

    y = xy[1]
    if y in "MTR":
        return "M"
    if y == "D":
        return "D"
    if y == "A":  # intent-to-add (git add -N)
        return "U"

    # worktree clean, already staged
    return None


def staged_letter(xy: str) -> str | None:
    """porcelain XY -> letter shown in unstage picker, None = nothing staged"""
    if xy in _CONFLICTS:
        return None

    x = xy[0]
    if x == "A":
        return "A"
    if x in "MT":
        return "M"
    if x == "D":
        return "D"
    return None


@dataclass(frozen=True)
class Row:
    path: str
    status: str
    is_dir: bool = False
    indent: int = 0


def _untracked_parent(path: str, untracked_dirs: list[str]) -> str | None:
    for d in untracked_dirs:
        if path != d and path.startswith(d):
            return d
    return None


def build_rows(changed: list[tuple[str, str]], untracked_dirs: list[str]) -> list[Row]:
    files = []
    for xy, path in changed:
        letter = status_letter(xy)
        if letter is not None:
            files.append((path, letter))
    files.sort()

    rows = []
    opened = set()
    for path, letter in files:
        parent = _untracked_parent(path, untracked_dirs)
        if parent is None:
            rows.append(Row(path, letter))
            continue

        # sorted, so everything under parent comes right after its dir row
        if parent not in opened:
            opened.add(parent)
            rows.append(Row(parent, "U", is_dir=True))
        rows.append(Row(path, letter, indent=1))

    return rows


def load_rows() -> list[Row]:
    return build_rows(ga.list_changed_files(), ga.list_untracked_dirs())


def load_staged_rows() -> list[Row]:
    files = []
    for xy, path in ga.list_staged_files():
        letter = staged_letter(xy)
        if letter is not None:
            files.append((path, letter))
    files.sort()

    # staged new files are tracked now, no untracked dir rows to group under
    return [Row(path, letter) for path, letter in files]


class AddPicker:
    def __init__(self, rows: list[Row], verb: str = "add") -> None:
        self.rows = rows
        self.verb = verb
        self.cursor = 0
        self.selected: set[str] = set()
        self.confirming = False
        self.message = ""

    def children(self, dir_path: str) -> list[str]:
        return [r.path for r in self.rows if r.indent > 0 and r.path.startswith(dir_path)]

    def check_mark(self, row: Row) -> str:
        if not row.is_dir:
            return "x" if row.path in self.selected else " "

        kids = self.children(row.path)
        n = sum(1 for k in kids if k in self.selected)
        if n == 0:
            return " "
        if n == len(kids):
            return "x"
        return "-"

    def _reset_confirm(self) -> None:
        self.confirming = False
        self.message = ""

    def move(self, delta: int) -> None:
        if not self.rows:
            return
        self.cursor = max(0, min(len(self.rows) - 1, self.cursor + delta))
        self._reset_confirm()

    def toggle(self) -> None:
        if not self.rows:
            return

        row = self.rows[self.cursor]
        if row.is_dir:
            kids = self.children(row.path)
            if all(k in self.selected for k in kids):
                self.selected.difference_update(kids)
            else:
                self.selected.update(kids)
        else:
            self.selected ^= {row.path}

        self._reset_confirm()

    def chosen(self) -> list[str]:
        # fully selected dir -> "dir/" instead of every file in it
        result = []
        covered = set()
        for row in self.rows:
            if row.is_dir:
                if self.check_mark(row) == "x":
                    result.append(row.path)
                    covered.update(self.children(row.path))
            elif row.path in self.selected and row.path not in covered:
                result.append(row.path)
        return result

    def press_enter(self) -> list[str] | None:
        """first enter shows what will be added, second enter returns it"""
        chosen = self.chosen()
        if not chosen:
            self.message = "No files selected"
            return None

        if self.confirming:
            return chosen

        self.confirming = True
        self.message = f"Press enter again to {self.verb}: " + " ".join(chosen)
        return None

    def list_fragments(self) -> StyleAndTextTuples:
        out: StyleAndTextTuples = []
        for i, row in enumerate(self.rows):
            here = i == self.cursor
            line_style = "class:cursor" if here else ""

            prefix = ("> " if here else "  ") + "  " * row.indent
            out.append((line_style, f"{prefix}[{self.check_mark(row)}] "))
            out.append((f"{line_style} class:status.{row.status.lower()}", f"({row.status})"))
            out.append((line_style, f" {row.path}"))
            if i < len(self.rows) - 1:
                out.append(("", "\n"))
        return out


def _legend_fragments(legend: list[tuple[str, str]]) -> StyleAndTextTuples:
    out: StyleAndTextTuples = [("", " ")]
    for letter, name in legend:
        out.append((f"class:status.{letter.lower()}", f"({letter})"))
        out.append(("", f" {name}  "))
    return out


def run_picker(picker: AddPicker, legend: list[tuple[str, str]] = LEGEND) -> list[str] | None:
    """full screen (alternate screen, like vi). returns chosen paths or None if canceled"""
    kb = KeyBindings()

    @kb.add("up")
    def _up(event):
        picker.move(-1)

    @kb.add("down")
    def _down(event):
        picker.move(1)

    @kb.add(" ")
    def _toggle(event):
        picker.toggle()

    @kb.add("enter")
    def _enter(event):
        chosen = picker.press_enter()
        if chosen is not None:
            event.app.exit(result=chosen)

    @kb.add("escape", eager=True)
    @kb.add("c-c")
    def _cancel(event):
        event.app.exit(result=None)

    file_list = Window(
        FormattedTextControl(
            picker.list_fragments,
            get_cursor_position=lambda: Point(0, picker.cursor),  # keeps cursor row scrolled into view
            focusable=True,
            show_cursor=False,
        ),
    )
    message = ConditionalContainer(
        Window(
            FormattedTextControl(lambda: [("class:message", " " + picker.message)]),
            wrap_lines=True,
            dont_extend_height=True,
        ),
        filter=Condition(lambda: bool(picker.message)),
    )

    body = HSplit([
        Window(FormattedTextControl(_legend_fragments(legend)), height=1),
        Window(height=1),
        file_list,
        message,
        Window(FormattedTextControl([("class:help", HELP_TEXT)]), height=1),
    ])

    app = Application(
        layout=Layout(body, focused_element=file_list),
        key_bindings=kb,
        style=_STYLE,
        full_screen=True,
    )
    # don't wait 0.5s to tell esc apart from escape sequences
    app.ttimeoutlen = st.ESC_TIMEOUT_SEC
    return app.run()
