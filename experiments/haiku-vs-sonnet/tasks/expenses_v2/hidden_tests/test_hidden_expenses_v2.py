import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from hidden_support import Api

TODAY = datetime.now(timezone.utc).date()


def group(owner, *others, **kw):
    g = owner("POST", "/groups", 201, json={"name": "Trip", "currency": "EUR", **kw})
    for u in others:
        g = owner("POST", f"/groups/{g['id']}/members", 201, json={"email": u.email})
    return g


def split(method, *entries):
    rows = [{"user_id": e[0].id, "value": e[1]} if isinstance(e, tuple) else {"user_id": e.id} for e in entries]
    return {"method": method, "entries": rows}


def bill(*items, **kw):
    """Items are (cents, user, user, ...)."""
    rows = [{"name": f"item {i}", "amount_cents": it[0], "user_ids": [u.id for u in it[1:]]} for i, it in enumerate(items)]
    return {"method": "items", "items": rows, **kw}


def payers(*pairs):
    return [{"user_id": u.id, "amount_cents": c} for u, c in pairs]


def body(amount, s, **kw):
    return {"description": "Dinner", "amount_cents": amount, "split": s, **kw}


def spend(user, g, amount, s, expect=201, headers=None, **kw):
    return user("POST", f"/groups/{g['id']}/expenses", expect, headers=headers, json=body(amount, s, **kw))


def at(g, e, tail=""):
    return f"/groups/{g['id']}/expenses/{e['id']}{tail}"


def replace(user, g, e, amount, s, expect=200, **kw):
    return user("PUT", at(g, e), expect, json=body(amount, s, **{"version": e["version"], **kw}))


def revert(user, g, e, to, version, expect=200):
    return user("POST", at(g, e, "/revert"), expect, json={"to_version": to, "version": version})


def history(user, g, e):
    return user("GET", at(g, e, "/history"), 200)


def pay(user, g, a, b, cents, expect=201, headers=None, **kw):
    data = {"from_user": a.id, "to_user": b.id, "amount_cents": cents, **kw}
    return user("POST", f"/groups/{g['id']}/settlements", expect, headers=headers, json=data)


def close(user, g, through, expect=200):
    return user("POST", f"/groups/{g['id']}/close", expect, json={"through": str(through)})


def cents(e, key="shares"):
    return [s["amount_cents"] for s in e[key]]


def who(e, key="shares"):
    return [s["user_id"] for s in e[key]]


def bal(user, g, **params):
    r = user("GET", f"/groups/{g['id']}/balances", 200, params=params)
    return [b["balance_cents"] for b in r["balances"]]


def statement(user, g, who, a, b, expect=200):
    return user("GET", f"/groups/{g['id']}/statement", expect, params={"user_id": who.id, "from": a, "to": b})


# --- groups and members

def test_group_and_members(ana, ben, cat):
    g = group(ana, name=" Trip ")
    assert (g["name"], g["currency"], g["owner_id"], g["closed_through"]) == ("Trip", "EUR", ana.id, None)
    g = ana("POST", f"/groups/{g['id']}/members", 201, json={"email": "BEN@Example.com"})
    assert g["members"] == [{"user_id": ana.id, "email": ana.email}, {"user_id": ben.id, "email": ben.email}]
    assert ben("GET", f"/groups/{g['id']}", 200) == g
    path = f"/groups/{g['id']}/members"
    ben("POST", path, 403, json={"email": cat.email})
    ana("POST", path, 409, json={"email": ben.email})
    ana("POST", path, 404, json={"email": "nobody@example.com"})
    ana("POST", "/groups", 422, json={"name": "x", "currency": "eur"})


