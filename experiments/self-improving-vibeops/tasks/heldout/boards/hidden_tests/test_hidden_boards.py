import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from hidden_support import Api

# Every field that the task describes. Anything else in an answer is allowed and ignored.
FIELDS = set("""
id name owner_id person_limit revision members user_id email columns limit tasks board_id column_id position
title description assignee_id estimate depends_on blocks is_blocked action total task_id start finish critical
""".split())


def known(x):
    if isinstance(x, list):
        return [known(i) for i in x]
    return {k: known(v) for k, v in x.items() if k in FIELDS} if isinstance(x, dict) else x


class User(Api):
    def __call__(self, method, path, expect=None, **kw):
        out = super().__call__(method, path, expect, **kw)
        return out if expect is None else known(out)


@pytest.fixture
def ana(client):
    return User(client, "ana@example.com")


@pytest.fixture
def ben(client):
    return User(client, "ben@example.com")


@pytest.fixture
def cat(client):
    return User(client, "cat@example.com")


class Board:
    """A board as one user sees it. Columns are named by a letter, tasks by their title."""

    def __init__(self, user, *others, columns="ABC", limits=None, person_limit=None):
        limits = limits or {}
        body = {"name": "Team", "person_limit": person_limit,
                "columns": [{"name": c, "limit": limits.get(c)} for c in columns]}
        b = user("POST", "/boards", 201, json=body)
        self.owner, self.id, self.path = user, b["id"], f"/boards/{b['id']}"
        self.cols = {c["name"]: c["id"] for c in b["columns"]}
        for o in others:
            user("POST", self.path + "/members", 201, json={"email": o.email})

    def get(self, user=None):
        return (user or self.owner)("GET", self.path, 200)

    @property
    def revision(self):
        return self.get()["revision"]

    def layout(self):
        """Such as {"A": "xy", "B": "", "C": "z"}; also checks the positions."""
        out = {}
        for c in self.get()["columns"]:
            assert [t["position"] for t in c["tasks"]] == list(range(len(c["tasks"])))
            assert {t["column_id"] for t in c["tasks"]} <= {c["id"]}
            out[c["name"]] = "".join(t["title"] for t in c["tasks"])
        return out

    def add(self, title, col=None, by=None, expect=201, params=None, **kw):
        if col:
            kw["column_id"] = self.cols[col]
        return (by or self.owner)("POST", self.path + "/tasks", expect, json={"title": title, **kw}, params=params)

    def move(self, task, col, position=None, by=None, expect=200, params=None):
        body = {"column_id": self.cols[col]} | ({} if position is None else {"position": position})
        return (by or self.owner)("POST", f"/tasks/{task['id']}/move", expect, json=body, params=params)

    def moves(self, *moves, expect=200, by=None):
        body = [{"task_id": t["id"], "column_id": self.cols[c]} | ({"position": p[0]} if p else {}) for t, c, *p in moves]
        return (by or self.owner)("POST", self.path + "/moves", expect, json={"moves": body})

    def patch(self, task, expect=200, by=None, **kw):
        return (by or self.owner)("PATCH", f"/tasks/{task['id']}", expect, json=kw)

    def task(self, task, expect=200, by=None):
        return (by or self.owner)("GET", f"/tasks/{task['id']}", expect)

    def delete(self, task, expect=204, by=None):
        return (by or self.owner)("DELETE", f"/tasks/{task['id']}", expect)

    def depend(self, task, on, expect=201, by=None):
        return (by or self.owner)("POST", f"/tasks/{task['id']}/dependencies", expect, json={"depends_on_id": on["id"]})

    def undo(self, expect=200, by=None):
        return (by or self.owner)("POST", self.path + "/undo", expect)

    def redo(self, expect=200, by=None):
        return (by or self.owner)("POST", self.path + "/redo", expect)

    def drop_column(self, col, to=None, expect=200, by=None):
        params = {"move_to": self.cols[to]} if to else {}
        return (by or self.owner)("DELETE", f"/columns/{self.cols[col]}", expect, params=params)

    def set_column(self, col, expect=200, by=None, **kw):
        return (by or self.owner)("PATCH", f"/columns/{self.cols[col]}", expect, json=kw)

    def schedule(self):
        out = self.owner("GET", self.path + "/schedule", 200)
        return out["total"], [(x["task_id"], x["start"], x["finish"], x["critical"]) for x in out["tasks"]]


