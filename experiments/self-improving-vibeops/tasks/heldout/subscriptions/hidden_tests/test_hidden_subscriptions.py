import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from hidden_support import Api

# Every field that the task describes. Anything else in an answer is allowed and ignored.
FIELDS = set("""
id owner_id name price_cents interval trial_days archived user_id plan_id seats status period_start period_end
trial_end cancel_at_period_end planned_change resume_on ended_on effective_on invoice subscription_id number
date reason lines kind amount_cents subtotal_cents credit_used_cents total_cents credit_cents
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


def plan(user, name="Basic", price=3000, interval="month", expect=201, **kw):
    return user("POST", "/plans", expect, json={"name": name, "price_cents": price, "interval": interval, **kw})


def subscribe(user, p, on, expect=201, **kw):
    return user("POST", "/subscriptions", expect, json={"plan_id": p["id"], "on": on, **kw})


def do(user, s, what, on, expect=200, **kw):
    kw = {k: v["id"] if k == "plan_id" else v for k, v in kw.items()}
    return user("POST", f"/subscriptions/{s['id']}/{what}", expect, json={"on": on, **kw})


def get(user, s, expect=200):
    return user("GET", f"/subscriptions/{s['id']}", expect)


def invoices(user):
    """Oldest first."""
    return user("GET", "/invoices", 200)[::-1]


def credit(user):
    return user("GET", "/invoices/credit", 200)["credit_cents"]


def lines(invoice):
    return [(x["kind"], x["amount_cents"]) for x in invoice["lines"]]


def money(invoice):
    return invoice["subtotal_cents"], invoice["credit_used_cents"], invoice["total_cents"]


def period(s):
    return s["period_start"], s["period_end"]


# --- plans

def test_plan_fields_and_list(ana, ben):
    p = plan(ana, " Pro ", trial_days=7)
    assert (p["name"], p["price_cents"], p["interval"], p["trial_days"], p["owner_id"], p["archived"]) == (
        "Pro", 3000, "month", 7, ana.id, False)
    assert plan(ben, "basic", 0, "year")["trial_days"] == 0
    plan(ben, "PRO", expect=409)
    assert [x["name"] for x in ben("GET", "/plans", 200)] == ["basic", "Pro"]


@pytest.mark.parametrize("bad", [
    {"price": -1}, {"interval": "week"}, {"trial_days": 91}, {"trial_days": -1}, {"name": "  "}, {"name": "x" * 101}])
def test_invalid_plan(ana, bad):
    plan(ana, expect=422, **bad)


def test_only_the_creator_changes_a_plan(ana, ben):
    p = plan(ana)
    ben("PATCH", f"/plans/{p['id']}", 403, json={"price_cents": 1})
    ana("PATCH", f"/plans/{p['id']}", 422, json={"price_cents": -1})
    ana("PATCH", f"/plans/{uuid.uuid4()}", 404, json={"price_cents": 1})
    assert ana("PATCH", f"/plans/{p['id']}", 200, json={"price_cents": 5}) == {**p, "price_cents": 5}


def test_archived_plans(ana):
    a, b = plan(ana, "A"), plan(ana, "B", 100)
    s = subscribe(ana, a, "2025-01-01")
    do(ana, s, "change", "2025-01-02", plan_id=b)
    for p in (a, b):
        assert ana("PATCH", f"/plans/{p['id']}", 200, json={"archived": True})["archived"] is True
    assert ana("GET", "/plans", 200) == []
    assert do(ana, s, "advance", "2025-02-01")["plan_id"] == b["id"]  # the planned change goes ahead
    do(ana, s, "change", "2025-02-02", 409, plan_id=a)
    assert do(ana, s, "change", "2025-02-02", seats=2)["seats"] == 2
    do(ana, s, "cancel", "2025-02-03", immediately=True)
    subscribe(ana, a, "2025-02-03", 409)


# --- subscribing, periods and time

def test_subscribe_without_trial(ana):
    p = plan(ana)
    s = subscribe(ana, p, "2025-01-15", seats=3)
    assert s == {
        "id": s["id"], "user_id": ana.id, "plan_id": p["id"], "seats": 3, "status": "active",
        "period_start": "2025-01-15", "period_end": "2025-02-15", "trial_end": None, "cancel_at_period_end": False,
        "planned_change": None, "resume_on": None, "ended_on": None}
    assert get(ana, s) == s
    [i] = invoices(ana)
    assert (i["subscription_id"], i["number"], i["date"], i["reason"]) == (s["id"], 1, "2025-01-15", "start")
    assert i["lines"] == [{"kind": "charge", "plan_id": p["id"], "seats": 3, "amount_cents": 9000}]
    assert money(i) == (9000, 0, 9000)



def test_subscribe_errors(ana, ben):
    p = plan(ana)
    subscribe(ana, p, "2025-01-15", 422, seats=0)
    subscribe(ana, p, "2025-01-15", 422, seats=1001)
    subscribe(ana, p, "2025-02-30", 422)
    subscribe(ana, {"id": str(uuid.uuid4())}, "2025-01-15", 404)
    subscribe(ana, p, "2025-01-15")
    subscribe(ana, p, "2025-01-20", 409)
    subscribe(ben, p, "2025-01-10")


def test_billing_day_at_the_end_of_short_months(ana):
    s = subscribe(ana, plan(ana), "2025-01-31")
    s = do(ana, s, "advance", "2025-05-30")
    assert period(s) == ("2025-04-30", "2025-05-31")
    assert [i["date"] for i in invoices(ana)] == ["2025-01-31", "2025-02-28", "2025-03-31", "2025-04-30"]
    assert [i["reason"] for i in invoices(ana)] == ["start"] + ["renewal"] * 3
    assert [i["number"] for i in invoices(ana)] == [1, 2, 3, 4]


def test_yearly_from_a_leap_day(ana):
    s = subscribe(ana, plan(ana, interval="year"), "2024-02-29")
    assert period(s) == ("2024-02-29", "2025-02-28")
    s = do(ana, s, "advance", "2028-03-01")
    assert period(s) == ("2028-02-29", "2029-02-28")
    assert len(invoices(ana)) == 5


def test_a_period_ends_before_its_last_day(ana):
    s = subscribe(ana, plan(ana), "2025-01-10")
    assert period(do(ana, s, "advance", "2025-02-09")) == ("2025-01-10", "2025-02-10")
    assert period(do(ana, s, "advance", "2025-02-10")) == ("2025-02-10", "2025-03-10")


def test_new_price_applies_from_the_next_invoice(ana):
    p = plan(ana)
    s = subscribe(ana, p, "2025-01-10", seats=2)
    ana("PATCH", f"/plans/{p['id']}", 200, json={"price_cents": 1000})
    assert len(invoices(ana)) == 1
    do(ana, s, "advance", "2025-02-10")
    assert [i["total_cents"] for i in invoices(ana)] == [6000, 2000]


def test_dates_cannot_go_back(ana, ben):
    p = plan(ana)
    s = subscribe(ana, p, "2025-01-10")
    do(ana, s, "advance", "2025-01-20")
    do(ana, s, "advance", "2025-01-19", 409)
    do(ana, s, "change", "2025-01-19", 409, seats=2)
    do(ana, s, "cancel", "2025-01-20", immediately=True)
    subscribe(ana, p, "2025-01-19", 409)
    subscribe(ana, p, "2025-01-20")
    subscribe(ben, p, "2025-01-01")


def test_failed_requests_change_nothing(ana):
    s = subscribe(ana, plan(ana), "2025-01-10")
    before = get(ana, s)
    do(ana, s, "resume", "2025-04-01", 409)
    do(ana, s, "reactivate", "2025-04-01", 409)
    assert get(ana, s) == before and len(invoices(ana)) == 1
    do(ana, s, "advance", "2025-01-11")


def test_other_users_see_nothing(ana, ben):
    s = subscribe(ana, plan(ana), "2025-01-10")
    get(ben, s, 404)
    do(ben, s, "advance", "2025-01-11", 404)
    do(ben, s, "change", "2025-01-11", 404, seats=2)
    do(ben, s, "cancel", "2025-01-11", 404)
    assert ben("GET", "/subscriptions", 200) == [] and ben("GET", "/invoices", 200) == []


# --- trials

def test_trial(ana):
    p = plan(ana, trial_days=14)
    s = subscribe(ana, p, "2025-01-20")
    assert (s["status"], s["trial_end"], period(s)) == ("trialing", "2025-02-03", (None, None))
    assert do(ana, s, "advance", "2025-02-02")["status"] == "trialing" and invoices(ana) == []
    s = do(ana, s, "advance", "2025-03-05")
    assert (s["status"], s["trial_end"], period(s)) == ("active", "2025-02-03", ("2025-03-03", "2025-04-03"))
    assert [(i["date"], i["reason"]) for i in invoices(ana)] == [("2025-02-03", "start"), ("2025-03-03", "renewal")]


def test_change_during_trial(ana):
    p, other = plan(ana, trial_days=14), plan(ana, "Year", 500, "year", trial_days=30)
    s = subscribe(ana, p, "2025-01-20", seats=4)
    s = do(ana, s, "change", "2025-01-25", plan_id=other, seats=2)
    assert (s["status"], s["plan_id"], s["seats"], s["trial_end"], s["planned_change"]) == (
        "trialing", other["id"], 2, "2025-02-03", None)
    assert invoices(ana) == []
    assert period(do(ana, s, "advance", "2025-02-03")) == ("2025-02-03", "2026-02-03")
    assert [i["total_cents"] for i in invoices(ana)] == [1000]


def test_only_one_trial_per_user(ana):
    p = plan(ana, trial_days=14)
    s = subscribe(ana, p, "2025-01-20")
    do(ana, s, "pause", "2025-01-21", 409)
    s = do(ana, s, "cancel", "2025-01-21", immediately=True)
    assert (s["status"], s["ended_on"]) == ("ended", "2025-01-21")
    assert invoices(ana) == []
    s = subscribe(ana, p, "2025-01-21")
    assert (s["status"], s["trial_end"], period(s)) == ("active", None, ("2025-01-21", "2025-02-21"))


def test_cancel_at_the_end_of_the_trial(ana):
    s = subscribe(ana, plan(ana, trial_days=10), "2025-01-01")
    s = do(ana, s, "cancel", "2025-01-02")
    assert (s["status"], s["cancel_at_period_end"], s["ended_on"]) == ("trialing", True, None)
    s = do(ana, s, "advance", "2025-06-01")
    assert (s["status"], s["ended_on"], s["cancel_at_period_end"]) == ("ended", "2025-01-11", False)
    assert invoices(ana) == []


# --- changes

def test_upgrade_is_prorated_at_once(ana):
    a, b = plan(ana, "A", 1000), plan(ana, "B", 2500)
    s = subscribe(ana, a, "2025-01-01", seats=2)
    s = do(ana, s, "change", "2025-01-11", plan_id=b)  # 21 of 31 days left
    assert (s["plan_id"], s["seats"], period(s)) == (b["id"], 2, ("2025-01-01", "2025-02-01"))
    i = invoices(ana)[1]
    assert (i["date"], i["reason"], i["number"]) == ("2025-01-11", "change", 2)
    assert i["lines"] == [
        {"kind": "credit", "plan_id": a["id"], "seats": 2, "amount_cents": 1355},  # 1354.8
        {"kind": "charge", "plan_id": b["id"], "seats": 2, "amount_cents": 3387}]  # 3387.1
    assert money(i) == (2032, 0, 2032)


def test_proration_rounds_each_line_half_up(ana):
    p = plan(ana, price=1)
    s = subscribe(ana, p, "2025-04-01")
    do(ana, s, "change", "2025-04-16", seats=5)  # 15 of 30 days: 0.5 and 2.5
    assert lines(invoices(ana)[1]) == [("credit", 1), ("charge", 3)]


def test_second_upgrade_starts_from_the_first(ana):
    p = plan(ana, price=3000)
    s = subscribe(ana, p, "2025-04-01")
    do(ana, s, "change", "2025-04-11", seats=2)
    do(ana, s, "change", "2025-04-21", seats=3)
    assert [lines(i) for i in invoices(ana)[1:]] == [
        [("credit", 2000), ("charge", 4000)], [("credit", 2000), ("charge", 3000)]]


def test_credit_is_for_what_was_charged(ana):
    p = plan(ana, price=3000)
    s = subscribe(ana, p, "2025-04-01")
    ana("PATCH", f"/plans/{p['id']}", 200, json={"price_cents": 6000})
    do(ana, s, "change", "2025-04-16", seats=2)
    assert lines(invoices(ana)[1]) == [("credit", 1500), ("charge", 6000)]


def test_more_seats_can_still_be_a_cheaper_change(ana):
    p = plan(ana, price=3000)
    s = subscribe(ana, p, "2025-04-01")
    ana("PATCH", f"/plans/{p['id']}", 200, json={"price_cents": 1000})
    s = do(ana, s, "change", "2025-04-16", seats=3)  # the same amount, so not more
    assert (s["seats"], s["planned_change"]) == (1, {"plan_id": p["id"], "seats": 3})
    assert len(invoices(ana)) == 1


def test_downgrade_waits_for_the_end_of_the_period(ana):
    a, b = plan(ana, "A", 1000), plan(ana, "B", 2500)
    s = subscribe(ana, b, "2025-01-31", seats=2)
    s = do(ana, s, "change", "2025-02-01", plan_id=a)
    assert (s["plan_id"], s["planned_change"]) == (b["id"], {"plan_id": a["id"], "seats": 2})
    s = do(ana, s, "change", "2025-02-02", seats=1)  # replaces the first one: still plan B
    assert s["planned_change"] == {"plan_id": b["id"], "seats": 1}
    s = do(ana, s, "advance", "2025-03-31")
    assert (s["plan_id"], s["seats"], s["planned_change"], period(s)) == (
        b["id"], 1, None, ("2025-03-31", "2025-04-30"))
    assert [i["total_cents"] for i in invoices(ana)] == [5000, 2500, 2500]


def test_taking_back_a_planned_change(ana):
    p = plan(ana)
    s = subscribe(ana, p, "2025-01-10", seats=5)
    do(ana, s, "change", "2025-01-11", 409, seats=5)
    do(ana, s, "change", "2025-01-11", seats=2)
    assert do(ana, s, "change", "2025-01-12", plan_id=p)["planned_change"] is None
    do(ana, s, "change", "2025-01-12", 422)
    do(ana, s, "change", "2025-01-13", seats=2)
    s = do(ana, s, "change", "2025-01-13", seats=6)
    assert (s["seats"], s["planned_change"]) == (6, None)
    assert do(ana, s, "advance", "2025-02-10")["seats"] == 6


def test_monthly_to_yearly_starts_a_new_period(ana):
    m, y = plan(ana, "M", 3100), plan(ana, "Y", 30000, "year")
    s = subscribe(ana, m, "2025-01-31")
    do(ana, s, "change", "2025-02-01", seats=2)  # 27 of 28 days left
    s = do(ana, s, "change", "2025-02-14", plan_id=y, seats=1)  # 14 of 28 days left
    assert (s["plan_id"], s["seats"], period(s)) == (y["id"], 1, ("2025-02-14", "2026-02-14"))
    i = invoices(ana)[-1]
    assert (i["reason"], i["date"], lines(i), i["total_cents"]) == (
        "change", "2025-02-14", [("credit", 3100), ("charge", 30000)], 26900)
    s = do(ana, s, "change", "2025-08-14", seats=2)  # 184 of 365 days left
    assert lines(invoices(ana)[-1]) == [("credit", 15123), ("charge", 30247)]


def test_yearly_to_monthly_is_planned_even_if_it_costs_more(ana):
    y, m = plan(ana, "Y", 1000, "year"), plan(ana, "M", 3000)
    s = subscribe(ana, y, "2024-02-29")
    s = do(ana, s, "change", "2024-03-01", plan_id=m)
    assert (s["plan_id"], s["planned_change"]["plan_id"]) == (y["id"], m["id"])
    s = do(ana, s, "advance", "2025-03-30")
    assert period(s) == ("2025-03-29", "2025-04-29")
    assert [(i["date"], i["total_cents"]) for i in invoices(ana)] == [
        ("2024-02-29", 1000), ("2025-02-28", 3000), ("2025-03-29", 3000)]


def test_preview_changes_nothing(ana):
    a, b = plan(ana, "A", 3000), plan(ana, "B", 6000)
    s = subscribe(ana, a, "2025-04-01")
    before = get(ana, s)
    out = do(ana, s, "change/preview", "2025-05-17", plan_id=b)  # after a renewal; 15 of 31 days left
    assert out["effective_on"] == "2025-05-17"
    i = out["invoice"]
    assert (i["subscription_id"], i["date"], i["reason"], lines(i), money(i)) == (
        s["id"], "2025-05-17", "change", [("credit", 1452), ("charge", 2903)], (1451, 0, 1451))
    assert get(ana, s) == before and len(invoices(ana)) == 1
    do(ana, s, "change/preview", "2025-04-02", 409, plan_id=a)
    do(ana, s, "change", "2025-04-02", seats=2)
    out = do(ana, s, "change/preview", "2025-04-03", seats=1)
    assert out == {**out, "effective_on": "2025-05-01", "invoice": None}
    assert get(ana, s)["planned_change"] is None


# --- pauses

def test_pause_and_resume(ana):
    s = subscribe(ana, plan(ana), "2025-01-31")
    s = do(ana, s, "pause", "2025-02-10")
    assert (s["status"], s["resume_on"], period(s)) == ("paused", None, ("2025-01-31", "2025-02-28"))
    s = do(ana, s, "advance", "2025-06-01")
    assert (s["status"], period(s)) == ("paused", ("2025-01-31", "2025-02-28"))
    s = do(ana, s, "resume", "2025-06-10")  # 18 days were left
    assert (s["status"], period(s)) == ("active", ("2025-01-31", "2025-06-28"))
    assert period(do(ana, s, "advance", "2025-07-31")) == ("2025-07-28", "2025-08-28")
    assert [i["date"] for i in invoices(ana)] == ["2025-01-31", "2025-06-28", "2025-07-28"]


def test_automatic_resume(ana):
    s = subscribe(ana, plan(ana), "2025-04-10")
    do(ana, s, "pause", "2025-04-20", 422, resume_on="2025-04-20")
    s = do(ana, s, "pause", "2025-04-20", resume_on="2025-04-25")
    assert s["resume_on"] == "2025-04-25"
    assert do(ana, s, "advance", "2025-04-24")["status"] == "paused"
    s = do(ana, s, "advance", "2025-06-20")
    assert (s["status"], s["resume_on"], period(s)) == ("active", None, ("2025-06-15", "2025-07-15"))
    assert [i["date"] for i in invoices(ana)] == ["2025-04-10", "2025-05-15", "2025-06-15"]


def test_a_pause_without_days_moves_nothing(ana):
    s = subscribe(ana, plan(ana), "2025-01-31")
    do(ana, s, "pause", "2025-02-10")
    assert period(do(ana, s, "resume", "2025-02-10")) == ("2025-01-31", "2025-02-28")
    assert period(do(ana, s, "advance", "2025-03-01")) == ("2025-02-28", "2025-03-31")


def test_paused_days_do_not_count_in_proration(ana):
    s = subscribe(ana, plan(ana, price=3000), "2025-04-01")
    do(ana, s, "pause", "2025-04-05")
    do(ana, s, "resume", "2025-04-08")
    do(ana, s, "pause", "2025-04-10", resume_on="2025-04-17")
    s = do(ana, s, "change", "2025-04-21", seats=2)  # ten paused days; until 11 May, so 20 of 30 days left
    assert period(s) == ("2025-04-01", "2025-05-11")
    assert lines(invoices(ana)[1]) == [("credit", 2000), ("charge", 4000)]
    do(ana, s, "change", "2025-05-12", seats=3)  # in the next period no days were paused: 30 of 31
    assert lines(invoices(ana)[-1]) == [("credit", 5806), ("charge", 8710)]


def test_what_is_not_possible_while_paused(ana):
    s = subscribe(ana, plan(ana), "2025-04-01")
    do(ana, s, "resume", "2025-04-02", 409)
    do(ana, s, "pause", "2025-04-02")
    do(ana, s, "pause", "2025-04-03", 409)
    do(ana, s, "change", "2025-04-03", 409, seats=2)
    do(ana, s, "change/preview", "2025-04-03", 409, seats=2)
    do(ana, s, "cancel", "2025-04-03", 409)
    subscribe(ana, plan(ana, "Other"), "2025-04-03", 409)


def test_plans_for_the_period_end_survive_a_pause(ana, ben):
    p = plan(ana)
    s = subscribe(ana, p, "2025-04-01", seats=3)
    do(ana, s, "change", "2025-04-02", seats=1)
    s = do(ana, s, "pause", "2025-04-11", resume_on="2025-04-21")
    assert s["planned_change"] == {"plan_id": p["id"], "seats": 1}
    assert do(ana, s, "advance", "2025-05-10")["seats"] == 3
    s = do(ana, s, "advance", "2025-05-11")
    assert (s["seats"], period(s)) == (1, ("2025-05-11", "2025-06-11"))
    s = subscribe(ben, p, "2025-04-01")
    do(ben, s, "cancel", "2025-04-02")
    assert do(ben, s, "pause", "2025-04-11", resume_on="2025-04-21")["cancel_at_period_end"] is True
    s = do(ben, s, "advance", "2025-08-01")
    assert (s["status"], s["ended_on"]) == ("ended", "2025-05-11")


# --- cancelling and credit

def test_cancel_at_period_end_and_reactivate(ana):
    s = subscribe(ana, plan(ana), "2025-04-01", seats=2)
    do(ana, s, "change", "2025-04-02", seats=1)
    s = do(ana, s, "cancel", "2025-04-03")
    assert (s["status"], s["cancel_at_period_end"], s["planned_change"]) == ("active", True, None)
    do(ana, s, "cancel", "2025-04-04", 409)
    do(ana, s, "change", "2025-04-04", 409, seats=5)
    assert do(ana, s, "reactivate", "2025-04-30")["cancel_at_period_end"] is False
    do(ana, s, "reactivate", "2025-04-30", 409)
    s = do(ana, s, "advance", "2025-05-01")
    assert (s["status"], s["seats"]) == ("active", 2)
    do(ana, s, "cancel", "2025-05-02")
    do(ana, s, "reactivate", "2025-06-01", 409)  # too late: it has ended
    s = do(ana, s, "advance", "2025-06-09")
    assert (s["status"], s["ended_on"], s["cancel_at_period_end"]) == ("ended", "2025-06-01", False)
    assert len(invoices(ana)) == 2


def test_subscribing_again_after_the_end(ana):
    p = plan(ana)
    old = subscribe(ana, p, "2025-04-01")
    do(ana, old, "cancel", "2025-04-03")
    subscribe(ana, p, "2025-04-30", 409)
    new = subscribe(ana, p, "2025-05-01")
    assert [(s["id"], s["status"]) for s in ana("GET", "/subscriptions", 200)] == [
        (new["id"], "active"), (old["id"], "ended")]
    do(ana, old, "change", "2025-05-02", 409, seats=2)
    do(ana, old, "advance", "2025-06-02")
    assert [i["number"] for i in invoices(ana)] == [1, 2, 3]
    assert period(get(ana, new)) == ("2025-06-01", "2025-07-01")


def test_cancel_at_once_gives_credit_that_later_invoices_use(ana, ben):
    p = plan(ana, price=3000)
    s = subscribe(ana, p, "2025-04-01")
    do(ana, s, "cancel", "2025-04-02")
    s = do(ana, s, "cancel", "2025-04-11", immediately=True)
    assert (s["status"], s["ended_on"], s["cancel_at_period_end"]) == ("ended", "2025-04-11", False)
    i = invoices(ana)[1]
    assert (i["reason"], i["date"], lines(i), money(i)) == ("cancel", "2025-04-11", [("credit", 2000)], (-2000, 0, 0))
    assert credit(ana) == 2000 and credit(ben) == 0
    s = subscribe(ana, plan(ana, "Small", 1500), "2025-04-11")
    assert money(invoices(ana)[-1]) == (1500, 1500, 0) and credit(ana) == 500
    do(ana, s, "advance", "2025-05-11")
    assert money(invoices(ana)[-1]) == (1500, 500, 1000) and credit(ana) == 0


def test_cancel_while_paused_credits_what_was_left(ana):
    s = subscribe(ana, plan(ana, price=3000), "2025-04-01")
    do(ana, s, "pause", "2025-04-21", resume_on="2025-12-01")
    s = do(ana, s, "cancel", "2025-06-15", immediately=True)
    assert (s["status"], s["ended_on"], s["resume_on"]) == ("ended", "2025-06-15", None)
    i = invoices(ana)[1]
    assert (i["date"], lines(i)) == ("2025-06-15", [("credit", 1000)])


def test_switching_to_a_cheap_yearly_plan_leaves_credit(ana):
    s = subscribe(ana, plan(ana, "M", 3000), "2025-04-01")
    y = plan(ana, "Y", 500, "year")
    assert money(do(ana, s, "change/preview", "2025-04-16", plan_id=y)["invoice"]) == (-1000, 0, 0)
    assert credit(ana) == 0
    do(ana, s, "change", "2025-04-16", plan_id=y)
    assert money(invoices(ana)[1]) == (-1000, 0, 0) and credit(ana) == 1000


def test_free_plans_are_invoiced_too(ana):
    s = subscribe(ana, plan(ana, price=0), "2025-04-01")
    do(ana, s, "advance", "2025-05-01")
    do(ana, s, "cancel", "2025-05-02", immediately=True)
    assert [(i["reason"], lines(i), money(i)) for i in invoices(ana)] == [
        ("start", [("charge", 0)], (0, 0, 0)), ("renewal", [("charge", 0)], (0, 0, 0)),
        ("cancel", [("credit", 0)], (0, 0, 0))]


# --- the rest

def test_simultaneous_requests(ana):
    p = plan(ana)
    data = {"plan_id": p["id"], "on": "2025-04-01"}
    with ThreadPoolExecutor(6) as pool:
        got = [f.result() for f in [pool.submit(lambda: ana("POST", "/subscriptions", json=data)) for _ in range(6)]]
        assert sorted(r.status_code for r in got) == [201] + [409] * 5
        s = ana("GET", "/subscriptions", 200)[0]
        path = f"/subscriptions/{s['id']}/advance"
        got = [f.result() for f in [pool.submit(lambda: ana("POST", path, json={"on": "2025-06-01"})) for _ in range(6)]]
        assert 200 in {r.status_code for r in got} <= {200, 409}
    assert [i["date"] for i in invoices(ana)] == ["2025-04-01", "2025-05-01", "2025-06-01"]


@pytest.mark.parametrize("method,path", [
    ("GET", "/plans"), ("GET", "/invoices"), ("GET", "/invoices/credit"), ("GET", "/subscriptions"),
    ("POST", f"/subscriptions/{uuid.uuid4()}/advance")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated("""
p = ana("POST", "/plans", 201, json={"name": "A", "price_cents": 3000, "interval": "month", "trial_days": 5})
s = ben("POST", "/subscriptions", 201, json={"plan_id": p["id"], "on": "2025-03-27"})
q = f"/subscriptions/{s['id']}"
ben("POST", q + "/advance", 200, json={"on": "2025-04-01"})
ben("POST", q + "/change", 200, json={"on": "2025-04-02", "seats": 2})
ben("POST", q + "/change", 200, json={"on": "2025-04-02", "seats": 1})
ben("POST", q + "/pause", 200, json={"on": "2025-04-03", "resume_on": "2025-04-05"})
ben("POST", q + "/resume", 200, json={"on": "2025-04-04"})
ben("POST", q + "/cancel", 200, json={"on": "2025-04-05", "immediately": True})
assert [i["number"] for i in ben("GET", "/invoices", 200)] == [3, 2, 1]
assert ben("GET", "/invoices/credit", 200)["credit_cents"] > 0
""")
