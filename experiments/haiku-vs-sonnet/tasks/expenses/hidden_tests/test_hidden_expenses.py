import uuid
from datetime import datetime, timedelta, timezone

import pytest
from hidden_support import Api


def group(owner, *others, **kw):
    g = owner("POST", "/groups", 201, json={"name": "Trip", "currency": "EUR", **kw})
    for u in others:
        g = owner("POST", f"/groups/{g['id']}/members", 201, json={"email": u.email})
    return g


def split(method, *entries):
    """Entries are users, or (user, value) pairs."""
    rows = [{"user_id": e[0].id, "value": e[1]} if isinstance(e, tuple) else {"user_id": e.id} for e in entries]
    return {"method": method, "entries": rows}


def body(amount, s, **kw):
    return {"description": "Dinner", "amount_cents": amount, "split": s, **kw}


def spend(user, g, amount, s, expect=201, headers=None, **kw):
    return user("POST", f"/groups/{g['id']}/expenses", expect, headers=headers, json=body(amount, s, **kw))


def pay(user, g, a, b, cents, expect=201, headers=None, **kw):
    data = {"from_user": a.id, "to_user": b.id, "amount_cents": cents, **kw}
    return user("POST", f"/groups/{g['id']}/settlements", expect, headers=headers, json=data)


def cents(e):
    return [s["amount_cents"] for s in e["shares"]]


def bal(user, g, **params):
    r = user("GET", f"/groups/{g['id']}/balances", 200, params=params)
    return [b["balance_cents"] for b in r["balances"]]


def transfers(user, g):
    r = user("GET", f"/groups/{g['id']}/balances", 200)
    return [(t["from_user"], t["to_user"], t["amount_cents"]) for t in r["transfers"]]


def test_group_and_members(ana, ben):
    g = group(ana, name="  Trip ")
    assert (g["name"], g["currency"], g["owner_id"]) == ("Trip", "EUR", ana.id)
    assert g["members"] == [{"user_id": ana.id, "email": ana.email}]
    g = ana("POST", f"/groups/{g['id']}/members", 201, json={"email": "BEN@Example.com"})
    assert [m["user_id"] for m in g["members"]] == [ana.id, ben.id]
    assert ben("GET", f"/groups/{g['id']}", 200) == g


@pytest.mark.parametrize("bad", [{"name": " "}, {"name": "x" * 101}, {"currency": "eur"}, {"currency": "EURO"}, {"currency": "E1R"}])
def test_invalid_group(ana, bad):
    ana("POST", "/groups", 422, json={"name": "Trip", "currency": "EUR", **bad})


def test_adding_members_errors(ana, ben, cat):
    g = group(ana, ben)
    path = f"/groups/{g['id']}/members"
    ben("POST", path, 403, json={"email": cat.email})
    ana("POST", path, 409, json={"email": ben.email})
    ana("POST", path, 404, json={"email": "nobody@example.com"})


def test_outsiders_get_404_everywhere(ana, ben, cat):
    g = group(ana, ben)
    e = spend(ana, g, 100, split("equal", ana, ben))
    p = f"/groups/{g['id']}"
    for path in (p, p + "/expenses", p + "/balances", f"{p}/expenses/{e['id']}"):
        cat("GET", path, 404)
    cat("POST", p + "/members", 404, json={"email": cat.email})
    spend(cat, g, 100, split("equal", ana), 404)
    pay(cat, g, ben, ana, 10, 404)
    cat("DELETE", f"{p}/expenses/{e['id']}", 404)
    ana("GET", f"/groups/{uuid.uuid4()}", 404)


def test_expense_fields_and_defaults(ana, ben):
    g = group(ana, ben)
    e = spend(ben, g, 1000, split("equal", ana, ben), description=" Taxi ")
    assert (e["description"], e["amount_cents"], e["paid_by"], e["created_by"], e["version"]) == (
        "Taxi", 1000, ben.id, ben.id, 1)
    assert e["spent_on"] == datetime.now(timezone.utc).date().isoformat()
    assert e["shares"] == [{"user_id": ana.id, "amount_cents": 500}, {"user_id": ben.id, "amount_cents": 500}]
    assert ana("GET", f"/groups/{g['id']}/expenses/{e['id']}", 200) == e


def test_payer_need_not_share(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ana, g, 100, split("equal", ana, cat), paid_by=ben.id)
    assert (e["paid_by"], e["created_by"]) == (ben.id, ana.id)
    assert bal(ana, g) == [-50, 100, -50]