def test_removing_and_rejoining(ana, ben, cat):
    g = group(ana, ben, cat)
    p = f"/groups/{g['id']}/members/"
    ben("DELETE", p + cat.id, 403)
    ana("DELETE", p + ana.id, 409)
    e = spend(ana, g, 100, split("equal", ana, ben))
    ben("DELETE", p + ben.id, 409)
    ana("DELETE", at(g, e), 204)
    ben("DELETE", p + ben.id, 204)
    ana("DELETE", p + ben.id, 404)
    ben("GET", f"/groups/{g['id']}", 404)
    g = ana("POST", f"/groups/{g['id']}/members", 201, json={"email": ben.email})
    assert [m["user_id"] for m in g["members"]] == [ana.id, cat.id, ben.id]


def test_outsiders_get_404_everywhere(ana, ben, cat):
    g = group(ana, ben)
    e = spend(ana, g, 100, split("equal", ana, ben))
    p = f"/groups/{g['id']}"
    for path in (p, p + "/expenses", p + "/balances", at(g, e), at(g, e, "/history")):
        cat("GET", path, 404)
    statement(cat, g, ana, "2025-01-01", "2025-01-02", 404)
    revert(cat, g, e, 1, 1, 404)
    close(cat, g, TODAY - timedelta(days=1), 404)
    pay(cat, g, ben, ana, 10, 404)
    spend(cat, g, 100, split("equal", ana), 404)


# --- expenses: fields, payers, currencies

def test_expense_fields_and_defaults(ana, ben):
    g = group(ana, ben)
    e = spend(ben, g, 1000, split("equal", ana, ben), description=" Taxi ")
    assert (e["description"], e["amount_cents"], e["currency"], e["rate"], e["group_amount_cents"]) == (
        "Taxi", 1000, "EUR", "1.000000", 1000)
    assert (e["created_by"], e["version"], e["spent_on"]) == (ben.id, 1, TODAY.isoformat())
    assert e["paid_by"] == [{"user_id": ben.id, "amount_cents": 1000}]
    assert e["shares"] == [{"user_id": ana.id, "amount_cents": 500}, {"user_id": ben.id, "amount_cents": 500}]
    assert ana("GET", at(g, e), 200) == e


def test_several_payers(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ana, g, 900, split("equal", ana, ben, cat), paid_by=payers((cat, 500), (ben, 400)))
    assert e["paid_by"] == payers((cat, 500), (ben, 400))
    assert bal(ana, g) == [-300, 100, 200]


@pytest.mark.parametrize("make", [
    lambda a, b, c: payers((a, 50), (b, 49)), lambda a, b, c: payers((a, 50), (a, 50)),
    lambda a, b, c: payers((a, 0), (b, 100)), lambda a, b, c: [], lambda a, b, c: payers((a, 50), (c, 50)),
])
def test_invalid_payers(ana, ben, cat, make):
    g = group(ana, ben)
    spend(ana, g, 100, split("equal", ana, ben), 422, paid_by=make(ana, ben, cat))


@pytest.mark.parametrize("amount,rate,want,shown", [
    (1000, "1.1", 1100, "1.100000"), (150, "0.33", 50, "0.330000"), (50, "0.03", 2, "0.030000"),
    (7, "0.5", 4, "0.500000"), (5, "0.5", 3, "0.500000"), (1_000_000_007, "1.234567", 1_234_567_009, "1.234567"),
    (100, "1.005", 101, "1.005000"), (100, "0.004999", 0, None), (100, "0.005", 1, "0.005000"),
])
def test_conversion_rounds_half_up(ana, ben, amount, rate, want, shown):
    g = group(ana, ben)
    if not want:
        spend(ana, g, amount, split("equal", ana), 422, currency="USD", rate=rate)
        return
    e = spend(ana, g, amount, split("equal", ana), currency="USD", rate=rate)
    assert (e["amount_cents"], e["currency"], e["rate"], e["group_amount_cents"]) == (amount, "USD", shown, want)


