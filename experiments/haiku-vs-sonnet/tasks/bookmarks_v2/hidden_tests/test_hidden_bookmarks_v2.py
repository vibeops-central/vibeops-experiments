import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

B, F = "/bookmarks", "/bookmark-folders"


def add(user, n="1", title="A", expect=201, **kw):
    """`n` is a full URL or the last part of one."""
    url = n if n is None or ":" in str(n) else f"https://e.com/{n}"
    return user("POST", B, expect, json={"url": url, "title": title, **kw})


def patch(user, b, expect=200, **kw):
    return user("PATCH", f"{B}/{b['id']}", expect, json=kw)


def drop(user, b, expect=204):
    return user("DELETE", f"{B}/{b['id']}", expect)


def titles(user, **params):
    return [b["title"] for b in user("GET", B, 200, params=params)["items"]]


def folder(user, name, parent=None, expect=201):
    return user("POST", F, expect, json={"name": name, "parent_id": parent and parent["id"]})


def move(user, f, parent, expect=200):
    return user("PATCH", f"{F}/{f['id']}", expect, json={"parent_id": parent and parent["id"]})


def share(user, f, other, expect=201):
    return user("POST", f"{F}/{f['id']}/shares", expect, json={"email": other.email})


def same(a, b):
    """Equal apart from the way the timestamps are written."""
    def rest(x):
        return {k: v for k, v in x.items() if not k.endswith("_at")}
    return rest(a) == rest(b)


def refused(user, method, path, **kw):
    """Managing a folder one can only read: the text allows both answers."""
    assert user(method, path, **kw).status_code in (403, 404)


def tree(user):
    def shape(nodes):
        return [(n["name"], n["count"], n["total_count"], shape(n["children"])) for n in nodes]
    return shape(user("GET", F, 200))


def walk(user, between=lambda page: None, **params):
    """All titles, page by page."""
    seen, cursor = [], None
    for page in range(50):
        r = user("GET", B, 200, params={**params, **({"cursor": cursor} if cursor else {})})
        seen += [b["title"] for b in r["items"]]
        cursor = r["next_cursor"]
        if cursor is None:
            return seen
        between(page)
    raise AssertionError("the pages never end")


# --- bookmarks

def test_create(ana):
    b = add(ana, "  HTTPS://Example.COM/Path/?b=2#frag ", title="  Hi ", notes="n", tags=[" Py ", "web", "PY"])
    assert set(b) >= {"id", "url", "title", "notes", "tags", "folder_id", "is_archived", "created_at", "updated_at"}
    assert (b["url"], b["title"], b["notes"], b["tags"], b["folder_id"], b["is_archived"]) == (
        "HTTPS://Example.COM/Path/?b=2#frag", "Hi", "n", ["py", "web"], None, False)
    assert same(ana("GET", f"{B}/{b['id']}", 200), b)


@pytest.mark.parametrize("bad", [
    {"n": "ftp://e.com/x"}, {"n": None}, {"title": "  "}, {"title": "x" * 201}, {"notes": "x" * 2001},
    {"tags": [" "]}, {"tags": ["x" * 31]}, {"tags": [str(i) for i in range(11)]}, {"folder_id": str(uuid.uuid4())},
])
def test_invalid_bookmark(ana, bad):
    add(ana, expect=422, **bad)


@pytest.mark.parametrize("a,b,ok", [
    ("https://e.com/a", "HTTPS://E.com:443/a/#top", 409), ("http://e.com:80", "http://e.com/", 409),
    ("https://e.com/a?x=1", "https://e.com/a/?x=1#z", 409), ("https://e.com/a", "https://e.com:80/a", 201),
    ("http://e.com/a", "http://e.com:443/a", 201), ("https://e.com/a", "https://e.com/A", 201),
    ("https://e.com/a", "http://e.com/a", 201), ("https://e.com/a", "https://e.com/a//", 201),
    ("https://e.com:8443/a", "https://e.com/a", 201), ("https://e.com/?u=b", "https://e.com/?u=b/", 201),
])
def test_same_url(ana, a, b, ok):
    add(ana, a)
    add(ana, b, expect=ok)


def test_duplicates_archived_trashed_and_other_users(ana, ben):
    b = add(ana)
    add(ben)
    patch(ana, b, is_archived=True)
    add(ana, expect=409)
    drop(ana, b)
    c = add(ana)
    d = add(ana, "2")
    patch(ana, d, 409, url="https://E.com/1/")
    patch(ana, c, url="https://e.com/1/#x")


