import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest

DAY = date(2031, 3, 3)


def day(n):
    return DAY + timedelta(days=n)


DOCUMENTED = set("""id sku name reorder_point product_id warehouse_id batch_code quantity expires_on batches reserved on_hand expired
    available hold_until shipped status allocations from_warehouse_id to_warehouse_id received_quantity units change reason
    items total date kind balance warehouse in_transit missing""".split())


def tidy(x):
    """Drops the fields that the task does not mention."""
    if isinstance(x, list):
        return [tidy(i) for i in x]
    if isinstance(x, dict):
        return {k: tidy(v) for k, v in x.items() if k in DOCUMENTED}
    return x


def ask(user, method, path, expect, today=0, params=None, body=None):
    kw = {} if body is None else {
        "json": {k: v.isoformat() if isinstance(v, date) else v for k, v in body.items()}}
    out = user(method, path, expect, params={"today": day(today).isoformat(), **(params or {})}, **kw)
    return out if expect is None else tidy(out)


def product(user, sku="ABC", expect=201, **kw):
    return ask(user, "POST", "/products", expect, body={"sku": sku, "name": "Thing", **kw})


def warehouse(user, name="North", expect=201):
    return ask(user, "POST", "/warehouses", expect, body={"name": name})


def receive(user, p, w, code, n, expires=None, expect=201, today=0):
    """`expires` is a number of days after DAY, or None."""
    body = {"product_id": p["id"], "warehouse_id": w["id"], "batch_code": code, "quantity": n}
    if expires is not None:
        body["expires_on"] = day(expires)
    return ask(user, "POST", "/receipts", expect, today, body=body)


def reserve(user, p, w, n, until=100, expect=201, today=0):
    return ask(user, "POST", "/reservations", expect, today,
               body={"product_id": p["id"], "warehouse_id": w["id"], "quantity": n, "hold_until": day(until)})


def reservation(user, r, today=0):
    return ask(user, "GET", f"/reservations/{r['id']}", 200, today)


def ship(user, r, n=None, expect=200, today=0):
    return ask(user, "POST", f"/reservations/{r['id']}/ship", expect, today, body=None if n is None else {"quantity": n})


def release(user, r, expect=200, today=0):
    return ask(user, "POST", f"/reservations/{r['id']}/release", expect, today)


def change(user, r, expect=200, today=0, **body):
    return ask(user, "PATCH", f"/reservations/{r['id']}", expect, today, body=body)


def transfer(user, p, a, b, n, expect=201, today=0, **kw):
    return ask(user, "POST", "/transfers", expect, today, body={
        "product_id": p["id"], "from_warehouse_id": a["id"], "to_warehouse_id": b["id"], "quantity": n, **kw})


def arrive(user, t, n=None, expect=200, today=0):
    return ask(user, "POST", f"/transfers/{t['id']}/receive", expect, today, body=None if n is None else {"quantity": n})


def call_back(user, t, expect=200, today=0):
    return ask(user, "POST", f"/transfers/{t['id']}/cancel", expect, today)


def adjust(user, p, w, code, n, expect=201, today=0, reason="count"):
    return ask(user, "POST", "/adjustments", expect, today, body={
        "product_id": p["id"], "warehouse_id": w["id"], "batch_code": code, "change": n, "reason": reason})


def stock(user, p, w, today=0):
    return ask(user, "GET", "/stock", 200, today, {"product_id": p["id"], "warehouse_id": w["id"]})


def totals(user, p, w, today=0):
    """(on hand, reserved, expired, available)"""
    s = stock(user, p, w, today)
    return s["on_hand"], s["reserved"], s["expired"], s["available"]


def batches(user, p, w, today=0):
    return [(b["batch_code"], b["quantity"], b["reserved"]) for b in stock(user, p, w, today)["batches"]]


def moves(user, p, today=0, **params):
    out = ask(user, "GET", "/movements", 200, today, {"product_id": p["id"], **params})
    return [(m["kind"], m["batch_code"], m["change"], m["balance"]) for m in out["items"]]


def units(rows):
    return [(u["batch_code"], u["quantity"]) for u in rows]


@pytest.fixture
def p(ana):
    return product(ana)


@pytest.fixture
def w(ana):
    return warehouse(ana)


# --- products, warehouses, receipts