@pytest.mark.parametrize("kw", [
    {"currency": "USD"}, {"rate": "1.1"}, {"currency": "EUR", "rate": "1"}, {"currency": "USD", "rate": "0"},
    {"currency": "USD", "rate": "-1"}, {"currency": "USD", "rate": "1.1234567"}, {"currency": "usd", "rate": "1.1"},
    {"currency": "USD", "rate": "abc"},
])
def test_invalid_currency_or_rate(ana, kw):
    spend(ana, group(ana), 100, split("equal", ana), 422, **kw)


def test_payers_and_shares_are_converted_exactly(ana, ben, cat):
    g = group(ana, ben, cat)
    # 100 at 1.01 is 101. Payers 50/50 -> 50.5 each, tie, first listed. Shares 33.67 each -> first two.
    e = spend(ana, g, 100, split("equal", cat, ana, ben), currency="USD", rate="1.01", paid_by=payers((ben, 50), (ana, 50)))
    assert (who(e, "paid_by"), cents(e, "paid_by")) == ([ben.id, ana.id], [51, 50])
    assert (who(e), cents(e)) == ([cat.id, ana.id, ben.id], [34, 34, 33])
    assert bal(ana, g) == [50 - 34, 51 - 33, -34]


def test_exact_split_in_another_currency(ana, ben, cat):
    g = group(ana, ben, cat)
    # 1000 at 0.333 is 333; exact parts 333/3 of 1:2:7 -> 33.3, 66.6, 233.1
    e = spend(ana, g, 1000, split("exact", (ana, 100), (ben, 200), (cat, 700)), currency="USD", rate="0.333")
    assert cents(e) == [33, 67, 233]


# --- splitting

def test_equal_and_shares(ana, ben, cat):
    g = group(ana, ben, cat)
    assert cents(spend(ana, g, 101, split("equal", cat, ana, ben))) == [34, 34, 33]
    assert cents(spend(ana, g, 100, split("shares", (ana, 1), (ben, 2), (cat, 4)))) == [14, 29, 57]
    assert cents(spend(ana, g, 100, split("shares", (ana, 5), (ben, 5), (cat, 3)))) == [39, 38, 23]


def test_percent_is_exact(ana, ben, cat):
    g = group(ana, ben, cat)
    assert cents(spend(ana, g, 10_000, split("percent", (ana, 4.36), (ben, 15.21), (cat, 80.43)))) == [436, 1521, 8043]
    assert cents(spend(ana, g, 1800, split("percent", (ana, 55.1), (ben, 5.2), (cat, 39.7)))) == [992, 94, 714]
    spend(ana, g, 100, split("percent", (ana, 50), (ben, 49.99)), 422)


def test_itemised_bill(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ana, g, 2400, bill((1200, cat, ana), (800, ben), extra_cents=400))
    # cat 600, ana 600, ben 800 of 2000; the extra 400 adds 120, 120, 160
    assert (who(e), cents(e)) == ([cat.id, ana.id, ben.id], [720, 720, 960])


def test_itemised_bill_rounds_once_at_the_end(ana, ben, cat):
    g = group(ana, ben, cat)
    # Each item is 1/3 each; together everyone's part is exactly 100.
    assert cents(spend(ana, g, 300, bill((100, ana, ben, cat), (100, ana, ben, cat), (100, ana, ben, cat)))) == [100, 100, 100]
    # ana 100/3, ben 100/3 + 50, cat 100/3 + 50 of 200, plus 20 extra: 36.67, 91.67, 91.67 -> ties, first two
    e = spend(ana, g, 220, bill((100, ana, ben, cat), (100, ben, cat), extra_cents=20))
    assert cents(e) == [37, 92, 91]


def test_itemised_bill_in_another_currency(ana, ben, cat):
    g = group(ana, ben, cat)
    # ana 50 + 100 = 150, ben 50, of 200; 211 at 0.9 is 189.9 -> 190; 142.5 and 47.5 -> tie, first
    e = spend(ana, g, 211, bill((100, ana, ben), (100, ana), extra_cents=11), currency="USD", rate="0.9")
    assert (e["group_amount_cents"], cents(e)) == (190, [143, 47])


