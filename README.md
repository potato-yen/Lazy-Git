# Lazy-Git

A tiny Git prompt for people who would rather pick than type.

Branches, commits and files come from a menu, so you never have to copy a hash out of `git log` or spell out `feature/that-long-branch-name` again. It is still plain Git underneath, just with less typing.

Not related to [jesseduffield/lazygit](https://github.com/jesseduffield/lazygit). The dash is how you tell them apart.

## Requirements

- Git 2.23 or later
- [Homebrew](https://brew.sh/), or Python 3.10+ and [uv](https://docs.astral.sh/uv/) to install from source

## Install and enable

```sh
brew install potato-yen/tap/lazy-git
```

That gives you a `lazy-git` command. Run it inside any Git repository.

Want to tinker with it? Install from source instead. It is an editable install, so your changes show up the next time you run `lazy-git`:

```sh
git clone https://github.com/potato-yen/Lazy-Git.git
cd Lazy-Git
uv tool install -e .
```

## Usage

```text
$ lazy-git
lazy-git> checkout              # no branch name? pick one
lazy-git> add                   # tick some files, enter twice
lazy-git> commit fix the thing
lazy-git> push                  # current branch, no questions asked
lazy-git> !git log --oneline -3
```

Leave out an argument and Lazy-Git fills the gap for you, with a picker, a prompt or just the current branch. Start a line with `!` to run anything else in your shell.

## Commands

The same list `help` prints:

```text
help                         Show this help
quit                         Exit Lazy-Git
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
brew update
brew upgrade lazy-git
```

From source, run `git pull` in your clone. If dependencies changed, also run `uv tool install -e . --reinstall`.

## Uninstall

```sh
brew uninstall lazy-git
```

From source, run `uv tool uninstall lazy-git`.
