import uuid

import pytest

B = "/bookmarks"


def add(user, url="https://example.com/a", title="A", expect=201, **kw):
    return user("POST", B, expect, json={"url": url, "title": title, **kw})


def titles(user, **params):
    return [b["title"] for b in user("GET", B, 200, params=params)["items"]]


def test_create_returns_all_fields(ana):
    b = add(ana, title="  Hello ", notes="n")
    assert set(b) >= {"id", "url", "title", "notes", "tags", "is_archived", "created_at", "updated_at"}
    assert (b["title"], b["notes"], b["tags"], b["is_archived"]) == ("Hello", "n", [], False)
    assert add(ana, url="https://example.com/2")["notes"] is None


def test_url_is_trimmed_but_otherwise_kept_as_sent(ana):
    b = add(ana, url="  HTTPS://Example.COM/Path/?b=2&a=1#frag ")
    assert b["url"] == "HTTPS://Example.COM/Path/?b=2&a=1#frag"
    assert add(ana, url="https://example.org")["url"] == "https://example.org"


@pytest.mark.parametrize("url", ["", "ftp://example.com/x", "example.com", "https://example.com/" + "a" * 2040, None])
def test_bad_url_rejected(ana, url):
    add(ana, url=url, expect=422)


@pytest.mark.parametrize("title,ok", [("", 422), ("   ", 422), ("x" * 201, 422), (" " + "x" * 200 + " ", 201)])
def test_title_length_is_measured_after_trimming(ana, title, ok):
    add(ana, title=title, expect=ok)


def test_notes_limit(ana):
    add(ana, notes="x" * 2001, expect=422)
    add(ana, notes="x" * 2000)


def test_tags_are_cleaned_and_deduplicated_in_order(ana):
    assert add(ana, tags=[" Python ", "web", "PYTHON", "Web", "a b"])["tags"] == ["python", "web", "a b"]


def test_ten_tag_limit_applies_after_deduplication(ana):
    ten = [f"t{i}" for i in range(10)]
    assert add(ana, tags=ten + ["T0", " t1 "])["tags"] == ten
    add(ana, url="https://example.com/b", tags=ten + ["t10"], expect=422)


@pytest.mark.parametrize("tag,ok", [("", 422), ("  ", 422), ("x" * 31, 422), ("  " + "x" * 30 + "  ", 201)])
def test_tag_length_is_measured_after_trimming(ana, tag, ok):
    add(ana, tags=[tag], expect=ok)


@pytest.mark.parametrize(
    "first,second",
    [
        ("https://example.com/a", "HTTPS://EXAMPLE.com/a"),
        ("https://example.com/a", "https://example.com/a#top"),
        ("https://example.com/a", "https://example.com/a/"),
        ("https://example.com", "https://example.com/"),
        ("https://example.com/a?x=1", "https://example.com/a/?x=1#z"),
    ],
)
def test_equivalent_urls_conflict(ana, first, second):
    add(ana, url=first)
    add(ana, url=second, expect=409)


@pytest.mark.parametrize(
    "first,second",
    [
        ("https://example.com/a", "https://example.com/A"),
        ("https://example.com/a?q=x", "https://example.com/a?q=X"),
        ("https://example.com/a", "http://example.com/a"),
        ("https://example.com/a", "https://example.com/a//"),
        ("https://example.com/a?u=b", "https://example.com/a?u=b/"),
    ],
)
def test_different_urls_do_not_conflict(ana, first, second):
    add(ana, url=first)
    add(ana, url=second)


def test_archived_bookmark_still_blocks_duplicates(ana):
    b = add(ana)
    ana("PATCH", f"{B}/{b['id']}", 200, json={"is_archived": True})
    add(ana, expect=409)


def test_other_users_and_deleted_bookmarks_do_not_block(ana, ben):
    b = add(ana)
    add(ben)
    ana("DELETE", f"{B}/{b['id']}", 204)
    add(ana)


def test_list_is_newest_first_and_paged_with_full_total(ana):
    for i in range(5):
        add(ana, url=f"https://example.com/{i}", title=f"t{i}")
    page = ana("GET", B, 200, params={"skip": 1, "limit": 2})
    assert [b["title"] for b in page["items"]] == ["t3", "t2"]
    assert (page["total"], page["skip"], page["limit"]) == (5, 1, 2)
    default = ana("GET", B, 200)
    assert (default["skip"], default["limit"]) == (0, 20)


@pytest.mark.parametrize("params", [{"skip": -1}, {"limit": 0}, {"limit": 101}, {"archived": "maybe"}])
def test_bad_list_parameters(ana, params):
    ana("GET", B, 422, params=params)


def test_tag_filter_needs_every_tag(ana):
    add(ana, url="https://e.com/1", title="both", tags=["python", "web"])
    add(ana, url="https://e.com/2", title="one", tags=["python"])
    add(ana, url="https://e.com/3", title="longer", tags=["python3", "web"])
    assert titles(ana, tag="python") == ["one", "both"]
    assert titles(ana, tag=[" PYTHON ", "Web"]) == ["both"]


def test_tag_filter_with_special_characters(ana):
    add(ana, url="https://e.com/1", title="quote", tags=['say "hi"', "c%"])
    add(ana, url="https://e.com/2", title="plain", tags=["cx", "café"])
    assert titles(ana, tag="c%") == ["quote"]
    assert titles(ana, tag='say "hi"') == ["quote"]
    assert titles(ana, tag="café") == ["plain"]