@pytest.mark.parametrize("make", [
    lambda a, b, c: bill((60, a), (30, b), extra_cents=9), lambda a, b, c: bill((60, a), (50, b), extra_cents=-10),
    lambda a, b, c: bill((100, a, a)), lambda a, b, c: bill((100,)), lambda a, b, c: bill(),
    lambda a, b, c: bill((100, a), (0, b)), lambda a, b, c: bill((100, a, c)),
    lambda a, b, c: split("shares", (a, 0), (b, 1)), lambda a, b, c: split("shares", (a, 1.5), (b, 1)),
    lambda a, b, c: split("exact", (a, 50), (b, 49)), lambda a, b, c: split("equal", a, a),
    lambda a, b, c: split("equal"), lambda a, b, c: split("equal", a, c), lambda a, b, c: split("thirds", a),
])
def test_invalid_split(ana, ben, cat, make):
    g = group(ana, ben)
    spend(ana, g, 100, make(ana, ben, cat), 422)


def test_expense_list(ana):
    g = group(ana)
    es = [spend(ana, g, 10, split("equal", ana), description=n, spent_on=d) for n, d in (
        ("a", "2025-03-02"), ("b", "2025-03-01"), ("c", "2025-03-02"), ("d", "2025-03-03"), ("x", "2025-03-02"))]
    ana("DELETE", at(g, es[4]), 204)
    path = f"/groups/{g['id']}/expenses"
    r = ana("GET", path, 200)
    assert [e["description"] for e in r["items"]] == ["d", "c", "a", "b"]
    assert (r["total"], r["skip"], r["limit"]) == (4, 0, 20)
    r = ana("GET", path, 200, params={"skip": 1, "limit": 2})
    assert [e["description"] for e in r["items"]] == ["c", "a"] and r["total"] == 4
    ana("GET", path, 422, params={"limit": 101})


# --- changing expenses

def test_replace(ana, ben):
    g = group(ana, ben)
    e = spend(ben, g, 1000, split("equal", ana, ben), spent_on="2025-01-01", currency="USD", rate="2",
              paid_by=payers((ana, 1000)))
    r = replace(ana, g, e, 300, split("shares", (ana, 2), (ben, 1)), description="Lunch")
    assert (r["id"], r["description"], r["version"], cents(r), r["created_by"]) == (e["id"], "Lunch", 2, [200, 100], ben.id)
    # everything left out goes back to the defaults of create
    assert (r["currency"], r["rate"], r["spent_on"]) == ("EUR", "1.000000", TODAY.isoformat())
    assert r["paid_by"] == payers((ana, 300))
    assert bal(ana, g) == [100, -100]
    replace(ana, g, e, 5, split("equal", ana), 409)  # version 1 is out of date
    ana("PUT", at(g, e), 422, json=body(5, split("equal", ana)))


def test_who_may_change_an_expense(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ben, g, 100, split("equal", ana, ben))
    replace(cat, g, e, 5, split("equal", ana), 403)
    cat("DELETE", at(g, e), 403)
    replace(ben, g, e, 200, split("equal", ana, ben))
    revert(cat, g, e, 1, 2, 403)
    revert(ana, g, e, 1, 2)
    ana("DELETE", at(g, e), 204)


def test_deleted_expense_is_gone(ana, ben):
    g = group(ana, ben)
    e = spend(ana, g, 100, split("equal", ana, ben))
    ana("DELETE", at(g, e), 204)
    ana("GET", at(g, e), 404)
    ana("DELETE", at(g, e), 404)
    replace(ana, g, e, 5, split("equal", ana), 404, version=2)
    assert bal(ana, g) == [0, 0]
    assert statement(ana, g, ana, "2020-01-01", str(TODAY))["lines"] == []
    other = group(ana)
    ana("GET", f"/groups/{other['id']}/expenses/{e['id']}/history", 404)


