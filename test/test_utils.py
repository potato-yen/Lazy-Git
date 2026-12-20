import utils as ut


def test_truncate():
    assert ut._truncate("hello", 10) == "hello"
    assert ut._truncate("hello", 5) == "hello"
    assert ut._truncate("hello world", 6) == "hello…"
    assert ut._truncate("hello", 0) == ""
    assert ut._truncate(None, 5) == ""


def test_fuzzy_in_order():
    assert ut._fuzzy_in_order("", "anything")
    assert ut._fuzzy_in_order("ftr", "feature")
    assert ut._fuzzy_in_order("FTR", "feature")
    assert not ut._fuzzy_in_order("rtf", "feature")
    assert not ut._fuzzy_in_order("x", "feature")


def test_remove_label():
    categorized = ut.remove_label(
        ["origin", "upstream"],
        ["origin/main", "origin/feat/login", "upstream/dev", "ghost/main", "noslash"],
        ["main", "dev"],
    )

    assert categorized == {
        "local": ["main", "dev"],
        "origin": ["main", "feat/login"],
        "upstream": ["dev"],
    }


def test_remove_label_remote_without_branches():
    categorized = ut.remove_label(["origin"], [], [])
    assert categorized == {"local": [], "origin": []}