def content(board):
    """What undo and redo have to restore."""
    return {k: board[k] for k in ("name", "person_limit", "columns")}


# --- boards and members

def test_board_fields(ana, ben):
    b = ana("POST", "/boards", 201, json={"name": " Team ", "columns": [{"name": " To do "}, {"name": "Done", "limit": 3}]})
    assert (b["name"], b["owner_id"], b["person_limit"], b["revision"]) == ("Team", ana.id, None, 0)
    assert b["members"] == [{"user_id": ana.id, "email": ana.email}]
    assert [(c["name"], c["limit"], c["tasks"]) for c in b["columns"]] == [("To do", None, []), ("Done", 3, [])]
    assert ana("GET", f"/boards/{b['id']}", 200) == b
    other = Board(ben, ana)
    assert [x["id"] for x in ana("GET", "/boards", 200)] == [b["id"], other.id]
    assert [(x["id"], x["name"]) for x in ben("GET", "/boards", 200)] == [(other.id, "Team")]


@pytest.mark.parametrize("bad", [
    {"name": " "}, {"columns": [{"name": "A"}]}, {"columns": [{"name": "A"}, {"name": "a"}]}, {"person_limit": 0},
    {"columns": [{"name": "A"}, {"name": "B", "limit": 0}]}, {"columns": [{"name": str(i)} for i in range(11)]}])
def test_invalid_board(ana, bad):
    ana("POST", "/boards", 422, json={"name": "T", "columns": [{"name": "A"}, {"name": "B"}], **bad})


def test_members(ana, ben, cat):
    b = Board(ana)
    out = ana("POST", b.path + "/members", 201, json={"email": "BEN@example.com"})
    assert [m["user_id"] for m in out["members"]] == [ana.id, ben.id]
    ana("POST", b.path + "/members", 409, json={"email": ben.email})
    ana("POST", b.path + "/members", 404, json={"email": "nobody@example.com"})
    ben("POST", b.path + "/members", 403, json={"email": cat.email})
    ben("DELETE", f"{b.path}/members/{ben.id}", 403)
    ana("DELETE", f"{b.path}/members/{ana.id}", 409)
    ana("DELETE", f"{b.path}/members/{cat.id}", 404)
    ana("DELETE", f"{b.path}/members/{ben.id}", 204)
    ben("GET", b.path, 404)
    assert ben("GET", "/boards", 200) == []


def test_outsiders_see_nothing(ana, ben):
    b = Board(ana)
    t, u = b.add("x"), b.add("y")
    b.task(t, 404, by=ben)
    b.patch(t, 404, by=ben, title="z")
    b.delete(t, 404, by=ben)
    b.depend(t, u, 404, by=ben)
    b.move(t, "B", by=ben, expect=404)
    b.set_column("B", 404, by=ben, name="Z")
    b.undo(404, by=ben)
    for p in ("/activity", "/schedule"):
        ben("GET", b.path + p, 404)


def test_removing_a_member_unassigns_and_ends_the_undo_history(ana, ben):
    b = Board(ana, ben)
    t = b.add("x", assignee_id=ben.id, by=ben)
    b.add("y")
    b.undo()
    ana("DELETE", f"{b.path}/members/{ben.id}", 204)
    assert b.task(t)["assignee_id"] is None
    b.undo(409)
    b.redo(409)
    assert b.revision == 3
    b.patch(t, 422, assignee_id=ben.id)
    b.patch(t, title="z")
    assert b.undo()["columns"][0]["tasks"][0]["title"] == "x"


# --- tasks and their order

def test_task_fields(ana, ben):
    b = Board(ana, ben)
    t = b.add(" x ", by=ben)
    assert t == {**t, "board_id": b.id, "column_id": b.cols["A"], "position": 0, "title": "x", "description": None,
                 "assignee_id": None, "estimate": 0, "depends_on": [], "blocks": [], "is_blocked": False}
    u = b.add("y", "B", description="d", assignee_id=ben.id, estimate=5)
    assert (u["column_id"], u["position"], u["description"], u["assignee_id"], u["estimate"]) == (
        b.cols["B"], 0, "d", ben.id, 5)
    assert b.task(u, by=ben) == u
    out = b.patch(u, description=None, assignee_id=None)
    assert out == {**u, "description": None, "assignee_id": None}
    b.task({"id": str(uuid.uuid4())}, 404)