def test_history(ana, ben):
    g = group(ana, ben)
    e1 = spend(ben, g, 100, split("equal", ana, ben))
    e2 = replace(ana, g, e1, 200, split("equal", ben))
    ben("DELETE", at(g, e1), 204)
    assert history(ana, g, e1) == [
        {"version": 1, "action": "created", "changed_by": ben.id, "expense": e1},
        {"version": 2, "action": "replaced", "changed_by": ana.id, "expense": e2},
        {"version": 3, "action": "deleted", "changed_by": ben.id, "expense": None},
    ]


def test_revert(ana, ben):
    g = group(ana, ben)
    e1 = spend(ben, g, 101, split("equal", ana, ben), currency="USD", rate="1.5", spent_on="2025-01-05")
    replace(ben, g, e1, 200, split("equal", ben), spent_on="2025-02-05")
    r = revert(ana, g, e1, 1, 2)
    assert r == {**e1, "version": 3}
    assert ana("GET", at(g, e1), 200) == r
    assert bal(ana, g, as_of="2025-01-05") == bal(ana, g) == [-76, 76]
    last = history(ana, g, e1)[-1]
    assert (last["version"], last["action"], last["changed_by"], last["expense"]) == (3, "reverted", ana.id, r)


def test_revert_brings_back_a_deleted_expense(ana, ben):
    g = group(ana, ben)
    e = spend(ana, g, 100, split("equal", ana, ben))
    ana("DELETE", at(g, e), 204)
    revert(ana, g, e, 1, 1, 409)
    assert revert(ana, g, e, 1, 2)["version"] == 3
    assert bal(ana, g) == [50, -50]
    assert ana("GET", f"/groups/{g['id']}/expenses", 200)["total"] == 1
    revert(ana, g, e, 2, 3, 422)  # a deletion
    revert(ana, g, e, 3, 3, 422)  # the current version
    revert(ana, g, e, 4, 3, 422)
    revert(ana, g, e, 1, 2, 409)


def test_expenses_with_former_members_are_frozen(ana, ben, cat):
    g = group(ana, ben, cat)
    shared = spend(ana, g, 100, split("equal", ana, ben))
    paid = spend(ana, g, 100, split("equal", ana, cat), paid_by=payers((ana, 50), (ben, 50)))
    ana("DELETE", f"/groups/{g['id']}/members/{ben.id}", 204)
    for e in (shared, paid):
        ana("DELETE", at(g, e), 409)
        replace(ana, g, e, 5, split("equal", ana), 409)


def test_revert_needs_everyone_present(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ana, g, 100, split("equal", ana, ben))
    replace(ana, g, e, 100, split("equal", ana, cat))
    gone = spend(ana, g, 100, split("equal", ana, ben))
    ana("DELETE", at(g, gone), 204)
    ana("DELETE", f"/groups/{g['id']}/members/{ben.id}", 204)
    revert(ana, g, e, 1, 2, 409)
    revert(ana, g, gone, 1, 2, 409)
    ana("POST", f"/groups/{g['id']}/members", 201, json={"email": ben.email})
    revert(ana, g, e, 1, 2)
    revert(ana, g, gone, 1, 2)


# --- settling, closing

def test_settlements(ana, ben, cat):
    g = group(ana, ben, cat)
    spend(ana, g, 300, split("equal", ana, ben, cat))
    s = pay(ben, g, ben, ana, 60)
    assert (s["from_user"], s["to_user"], s["amount_cents"], s["settled_on"]) == (ben.id, ana.id, 60, TODAY.isoformat())
    assert bal(ana, g) == [140, -40, -100]
    pay(ben, g, ben, ana, 41, 409)
    pay(ben, g, ben, cat, 10, 409)
    pay(cat, g, ben, ana, 10, 403)
    pay(ana, g, ana, ana, 10, 422)
    pay(ben, g, ben, ana, 0, 422)
    pay(ana, g, ben, ana, 40)