def test_patch(ana):
    f = folder(ana, "f")
    b = add(ana, notes="keep", tags=["x"], folder_id=f["id"])
    p = patch(ana, b, title=" B ")
    assert (p["title"], p["notes"], p["tags"], p["folder_id"]) == ("B", "keep", ["x"], f["id"])
    p = patch(ana, b, notes=None, folder_id=None)
    assert (p["notes"], p["folder_id"]) == (None, None)
    for field in ("url", "title", "tags", "is_archived"):
        patch(ana, b, 422, **{field: None})
    patch(ana, b, 422, folder_id=str(uuid.uuid4()))


def test_simultaneous_creates_give_one_bookmark(ana):
    for i in range(3):
        with ThreadPoolExecutor(6) as pool:
            data = {"url": f"https://e.com/{i}", "title": "x"}
            got = [f.result().status_code for f in [pool.submit(lambda: ana("POST", B, json=data)) for _ in range(6)]]
        assert sorted(got) == [201] + [409] * 5, got
    assert ana("GET", B, 200)["total"] == 3


# --- trash

def test_trash(ana, ben):
    f = folder(ana, "f")
    a, b = add(ana, "1", "a", tags=["x"], folder_id=f["id"]), add(ana, "2", "b")
    drop(ana, a)
    drop(ana, b)
    assert titles(ana) == [] and ana("GET", f"{B}/tags", 200) == [] and tree(ana) == [("f", 0, 0, [])]
    rows = ana("GET", f"{B}/trash", 200)
    assert [r["title"] for r in rows] == ["b", "a"] and all(r["deleted_at"] for r in rows)
    ana("GET", f"{B}/{a['id']}", 404)
    patch(ana, a, 404, title="z")
    drop(ana, a, 404)
    assert ben("GET", f"{B}/trash", 200) == []
    ben("POST", f"{B}/{a['id']}/restore", 404)
    ben("DELETE", f"{B}/trash/{a['id']}", 404)
    r = ana("POST", f"{B}/{a['id']}/restore", 200)
    assert (r["title"], r["tags"], r["folder_id"]) == ("a", ["x"], f["id"])
    ana("POST", f"{B}/{a['id']}/restore", 404)
    ana("DELETE", f"{B}/trash/{a['id']}", 404)
    ana("DELETE", f"{B}/trash/{b['id']}", 204)
    assert ana("GET", f"{B}/trash", 200) == []


def test_restore_conflicts_with_a_new_bookmark(ana):
    b = add(ana)
    drop(ana, b)
    c = add(ana, "HTTPS://e.com/1/")
    ana("POST", f"{B}/{b['id']}/restore", 409)
    drop(ana, c)
    ana("POST", f"{B}/{b['id']}/restore", 200)
    ana("POST", f"{B}/{c['id']}/restore", 409)


# --- folders

def test_folder_tree_and_counts(ana):
    a, b = folder(ana, "alpha"), folder(ana, " Beta ")
    c = folder(ana, "child", a)
    folder(ana, "Alt", a)
    assert (c["name"], c["parent_id"], b["name"], b["parent_id"]) == ("child", a["id"], "Beta", None)
    add(ana, "1", folder_id=a["id"])
    add(ana, "2", folder_id=c["id"])
    x = add(ana, "3", folder_id=c["id"])
    drop(ana, add(ana, "4", folder_id=c["id"]))
    add(ana, "5")
    patch(ana, x, is_archived=True)
    assert tree(ana) == [("alpha", 1, 2, [("Alt", 0, 0, []), ("child", 1, 1, [])]), ("Beta", 0, 0, [])]


def test_folder_names_are_unique_side_by_side(ana, ben):
    a = folder(ana, "Élan")
    folder(ana, " élan ", expect=409)
    folder(ben, "Élan")
    c = folder(ana, "élan", a)
    ana("PATCH", f"{F}/{a['id']}", 200, json={"name": "ÉLAN"})  # its own name in another case
    move(ana, c, None, 409)
    r = ana("PATCH", f"{F}/{c['id']}", 200, json={"parent_id": None, "name": "other"})
    assert (r["name"], r["parent_id"]) == ("other", None)
    for bad in ({"name": " "}, {"name": None}, {"name": "x" * 101}, {"parent_id": str(uuid.uuid4())}):
        ana("PATCH", f"{F}/{c['id']}", 422, json=bad)
    folder(ben, "x", a, 422)
    move(ben, a, None, 404)
    ben("DELETE", f"{F}/{a['id']}", 404)