@pytest.mark.parametrize("bad", [{"title": " "}, {"estimate": -1}, {"estimate": 1001}, {"description": "x" * 2001},
                                 {"assignee_id": str(uuid.uuid4())}])
def test_invalid_task(ana, bad):
    b = Board(ana)
    ana("POST", b.path + "/tasks", 422, json={"title": "x", **bad})
    b.patch(b.add("x"), 422, **bad)


def test_null_is_not_allowed_everywhere(ana):
    b = Board(ana)
    t = b.add("x")
    b.patch(t, 422, title=None)
    b.patch(t, 422, estimate=None)
    assert b.task(t) == t


def test_creating_at_a_position(ana):
    b = Board(ana)
    for title, position in (("x", None), ("y", 0), ("z", 1), ("w", 3)):
        kw = {} if position is None else {"position": position}
        assert b.add(title, **kw)["title"] == title
    assert b.layout() == {"A": "yzxw", "B": "", "C": ""}
    b.add("v", position=5, expect=422)
    b.add("v", position=-1, expect=422)


def test_moving_within_a_column(ana):
    b = Board(ana)
    w, x, y, z = (b.add(t) for t in "wxyz")
    assert b.move(w, "A", 2)["position"] == 2
    assert b.layout()["A"] == "xywz"
    b.move(z, "A", 0)
    assert b.layout()["A"] == "zxyw"
    b.move(x, "A")
    assert b.layout()["A"] == "zywx"
    b.move(z, "A", 4, expect=422)  # it can only be last at 3
    b.move(z, "A", 3)
    assert b.layout()["A"] == "ywxz"


def test_moving_between_columns(ana):
    b = Board(ana)
    x, y, z = b.add("x"), b.add("y", "B"), b.add("z", "B")
    out = b.move(x, "B", 1)
    assert (out["column_id"], out["position"]) == (b.cols["B"], 1)
    assert b.layout() == {"A": "", "B": "yxz", "C": ""}
    b.move(y, "A", 1, expect=422)
    b.move(y, "C", 0)
    assert b.layout() == {"A": "", "B": "xz", "C": "y"}
    other = Board(ana)
    ana("POST", f"/tasks/{z['id']}/move", 422, json={"column_id": other.cols["A"]})


def test_deleting_a_task(ana):
    b = Board(ana)
    x, y, z = (b.add(t) for t in "xyz")
    b.depend(y, x)
    b.depend(z, y)
    b.delete(y)
    b.task(y, 404)
    b.delete(y, 404)
    assert b.layout()["A"] == "xz"
    assert b.task(x)["blocks"] == [] and b.task(z)["depends_on"] == [] and not b.task(z)["is_blocked"]


# --- limits

def test_column_limit(ana):
    b = Board(ana, limits={"B": 2})
    x, y, z = b.add("x"), b.add("y", "B"), b.add("z", "B")
    b.add("w", "B", expect=409)
    b.move(x, "B", expect=409)
    b.move(y, "B", 1)  # stays in the full column
    b.move(z, "A")
    b.move(x, "B", 0)
    assert b.layout() == {"A": "z", "B": "xy", "C": ""}


def test_limit_below_what_is_there(ana):
    b = Board(ana)
    x, y, z = (b.add(t, "B") for t in "xyz")
    assert b.set_column("B", limit=1)["columns"][1]["limit"] == 1
    b.move(x, "B", 2)
    b.patch(y, title="Y")
    b.move(z, "A")
    b.move(z, "B", expect=409)
    b.moves((z, "B", 0), (y, "A", 0))  # as many as before
    assert b.layout() == {"A": "Y", "B": "zx", "C": ""}
    b.set_column("B", limit=None)
    b.add("w", "B")