def test_closing_the_books(ana, ben):
    g = group(ana, ben)
    close(ben, g, "2025-01-31", 403)
    close(ana, g, TODAY, 422)
    assert close(ana, g, "2025-01-31")["closed_through"] == "2025-01-31"
    assert ben("GET", f"/groups/{g['id']}", 200)["closed_through"] == "2025-01-31"
    close(ana, g, "2025-01-31", 409)
    close(ana, g, "2025-01-30", 409)
    close(ana, g, TODAY - timedelta(days=1))


def test_nothing_changes_in_a_closed_period(ana, ben):
    g = group(ana, ben)
    s = split("equal", ana, ben)
    old, new = spend(ana, g, 100, s, spent_on="2025-01-31"), spend(ana, g, 100, s, spent_on="2025-02-01")
    close(ana, g, "2025-01-31")
    spend(ana, g, 100, s, 409, spent_on="2025-01-31")
    pay(ben, g, ben, ana, 10, 409, settled_on="2025-01-15")
    ana("DELETE", at(g, old), 409)
    replace(ana, g, old, 100, s, 409, spent_on="2025-02-10")  # moving it out
    replace(ana, g, new, 100, s, 409, spent_on="2025-01-10")  # moving it in
    replace(ana, g, new, 200, s, spent_on="2025-02-02")
    pay(ben, g, ben, ana, 10, settled_on="2025-02-01")
    assert bal(ana, g, as_of="2025-01-31") == [50, -50]


def test_reverting_respects_closed_periods(ana, ben):
    g = group(ana, ben)
    s = split("equal", ana, ben)
    moved = spend(ana, g, 100, s, spent_on="2025-01-10")
    replace(ana, g, moved, 100, s, spent_on="2025-03-10")
    deleted = spend(ana, g, 100, s, spent_on="2025-01-10")
    ana("DELETE", at(g, deleted), 204)
    late = spend(ana, g, 100, s, spent_on="2025-03-01")
    replace(ana, g, late, 100, s, spent_on="2025-01-05")
    close(ana, g, "2025-01-31")
    revert(ana, g, moved, 1, 2, 409)
    revert(ana, g, deleted, 1, 2, 409)
    revert(ana, g, late, 1, 2, 409)
    assert bal(ana, g) == [100, -100]


# --- balances and statement

def test_transfers(ana, ben, cat, client):
    dan = Api(client, "dan@example.com")
    g = group(ana, ben, cat, dan)
    spend(ana, g, 1500, split("exact", (cat, 1100), (dan, 400)), paid_by=payers((ana, 1000), (ben, 500)))
    r = ana("GET", f"/groups/{g['id']}/balances", 200)
    assert [(t["from_user"], t["to_user"], t["amount_cents"]) for t in r["transfers"]] == [
        (cat.id, ana.id, 1000), (dan.id, ben.id, 400), (cat.id, ben.id, 100)]


def test_transfer_ties_go_to_whoever_joined_first(ana, ben, cat):
    g = group(ana, ben, cat)
    spend(cat, g, 200, split("equal", ben, ana))
    r = ana("GET", f"/groups/{g['id']}/balances", 200)
    assert [t["from_user"] for t in r["transfers"]] == [ana.id, ben.id]


def test_balances_as_of_a_day(ana, ben):
    g = group(ana, ben)
    s = split("equal", ana, ben)
    spend(ana, g, 100, s, spent_on="2025-01-10")
    spend(ana, g, 1000, s, spent_on="2025-01-20")
    pay(ben, g, ben, ana, 50, settled_on="2025-01-15")
    assert [bal(ana, g, as_of=f"2025-01-{d}") for d in ("09", "10", "15", "20")] == [[0, 0], [50, -50], [0, 0], [500, -500]]


