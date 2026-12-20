from pathlib import Path

import command as cmd

README = Path(__file__).resolve().parent.parent / "README.md"


def readme_commands() -> list[str]:
    text = README.read_text()
    section = text.split("## Commands", 1)[1]
    block = section.split("```text", 1)[1].split("```", 1)[0]
    return [line.rstrip() for line in block.strip("\n").splitlines()]


def help_commands(capsys) -> list[str]:
    cmd.cmd_help([])
    output = capsys.readouterr().out

    # command lines only: between the title and "Notes:"
    body = output.split("\n", 1)[1].split("Notes:", 1)[0]
    lines = []
    for line in body.strip("\n").splitlines():
        lines.append(line.strip())
    return lines


def test_readme_matches_help(capsys):
    # forgot to update README after changing a command? this fails
    assert readme_commands() == help_commands(capsys)
