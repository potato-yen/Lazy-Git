import time
from typing import Any, Callable, TypeVar

import git_adapter as ga
import setting as st
import utils as ut

T = TypeVar("T")


class TTLCache:
    def __init__(self, ttl_sec: float = st.CACHE_TTL_SEC) -> None:
        self.ttl_sec = float(ttl_sec)
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str, loader: Callable[[], T]) -> T:
        now = time.monotonic()
        hit = self._store.get(key)
        if hit is not None and now - hit[0] < self.ttl_sec:
            return hit[1]

        value = loader()
        self._store[key] = (now, value)
        return value

    def clear(self) -> None:
        self._store.clear()


# shared by completer and pickers
_cache = TTLCache()


def clear() -> None:
    _cache.clear()


def is_git_repo() -> bool:
    return _cache.get("is_git_repo", ga.is_git_repo)


def head_label() -> str | None:
    # prompt asks on every keystroke, don't spawn git each time
    return _cache.get("head_label", ga.head_label)


def remote_names() -> list[str]:
    return _cache.get("remote_names", ga.list_remote_names)


def local_branches() -> list[str]:
    return _cache.get("local_branches", ga.list_local_branches)


def remote_branches() -> list[str]:
    return _cache.get("remote_branches", ga.list_remote_branches)


def labeled_branches() -> list[str]:
    return local_branches() + remote_branches()


def unlabeled_branches() -> dict[str, list[str]]:
    return ut.remove_label(remote_names(), remote_branches(), local_branches())


def commits(limit: int = st.COMMITS_LIMIT) -> list[tuple[str, str]]:
    return _cache.get(f"commits:{limit}", lambda: ga.list_commits(limit))