def test_person_limit(ana, ben):
    b = Board(ana, ben, columns="ABCD", person_limit=1)
    x = b.add("x", "B", assignee_id=ben.id)
    y = b.add("y", assignee_id=ben.id)
    b.add("z", "D", assignee_id=ben.id)  # neither the first nor the last column counts
    b.add("w", "C", assignee_id=ben.id, expect=409)
    b.move(y, "C", expect=409)
    b.move(x, "C")
    free = b.add("v", "B")
    b.patch(free, 409, assignee_id=ben.id)
    b.patch(free, assignee_id=ana.id)
    b.patch(x, assignee_id=None)
    b.move(y, "B")
    b.patch(x, 409, assignee_id=ben.id)


def test_lowering_the_person_limit(ana, ben):
    b = Board(ana, ben)
    x, y = b.add("x", "B", assignee_id=ben.id), b.add("y", "B", assignee_id=ben.id)
    ben("PATCH", b.path, 403, json={"person_limit": 1})
    assert ana("PATCH", b.path, 200, json={"person_limit": 1})["person_limit"] == 1
    b.patch(x, title="X")
    b.move(y, "B", 0)
    b.add("z", "B", assignee_id=ben.id, expect=409)
    assert ana("PATCH", b.path, 200, json={"name": "New"})["person_limit"] == 1
    ana("PATCH", b.path, 200, json={"person_limit": None})
    b.add("z", "B", assignee_id=ben.id)


# --- moving several tasks

def test_several_moves_swap_between_full_columns(ana, ben):
    b = Board(ana, ben, columns="ABCD", limits={"B": 1, "C": 1}, person_limit=1)
    x, y = b.add("x", "B", assignee_id=ben.id), b.add("y", "C", assignee_id=ana.id)
    out = b.moves((x, "C"), (y, "B"))
    assert out["id"] == b.id
    assert b.layout() == {"A": "", "B": "y", "C": "x", "D": ""}
    z = b.add("z", assignee_id=ben.id)
    b.moves((z, "C"), (x, "D"))
    assert b.layout() == {"A": "", "B": "y", "C": "z", "D": "x"}


def test_several_moves_are_all_or_nothing(ana):
    b = Board(ana, limits={"B": 1})
    x, y, z = (b.add(t) for t in "xyz")
    before = b.get()
    b.moves((x, "C"), (y, "B"), (z, "B"), expect=409)
    b.moves((x, "B"), (y, "A", 2), expect=422)  # only two are left in A by then
    b.moves((x, "B"), ({"id": str(uuid.uuid4())}, "A"), expect=422)
    ana("POST", b.path + "/moves", 422, json={"moves": []})
    assert b.get() == before
    b.moves((x, "B"), (y, "A", 1), (x, "A", 1), (z, "A", 0))
    assert b.layout() == {"A": "zxy", "B": "", "C": ""}
    assert b.revision == before["revision"] + 1


def test_several_moves_into_done_in_any_order(ana):
    b = Board(ana)
    x, y = b.add("x"), b.add("y")
    b.depend(y, x)
    b.moves((y, "C"), expect=409)
    b.moves((y, "C"), (x, "C"))
    assert b.layout()["C"] == "yx"
    b.moves((x, "A"), expect=409)
    b.moves((x, "A"), (y, "B"))
    assert b.task(y)["is_blocked"] is True


# --- dependencies

def test_dependencies(ana):
    b = Board(ana)
    x, y, z = (b.add(t) for t in "xyz")
    b.depend(z, y)
    out = b.depend(z, x)
    assert (out["id"], out["depends_on"], out["is_blocked"]) == (z["id"], [y["id"], x["id"]], True)
    b.depend(y, x)
    assert b.task(x)["blocks"] == [y["id"], z["id"]]
    b.depend(y, x, 409)
    b.depend(y, y, 422)
    b.depend(y, {"id": str(uuid.uuid4())}, 422)
    b.depend(y, Board(ana).add("o"), 422)
    b.depend(x, z, 409)
    ana("DELETE", f"/tasks/{z['id']}/dependencies/{y['id']}", 204)
    ana("DELETE", f"/tasks/{z['id']}/dependencies/{y['id']}", 404)
    assert b.task(z)["depends_on"] == [x["id"]]