def test_products(ana, ben):
    a = product(ana, " bolt-1 ", reorder_point=5)
    assert (a["sku"], a["name"], a["reorder_point"]) == ("bolt-1", "Thing", 5)
    assert product(ana, "Axle")["reorder_point"] == 0
    product(ben, "BOLT-1", 409)
    product(ana, "Cog")
    assert [x["sku"] for x in ask(ben, "GET", "/products", 200)] == ["Axle", "bolt-1", "Cog"]
    for bad in ({"sku": " "}, {"sku": "x" * 41}, {"reorder_point": -1}, {"name": ""}):
        product(ana, **{"sku": "x", **bad}, expect=422)


def test_warehouses(ana, ben):
    assert warehouse(ana, " north ")["name"] == "north"
    warehouse(ben, "North", 409)
    warehouse(ben, "East")
    warehouse(ben, " ", 422)
    assert [x["name"] for x in ask(ana, "GET", "/warehouses", 200)] == ["East", "north"]


def test_today_is_required(ana, p, w):
    params = {"product_id": p["id"], "warehouse_id": w["id"]}
    ana("GET", "/stock", 422, params=params)
    ana("GET", "/stock", 422, params={**params, "today": "soon"})
    ana("POST", "/receipts", 422, json={**params, "batch_code": "a", "quantity": 1})


def test_receipt(ana, ben, p, w):
    r = receive(ana, p, w, " L1 ", 5, 10)
    assert (r["product_id"], r["warehouse_id"], r["batch_code"], r["quantity"], r["expires_on"]) == (
        p["id"], w["id"], "L1", 5, day(10).isoformat())
    assert receive(ana, p, w, "l1", 2)["expires_on"] is None
    receive(ben, p, w, "L1", 3, 10, today=10)
    s = stock(ben, p, w, 10)
    assert [(b["batch_code"], b["expires_on"], b["quantity"], b["reserved"]) for b in s["batches"]] == [
        ("L1", day(10).isoformat(), 8, 0), ("l1", None, 2, 0)]
    assert (s["product_id"], s["warehouse_id"], s["on_hand"], s["available"]) == (p["id"], w["id"], 10, 10)


def test_receipt_errors(ana, p, w):
    receive(ana, p, w, "a", 0, expect=422)
    receive(ana, p, w, " ", 1, expect=422)
    receive(ana, {"id": str(uuid.uuid4())}, w, "a", 1, expect=404)
    receive(ana, p, {"id": str(uuid.uuid4())}, "a", 1, expect=404)
    ask(ana, "GET", "/stock", 404, params={"product_id": str(uuid.uuid4()), "warehouse_id": w["id"]})
    receive(ana, p, w, "a", 1, 4, expect=422, today=5)
    assert totals(ana, p, w, 5) == (0, 0, 0, 0)


def test_a_batch_has_one_expiry_date_everywhere(ana, p, w):
    other = warehouse(ana, "South")
    receive(ana, p, w, "a", 5, 10)
    receive(ana, p, other, "a", 5, 11, expect=409)
    receive(ana, p, other, "a", 5, expect=409)
    adjust(ana, p, w, "a", -5)
    receive(ana, p, other, "a", 5, 11, expect=409)  # still the same batch, though none is left
    receive(ana, p, other, "a", 5, 10)
    receive(ana, product(ana, "other"), other, "a", 5, 11)
    assert batches(ana, p, w) == []


def test_batches_are_listed_in_the_order_of_use(ana, p, w):
    for code, expires in (("n2", None), ("b", 20), ("z", 10), ("N1", None), ("a", 20), ("x", 2)):
        receive(ana, p, w, code, 1, expires)
    assert [b[0] for b in batches(ana, p, w, 5)] == ["x", "z", "a", "b", "N1", "n2"]


def test_expired_stock(ana, p, w):
    receive(ana, p, w, "a", 5, 10)
    receive(ana, p, w, "b", 3, 20)
    assert totals(ana, p, w, 10) == (8, 0, 0, 8)
    assert totals(ana, p, w, 11) == (8, 0, 5, 3)


# --- reservations

def test_reservation_fields(ana, ben, p, w):
    receive(ana, p, w, "late", 5, 20)
    receive(ana, p, w, "soon", 3, 10)
    receive(ana, p, w, "never", 5)
    r = reserve(ben, p, w, 9, until=7)
    assert (r["product_id"], r["warehouse_id"], r["quantity"], r["shipped"], r["status"], r["hold_until"]) == (
        p["id"], w["id"], 9, 0, "open", day(7).isoformat())
    assert units(r["allocations"]) == [("soon", 3), ("late", 5), ("never", 1)]
    assert reservation(ana, r) == r
    assert batches(ana, p, w) == [("soon", 3, 3), ("late", 5, 5), ("never", 5, 1)]
    assert totals(ana, p, w) == (13, 9, 0, 4)


