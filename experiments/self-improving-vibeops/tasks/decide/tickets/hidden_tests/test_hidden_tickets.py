import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from hidden_support import Api

UTC = timezone.utc
T0 = datetime(2031, 3, 3, 12, 0, tzinfo=UTC)  # when sales start
START = T0 + timedelta(days=30)


def after(minutes=0, **kw):
    return T0 + timedelta(minutes=minutes, **kw)


def when(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    assert d.utcoffset() == timedelta(0), f"not explicit UTC: {s}"
    return d


DOCUMENTED = set("""id name starts_at sales_start sales_end capacity max_per_user hold_minutes ticket_types price_cents quantity
    organizer_id cancelled available code percent max_uses ticket_type_ids event_id items ticket_type_id user_id created_at
    expires_at status unit_price_cents discount_cents total_cents refunded_quantity refunded_cents amount_cents order
    refunded_orders held sold refunded revenue_cents""".split())


def tidy(x):
    """The same moment may be written in several ways, so date-times are brought into one form.
    Fields that the task does not mention are dropped."""
    if isinstance(x, list):
        return [tidy(i) for i in x]
    if isinstance(x, dict):
        return {k: when(v).isoformat() if isinstance(v, str) and (k.endswith("_at") or k.startswith("sales_"))
                else tidy(v) for k, v in x.items() if k in DOCUMENTED}
    return x


def ask(user, method, path, expect, now=T0, params=None, **kw):
    out = user(method, path, expect, params={"now": now.isoformat(), **(params or {})}, **kw)
    return out if expect is None else tidy(out)


def event_body(name="Gala", types=(("Seat", 1000, 100),), **kw):
    body = {"name": name, "starts_at": START, "sales_start": T0, "sales_end": START, "capacity": 100,
            "ticket_types": [{"name": n, "price_cents": p, "quantity": q} for n, p, q in types], **kw}
    return {k: v.isoformat() if isinstance(v, datetime) else v for k, v in body.items()}


def make(user, expect=201, **kw):
    return ask(user, "POST", "/events", expect, json=event_body(**kw))


def view(user, e, now=T0):
    return ask(user, "GET", f"/events/{e['id']}", 200, now)


def available(user, e, now=T0):
    return [t["available"] for t in view(user, e, now)["ticket_types"]]


def wanted(e, *quantities):
    return [{"ticket_type_id": t["id"], "quantity": q} for t, q in zip(e["ticket_types"], quantities) if q]


def order(user, e, *quantities, expect=201, now=T0, **kw):
    return ask(user, "POST", f"/events/{e['id']}/orders", expect, now, json={"items": wanted(e, *quantities), **kw})


def act(user, o, what, expect=200, now=T0):
    return ask(user, "POST", f"/orders/{o['id']}/{what}", expect, now)


def buy(user, e, *quantities, now=T0, **kw):
    return act(user, order(user, e, *quantities, now=now, **kw), "pay", now=now)


def refund(user, e, o, *quantities, expect=200, now=T0):
    kw = {"json": {"items": wanted(e, *quantities)}} if quantities else {}
    return ask(user, "POST", f"/orders/{o['id']}/refund", expect, now, **kw)


def look(user, o, now=T0, expect=200):
    return ask(user, "GET", f"/orders/{o['id']}", expect, now)


def code(user, e, name="SAVE", percent=10, max_uses=100, expect=201, now=T0, **kw):
    body = {"code": name, "percent": percent, "max_uses": max_uses, **kw}
    return ask(user, "POST", f"/events/{e['id']}/codes", expect, now, json=body)


def change(user, e, expect=200, now=T0, **kw):
    body = {k: v.isoformat() if isinstance(v, datetime) else v for k, v in kw.items()}
    return ask(user, "PATCH", f"/events/{e['id']}", expect, now, json=body)


def change_type(user, e, i=0, expect=200, now=T0, **kw):
    return ask(user, "PATCH", f"/events/{e['id']}/ticket-types/{e['ticket_types'][i]['id']}", expect, now, json=kw)


def call_off(user, e, expect=200, now=T0):
    out = ask(user, "POST", f"/events/{e['id']}/cancel", expect, now)
    return (out["refunded_orders"], out["refunded_cents"]) if expect == 200 else None


def sales(user, e, now=T0, expect=200):
    out = ask(user, "GET", f"/events/{e['id']}/sales", expect, now)
    if expect == 200:
        return [(t["held"], t["sold"], t["refunded"]) for t in out["ticket_types"]], out["revenue_cents"]


# --- events

def test_event_fields(ana, ben):
    e = make(ana, name=" Gala ", types=[(" Seat ", 1000, 60), ("Box", 0, 50)], capacity=55,
             starts_at=START.astimezone(timezone(timedelta(hours=2))))
    assert (e["name"], e["organizer_id"], e["capacity"], e["max_per_user"], e["hold_minutes"], e["cancelled"]) == (
        "Gala", ana.id, 55, 10, 10, False)
    assert [when(e[k]) for k in ("starts_at", "sales_start", "sales_end")] == [START, T0, START]
    assert [(t["name"], t["price_cents"], t["quantity"], t["available"]) for t in e["ticket_types"]] == [
        ("Seat", 1000, 60, 55), ("Box", 0, 50, 50)]
    assert view(ben, e) == e


@pytest.mark.parametrize("bad", [
    {"name": " "}, {"capacity": 0}, {"max_per_user": 0}, {"hold_minutes": 61}, {"types": []},
    {"types": [("A", -1, 1)]}, {"types": [("A", 1, 0)]}, {"types": [("A", 1, 1), (" a", 1, 1)]},
    {"sales_start": START}, {"sales_end": START + timedelta(minutes=1)}, {"starts_at": "2031-05-01T10:00:00"},
])
def test_invalid_event(ana, bad):
    make(ana, 422, **bad)


def test_events_are_listed_by_start_then_name(ana, ben):
    make(ana, name="beta")
    make(ben, name="Alpha")
    make(ana, name="Zoo", starts_at=START - timedelta(days=1), sales_end=START - timedelta(days=1))
    assert [e["name"] for e in ask(ben, "GET", "/events", 200)] == ["Zoo", "Alpha", "beta"]


def test_now_is_required(ana):
    e = make(ana)
    ana("GET", f"/events/{e['id']}", 422)
    ana("POST", f"/events/{e['id']}/orders", 422, json={"items": wanted(e, 1)})
    ana("GET", "/orders", 422, params={"now": "2031-03-03T12:00:00"})


# --- orders

def test_order_fields(ana, ben):
    e = make(ana, types=[("Seat", 1000, 50), ("Box", 2500, 50)], hold_minutes=7)
    o = order(ben, e, 2, 1, now=after(5))
    assert (o["event_id"], o["user_id"], o["status"], o["code"]) == (e["id"], ben.id, "held", None)
    assert (when(o["created_at"]), when(o["expires_at"])) == (after(5), after(12))
    assert [(i["ticket_type_id"], i["quantity"], i["unit_price_cents"], i["discount_cents"], i["total_cents"],
             i["refunded_quantity"]) for i in o["items"]] == [
        (e["ticket_types"][0]["id"], 2, 1000, 0, 2000, 0), (e["ticket_types"][1]["id"], 1, 2500, 0, 2500, 0)]
    assert (o["discount_cents"], o["total_cents"], o["refunded_cents"]) == (0, 4500, 0)
    assert look(ben, o, after(5)) == o
    assert available(ana, e, after(5)) == [48, 49]


def test_items_keep_the_order_given(ana, ben):
    e = make(ana, types=[("A", 1, 9), ("B", 2, 9)])
    items = wanted(e, 1, 2)[::-1]
    o = ask(ben, "POST", f"/events/{e['id']}/orders", 201, json={"items": items})
    assert [(i["ticket_type_id"], i["quantity"]) for i in o["items"]] == [
        (i["ticket_type_id"], i["quantity"]) for i in items]


def test_invalid_order(ana, ben):
    e, other = make(ana), make(ana, name="Other")
    path = f"/events/{e['id']}/orders"
    for items in ([], wanted(e, 1) * 2, wanted(other, 1), [{**wanted(e, 1)[0], "quantity": 0}]):
        ask(ben, "POST", path, 422, json={"items": items})
    ask(ben, "POST", f"/events/{uuid.uuid4()}/orders", 404, json={"items": wanted(e, 1)})


def test_sales_period(ana, ben):
    end = after(60)
    e = make(ana, sales_start=after(5), sales_end=end)
    order(ben, e, 1, expect=409, now=after(5) - timedelta(seconds=1))
    order(ben, e, 1, now=after(5))
    o = order(ben, e, 1, now=end - timedelta(seconds=1))
    order(ben, e, 1, expect=409, now=end)
    assert act(ben, o, "pay", now=end + timedelta(minutes=5))["status"] == "paid"


def test_quantity_and_capacity_limits(ana, ben, cat):
    e = make(ana, types=[("Seat", 100, 4), ("Box", 100, 4)], capacity=6)
    order(ben, e, 3, 1)
    assert available(ana, e) == [1, 2]
    order(cat, e, 2, 0, expect=409)
    order(cat, e, 1, 2, expect=409)
    order(cat, e, 0, 3, expect=409)
    order(cat, e, 0, 2)
    assert available(ana, e) == [0, 0]


def test_limit_per_user(ana, ben):
    e = make(ana, types=[("Seat", 100, 50), ("Box", 100, 50)], max_per_user=4)
    order(ben, e, 3, 2, expect=409)
    o = buy(ben, e, 2, 1)
    order(ben, e, 0, 2, expect=409)
    refund(ben, e, o, 1)
    buy(ben, e, 0, 2)
    order(ben, e, 1, expect=409)
    order(ana, e, 4)


# --- holds

def test_a_hold_expires(ana, ben, cat):
    e = make(ana, types=[("Seat", 100, 3)], max_per_user=3)
    o = order(ben, e, 3)
    order(cat, e, 1, expect=409, now=after(10) - timedelta(seconds=1))
    now = after(10)
    assert look(ben, o, now)["status"] == "expired"
    assert available(ana, e, now) == [3]
    act(ben, o, "pay", 409, now)
    act(ben, o, "cancel", 409, now)
    assert sales(ana, e, now) == ([(0, 0, 0)], 0)
    order(ben, e, 1, now=now)
    order(cat, e, 2, now=now)


def test_pay_and_cancel(ana, ben):
    e = make(ana)
    o = order(ben, e, 2)
    act(ana, o, "pay", 403)
    act(ana, o, "cancel", 403)
    assert act(ben, o, "pay", now=after(9))["status"] == "paid"
    act(ben, o, "pay", 409, after(9))
    act(ben, o, "cancel", 409, after(9))
    assert look(ben, o, after(500))["status"] == "paid"
    o = order(ben, e, 2, now=after(500))
    assert act(ben, o, "cancel", now=after(500))["status"] == "cancelled"
    assert available(ben, e, after(500)) == [98]
    act(ben, o, "pay", 409, after(500))
    assert look(ben, o, after(600))["status"] == "cancelled"


def test_a_new_order_replaces_the_held_one(ana, ben):
    e = make(ana, types=[("Seat", 100, 5)], max_per_user=5)
    first = order(ben, e, 3)
    second = order(ben, e, 5, now=after(1))  # only possible because the first gives its tickets back
    assert look(ben, first, after(1))["status"] == "cancelled"
    assert available(ana, e, after(1)) == [0]
    act(ben, first, "pay", 409, after(1))
    act(ben, second, "pay", now=after(1))


def test_a_refused_order_leaves_the_held_one(ana, ben):
    e = make(ana, types=[("Seat", 100, 5)])
    o = order(ben, e, 3)
    order(ben, e, 6, expect=409)
    order(ben, e, 1, expect=422, code="nope")
    assert look(ben, o) == o
    act(ben, o, "pay")


def test_only_the_own_held_order_of_the_event_is_replaced(ana, ben, cat):
    e, other = make(ana), make(ana, name="Other")
    kept = [buy(ben, e, 1), order(ben, other, 1), order(cat, e, 1)]
    order(ben, e, 1)
    assert [look(ana, o)["status"] for o in kept] == ["paid", "held", "held"]


# --- discount codes

def test_code_fields_and_errors(ana, ben):
    e, other = make(ana, types=[("A", 1, 9), ("B", 1, 9)]), make(ana, name="Other")
    a = e["ticket_types"][0]["id"]
    c = code(ana, e, " Spring ", 15, 3, ticket_type_ids=[a])
    assert (c["event_id"], c["code"], c["percent"], c["max_uses"], c["ticket_type_ids"]) == (e["id"], "Spring", 15, 3, [a])
    assert code(ana, e, "all")["ticket_type_ids"] is None
    code(ana, e, "SPRING", expect=409)
    code(ana, other, "spring")
    code(ben, e, "x", expect=403)
    for bad in ({"name": " "}, {"percent": 0}, {"percent": 101}, {"max_uses": 0}, {"ticket_type_ids": []},
                {"ticket_type_ids": [other["ticket_types"][0]["id"]]}):
        code(ana, e, **{"name": "bad", **bad}, expect=422)


def test_discount_is_rounded_for_each_item(ana, ben):
    e = make(ana, types=[("A", 105, 50), ("B", 35, 50), ("C", 333, 50)])
    code(ana, e, "Ten", 10)
    o = order(ben, e, 1, 1, 2, code="tEN")
    # 10.5, 3.5 and 66.6 cents
    assert [(i["discount_cents"], i["total_cents"]) for i in o["items"]] == [(11, 94), (4, 31), (67, 599)]
    assert (o["code"], o["discount_cents"], o["total_cents"]) == ("Ten", 82, 724)


def test_code_for_some_types(ana, ben):
    e = make(ana, types=[("A", 1000, 50), ("B", 1000, 50)])
    code(ana, e, "B-half", 50, ticket_type_ids=[e["ticket_types"][1]["id"]])
    o = order(ben, e, 1, 3, code="b-HALF")
    assert [i["discount_cents"] for i in o["items"]] == [0, 1500]
    order(ben, e, 1, 0, expect=422, code="B-half")
    order(ben, e, 1, 0, expect=422, code="other")


def test_uses_of_a_code(ana, ben, cat):
    e = make(ana)
    code(ana, e, max_uses=1)
    order(ben, e, 1, code="save")
    order(cat, e, 1, expect=409, code="save")
    order(cat, e, 1)
    order(cat, e, 1, now=after(10), code="save")  # ben's hold has expired
    order(ben, e, 1, expect=409, now=after(10), code="save")
    o = order(cat, e, 2, now=after(11), code="SAVE")  # replaces cat's order that used the code
    act(cat, o, "cancel", now=after(12))
    o = buy(ben, e, 1, now=after(12), code="save")
    refund(ben, e, o, now=after(12))
    order(cat, e, 1, expect=409, now=after(12), code="save")  # a refunded order still counts


# --- refunds

def test_refund_everything(ana, ben):
    e = make(ana, types=[("A", 1000, 5), ("B", 300, 5)])
    o = buy(ben, e, 2, 1)
    out = refund(ben, e, o)
    assert out["amount_cents"] == 2300
    assert (out["order"]["status"], out["order"]["refunded_cents"], out["order"]["total_cents"]) == ("refunded", 2300, 2300)
    assert [i["refunded_quantity"] for i in out["order"]["items"]] == [2, 1]
    assert look(ben, o) == out["order"]
    assert available(ana, e) == [5, 5]
    refund(ben, e, o, expect=409)


def test_refund_errors(ana, ben):
    e = make(ana, types=[("A", 1000, 50), ("B", 300, 50)])
    held = order(ben, e, 1)
    refund(ben, e, held, expect=409)
    o = act(ben, held, "pay")
    refund(ana, e, o, expect=403)
    refund(ben, e, o, 0, 1, expect=422)
    refund(ben, e, o, 2, expect=409)
    path = f"/orders/{o['id']}/refund"
    ask(ben, "POST", path, 422, json={"items": []})
    ask(ben, "POST", path, 422, json={"items": wanted(e, 1) * 2})
    assert look(ben, o) == o


def test_a_refund_is_all_or_nothing(ana, ben):
    e = make(ana, types=[("A", 1000, 50), ("B", 300, 50)])
    o = buy(ben, e, 2, 1)
    refund(ben, e, o, 1, 2, expect=409)
    assert look(ben, o) == o


def test_partial_refunds_add_up_to_what_was_paid(ana, ben):
    e = make(ana, types=[("A", 335, 50), ("B", 500, 50)])
    code(ana, e, "x", 1, ticket_type_ids=[e["ticket_types"][0]["id"]])
    o = buy(ben, e, 3, 1, code="x")
    assert o["items"][0]["total_cents"] == 995  # 331.67 each
    got = [refund(ben, e, o, 1)["amount_cents"] for _ in range(3)]
    assert got == [332, 331, 332]
    now = look(ben, o)
    assert (now["status"], now["refunded_cents"], now["items"][0]["refunded_quantity"]) == ("paid", 995, 3)
    refund(ben, e, o, 1, expect=409)
    assert refund(ben, e, o)["amount_cents"] == 500


@pytest.mark.parametrize("notice,amounts", [
    (timedelta(days=7), [101, 303]), (timedelta(days=7) - timedelta(seconds=1), [51, 152]),
    (timedelta(hours=24), [51, 152]), (timedelta(hours=24) - timedelta(seconds=1), None),
])
def test_refunds_shrink_as_the_event_comes_closer(ana, ben, notice, amounts):
    e = make(ana, types=[("A", 101, 50), ("B", 303, 50)])
    o = buy(ben, e, 2, 1)
    now = START - notice
    if amounts is None:
        refund(ben, e, o, expect=409, now=now)
    else:
        assert refund(ben, e, o, 1, 0, now=now)["amount_cents"] == amounts[0]
        assert refund(ben, e, o, 0, 1, now=now)["amount_cents"] == amounts[1]


def test_half_refunds_are_rounded_for_each_item(ana, ben):
    e = make(ana, types=[("A", 101, 50), ("B", 303, 50)])
    o = buy(ben, e, 1, 1)
    out = refund(ben, e, o, now=START - timedelta(days=2))
    assert (out["amount_cents"], out["order"]["refunded_cents"], out["order"]["status"]) == (203, 203, "refunded")
    assert sales(ana, e, START - timedelta(days=2)) == ([(0, 0, 1), (0, 0, 1)], 201)


def test_refund_notice_follows_a_moved_event(ana, ben):
    e = make(ana)
    o = buy(ben, e, 2)
    now = START - timedelta(hours=30)
    change(ana, e, now=now, starts_at=START + timedelta(days=30))
    assert refund(ben, e, o, 1, now=now)["amount_cents"] == 1000


# --- changing an event

def test_change_event(ana, ben):
    e = make(ana)
    change(ben, e, 403, name="Mine")
    out = change(ana, e, name=" New ", hold_minutes=20, sales_end=START - timedelta(days=1))
    assert out == {**e, "name": "New", "hold_minutes": 20, "sales_end": out["sales_end"]}
    assert when(out["sales_end"]) == START - timedelta(days=1)
    change(ana, e, 422, starts_at=START - timedelta(days=2))  # before the end of sales
    change(ana, e, 422, sales_start=START)
    change(ana, e, 422, name="")
    assert view(ana, e) == out


def test_capacity_and_quantity_stay_above_what_is_taken(ana, ben, cat):
    e = make(ana, types=[("A", 100, 50), ("B", 100, 50)])
    o = buy(ben, e, 3, 1)
    order(cat, e, 2)
    change(ana, e, 409, capacity=5)
    change_type(ana, e, 0, 409, quantity=4)
    refund(ben, e, o, 1)
    assert [t["available"] for t in change(ana, e, capacity=5)["ticket_types"]] == [0, 0]
    change_type(ana, e, 0, quantity=4)
    now = after(10)  # cat's hold has expired
    change_type(ana, e, 0, 409, now, quantity=1)
    assert change_type(ana, e, 0, 200, now, quantity=2)["ticket_types"][0]["quantity"] == 2
    change(ana, e, 200, now, capacity=3)


def test_change_ticket_type(ana, ben):
    e, other = make(ana, types=[("A", 100, 50), ("B", 200, 50)]), make(ana, name="Other")
    o = order(ben, e, 2)
    out = change_type(ana, e, 0, price_cents=150)
    assert [(t["name"], t["price_cents"], t["quantity"]) for t in out["ticket_types"]] == [("A", 150, 50), ("B", 200, 50)]
    assert act(ben, o, "pay")["total_cents"] == 200
    assert refund(ben, e, o)["amount_cents"] == 200
    assert order(ben, e, 2)["total_cents"] == 300
    change_type(ben, e, 0, 403, price_cents=1)
    change_type(ana, e, 0, 422, price_cents=-1)
    change_type(ana, {"id": e["id"], "ticket_types": other["ticket_types"]}, 0, 404, price_cents=1)


def test_changes_do_not_touch_orders_that_exist(ana, ben):
    e = make(ana)
    o = order(ben, e, 8)
    change(ana, e, max_per_user=2, hold_minutes=1)
    assert look(ben, o, after(5)) == o
    act(ben, o, "pay", now=after(5))
    order(ben, e, 1, expect=409, now=after(5))


# --- cancelling an event

def test_cancel_event(ana, ben, cat):
    e = make(ana, types=[("A", 335, 50), ("B", 500, 50)])
    code(ana, e, "x", 1)
    now = START - timedelta(hours=1)
    paid = buy(ben, e, 3, 1, code="x")  # 995 and 495
    refund(ben, e, paid, 1)  # 332
    back = buy(ben, e, 1)
    refund(ben, e, back)
    expired = order(cat, e, 1)
    held = order(cat, e, 1, now=now)
    call_off(ben, e, 403, now)
    assert call_off(ana, e, now=now) == (1, 663 + 495)
    out = look(ben, paid, now)
    assert (out["status"], out["refunded_cents"], [i["refunded_quantity"] for i in out["items"]]) == ("refunded", 1490, [3, 1])
    assert [look(cat, o, now)["status"] for o in (expired, held)] == ["expired", "cancelled"]
    assert view(ben, e, now)["cancelled"] is True
    assert sales(ana, e, now) == ([(0, 0, 4), (0, 0, 1)], 0)


def test_nothing_works_after_cancelling(ana, ben):
    e = make(ana)
    o = order(ben, e, 1)
    call_off(ana, e)
    call_off(ana, e, 409)
    act(ben, o, "pay", 409)
    order(ben, e, 1, expect=409)
    change(ana, e, 409, name="x")
    change_type(ana, e, 0, 409, price_cents=5)
    code(ana, e, expect=409)


def test_an_event_that_started_cannot_be_cancelled(ana):
    e, other = make(ana), make(ana, name="Other")
    call_off(ana, e, now=START - timedelta(seconds=1))
    call_off(ana, other, 409, START)


# --- looking things up

def test_order_lists_and_access(ana, ben, cat):
    e, other = make(ana), make(cat, name="Other")
    a = buy(ben, e, 1)
    b = order(ben, other, 1)
    c = order(ben, e, 1, now=after(5))
    order(ana, e, 1, now=after(5))

    def mine(now=after(5), **params):
        return [o["id"] for o in ask(ben, "GET", "/orders", 200, now, params)]

    assert mine() == [c["id"], b["id"], a["id"]]
    assert mine(event_id=e["id"]) == [c["id"], a["id"]]
    assert mine(status="held") == [c["id"], b["id"]]
    assert mine(after(10), status="held") == [c["id"]]
    assert mine(after(10), status="expired") == [b["id"]]
    ask(ben, "GET", "/orders", 422, after(10), {"status": "lost"})
    look(ana, a, after(10))
    look(cat, a, after(10), 403)
    look(ben, {"id": uuid.uuid4()}, after(10), 404)


def test_sales(ana, ben, cat):
    e = make(ana, types=[("A", 1000, 50), ("B", 300, 50)])
    o = buy(ben, e, 3, 1)
    refund(ben, e, o, 1)
    order(cat, e, 2)
    assert sales(ana, e) == ([(2, 2, 1), (0, 1, 0)], 2300)
    assert sales(ana, e, after(10)) == ([(0, 2, 1), (0, 1, 0)], 2300)
    sales(ben, e, after(10), expect=403)
    out = ask(ana, "GET", f"/events/{e['id']}/sales", 200, after(10))
    assert [(t["ticket_type_id"], t["name"]) for t in out["ticket_types"]] == [
        (t["id"], t["name"]) for t in e["ticket_types"]]


# --- requests at the same moment

def together(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return sorted(f.result().status_code for f in [pool.submit(c) for c in calls])


def test_simultaneous_orders_do_not_oversell(client):
    users = [Api(client, f"u{i}@example.com") for i in range(6)]
    for n in range(3):
        e = make(users[0], name=f"e{n}", capacity=2)
        got = together(*[lambda u=u: order(u, e, 1, expect=None) for u in users])
        assert got == [201] * 2 + [409] * 4, got


def test_simultaneous_refunds_pay_once(ana, ben):
    e = make(ana)
    for _ in range(3):
        o = buy(ben, e, 2)
        got = together(*[lambda: refund(ben, e, o, 2, expect=None)] * 5)
        assert got == [200] + [409] * 4, got
        assert look(ben, o)["refunded_cents"] == 2000


# --- the rest

@pytest.mark.parametrize("method,path", [
    ("GET", "/events"), ("GET", "/orders"), ("POST", f"/orders/{uuid.uuid4()}/pay"),
    ("GET", f"/events/{uuid.uuid4()}/sales")])
def test_needs_sign_in(client, method, path):
    r = client.request(method, "/api/v1" + path, params={"now": T0.isoformat()})
    assert r.status_code == 401


def test_works_on_migrated_database(migrated):
    migrated("""
t = {"now": "2031-03-03T12:00:00Z"}
body = {"name": "Gala", "starts_at": "2031-04-03T12:00:00Z", "sales_start": t["now"], "sales_end": "2031-04-01T12:00:00Z",
        "capacity": 10, "ticket_types": [{"name": "A", "price_cents": 100, "quantity": 5}]}
e = ana("POST", "/events", 201, params=t, json=body)
p = f"/events/{e['id']}"
ana("POST", f"{p}/codes", 201, params=t, json={"code": "x", "percent": 50, "max_uses": 2})
ana("PATCH", p, 200, params=t, json={"capacity": 9})
items = [{"ticket_type_id": e["ticket_types"][0]["id"], "quantity": 2}]
for _ in range(2):
    o = ben("POST", f"{p}/orders", 201, params=t, json={"items": items, "code": "X"})
ben("POST", f"/orders/{o['id']}/pay", 200, params=t)
assert ben("POST", f"/orders/{o['id']}/refund", 200, params=t, json={"items": [{**items[0], "quantity": 1}]})["amount_cents"] == 50
assert ana("POST", f"{p}/cancel", 200, params=t)["refunded_cents"] == 50
assert [x["status"] for x in ben("GET", "/orders", 200, params=t)] == ["refunded", "cancelled"]
""")