def test_long_circles_are_refused(ana):
    b = Board(ana)
    ts = [b.add(t) for t in "uvwxyz"]
    for a, c in zip(ts, ts[1:]):
        b.depend(c, a)
    b.depend(ts[5], ts[0])
    b.depend(ts[0], ts[5], 409)
    b.depend(ts[1], ts[4], 409)


def test_done_tasks_only_depend_on_done_tasks(ana):
    b = Board(ana)
    x, y, z = b.add("x"), b.add("y"), b.add("z", "C")
    b.depend(y, x)
    b.move(y, "C", expect=409)
    b.move(y, "B")  # blocked tasks may be worked on
    b.move(x, "C")
    assert b.task(y)["is_blocked"] is False
    b.move(y, "C")
    b.move(x, "B", expect=409)
    b.move(x, "C", 0)
    b.depend(z, b.add("w"), 409)
    b.depend(z, x)
    b.move(y, "A")
    b.move(x, "A", expect=409)  # z is still done
    b.move(z, "A")
    b.move(x, "A")


# --- columns

def test_adding_and_changing_columns(ana, ben):
    b = Board(ana, ben)
    out = ana("POST", b.path + "/columns", 201, json={"name": "New", "index": 2, "limit": 4})
    assert [(c["name"], c["limit"]) for c in out["columns"]] == [("A", None), ("B", None), ("New", 4), ("C", None)]
    for index in (0, 4, -1):
        ana("POST", b.path + "/columns", 422, json={"name": "X", "index": index})
    ana("POST", b.path + "/columns", 201, json={"name": "X", "index": 3})
    ana("POST", b.path + "/columns", 409, json={"name": "new", "index": 1})
    ben("POST", b.path + "/columns", 403, json={"name": "Y", "index": 1})
    b.set_column("B", 409, name="a")
    b.set_column("B", 403, by=ben, name="Z")
    b.set_column("B", 422, limit=0)
    b.set_column("B", limit=2)
    assert b.set_column("B", name="b")["columns"][1] == {"id": b.cols["B"], "name": "b", "limit": 2, "tasks": []}


def test_at_most_ten_columns(ana):
    b = Board(ana, columns="ABCDEFGHI")
    ana("POST", b.path + "/columns", 201, json={"name": "X", "index": 8})
    ana("POST", b.path + "/columns", 409, json={"name": "Y", "index": 8})


def test_deleting_a_column(ana, ben):
    b = Board(ana, ben, columns="ABCDE", limits={"C": 2})
    for t, c in (("w", "A"), ("x", "B"), ("y", "B"), ("z", "C")):
        b.add(t, c)
    b.drop_column("B", expect=422)
    b.drop_column("B", "B", expect=422)
    b.drop_column("B", "C", expect=409)
    b.drop_column("B", "A", by=ben, expect=403)
    b.drop_column("A", "B", expect=409)
    b.drop_column("E", "B", expect=409)
    assert [c["name"] for c in b.drop_column("B", "A")["columns"]] == ["A", "C", "D", "E"]
    assert b.layout() == {"A": "wxy", "C": "z", "D": "", "E": ""}
    b.drop_column("D")
    b.drop_column("D", expect=404)


def test_deleting_a_column_follows_the_other_rules(ana, ben):
    b = Board(ana, ben, columns="ABCD", person_limit=1)
    x, y = b.add("x"), b.add("y", "B")
    b.depend(y, x)
    b.drop_column("B", "D", expect=409)  # y would be done before x
    b.move(x, "B")
    b.drop_column("B", "D")
    assert b.layout() == {"A": "", "C": "", "D": "yx"}
    assert b.task(y)["is_blocked"] is False


# --- changes, undo and redo

def test_revision_counts_changes_only(ana, ben):
    b = Board(ana)
    x = b.add("x")
    y = b.add("y")
    assert b.revision == 2
    b.move(x, "A", 0)
    b.move(y, "A")
    b.patch(x, title="x", estimate=0)
    b.moves((x, "B"), (x, "A", 0))
    b.set_column("B", limit=None)
    ana("PATCH", b.path, 200, json={"name": "Team"})
    b.move(x, "C", 7, expect=422)
    ana("POST", b.path + "/members", 201, json={"email": ben.email})
    assert b.revision == 2
    b.depend(y, x)
    ana("PATCH", b.path, 200, json={"name": "Other"})
    b.set_column("B", limit=3)
    b.delete(y)
    assert b.revision == 6
    b.undo()
    b.redo()
    assert b.revision == 8
    ana("DELETE", f"{b.path}/members/{ben.id}", 204)
    assert b.revision == 8