def test_statement(ana, ben, cat):
    g = group(ana, ben, cat)
    s = split("equal", ana, ben)
    spend(ana, g, 100, s, spent_on="2025-01-05")
    c = spend(ana, g, 300, s, spent_on="2025-01-20")
    p = pay(ben, g, ben, ana, 80, settled_on="2025-01-12")
    b = spend(ben, g, 40, s, spent_on="2025-01-12")
    a = spend(ana, g, 60, s, spent_on="2025-01-10")
    spend(ana, g, 60, split("equal", ana, cat), spent_on="2025-01-11")  # ben has no part in it
    spend(ana, g, 60, s, spent_on="2025-01-21")
    out = statement(cat, g, ben, "2025-01-10", "2025-01-20")
    assert out["opening_cents"] == -50 and out["closing_cents"] == -130
    got = [(x["date"], x["kind"], x["id"], x["change_cents"], x["balance_cents"]) for x in out["lines"]]
    assert got == [
        ("2025-01-10", "expense", a["id"], -30, -80), ("2025-01-12", "expense", b["id"], 20, -60),
        ("2025-01-12", "settlement", p["id"], 80, 20), ("2025-01-20", "expense", c["id"], -150, -130)]


def test_statement_payer_and_sharer_and_zero_lines(ana, ben):
    g = group(ana, ben)
    e = spend(ana, g, 100, split("equal", ana, ben), paid_by=payers((ana, 50), (ben, 50)), spent_on="2025-01-05")
    f = spend(ana, g, 100, split("exact", (ben, 0), (ana, 100)), spent_on="2025-01-05")
    lines = statement(ana, g, ben, "2025-01-05", "2025-01-05")["lines"]
    assert [(x["id"], x["change_cents"]) for x in lines] == [(e["id"], 0), (f["id"], 0)]


def test_statement_errors_and_agreement_with_balances(ana, ben, cat):
    g = group(ana, ben)
    statement(ana, g, cat, "2025-01-01", "2025-01-02", 404)
    statement(ana, g, ben, "2025-01-03", "2025-01-02", 422)
    spend(ana, g, 333, split("percent", (ana, 33.33), (ben, 66.67)), currency="USD", rate="0.77", spent_on="2025-01-02")
    e = spend(ana, g, 99, split("equal", ana, ben), spent_on="2025-01-01")
    replace(ana, g, e, 199, split("equal", ana, ben), spent_on="2025-01-03")
    out = statement(ana, g, ben, "2025-01-03", "2025-01-31")
    assert out["opening_cents"] == bal(ana, g, as_of="2025-01-02")[1]
    assert out["closing_cents"] == bal(ana, g)[1]
    assert len(out["lines"]) == 1


# --- retries and requests at the same moment

def test_retry_returns_the_first_response(ana, ben):
    g = group(ana, ben)
    key = {"Idempotency-Key": "k1"}
    s = split("equal", ana, ben)
    e = spend(ana, g, 100, s, headers=key, spent_on="2025-01-05")
    replace(ana, g, e, 7, s, spent_on="2025-01-05")
    close(ana, g, "2025-01-31")
    assert spend(ana, g, 100, s, 200, headers=key, spent_on="2025-01-05") == e  # even though the period is closed
    spend(ana, g, 101, s, 409, headers=key, spent_on="2025-01-05")
    assert ana("GET", f"/groups/{g['id']}/expenses", 200)["total"] == 1


def test_retry_after_a_member_left(ana, ben):
    g = group(ana, ben)
    key = {"Idempotency-Key": "k1"}
    e = spend(ana, g, 100, split("equal", ana, ben), headers=key)
    p = pay(ben, g, ben, ana, 50, headers=key)
    assert pay(ben, g, ben, ana, 50, 200, headers=key) == p
    ana("DELETE", f"/groups/{g['id']}/members/{ben.id}", 204)
    assert spend(ana, g, 100, split("equal", ana, ben), 200, headers=key) == e


