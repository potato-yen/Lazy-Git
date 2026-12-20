from conftest import git

import cache as ca


class Counter:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self) -> int:
        self.calls += 1
        return self.calls


def test_ttl_cache_hit():
    cache = ca.TTLCache(ttl_sec=60)
    loader = Counter()

    assert cache.get("k", loader) == 1
    assert cache.get("k", loader) == 1
    assert loader.calls == 1


def test_ttl_cache_expired(monkeypatch):
    now = {"t": 100.0}
    monkeypatch.setattr(ca.time, "monotonic", lambda: now["t"])

    cache = ca.TTLCache(ttl_sec=2)
    loader = Counter()

    assert cache.get("k", loader) == 1
    now["t"] += 1.9
    assert cache.get("k", loader) == 1
    now["t"] += 0.2
    assert cache.get("k", loader) == 2


def test_ttl_cache_keys_and_clear():
    cache = ca.TTLCache(ttl_sec=60)
    loader = Counter()

    assert cache.get("a", loader) == 1
    assert cache.get("b", loader) == 2

    cache.clear()
    assert cache.get("a", loader) == 3


def test_cached_git_data(repo):
    assert ca.is_git_repo() is True
    assert ca.remote_names() == ["origin"]
    assert ca.local_branches() == ["feature", "main"]
    assert ca.remote_branches() == ["origin/feature", "origin/main"]
    assert ca.labeled_branches() == ["feature", "main", "origin/feature", "origin/main"]
    assert ca.unlabeled_branches() == {"local": ["feature", "main"], "origin": ["feature", "main"]}
    assert [subject for _, subject in ca.commits(2)] == ["third", "second"]


def test_dispatch_clears_cache(repo):
    import lazygit as lg

    assert ca.local_branches() == ["feature", "main"]
    git(repo, "branch", "new-one")
    assert ca.local_branches() == ["feature", "main"]  # still cached

    lg.dispatch(["status"])
    assert ca.local_branches() == ["feature", "main", "new-one"]