def test_expected_revision(ana):
    b = Board(ana)
    x = b.add("x", params={"revision": 0})
    b.add("y", params={"revision": 0}, expect=409)
    b.move(x, "B", params={"revision": 0}, expect=409)
    b.move(x, "B", params={"revision": 1})
    ana("PATCH", f"/tasks/{x['id']}", 409, json={"title": "z"}, params={"revision": 1})
    ana("PATCH", b.path, 409, json={"name": "z"}, params={"revision": 3})
    ana("DELETE", f"/columns/{b.cols['B']}", 409, params={"move_to": b.cols["A"], "revision": 1})
    ana("DELETE", f"/tasks/{x['id']}", 409, params={"revision": 1})
    assert b.layout() == {"A": "", "B": "x", "C": ""}
    ana("DELETE", f"/tasks/{x['id']}", 204, params={"revision": 2})


def test_undo_and_redo_restore_everything(ana):
    b = Board(ana, limits={"B": 3})
    seen = [content(b.get())]

    def did(_):
        seen.append(content(b.get()))
        assert seen[-1] != seen[-2]

    did(b.add("w", "B", estimate=2))
    w = b.get()["columns"][1]["tasks"][0]
    did(b.add("x", "B", assignee_id=ana.id))
    x = b.get()["columns"][1]["tasks"][1]
    did(b.add("y", "B"))
    y = b.get()["columns"][1]["tasks"][2]
    did(b.depend(y, x))
    did(b.depend(y, w))
    did(b.depend(x, w))
    did(b.patch(x, title="X", assignee_id=None))
    did(b.delete(x))  # from the middle of the column and of a chain
    did(b.moves((w, "C"), (y, "A")))
    did(b.set_column("B", name="Doing", limit=1))
    did(ana("POST", b.path + "/columns", 201, json={"name": "N", "index": 1}))
    did(b.drop_column("B"))
    did(ana("PATCH", b.path, 200, json={"name": "Z", "person_limit": 2}))
    for state in seen[-2::-1]:
        assert content(b.undo()) == state
    b.undo(409)
    for state in seen[1:]:
        assert content(b.redo()) == state
    b.redo(409)


def test_a_new_change_ends_redo(ana):
    b = Board(ana)
    x = b.add("x")
    b.add("y")
    b.undo()
    b.move(x, "A", 0)  # changes nothing, so redo is still possible
    b.redo()
    assert b.layout()["A"] == "xy"
    b.undo()
    b.undo()
    b.add("z")
    b.redo(409)
    assert b.layout()["A"] == "z"
    b.undo()
    assert b.layout()["A"] == ""
    b.undo(409)


def test_who_may_undo(ana, ben, cat):
    b = Board(ana, ben, cat)
    x = b.add("x", by=ben)
    b.move(x, "B", by=cat)
    b.undo(403, by=ben)
    b.undo(by=cat)
    b.redo(403, by=ben)
    b.undo(by=ben)
    b.redo(403, by=cat)
    b.redo(by=ana)
    b.redo(by=cat)
    assert b.layout() == {"A": "", "B": "x", "C": ""}
    b.undo(by=ana)
    log = ana("GET", b.path + "/activity", 200)
    assert [(e["revision"], e["user_id"], e["action"]) for e in log[::-1]] == [
        (1, ben.id, "change"), (2, cat.id, "change"), (3, cat.id, "undo"), (4, ben.id, "undo"),
        (5, ana.id, "redo"), (6, cat.id, "redo"), (7, ana.id, "undo")]


def test_undo_is_not_stopped_by_limits(ana):
    b = Board(ana)
    x, y = b.add("x", "B"), b.add("y", "B")
    b.set_column("B", limit=1)
    b.move(x, "A")
    b.undo()
    assert b.layout() == {"A": "", "B": "xy", "C": ""}
    b.move(y, "B", 0)
    b.move(y, "A")
    b.move(y, "B", expect=409)