def test_keys_are_separate_and_failures_free_them(ana, ben):
    g, other = group(ana, ben), group(ana, ben)
    key = {"Idempotency-Key": "k1"}
    s = split("equal", ana, ben)
    pay(ben, g, ben, ana, 50, 409, headers=key)
    spend(ana, g, 100, s, headers=key)
    spend(ben, g, 100, s, headers=key)
    spend(ana, other, 100, s, headers=key)
    spend(ana, g, 100, s)
    pay(ben, g, ben, ana, 50, headers=key)


def together(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return [f.result() for f in [pool.submit(c) for c in calls]]


def test_simultaneous_retries_create_one_expense(ana, ben):
    g = group(ana, ben)
    for i in range(3):
        key, data = {"Idempotency-Key": f"k{i}"}, body(100, split("equal", ana, ben))
        got = together(*[lambda: ana("POST", f"/groups/{g['id']}/expenses", headers=key, json=data)] * 6)
        assert sorted(r.status_code for r in got) == [200] * 5 + [201]
        assert len({r.json()["id"] for r in got}) == 1
    assert ana("GET", f"/groups/{g['id']}/expenses", 200)["total"] == 3


def test_simultaneous_settlements_stay_within_what_is_owed(ana, ben):
    g = group(ana, ben)
    for _ in range(3):
        spend(ana, g, 200, split("equal", ana, ben))
        data = {"from_user": ben.id, "to_user": ana.id, "amount_cents": 50}
        got = together(*[lambda: ben("POST", f"/groups/{g['id']}/settlements", json=data)] * 6)
        assert sorted(r.status_code for r in got) == [201] * 2 + [409] * 4
        assert bal(ana, g) == [0, 0]


def test_simultaneous_changes_need_the_current_version(ana):
    g = group(ana)
    e = spend(ana, g, 10, split("equal", ana))
    calls = [lambda i=i: ana("PUT", at(g, e), json=body(i, split("equal", ana), version=1)) for i in range(1, 7)]
    assert sorted(r.status_code for r in together(*calls)) == [200] + [409] * 5
    assert [h["version"] for h in history(ana, g, e)] == [1, 2]


@pytest.mark.parametrize("method,path", [("POST", "/groups"), ("GET", f"/groups/{uuid.uuid4()}/statement"),
                                         ("GET", f"/groups/{uuid.uuid4()}/balances")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated("""
g = ana("POST", "/groups", 201, json={"name": "T", "currency": "EUR"})
p = "/groups/" + g["id"]
ana("POST", p + "/members", 201, json={"email": "ben@example.com"})
bill = {"method": "items", "items": [{"name": "a", "amount_cents": 100, "user_ids": [ana.id, ben.id]}], "extra_cents": 1}
data = {"description": "x", "amount_cents": 101, "split": bill, "currency": "USD", "rate": "2", "spent_on": "2025-01-05"}
h = {"Idempotency-Key": "k"}
e = ana("POST", p + "/expenses", 201, headers=h, json=data)
ana("POST", p + "/expenses", 200, headers=h, json=data)
ben("POST", p + "/settlements", 201, json={"from_user": ben.id, "to_user": ana.id, "amount_cents": 101})
ana("PUT", p + "/expenses/" + e["id"], 200, json={**data, "version": 1})
ana("DELETE", p + "/expenses/" + e["id"], 204)
ana("POST", p + "/expenses/" + e["id"] + "/revert", 200, json={"to_version": 1, "version": 3})
ana("POST", p + "/close", 200, json={"through": "2025-01-31"})
assert len(ana("GET", p + "/expenses/" + e["id"] + "/history", 200)) == 4
assert [b["balance_cents"] for b in ana("GET", p + "/balances", 200)["balances"]] == [0, 0]
""")