def chain(user, prefix, n, parent=None):
    out = []
    for i in range(n):
        parent = folder(user, f"{prefix}{i}", parent)
        out.append(parent)
    return out


def test_folder_depth(ana):
    a = chain(ana, "a", 5)
    folder(ana, "six", a[4], 409)
    b = chain(ana, "b", 3)
    move(ana, b[0], a[2], 409)  # would reach level 6
    move(ana, b[0], a[1])  # exactly 5
    folder(ana, "six", b[2], 409)


def test_folder_cannot_move_into_itself(ana):
    a = chain(ana, "a", 3)
    move(ana, a[0], a[0], 409)
    move(ana, a[0], a[2], 409)
    move(ana, a[2], a[0])
    assert tree(ana) == [("a0", 0, 0, [("a1", 0, 0, []), ("a2", 0, 0, [])])]


def test_deleting_a_folder_moves_its_content_up(ana):
    top = folder(ana, "top")
    mid = folder(ana, "mid", top)
    folder(ana, "MID", mid)  # takes the place of the folder it was in
    low = folder(ana, "low", mid)
    b, gone, deep = (add(ana, str(i), folder_id=f["id"]) for i, f in enumerate((mid, mid, low)))
    drop(ana, gone)
    ana("DELETE", f"{F}/{mid['id']}", 204)
    assert tree(ana) == [("top", 1, 2, [("low", 1, 1, []), ("MID", 0, 0, [])])]
    assert ana("GET", f"{B}/{b['id']}", 200)["folder_id"] == top["id"]
    assert ana("GET", f"{B}/{deep['id']}", 200)["folder_id"] == low["id"]
    assert ana("POST", f"{B}/{gone['id']}/restore", 200)["folder_id"] == top["id"]
    ana("DELETE", f"{F}/{top['id']}", 204)
    assert ana("GET", f"{B}/{b['id']}", 200)["folder_id"] is None


def test_deleting_a_folder_can_clash(ana):
    a = folder(ana, "a")
    folder(ana, "B")
    folder(ana, "aa", a)
    folder(ana, "b", a)
    x = add(ana, folder_id=a["id"])
    before = tree(ana)
    ana("DELETE", f"{F}/{a['id']}", 409)
    assert tree(ana) == before and ana("GET", f"{B}/{x['id']}", 200)["folder_id"] == a["id"]


# --- sharing

def test_sharing_gives_read_access_below(ana, ben, cat):
    a = chain(ana, "a", 3)
    own, below, outside = add(ana, "1", "own", folder_id=a[1]["id"]), add(ana, "2", "below", folder_id=a[2]["id"]), add(ana, "3", "out", folder_id=a[0]["id"])
    assert share(ana, a[1], ben) == {"user_id": ben.id, "email": ben.email}
    assert same(ben("GET", f"{B}/{own['id']}", 200), own)
    ben("GET", f"{B}/{below['id']}", 200)
    ben("GET", f"{B}/{outside['id']}", 404)
    cat("GET", f"{B}/{own['id']}", 404)
    assert titles(ben, folder=a[1]["id"]) == ["own"]
    assert titles(ben, folder=a[1]["id"], deep="true", q="-nothing") == ["below", "own"]
    assert titles(ben, folder=a[2]["id"]) == ["below"]
    ben("GET", B, 404, params={"folder": a[0]["id"]})
    cat("GET", B, 404, params={"folder": a[1]["id"]})
    assert titles(ben) == [] and tree(ben) == []


def test_shared_bookmarks_are_read_only(ana, ben):
    f = folder(ana, "f")
    b, other = add(ana, folder_id=f["id"]), add(ana, "2")
    share(ana, f, ben)
    patch(ben, b, 403, title="x")
    drop(ben, b, 403)
    patch(ben, other, 404, title="x")
    add(ben, "9", folder_id=f["id"], expect=422)
    folder(ben, "x", f, 422)
    refused(ben, "DELETE", f"{F}/{f['id']}")
    refused(ben, "POST", f"{F}/{f['id']}/shares", json={"email": ana.email})
    drop(ana, b)
    ben("GET", f"{B}/{b['id']}", 404)
    patch(ben, b, 404, title="x")