def test_reservation_errors(ana, p, w):
    receive(ana, p, w, "a", 5, 10)
    receive(ana, p, warehouse(ana, "South"), "a", 5, 10)
    reserve(ana, p, w, 6, expect=409)
    reserve(ana, p, w, 0, expect=422)
    reserve(ana, p, {"id": str(uuid.uuid4())}, 1, expect=404)
    reserve(ana, p, w, 3)
    reserve(ana, p, w, 3, expect=409)
    reserve(ana, p, w, 1, until=4, expect=422, today=5)
    assert totals(ana, p, w, 5) == (5, 3, 0, 2)


def test_expired_batches_are_not_reserved(ana, p, w):
    receive(ana, p, w, "a", 5, 10)
    receive(ana, p, w, "b", 5, 20)
    reserve(ana, p, w, 6, expect=409, today=11)
    assert units(reserve(ana, p, w, 5, today=11)["allocations"]) == [("b", 5)]


def test_a_reservation_lapses(ana, p, w):
    receive(ana, p, w, "a", 5)
    r = reserve(ana, p, w, 4, until=7)
    ship(ana, r, 1)
    assert reservation(ana, r, 7)["status"] == "open"
    assert totals(ana, p, w, 7) == (4, 3, 0, 1)
    out = reservation(ana, r, 8)
    assert (out["status"], out["allocations"], out["quantity"], out["shipped"]) == ("lapsed", [], 4, 1)
    assert totals(ana, p, w, 8) == (4, 0, 0, 4)
    ship(ana, r, expect=409, today=8)
    release(ana, r, 409, 8)
    change(ana, r, 409, 8, hold_until=day(20))
    reserve(ana, p, w, 4, today=8)


def test_release(ana, p, w):
    receive(ana, p, w, "a", 5)
    r = reserve(ana, p, w, 4)
    out = release(ana, r)
    assert (out["status"], out["allocations"]) == ("released", [])
    assert totals(ana, p, w) == (5, 0, 0, 5)
    release(ana, r, 409)
    ship(ana, r, expect=409)
    assert reservation(ana, r, 200)["status"] == "released"


def test_ship_in_parts(ana, p, w):
    receive(ana, p, w, "a", 3, 10)
    receive(ana, p, w, "b", 5, 20)
    r = reserve(ana, p, w, 6)
    out = ship(ana, r, 4)
    assert (out["status"], out["quantity"], out["shipped"], units(out["allocations"])) == ("open", 6, 4, [("b", 2)])
    assert batches(ana, p, w) == [("b", 4, 2)]
    ship(ana, r, 3, 409)
    ship(ana, r, 0, 422)
    out = ship(ana, r)
    assert (out["status"], out["shipped"], out["allocations"]) == ("shipped", 6, [])
    assert totals(ana, p, w) == (2, 0, 0, 2)
    ship(ana, r, expect=409)
    assert reservation(ana, r, 200)["status"] == "shipped"


def test_expired_units_are_not_shipped(ana, p, w):
    receive(ana, p, w, "a", 3, 10)
    receive(ana, p, w, "b", 3, 20)
    r = reserve(ana, p, w, 5)
    ship(ana, r, 1, today=10)
    ship(ana, r, 1, 409, today=11)
    ship(ana, r, expect=409, today=11)
    assert units(reservation(ana, r, 11)["allocations"]) == [("a", 2), ("b", 2)]
    assert totals(ana, p, w, 11) == (5, 4, 2, 1)
    late = reserve(ana, p, w, 1, today=11)
    ship(ana, late, today=11)
    assert batches(ana, p, w, 11) == [("a", 2, 2), ("b", 2, 2)]


def test_only_the_units_shipped_now_must_be_good(ana, p, w):
    receive(ana, p, w, "b", 3, 20)
    r = reserve(ana, p, w, 2)
    receive(ana, p, w, "a", 3, 10)
    change(ana, r, quantity=4)
    assert units(reservation(ana, r)["allocations"]) == [("a", 2), ("b", 2)]
    ship(ana, r, 2, today=10)
    assert ship(ana, r, 2, today=11)["status"] == "shipped"