def test_equal_split_leftover_goes_to_first_entries(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ana, g, 101, split("equal", cat, ana, ben))
    assert [s["user_id"] for s in e["shares"]] == [cat.id, ana.id, ben.id]
    assert cents(e) == [34, 34, 33]
    assert cents(spend(ana, g, 1, split("equal", ben, ana))) == [1, 0]


def test_shares_leftover_goes_to_largest_fraction(ana, ben, cat):
    g = group(ana, ben, cat)
    # 100 split 1:2:4 is 14.28, 28.57, 57.14 -> the spare cent goes to the second entry.
    assert cents(spend(ana, g, 100, split("shares", (ana, 1), (ben, 2), (cat, 4)))) == [14, 29, 57]
    # 100 split 5:5:3 is 38.46, 38.46, 23.07 -> tie, first listed.
    assert cents(spend(ana, g, 100, split("shares", (ana, 5), (ben, 5), (cat, 3)))) == [39, 38, 23]


def test_percent_split(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ana, g, 1000, split("percent", (ana, 33.33), (ben, 33.33), (cat, 33.34)))
    assert cents(e) == [333, 333, 334]
    # In binary floating point these add up to 100.00000000000001, but they are exactly 100.
    assert cents(spend(ana, g, 10_000, split("percent", (ana, 4.36), (ben, 15.21), (cat, 80.43)))) == [436, 1521, 8043]
    # 0.29, 0.29, 0.42 -> no whole cents at all; the spare one goes to the largest fraction.
    assert cents(spend(ana, g, 1, split("percent", (ana, 29), (ben, 29), (cat, 42)))) == [0, 0, 1]


def test_percent_split_ties_are_exact(ana, ben, cat):
    g = group(ana, ben, cat)
    # 150 at 1%, 7%, 92% is 1.5, 10.5, 138.0 -> an exact tie, so the first entry gets the cent.
    assert cents(spend(ana, g, 150, split("percent", (ana, 1), (ben, 7), (cat, 92)))) == [2, 10, 138]
    assert cents(spend(ana, g, 150, split("percent", (ben, 7), (ana, 1), (cat, 92)))) == [11, 1, 138]
    # 1800 at 55.1%, 5.2%, 39.7% is 991.8, 93.6, 714.6 -> two spare cents: first, then the tied second.
    # Binary floating point gets this tie wrong.
    assert cents(spend(ana, g, 1800, split("percent", (ana, 55.1), (ben, 5.2), (cat, 39.7)))) == [992, 94, 714]


def test_very_large_amounts_stay_exact(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ana, g, 2_000_000_003, split("shares", (ana, 1), (ben, 1), (cat, 1)))
    assert cents(e) == [666_666_668, 666_666_668, 666_666_667]


def test_exact_split(ana, ben):
    g = group(ana, ben)
    assert cents(spend(ana, g, 100, split("exact", (ana, 0), (ben, 100)))) == [0, 100]
    spend(ana, g, 100, split("exact", (ana, 50), (ben, 49)), 422)
    spend(ana, g, 100, split("exact", (ana, -1), (ben, 101)), 422)


@pytest.mark.parametrize("make", [
    lambda a, b: body(100, split("percent", (a, 50), (b, 49.99))),
    lambda a, b: body(100, split("percent", (a, 50.005), (b, 49.995))),
    lambda a, b: body(100, split("percent", (a, 0), (b, 100))),
    lambda a, b: body(100, split("shares", (a, 0), (b, 1))),
    lambda a, b: body(100, split("shares", (a, 1.5), (b, 1))),
    lambda a, b: body(100, split("shares", a, b)),
    lambda a, b: body(100, split("equal", a, a)),
    lambda a, b: body(100, split("equal")),
    lambda a, b: body(100, split("thirds", a, b)),
    lambda a, b: body(0, split("equal", a, b)),
    lambda a, b: body(100, split("equal", a, b), description="  "),
    lambda a, b: body(100, split("equal", a, b), spent_on="yesterday"),
])
def test_invalid_expense(ana, ben, make):
    g = group(ana, ben)
    ana("POST", f"/groups/{g['id']}/expenses", 422, json=make(ana, ben))


def test_payer_and_entries_must_be_members(ana, ben, cat):
    g = group(ana, ben)
    spend(ana, g, 100, split("equal", ana, cat), 422)
    spend(ana, g, 100, split("equal", ana, ben), 422, paid_by=cat.id)