def test_sharing_follows_the_tree(ana, ben):
    shared, private = folder(ana, "shared"), folder(ana, "private")
    child = folder(ana, "child", private)
    b = add(ana, folder_id=child["id"])
    share(ana, shared, ben)
    ben("GET", f"{B}/{b['id']}", 404)
    move(ana, child, shared)
    ben("GET", f"{B}/{b['id']}", 200)
    move(ana, child, None)
    ben("GET", f"{B}/{b['id']}", 404)
    patch(ana, b, folder_id=shared["id"])
    ben("GET", f"{B}/{b['id']}", 200)
    ana("DELETE", f"{F}/{shared['id']}", 204)
    ben("GET", f"{B}/{b['id']}", 404)


def test_managing_shares(ana, ben, cat):
    f, z = folder(ana, "f"), folder(cat, "E")
    ana("POST", f"{F}/{f['id']}/shares", 201, json={"email": "BEN@example.com"})
    share(ana, f, ben, 409)
    share(ana, f, ana, 422)
    ana("POST", f"{F}/{f['id']}/shares", 404, json={"email": "nobody@example.com"})
    share(cat, z, ben)
    folder(ana, "sub", f)
    assert ben("GET", f"{F}/shared", 200) == [
        {"id": z["id"], "name": "E", "owner_email": cat.email}, {"id": f["id"], "name": "f", "owner_email": ana.email}]
    refused(ben, "DELETE", f"{F}/{f['id']}/shares/{ben.id}")
    ana("DELETE", f"{F}/{f['id']}/shares/{cat.id}", 404)
    ana("DELETE", f"{F}/{f['id']}/shares/{ben.id}", 204)
    assert [x["name"] for x in ben("GET", f"{F}/shared", 200)] == ["E"]
    ben("GET", B, 404, params={"folder": f["id"]})


# --- listing and searching

def test_folder_and_archived_filters(ana):
    a = chain(ana, "a", 3)
    for i, f in enumerate(a):
        add(ana, str(i), f"t{i}", folder_id=f["id"])
    add(ana, "9", "loose")
    old = add(ana, "8", "old", folder_id=a[0]["id"])
    patch(ana, old, is_archived=True)
    assert titles(ana) == ["loose", "t2", "t1", "t0"]
    assert titles(ana, folder="none") == ["loose"]
    assert titles(ana, folder=a[0]["id"]) == ["t0"]
    assert titles(ana, folder=a[0]["id"], deep="true") == ["t2", "t1", "t0"]
    assert titles(ana, folder=a[0]["id"], archived="all") == ["old", "t0"]
    assert titles(ana, archived="true") == ["old"]
    ana("GET", B, 404, params={"folder": str(uuid.uuid4())})
    assert ana("GET", B, params={"folder": "x"}).status_code in (404, 422)  # the text allows both
    for bad in ({"archived": "maybe"}, {"sort": "url"}, {"limit": 0}, {"limit": 101}, {"cursor": "junk"}):
        ana("GET", B, 422, params=bad)


@pytest.fixture
def library(ana):
    rows = [
        ("https://docs.python.org/3", "Python docs", "the reference", ["python", "docs"]),
        ("https://python.org", "Python home", None, ["python"]),
        ("https://notpython.org/x", "Snake care", "python as a pet", ["animals"]),
        ("https://e.com/python.org", "Cooking or baking", "100% rye", ["to do"]),
        ("https://e.com/2", "ÉCLAIR a_b foo:bar", 'say "hi"', ["to"]),
    ]
    for url, title, notes, tags in rows:
        add(ana, url, title, notes=notes, tags=tags)

    def search(q):
        return {t.split()[0] for t in titles(ana, q=q)}
    return search


def test_search_words_and_phrases(library):
    assert library("PYTHON") == {"Python", "Snake"}
    assert library("python reference") == {"Python"}
    assert library('"python as"') == {"Snake"} and library('"as python"') == set()
    assert library("  ") == {"Python", "Snake", "Cooking", "ÉCLAIR"}
    assert library("100%") == {"Cooking"} and library("%") == {"Cooking"} and library("_") == {"ÉCLAIR"}
    assert library("éclair") == {"ÉCLAIR"} and library("foo:bar") == {"ÉCLAIR"}


def test_search_tags(library):
    assert library("tag:Python") == {"Python"} and library("tag:pyth") == set()
    assert library('tag:"to do"') == {"Cooking"} and library("tag:to") == {"ÉCLAIR"}
    assert library("tag:python tag:docs pet") == set()


def test_search_site(ana, library):
    assert titles(ana, q="site:Python.org") == ["Python home", "Python docs"]
    assert titles(ana, q="site:docs.python.org") == ["Python docs"]
    assert titles(ana, q="site:org") == ["Snake care", "Python home", "Python docs"]