def test_raising_a_reservation(ana, p, w):
    receive(ana, p, w, "b", 3, 20)
    r = reserve(ana, p, w, 2)
    receive(ana, p, w, "a", 1, 10)
    out = change(ana, r, quantity=4)
    assert (out["quantity"], units(out["allocations"])) == (4, [("a", 1), ("b", 3)])
    receive(ana, p, w, "c", 1)
    change(ana, r, 409, quantity=6, hold_until=day(50))
    assert reservation(ana, r) == out
    ship(ana, r, 2)
    out = change(ana, r, quantity=5)
    assert (out["shipped"], units(out["allocations"])) == (2, [("b", 2), ("c", 1)])


def test_lowering_a_reservation(ana, p, w):
    receive(ana, p, w, "a", 3, 10)
    receive(ana, p, w, "b", 3, 20)
    receive(ana, p, w, "c", 3)
    r = reserve(ana, p, w, 8)
    out = change(ana, r, quantity=5)
    assert (out["quantity"], units(out["allocations"])) == (5, [("a", 3), ("b", 2)])
    ship(ana, r, 2)
    out = change(ana, r, quantity=3)
    assert (out["quantity"], out["shipped"], units(out["allocations"])) == (3, 2, [("a", 1)])
    change(ana, r, 409, quantity=2)
    assert totals(ana, p, w) == (7, 1, 0, 6)


def test_changing_the_hold(ana, p, w):
    receive(ana, p, w, "a", 3)
    r = reserve(ana, p, w, 2, until=5)
    change(ana, r, 422, 3, hold_until=day(2))
    out = change(ana, r, 200, 3, hold_until=day(9))
    assert (out["hold_until"], out["quantity"]) == (day(9).isoformat(), 2)
    assert reservation(ana, r, 9)["status"] == "open"
    assert reservation(ana, r, 10)["status"] == "lapsed"


def test_list_of_reservations(ana, p, w):
    q, south = product(ana, "Q"), warehouse(ana, "South")
    for x, y in ((p, w), (q, w), (p, south)):
        receive(ana, x, y, "a", 9)
    rs = [reserve(ana, p, w, 1), reserve(ana, q, w, 1, until=3), reserve(ana, p, south, 1), reserve(ana, p, w, 2)]
    ship(ana, rs[0])
    release(ana, rs[3])

    def find(today=0, **params):
        ids = [r["id"] for r in rs]
        return [ids.index(r["id"]) for r in ask(ana, "GET", "/reservations", 200, today, params)]

    assert find() == [0, 1, 2, 3]
    assert find(product_id=p["id"]) == [0, 2, 3]
    assert find(product_id=p["id"], warehouse_id=w["id"]) == [0, 3]
    assert find(status="open") == [1, 2]
    assert find(4, status="open") == [2]
    assert find(4, status="lapsed") == [1]
    assert (find(4, status="shipped"), find(4, status="released")) == ([0], [3])
    ask(ana, "GET", "/reservations", 422, 4, {"status": "lost"})


# --- transfers

def test_transfer(ana, p, w):
    south = warehouse(ana, "South")
    receive(ana, p, w, "b", 5, 20)
    receive(ana, p, w, "a", 3, 10)
    t = transfer(ana, p, w, south, 5)
    assert (t["product_id"], t["from_warehouse_id"], t["to_warehouse_id"], t["quantity"], t["batch_code"], t["status"],
            t["received_quantity"], units(t["units"])) == (
        p["id"], w["id"], south["id"], 5, None, "in_transit", None, [("a", 3), ("b", 2)])
    assert batches(ana, p, w) == [("b", 3, 0)] and batches(ana, p, south) == []
    done = arrive(ana, t)
    assert (done["status"], done["received_quantity"], done["units"]) == ("received", 5, t["units"])
    assert batches(ana, p, south) == [("a", 3, 0), ("b", 2, 0)]
    assert ask(ana, "GET", f"/transfers/{t['id']}", 200) == done
    arrive(ana, t, expect=409)
    call_back(ana, t, 409)


def test_transfer_errors(ana, p, w):
    south = warehouse(ana, "South")
    receive(ana, p, w, "a", 5)
    transfer(ana, p, w, w, 1, 422)
    transfer(ana, p, w, south, 0, 422)
    transfer(ana, p, w, south, 6, 409)
    transfer(ana, p, south, w, 1, 409)
    transfer(ana, p, w, {"id": str(uuid.uuid4())}, 1, 404)
    ask(ana, "POST", f"/transfers/{uuid.uuid4()}/receive", 404)
    assert totals(ana, p, w) == (5, 0, 0, 5)