def test_expense_list_order_and_paging(ana):
    g = group(ana)
    for name, day in (("a", "2025-03-02"), ("b", "2025-03-01"), ("c", "2025-03-02"), ("d", "2025-03-03")):
        spend(ana, g, 10, split("equal", ana), description=name, spent_on=day)
    path = f"/groups/{g['id']}/expenses"
    r = ana("GET", path, 200)
    assert [e["description"] for e in r["items"]] == ["d", "c", "a", "b"]
    assert (r["total"], r["skip"], r["limit"]) == (4, 0, 20)
    r = ana("GET", path, 200, params={"skip": 1, "limit": 2})
    assert [e["description"] for e in r["items"]] == ["c", "a"] and r["total"] == 4
    for bad in ({"limit": 0}, {"limit": 101}, {"skip": -1}):
        ana("GET", path, 422, params=bad)


def test_replace_expense(ana, ben):
    g = group(ana, ben)
    e = spend(ben, g, 1000, split("equal", ana, ben), spent_on="2025-01-01")
    path = f"/groups/{g['id']}/expenses/{e['id']}"
    new = body(300, split("shares", (ana, 2), (ben, 1)), description="Lunch", version=1, spent_on="2025-01-02")
    r = ben("PUT", path, 200, json=new)
    assert (r["id"], r["description"], r["version"], cents(r), r["spent_on"]) == (
        e["id"], "Lunch", 2, [200, 100], "2025-01-02")
    assert ben("GET", path, 200) == r
    assert bal(ana, g) == [-200, 200]


def test_replace_needs_current_version(ana):
    g = group(ana)
    e = spend(ana, g, 1000, split("equal", ana))
    path = f"/groups/{g['id']}/expenses/{e['id']}"
    ana("PUT", path, 422, json=body(5, split("equal", ana)))
    ana("PUT", path, 200, json=body(5, split("equal", ana), version=1))
    ana("PUT", path, 409, json=body(6, split("equal", ana), version=1))
    assert ana("GET", path, 200)["amount_cents"] == 5
    ana("PUT", path, 200, json=body(6, split("equal", ana), version=2))


def test_replace_applies_defaults_and_keeps_creator(ana, ben):
    g = group(ana, ben)
    e = spend(ben, g, 100, split("equal", ana, ben), spent_on="2025-01-01")
    r = ana("PUT", f"/groups/{g['id']}/expenses/{e['id']}", 200, json=body(100, split("equal", ana, ben), version=1))
    assert (r["paid_by"], r["created_by"]) == (ana.id, ben.id)
    assert r["spent_on"] == datetime.now(timezone.utc).date().isoformat()


def test_who_may_change_an_expense(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ben, g, 100, split("equal", ana, ben))
    path = f"/groups/{g['id']}/expenses/{e['id']}"
    cat("PUT", path, 403, json=body(5, split("equal", ana), version=1))
    cat("DELETE", path, 403)
    ana("DELETE", path, 204)


def test_deleted_expense_is_gone(ana, ben):
    g = group(ana, ben)
    e = spend(ana, g, 100, split("equal", ana, ben))
    path = f"/groups/{g['id']}/expenses/{e['id']}"
    ana("DELETE", path, 204)
    ana("GET", path, 404)
    ana("DELETE", path, 404)
    ana("PUT", path, 404, json=body(5, split("equal", ana), version=1))
    assert ana("GET", f"/groups/{g['id']}/expenses", 200)["total"] == 0
    assert bal(ana, g) == [0, 0]


def test_expense_ids_do_not_leak_between_groups(ana, ben):
    mine, shared = group(ana), group(ana, ben)
    e = spend(ana, mine, 100, split("equal", ana))
    ben("GET", f"/groups/{shared['id']}/expenses/{e['id']}", 404)
    ana("DELETE", f"/groups/{shared['id']}/expenses/{e['id']}", 404)


def test_settlement_changes_balances(ana, ben):
    g = group(ana, ben)
    spend(ana, g, 1000, split("equal", ana, ben))
    s = pay(ben, g, ben, ana, 200)
    assert (s["from_user"], s["to_user"], s["amount_cents"]) == (ben.id, ana.id, 200)
    assert s["settled_on"] == datetime.now(timezone.utc).date().isoformat() and s["id"]
    assert bal(ana, g) == [300, -300]
    pay(ana, g, ben, ana, 300)
    assert bal(ana, g) == [0, 0]