def test_search_not(ana, library):
    assert titles(ana, q="python -tag:docs") == ["Snake care", "Python home"]
    assert titles(ana, q='python -"as a"') == ["Python home", "Python docs"]
    assert titles(ana, q="-python") == ["ÉCLAIR a_b foo:bar", "Cooking or baking"]
    assert titles(ana, q="-site:python.org -rye") == ["ÉCLAIR a_b foo:bar", "Snake care"]


def test_search_or(ana, library):
    assert titles(ana, q="python pet OR home") == ["Snake care", "Python home"]
    assert titles(ana, q="pet OR home python") == ["Snake care", "Python home"]
    assert titles(ana, q="tag:docs OR rye OR éclair") == ["ÉCLAIR a_b foo:bar", "Cooking or baking", "Python docs"]
    assert titles(ana, q="python -pet OR tag:animals") == ["Snake care", "Python home", "Python docs"]
    assert titles(ana, q="cooking or baking") == ["Cooking or baking"]
    assert titles(ana, q='cooking "OR" baking') == ["Cooking or baking"]


@pytest.mark.parametrize("q", ['"open', 'a "b c', 'tag:"x', '""', "a -", "tag:", "-site:", "OR", "OR a", "a OR", "a OR OR b"])
def test_malformed_search(ana, q):
    ana("GET", B, 422, params={"q": q})


def test_sorting(ana):
    for i, t in enumerate(["b", "Élan", "a", "B", "éclair"]):
        add(ana, str(i), t)
    assert titles(ana) == ["éclair", "B", "a", "Élan", "b"]
    assert titles(ana, sort="oldest") == ["b", "Élan", "a", "B", "éclair"]
    assert titles(ana, sort="title") == ["a", "B", "b", "éclair", "Élan"]


def test_paging(ana):
    for i in range(7):
        add(ana, str(i), f"t{i}" if i != 3 else "other")
    r = ana("GET", B, 200, params={"q": "t", "limit": 3})
    assert ([b["title"] for b in r["items"]], r["total"]) == (["t6", "t5", "t4"], 7)
    assert walk(ana, limit=3) == ["t6", "t5", "t4", "other", "t2", "t1", "t0"]
    assert ana("GET", B, 200, params={"limit": 7})["next_cursor"] is None
    r2 = ana("GET", B, 200, params={"q": "t", "limit": 1, "cursor": r["next_cursor"]})
    assert ([b["title"] for b in r2["items"]], r2["total"]) == (["other"], 7)


@pytest.mark.parametrize("sort,want", [("newest", ["x"] * 6), ("oldest", ["x"] * 6), ("title", ["x"] * 6)])
def test_paging_with_equal_titles(ana, sort, want):
    ids = [add(ana, str(i), "x")["id"] for i in range(6)]
    seen, cursor = [], None
    for _ in range(10):  # bounded, so that broken paging can't hang the suite
        r = ana("GET", B, 200, params={"sort": sort, "limit": 2, **({"cursor": cursor} if cursor else {})})
        seen += [b["id"] for b in r["items"]]
        cursor = r["next_cursor"]
        if not cursor:
            break
    assert seen == (ids if sort == "oldest" else ids[::-1])


@pytest.mark.parametrize("sort,want", [
    ("newest", ["m5", "m4", "m3", "m2", "m1", "m0"]), ("title", ["m0", "m1", "m2", "m3", "m4", "m5"])])
def test_paging_while_things_change(ana, sort, want):
    made = {t: add(ana, t, t) for t in ["m0", "m1", "m2", "m3", "m4", "m5"]}

    def between(page):
        if page == 0:
            drop(ana, made[want[1]])  # the last one shown
            drop(ana, made[want[0]])
            add(ana, "new", "a new one")  # sorts before everything already shown

    assert walk(ana, between, sort=sort, limit=2) == want


def test_cursor_belongs_to_its_search(ana):
    f = folder(ana, "f")
    for i in range(4):
        add(ana, str(i), folder_id=f["id"])
    base = {"folder": f["id"], "limit": 1}
    c = ana("GET", B, 200, params=base)["next_cursor"]
    ana("GET", B, 200, params={**base, "limit": 3, "cursor": c})
    for other in ({"q": "a"}, {"sort": "oldest"}, {"archived": "all"}, {"deep": "true"}, {"folder": "none"}):
        ana("GET", B, 422, params={**base, "cursor": c, **other})


# --- tags and import