def test_search_title_and_notes_ignoring_case(ana):
    add(ana, url="https://e.com/1", title="Learn FastAPI")
    add(ana, url="https://e.com/2", title="Other", notes="about fastapi too")
    add(ana, url="https://e.com/fastapi", title="Third")
    assert titles(ana, q="FASTapi") == ["Other", "Learn FastAPI"]


@pytest.mark.parametrize("q,expected", [("100%", ["100% sure"]), ("a_b", ["a_b"]), ("\\", ["back\\slash"])])
def test_search_is_literal(ana, q, expected):
    for i, t in enumerate(["100% sure", "1000 things", "a_b", "axb", "back\\slash"]):
        add(ana, url=f"https://e.com/{i}", title=t)
    assert titles(ana, q=q) == expected


def test_archived_filter_and_combined_total(ana):
    a = add(ana, url="https://e.com/1", title="old", tags=["x"])
    add(ana, url="https://e.com/2", title="new", tags=["x"])
    ana("PATCH", f"{B}/{a['id']}", 200, json={"is_archived": True})
    assert titles(ana) == ["new"]
    assert titles(ana, archived="false") == ["new"]
    assert titles(ana, archived="true") == ["old"]
    assert titles(ana, archived="all") == ["new", "old"]
    r = ana("GET", B, 200, params={"archived": "all", "tag": "x", "q": "o", "limit": 1})
    assert r["total"] == 1


def test_patch_changes_only_what_is_sent(ana):
    b = add(ana, title="A", notes="keep", tags=["x"])
    p = ana("PATCH", f"{B}/{b['id']}", 200, json={"title": " B "})
    assert (p["title"], p["notes"], p["tags"], p["url"]) == ("B", "keep", ["x"], b["url"])
    assert ana("GET", f"{B}/{b['id']}", 200)["title"] == "B"
    assert p["created_at"][:19] == b["created_at"][:19]


def test_patch_null_clears_notes_only(ana):
    b = add(ana, notes="n", tags=["x"])
    assert ana("PATCH", f"{B}/{b['id']}", 200, json={"notes": None})["notes"] is None
    for field in ("url", "title", "tags", "is_archived"):
        ana("PATCH", f"{B}/{b['id']}", 422, json={field: None})


def test_patch_follows_create_rules(ana):
    b = add(ana)
    path = f"{B}/{b['id']}"
    assert ana("PATCH", path, 200, json={"tags": ["B", "b ", "a"]})["tags"] == ["b", "a"]
    assert ana("PATCH", path, 200, json={"tags": []})["tags"] == []
    for bad in ({"title": "  "}, {"url": "nope"}, {"tags": [""]}, {"notes": "x" * 2001}):
        ana("PATCH", path, 422, json=bad)


def test_patch_url_duplicate_rule(ana):
    a = add(ana, url="https://e.com/1")
    add(ana, url="https://e.com/2")
    path = f"{B}/{a['id']}"
    ana("PATCH", path, 409, json={"url": "https://E.com/2/"})
    assert ana("PATCH", path, 200, json={"url": "https://e.com/1/#x"})["url"] == "https://e.com/1/#x"
    ana("PATCH", path, 200, json={"url": "https://e.com/3"})
    add(ana, url="https://e.com/1")
    add(ana, url="https://e.com/3", expect=409)


def test_delete_then_gone(ana):
    b = add(ana)
    ana("DELETE", f"{B}/{b['id']}", 204)
    ana("GET", f"{B}/{b['id']}", 404)
    ana("DELETE", f"{B}/{b['id']}", 404)


def test_other_users_bookmarks_are_invisible(ana, ben):
    b = add(ana, tags=["secret"])
    path = f"{B}/{b['id']}"
    ben("GET", path, 404)
    ben("PATCH", path, 404, json={"title": "x"})
    ben("DELETE", path, 404)
    assert ben("GET", B, 200)["total"] == 0
    assert ben("GET", f"{B}/tags", 200) == []
    ana("GET", f"{B}/{uuid.uuid4()}", 404)


def test_tag_counts_order_and_archived(ana):
    add(ana, url="https://e.com/1", tags=["b", "a", "z"])
    add(ana, url="https://e.com/2", tags=["z"])
    c = add(ana, url="https://e.com/3", tags=["z", "a", "a", "hidden"])
    ana("PATCH", f"{B}/{c['id']}", 200, json={"is_archived": True})
    assert ana("GET", f"{B}/tags", 200) == [
        {"tag": "z", "count": 2}, {"tag": "a", "count": 1}, {"tag": "b", "count": 1},
    ]


@pytest.mark.parametrize("method,path", [("GET", ""), ("POST", ""), ("GET", "/tags"), ("GET", f"/{uuid.uuid4()}"), ("DELETE", f"/{uuid.uuid4()}")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + B + path).status_code == 401


def test_existing_auth_still_works(ana):
    assert ana("GET", "/auth/me", 200)["email"] == "ana@example.com"
    ana("POST", "/auth/register", 409, json={"email": "ana@example.com", "password": "ValidPass1"})


def test_works_on_migrated_database(migrated):
    migrated("""
b = ana("POST", "/bookmarks", 201, json={"url": "https://e.com", "title": "t", "tags": ["x"], "notes": "n"})
ana("PATCH", "/bookmarks/" + b["id"], 200, json={"is_archived": True})
assert ana("GET", "/bookmarks", 200, params={"archived": "all", "tag": "x"})["total"] == 1
ana("POST", "/bookmarks", 409, json={"url": "https://e.com/", "title": "t"})
ben("POST", "/bookmarks", 201, json={"url": "https://e.com", "title": "t"})
ana("DELETE", "/bookmarks/" + b["id"], 204)
""")