def test_settlement_limits(ana, ben, cat):
    g = group(ana, ben, cat)
    spend(ana, g, 300, split("equal", ana, ben, cat))  # ana +200, ben -100, cat -100
    pay(ben, g, ben, ana, 101, 409)
    pay(ana, g, ana, ben, 10, 409)
    pay(ben, g, ben, cat, 10, 409)
    pay(ben, g, ben, ana, 100)
    pay(ben, g, ben, ana, 1, 409)


def test_settlement_limited_by_what_is_owed_to_receiver(ana, ben, cat):
    g = group(ana, ben, cat)
    spend(ana, g, 100, split("exact", (cat, 100)))
    spend(ben, g, 30, split("exact", (cat, 30)))  # cat owes 130; ben is owed 30
    pay(cat, g, cat, ben, 31, 409)
    pay(cat, g, cat, ben, 30)


def test_settlement_errors(ana, ben, cat):
    g = group(ana, ben, cat)
    spend(ana, g, 200, split("equal", ana, ben))
    pay(cat, g, ben, ana, 10, 403)
    pay(ana, g, ana, ana, 10, 422)
    pay(ben, g, ben, ana, 0, 422)
    data = {"from_user": ben.id, "to_user": str(uuid.uuid4()), "amount_cents": 10}
    ben("POST", f"/groups/{g['id']}/settlements", 422, json=data)


def test_transfers_match_largest_debt_with_largest_credit(ana, ben, cat, client):
    dan = Api(client, "dan@example.com")
    g = group(ana, ben, cat, dan)
    spend(ana, g, 500, split("exact", (cat, 300), (dan, 200)))
    spend(ben, g, 400, split("exact", (cat, 100), (dan, 300)))
    # ana +500, ben +400, cat -400, dan -500
    assert transfers(ana, g) == [(dan.id, ana.id, 500), (cat.id, ben.id, 400)]


def test_transfer_ties_go_to_whoever_joined_first(ana, ben, cat):
    g = group(ana, ben, cat)
    spend(cat, g, 200, split("equal", ben, ana))
    assert transfers(ana, g) == [(ana.id, cat.id, 100), (ben.id, cat.id, 100)]
    assert transfers(cat, group(cat, ben)) == []


def test_transfers_reorder_after_each_step(ana, ben, cat, client):
    dan = Api(client, "dan@example.com")
    g = group(ana, ben, cat, dan)
    spend(ana, g, 1000, split("exact", (cat, 600), (dan, 400)))
    spend(ben, g, 500, split("exact", (cat, 500)))
    # ana +1000, ben +500, cat -1100, dan -400: cat pays ana 1000, dan pays ben 400, cat pays ben 100
    assert transfers(ana, g) == [(cat.id, ana.id, 1000), (dan.id, ben.id, 400), (cat.id, ben.id, 100)]


def test_balances_as_of_a_day(ana, ben):
    g = group(ana, ben)
    spend(ana, g, 100, split("equal", ana, ben), spent_on="2025-01-10")
    spend(ana, g, 1000, split("equal", ana, ben), spent_on="2025-01-20")
    pay(ben, g, ben, ana, 50, settled_on="2025-01-15")
    assert bal(ana, g, as_of="2025-01-09") == [0, 0]
    assert bal(ana, g, as_of="2025-01-10") == [50, -50]
    assert bal(ana, g, as_of="2025-01-15") == [0, 0]
    assert bal(ana, g) == [500, -500]
    ana("GET", f"/groups/{g['id']}/balances", 422, params={"as_of": "x"})


def test_removing_members_rules(ana, ben, cat):
    g = group(ana, ben, cat)
    p = f"/groups/{g['id']}/members/"
    ben("DELETE", p + cat.id, 403)
    ana("DELETE", p + ana.id, 409)
    ana("DELETE", p + str(uuid.uuid4()), 404)
    e = spend(ana, g, 100, split("equal", ana, ben))
    ana("DELETE", p + ben.id, 409)
    ben("DELETE", p + ben.id, 409)
    ana("DELETE", f"/groups/{g['id']}/expenses/{e['id']}", 204)
    ben("DELETE", p + ben.id, 204)
    ana("DELETE", p + cat.id, 204)
    ben("GET", f"/groups/{g['id']}", 404)