def test_tag_counts(ana, ben):
    add(ana, "1", tags=["b", "a", "z"])
    add(ana, "2", tags=["z"])
    patch(ana, add(ana, "3", tags=["z", "hidden"]), is_archived=True)
    assert ana("GET", f"{B}/tags", 200) == [{"tag": "z", "count": 2}, {"tag": "a", "count": 1}, {"tag": "b", "count": 1}]
    assert ben("GET", f"{B}/tags", 200) == []


def test_rename_tag(ana, ben):
    a = add(ana, "1", tags=["x", "old", "y"])
    b = add(ana, "2", tags=["old", "x", "new"])
    c = add(ana, "3", tags=["new", "x", "old"])
    add(ana, "4", tags=["older"])
    other = add(ben, "1", tags=["old"])
    patch(ana, b, is_archived=True)
    drop(ana, c)
    path = f"{B}/tags/rename"
    assert ana("POST", path, 200, json={"from": " OLD ", "to": "New "}) == {"changed": 3}
    assert ana("GET", f"{B}/{a['id']}", 200)["tags"] == ["x", "new", "y"]
    assert ana("GET", f"{B}/{b['id']}", 200)["tags"] == ["new", "x"]
    assert ana("POST", f"{B}/{c['id']}/restore", 200)["tags"] == ["new", "x"]
    assert ben("GET", f"{B}/{other['id']}", 200)["tags"] == ["old"]
    ana("POST", path, 404, json={"from": "old", "to": "z"})
    for bad in ({"from": "new", "to": " NEW"}, {"from": "new", "to": " "}, {"from": "new", "to": "x" * 31}, {"from": "new"}):
        ana("POST", path, 422, json=bad)


def test_import(ana):
    f = folder(ana, "f")
    here = add(ana, "1")
    rows = [
        {"url": "https://e.com/2", "title": " two ", "tags": ["X"], "folder_id": f["id"]},
        {"url": "https://E.com/1/", "title": "dup"}, {"url": "nope", "title": "bad"},
        {"url": "https://e.com/2#again", "title": "dup of the first"}, {"url": "https://e.com/3"}, "text",
        {"url": "https://e.com/3", "title": "x", "folder_id": str(uuid.uuid4())}, {"url": "https://e.com/3", "title": "three"},
    ]
    r = ana("POST", f"{B}/import", 200, json={"bookmarks": rows})
    assert [x["status"] for x in r["results"]] == [
        "created", "duplicate", "invalid", "duplicate", "invalid", "invalid", "invalid", "created"]
    assert r["created"] == 2
    assert r["results"][1]["id"] == here["id"] and r["results"][3]["id"] == r["results"][0]["id"]
    assert r["results"][2]["id"] is None
    two = ana("GET", f"{B}/{r['results'][0]['id']}", 200)
    assert (two["title"], two["tags"], two["folder_id"]) == ("two", ["x"], f["id"])
    assert titles(ana) == ["three", "two", "A"]  # in the order of the import
    for bad in ([], [{}] * 201):
        ana("POST", f"{B}/import", 422, json={"bookmarks": bad})


# --- the rest

def test_other_users_bookmarks_are_invisible(ana, ben):
    b = add(ana, tags=["secret"])
    ben("GET", f"{B}/{b['id']}", 404)
    patch(ben, b, 404, title="x")
    drop(ben, b, 404)
    assert ben("GET", B, 200) == {"items": [], "total": 0, "next_cursor": None}


@pytest.mark.parametrize("method,path", [("GET", B), ("GET", f"{B}/trash"), ("POST", f"{B}/import"), ("GET", F), ("GET", f"{F}/shared")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated("""
f = ana("POST", "/bookmark-folders", 201, json={"name": "f"})
b = ana("POST", "/bookmarks", 201, json={"url": "https://e.com", "title": "t", "tags": ["x"], "folder_id": f["id"]})
ana("POST", "/bookmark-folders/" + f["id"] + "/shares", 201, json={"email": "ben@example.com"})
ben("GET", "/bookmarks/" + b["id"], 200)
ana("DELETE", "/bookmarks/" + b["id"], 204)
ana("POST", "/bookmarks/import", 200, json={"bookmarks": [{"url": "https://e.com/2", "title": "t"}]})
ana("POST", "/bookmarks/tags/rename", 200, json={"from": "x", "to": "y"})
ana("POST", "/bookmarks/" + b["id"] + "/restore", 200)
assert ana("GET", "/bookmarks", 200, params={"q": "tag:y"})["total"] == 1
ana("DELETE", "/bookmark-folders/" + f["id"], 204)
""")