def test_transfers_leave_reserved_and_expired_units(ana, p, w):
    south = warehouse(ana, "South")
    receive(ana, p, w, "a", 5, 10)
    receive(ana, p, w, "b", 5, 20)
    receive(ana, p, w, "c", 5, 30)
    reserve(ana, p, w, 7)
    transfer(ana, p, w, south, 9, 409)
    transfer(ana, p, w, south, 9, 409, today=11)
    assert units(transfer(ana, p, w, south, 5, today=11)["units"]) == [("b", 3), ("c", 2)]
    assert totals(ana, p, w, 11) == (10, 7, 5, 3)


def test_transfer_of_one_batch(ana, p, w):
    south = warehouse(ana, "South")
    receive(ana, p, w, "a", 5, 10)
    receive(ana, p, w, "b", 5, 20)
    reserve(ana, p, w, 6)
    transfer(ana, p, w, south, 5, 409, batch_code="b")
    transfer(ana, p, w, south, 1, 409, batch_code="zzz")
    t = transfer(ana, p, w, south, 4, batch_code="b")
    assert (t["batch_code"], units(t["units"])) == ("b", [("b", 4)])
    receive(ana, p, w, "a", 5, 10)
    transfer(ana, p, w, south, 1, 409, today=11, batch_code="a")


def test_partial_arrival(ana, p, w):
    south = warehouse(ana, "South")
    receive(ana, p, w, "a", 3, 10)
    receive(ana, p, w, "b", 5, 20)
    t = transfer(ana, p, w, south, 7)
    arrive(ana, t, 8, 422)
    out = arrive(ana, t, 4)
    assert (out["status"], out["quantity"], out["received_quantity"], units(out["units"])) == (
        "received", 7, 4, [("a", 3), ("b", 4)])
    assert batches(ana, p, south) == [("a", 3, 0), ("b", 1, 0)]
    assert totals(ana, p, w) == (1, 0, 0, 1)
    t = transfer(ana, p, w, south, 1)
    assert arrive(ana, t, 0)["received_quantity"] == 0
    assert totals(ana, p, south) == (4, 0, 0, 4)


def test_batches_can_expire_on_the_way(ana, p, w):
    south = warehouse(ana, "South")
    receive(ana, p, w, "a", 3, 10)
    first, second = transfer(ana, p, w, south, 1), transfer(ana, p, w, south, 2)
    arrive(ana, first, today=11)
    assert call_back(ana, second, today=11)["status"] == "cancelled"
    assert totals(ana, p, south, 11) == (1, 0, 1, 0)
    assert totals(ana, p, w, 11) == (2, 0, 2, 0)


def test_cancelled_transfer(ana, p, w):
    south = warehouse(ana, "South")
    receive(ana, p, w, "a", 3, 10)
    receive(ana, p, w, "b", 3, 20)
    t = transfer(ana, p, w, south, 4)
    out = call_back(ana, t)
    assert (out["status"], out["received_quantity"], out["units"]) == ("cancelled", None, t["units"])
    assert batches(ana, p, w) == [("a", 3, 0), ("b", 3, 0)]
    assert totals(ana, p, south) == (0, 0, 0, 0)
    arrive(ana, t, expect=409)
    call_back(ana, t, 409)


# --- adjustments

def test_adjustment(ana, p, w):
    receive(ana, p, w, "a", 5, 10)
    out = adjust(ana, p, w, "a", -2, reason=" broken ")
    assert (out["product_id"], out["warehouse_id"], out["batch_code"], out["change"], out["reason"], out["quantity"]) == (
        p["id"], w["id"], "a", -2, "broken", 3)
    assert adjust(ana, p, w, "a", 4)["quantity"] == 7
    assert adjust(ana, p, w, "a", -7, today=11)["quantity"] == 0  # throwing expired units away
    adjust(ana, p, w, "a", -1, 409, 11)
    adjust(ana, p, w, "a", 0, 422, 11)
    adjust(ana, p, w, "a", 1, 422, 11, reason=" ")
    adjust(ana, p, w, "b", 1, 404, 11)
    assert batches(ana, p, w, 11) == []