def test_rejoining_counts_as_last(ana, ben, cat):
    g = group(ana, ben, cat)
    ana("DELETE", f"/groups/{g['id']}/members/{ben.id}", 204)
    g = ana("POST", f"/groups/{g['id']}/members", 201, json={"email": ben.email})
    assert [m["user_id"] for m in g["members"]] == [ana.id, cat.id, ben.id]
    ben("GET", f"/groups/{g['id']}", 200)


def test_expenses_with_former_members_are_frozen(ana, ben, cat):
    g = group(ana, ben, cat)
    e = spend(ana, g, 100, split("equal", ana, ben))
    pay(ben, g, ben, ana, 50)
    ana("DELETE", f"/groups/{g['id']}/members/{ben.id}", 204)
    path = f"/groups/{g['id']}/expenses/{e['id']}"
    ana("DELETE", path, 409)
    ana("PUT", path, 409, json=body(5, split("equal", ana), version=1))
    assert bal(ana, g) == [0, 0]
    assert ana("GET", path, 200)["amount_cents"] == 100


def test_retry_returns_the_first_response(ana, ben):
    g = group(ana, ben)
    key = {"Idempotency-Key": "k1"}
    e = spend(ana, g, 100, split("equal", ana, ben), headers=key)
    assert spend(ana, g, 100, split("equal", ana, ben), 200, headers=key) == e
    assert ana("GET", f"/groups/{g['id']}/expenses", 200)["total"] == 1
    spend(ana, g, 101, split("equal", ana, ben), 409, headers=key)


def test_retry_after_change_or_delete(ana):
    g = group(ana)
    key = {"Idempotency-Key": "k1"}
    e = spend(ana, g, 100, split("equal", ana), headers=key)
    path = f"/groups/{g['id']}/expenses/{e['id']}"
    ana("PUT", path, 200, json=body(7, split("equal", ana), version=1))
    assert spend(ana, g, 100, split("equal", ana), 200, headers=key) == e
    ana("DELETE", path, 204)
    assert spend(ana, g, 100, split("equal", ana), 200, headers=key) == e
    assert ana("GET", f"/groups/{g['id']}/expenses", 200)["total"] == 0


def test_keys_are_separate_per_user_group_and_endpoint(ana, ben):
    g, other = group(ana, ben), group(ana, ben)
    key = {"Idempotency-Key": "k1"}
    spend(ana, g, 100, split("equal", ana, ben), headers=key)
    spend(ben, g, 100, split("equal", ana, ben), headers=key)
    spend(ana, other, 100, split("equal", ana, ben), headers=key)
    spend(ana, g, 100, split("equal", ana, ben))
    pay(ben, g, ben, ana, 10, headers=key)


def test_settlement_retry(ana, ben):
    g = group(ana, ben)
    spend(ana, g, 200, split("equal", ana, ben))
    key = {"Idempotency-Key": "s1"}
    s = pay(ben, g, ben, ana, 100, headers=key)
    assert pay(ben, g, ben, ana, 100, 200, headers=key) == s
    assert bal(ana, g) == [0, 0]


def test_failed_request_does_not_use_up_the_key(ana, ben):
    g = group(ana, ben)
    key = {"Idempotency-Key": "k1"}
    pay(ben, g, ben, ana, 50, 409, headers=key)
    spend(ana, g, 100, split("equal", ana, ben))
    pay(ben, g, ben, ana, 50, 201, headers=key)


@pytest.mark.parametrize("method,path", [("POST", "/groups"), ("GET", f"/groups/{uuid.uuid4()}"),
                                         ("GET", f"/groups/{uuid.uuid4()}/balances")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated("""
g = ana("POST", "/groups", 201, json={"name": "T", "currency": "EUR"})
p = "/groups/" + g["id"]
ana("POST", p + "/members", 201, json={"email": "ben@example.com"})
split = {"method": "equal", "entries": [{"user_id": ana.id}, {"user_id": ben.id}]}
h = {"Idempotency-Key": "k"}
e = ana("POST", p + "/expenses", 201, headers=h, json={"description": "x", "amount_cents": 101, "split": split})
ana("POST", p + "/expenses", 200, headers=h, json={"description": "x", "amount_cents": 101, "split": split})
ben("POST", p + "/settlements", 201, json={"from_user": ben.id, "to_user": ana.id, "amount_cents": 50})
assert [b["balance_cents"] for b in ana("GET", p + "/balances", 200)["balances"]] == [0, 0]
ana("DELETE", p + "/expenses/" + e["id"], 204)
""")
