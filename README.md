# Lazy-Git

A tiny Git prompt for people who would rather pick than type.

Branches, commits and files come from a menu, so you never have to copy a hash out of `git log` or spell out `feature/that-long-branch-name` again. It is still plain Git underneath, just with less typing.

Not related to [jesseduffield/lazygit](https://github.com/jesseduffield/lazygit). Install both and they will fight over the `lazygit` command.

## Requirements

- Python 3.10 or later
- Git 2.23 or later
- [uv](https://docs.astral.sh/uv/)

## Install and enable

```sh
git clone https://github.com/potato-yen/Lazy-Git.git
cd Lazy-Git
uv tool install -e .
```

That gives you a `lazygit` command. Run it inside any Git repository.

## Usage

```text
$ lazygit
lazygit> checkout              # no branch name? pick one
lazygit> add                   # tick some files, enter twice
lazygit> commit fix the thing
lazygit> push                  # current branch, no questions asked
lazygit> !git log --oneline -3
```

Leave out an argument and Lazy-Git fills the gap for you, with a picker, a prompt or just the current branch. Start a line with `!` to run anything else in your shell.

## Commands

The same list `help` prints:

```text
help                         Show this help
quit                         Exit LazyGit
clear                        Clear the screen
remotes                      List remote names
branches                     List local and remote branches
commits [N]                  List latest N commits (default: 10)
fetch                        git fetch --all --prune
status                       git status -sb
checkout [branch]            git checkout <branch> (no arg opens picker)
new [name]                   git switch -c <name> (no arg asks for name)
add [path...]                git add <path...> (no arg opens file picker)
unstage [path...]            git reset -- <path...> (no arg opens file picker)
commit [message]             git commit -m <message> (no arg asks for message)
reset [sha]                  git reset <sha> (no arg opens picker)
push [remote branch]         git push <remote> <branch> (no arg: current branch, sets upstream if missing)
pull [remote branch]         git pull <remote> <branch> (no arg: current branch from upstream)

!<shell command>             Run a shell command, output goes straight to the terminal
```

## Update

```sh
cd Lazy-Git
git pull
```

It is an editable install, so the next `lazygit` already runs the new code. If dependencies changed, run `uv tool install -e . --reinstall`.

## Uninstall

```sh
uv tool uninstall lazygit
```