def test_an_adjustment_can_put_a_batch_into_another_warehouse(ana, p, w):
    south = warehouse(ana, "South")
    receive(ana, p, w, "a", 5, 10)
    assert adjust(ana, p, south, "a", 2)["quantity"] == 2
    assert (totals(ana, p, w), totals(ana, p, south)) == ((5, 0, 0, 5), (2, 0, 0, 2))


def test_adjustments_leave_reserved_units(ana, p, w):
    receive(ana, p, w, "a", 5)
    receive(ana, p, w, "b", 5)
    r = reserve(ana, p, w, 3, until=5)
    adjust(ana, p, w, "a", -3, 409)
    assert adjust(ana, p, w, "a", -2)["quantity"] == 3
    adjust(ana, p, w, "b", -5)
    adjust(ana, p, w, "a", -1, 409)
    assert units(reservation(ana, r)["allocations"]) == [("a", 3)]
    assert adjust(ana, p, w, "a", -1, today=6)["quantity"] == 2  # the reservation has lapsed


# --- movements

def test_movements(ana, p, w):
    south = warehouse(ana, "South")
    receive(ana, product(ana, "other"), w, "a", 50)
    receive(ana, p, w, "a", 3, 10)
    receive(ana, p, w, "b", 5, 20)
    ship(ana, reserve(ana, p, w, 1))
    t = transfer(ana, p, w, south, 4, today=1)
    arrive(ana, t, 3, today=2)
    adjust(ana, p, w, "b", 2, today=2)
    call_back(ana, transfer(ana, p, w, south, 1, today=2), today=2)
    assert moves(ana, p, warehouse_id=w["id"], today=3) == [
        ("transfer_in", "b", 1, 5), ("transfer_out", "b", -1, 4), ("adjustment", "b", 2, 5),
        ("transfer_out", "b", -2, 3), ("transfer_out", "a", -2, 5), ("shipment", "a", -1, 7),
        ("receipt", "b", 5, 8), ("receipt", "a", 3, 3)]
    assert moves(ana, p, warehouse_id=south["id"], today=3) == [("transfer_in", "b", 1, 3), ("transfer_in", "a", 2, 2)]
    out = ask(ana, "GET", "/movements", 200, 3, {"product_id": p["id"], "limit": 2, "skip": 3})
    assert out["total"] == 10
    assert [(m["warehouse_id"], m["change"], m["date"]) for m in out["items"]] == [
        (south["id"], 1, day(2).isoformat()), (south["id"], 2, day(2).isoformat())]


def test_refused_requests_leave_no_movements(ana, p, w):
    receive(ana, p, w, "b", 3, 20)
    receive(ana, p, w, "c", 3, 30)
    adjust(ana, p, w, "b", -4, 409)
    transfer(ana, p, w, warehouse(ana, "South"), 7, 409)
    r = reserve(ana, p, w, 5)
    ship(ana, r, 6, 409)
    ship(ana, r, expect=409, today=21)
    assert [m[0] for m in moves(ana, p, 21)] == ["receipt", "receipt"]
    ask(ana, "GET", "/movements", 422, 21, {"product_id": p["id"], "limit": 201})


# --- overviews

def test_expiring_stock(ana):
    north, south = warehouse(ana, "north"), warehouse(ana, "South")
    x, y = product(ana, "x1"), product(ana, "Y1")
    receive(ana, y, north, "a", 1, 12)
    receive(ana, x, south, "b", 2, 12)
    receive(ana, x, south, "a", 3, 12)
    receive(ana, x, north, "b", 4, 12)
    receive(ana, y, south, "c", 5, 10)
    receive(ana, y, south, "d", 6, 13)
    receive(ana, y, south, "e", 7, 9)
    receive(ana, y, south, "f", 8)
    receive(ana, y, south, "g", 9, 11)
    adjust(ana, y, south, "g", -9)
    reserve(ana, x, north, 4)

    def find(n, expect=200):
        out = ask(ana, "GET", "/stock/expiring", expect, 10, {"days": n})
        return out if expect != 200 else [(e["sku"], e["warehouse"], e["batch_code"], e["quantity"]) for e in out]

    assert find(2) == [("Y1", "South", "c", 5), ("x1", "north", "b", 4), ("x1", "South", "a", 3),
                       ("x1", "South", "b", 2), ("Y1", "north", "a", 1)]
    assert find(0) == [("Y1", "South", "c", 5)]
    find(-1, 422)
    first = ask(ana, "GET", "/stock/expiring", 200, 10, {"days": 0})[0]
    assert (first["product_id"], first["warehouse_id"], first["expires_on"]) == (y["id"], south["id"], day(10).isoformat())