def test_undone_tasks_and_columns_are_gone(ana):
    b = Board(ana)
    x = b.add("x")
    b.undo()
    b.task(x, 404)
    b.move(x, "B", expect=404)
    b.undo(409)
    b.redo()
    assert b.task(x) == x
    b.drop_column("B")
    b.add("y", "B", expect=422)
    b.undo()
    b.add("y", "B")


# --- schedule

def test_schedule(ana):
    b = Board(ana)
    a, c, d, e, f = (b.add(t, estimate=n) for t, n in (("a", 3), ("c", 2), ("d", 4), ("e", 1), ("f", 6)))
    b.depend(d, a)
    b.depend(d, c)
    b.depend(e, c)
    assert b.schedule() == (7, [
        (a["id"], 0, 3, True), (c["id"], 0, 2, False), (f["id"], 0, 6, False), (e["id"], 2, 3, False),
        (d["id"], 3, 7, True)])
    b.move(a, "C")
    assert b.schedule() == (6, [
        (c["id"], 0, 2, True), (f["id"], 0, 6, True), (d["id"], 2, 6, True), (e["id"], 2, 3, False)])


def test_schedule_lists_dependencies_first(ana):
    b = Board(ana)
    assert b.schedule() == (0, [])
    x, y, z = b.add("x", estimate=2), b.add("y"), b.add("z")
    b.depend(x, z)
    b.depend(z, y)
    w = b.add("w", "B")
    assert b.schedule() == (2, [
        (y["id"], 0, 0, True), (z["id"], 0, 0, True), (x["id"], 0, 2, True), (w["id"], 0, 0, False)])


# --- the rest

def together(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return sorted(r.result().status_code for r in [pool.submit(c) for c in calls])


def test_simultaneous_requests(ana):
    b = Board(ana, limits={"B": 3})
    data = {"title": "x", "column_id": b.cols["B"], "position": 0}
    assert together(*[lambda: ana("POST", b.path + "/tasks", json=data)] * 6) == [201] * 3 + [409] * 3
    assert b.layout()["B"] == "xxx" and b.revision == 3
    data = {"title": "y"}
    assert together(*[lambda: ana("POST", b.path + "/tasks", json=data, params={"revision": 3})] * 6) == [201] + [409] * 5
    got = together(*[lambda: ana("POST", b.path + "/undo")] * 6)
    assert set(got) == {200, 409} and b.revision == 4 + got.count(200)


@pytest.mark.parametrize("method,path", [
    ("GET", "/boards"), ("GET", f"/tasks/{uuid.uuid4()}"), ("POST", f"/boards/{uuid.uuid4()}/undo"),
    ("DELETE", f"/columns/{uuid.uuid4()}")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated("""
b = ana("POST", "/boards", 201, json={"name": "T", "columns": [{"name": "A"}, {"name": "B", "limit": 2}, {"name": "C"}]})
p = f"/boards/{b['id']}"
cols = [c["id"] for c in b["columns"]]
ana("POST", p + "/members", 201, json={"email": "ben@example.com"})
x = ben("POST", p + "/tasks", 201, json={"title": "x", "estimate": 2, "assignee_id": ben.id})
y = ben("POST", p + "/tasks", 201, json={"title": "y"})
ben("POST", f"/tasks/{y['id']}/dependencies", 201, json={"depends_on_id": x["id"]})
ben("POST", p + "/moves", 200, json={"moves": [{"task_id": x["id"], "column_id": cols[1]}]})
ben("PATCH", f"/tasks/{x['id']}", 200, json={"title": "z"})
ana("DELETE", f"/columns/{cols[1]}", 200, params={"move_to": cols[0]})
ana("POST", p + "/undo", 200)
ana("POST", p + "/redo", 200)
assert ana("GET", p + "/schedule", 200)["total"] == 2
assert len(ana("GET", p + "/activity", 200)) == 8
ana("DELETE", f"/tasks/{x['id']}", 204)
ana("DELETE", f"{p}/members/{ben.id}", 204)
ana("POST", p + "/undo", 409)
""")