def test_reorder(ana):
    w, south = warehouse(ana), warehouse(ana, "South")
    low, enough, none, plain = (product(ana, "low", reorder_point=10), product(ana, "enough", reorder_point=10),
                                product(ana, "None", reorder_point=4), product(ana, "plain"))
    receive(ana, low, w, "a", 4, 10)
    receive(ana, low, w, "b", 5, 20)
    receive(ana, low, south, "b", 1, 20)
    receive(ana, enough, w, "a", 12)
    receive(ana, plain, w, "a", 1)
    reserve(ana, low, w, 2, until=30)  # of batch a
    transfer(ana, low, w, south, 3)  # 2 of batch a, 1 of batch b

    def find(today=0):
        return [(r["sku"], r["available"], r["in_transit"], r["missing"]) for r in ask(ana, "GET", "/reorder", 200, today)]

    assert find() == [("None", 0, 0, 4), ("low", 5, 3, 2)]
    assert find(11) == [("low", 5, 1, 4), ("None", 0, 0, 4)]
    transfer(ana, enough, w, south, 2, today=11)
    reserve(ana, enough, w, 2, today=11, until=11)
    assert find(11) == [("low", 5, 1, 4), ("None", 0, 0, 4)]  # "enough" has exactly 8 + 2
    reserve(ana, enough, w, 3, today=11)
    assert find(11) == [("low", 5, 1, 4), ("None", 0, 0, 4), ("enough", 5, 2, 3)]
    assert find(12)[2] == ("enough", 7, 2, 1)
    row = ask(ana, "GET", "/reorder", 200, 12)[0]
    assert row["product_id"] == low["id"]


# --- requests at the same moment

def together(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return sorted(f.result().status_code for f in [pool.submit(c) for c in calls])


def test_simultaneous_reservations(ana, ben, p):
    for i in range(3):
        w = warehouse(ana, f"w{i}")
        receive(ana, p, w, "a", 5)
        got = together(*[lambda u=u: reserve(u, p, w, 2, expect=None) for u in (ana, ben) * 3])
        assert got == [201] * 2 + [409] * 4, got
        assert totals(ana, p, w) == (5, 4, 0, 1)


def test_simultaneous_arrivals_count_once(ana, ben, p, w):
    south = warehouse(ana, "South")
    receive(ana, p, w, "a", 9)
    for i in range(3):
        t = transfer(ana, p, w, south, 3)
        got = together(*[lambda u=u: arrive(u, t, expect=None) for u in (ana, ben) * 3])
        assert got == [200] + [409] * 5, got
        assert totals(ana, p, south) == (3 * i + 3, 0, 0, 3 * i + 3)


# --- the rest

@pytest.mark.parametrize("method,path", [
    ("GET", "/products"), ("GET", "/reorder"), ("GET", "/reservations"), ("POST", f"/transfers/{uuid.uuid4()}/cancel")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path, params={"today": "2031-03-03"}).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated("""
t = {"today": "2031-03-03"}
p = ana("POST", "/products", 201, params=t, json={"sku": "A", "name": "A"})["id"]
w, s = [ana("POST", "/warehouses", 201, params=t, json={"name": n})["id"] for n in "WS"]
at = {"product_id": p, "warehouse_id": w}
ana("POST", "/receipts", 201, params=t, json={**at, "batch_code": "x", "quantity": 9, "expires_on": "2031-04-01"})
r = ben("POST", "/reservations", 201, params=t, json={**at, "quantity": 3, "hold_until": "2031-03-05"})
ben("POST", f"/reservations/{r['id']}/ship", 200, params=t, json={"quantity": 1})
m = ben("POST", "/transfers", 201, params=t, json={"product_id": p, "from_warehouse_id": w, "to_warehouse_id": s, "quantity": 2})
ben("POST", f"/transfers/{m['id']}/receive", 200, params=t)
ana("POST", "/adjustments", 201, params=t, json={**at, "batch_code": "x", "change": -1, "reason": "lost"})
out = ana("GET", "/stock", 200, params={**t, **at})
assert (out["on_hand"], out["reserved"], out["available"]) == (5, 2, 3)
assert ana("GET", "/movements", 200, params={**t, "product_id": p})["total"] == 5
""")
