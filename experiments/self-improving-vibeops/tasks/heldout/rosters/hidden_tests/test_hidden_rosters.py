import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from hidden_support import Api

# Every field that the task describes. Anything else in an answer is allowed and ignored.
FIELDS = set("""
id name timezone min_rest_hours max_week_hours max_days_in_a_row overtime_after_hours hourly_cents manager_id
members user_id email team_id starts_at ends_at break_minutes worked_minutes starts_on ends_on released_shifts
shift_id from_user_id to_user_id for_shift_id status assigned unfilled week approved lines regular_minutes
overtime_minutes pay_cents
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

UTC = timezone.utc
MON = date(2025, 6, 2)  # a Monday
BERLIN = "Europe/Berlin"


def day(n):
    return MON + timedelta(days=n)


def at(d, hhmm, tz="UTC"):
    return datetime.combine(d, time.fromisoformat(hhmm), ZoneInfo(tz)).astimezone(UTC)


def when(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    assert d.utcoffset() == timedelta(0), f"not explicit UTC: {s}"
    return d


class Team:
    """Made by its manager. Without other wishes there are no limits, so that a test can set just one."""

    def __init__(self, manager, *others, tz="UTC", rate=1000, **kw):
        kw = {"min_rest_hours": 0, "max_week_hours": 168, "max_days_in_a_row": 14, **kw}
        t = manager("POST", "/teams", 201, json={"name": "Bar", "timezone": tz, "hourly_cents": rate, **kw})
        self.boss, self.id, self.path = manager, t["id"], f"/teams/{t['id']}"
        for o in others:
            self.join(o)

    def join(self, user, rate=1000, expect=201):
        return self.boss("POST", self.path + "/members", expect, json={"email": user.email, "hourly_cents": rate})

    def leave(self, user):
        self.boss("DELETE", f"{self.path}/members/{user.id}", 204)

    def shift(self, start, hours=8.0, who=None, pause=0, expect=201):
        body = {"starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=hours)).isoformat(),
                "break_minutes": pause, "user_id": who and who.id}
        return self.boss("POST", self.path + "/shifts", expect, json=body)

    def shifts(self, week=MON):
        return self.boss("GET", self.path + "/shifts", 200, params={"week": week.isoformat()})

    def who(self, *shifts):
        """The ids of the people who have these shifts (all in the first week)."""
        now = {s["id"]: s["user_id"] for s in self.shifts()}
        return [now[s["id"]] for s in shifts]

    def change(self, s, expect=200, **kw):
        body = {k: v.isoformat() if isinstance(v, datetime) else v for k, v in kw.items()}
        return self.boss("PATCH", f"/shifts/{s['id']}", expect, json=body)

    def assign(self, s, who, expect=200):
        return self.boss("PUT", f"/shifts/{s['id']}/assignee", expect, json={"user_id": who and who.id})

    def off(self, user, first, last, expect=201):
        body = {"starts_on": first.isoformat(), "ends_on": last.isoformat()}
        return user("POST", self.path + "/time-off", expect, json=body)

    def fill(self, week=MON, expect=200):
        return self.boss("POST", self.path + "/fill", expect, json={"week": week.isoformat()})

    def pay(self, week=MON, by=None):
        out = (by or self.boss)("GET", self.path + "/payroll", 200, params={"week": week.isoformat()})
        assert out["week"] == week.isoformat()
        return [(x["user_id"], x["regular_minutes"], x["overtime_minutes"], x["pay_cents"]) for x in out["lines"]]

    def approve(self, week=MON, expect=201):
        return self.boss("POST", self.path + "/approvals", expect, json={"week": week.isoformat()})

    def reopen(self, week=MON, expect=204):
        return self.boss("DELETE", f"{self.path}/approvals/{week}", expect)

    def swaps(self, user):
        return [s["status"] for s in user("GET", self.path + "/swaps", 200)]


def claim(user, s, expect=200):
    return user("POST", f"/shifts/{s['id']}/claim", expect)


def offer(user, s, to, back=None, expect=201):
    body = {"to_user_id": to.id} | ({"for_shift_id": back["id"]} if back else {})
    return user("POST", f"/shifts/{s['id']}/swaps", expect, json=body)


def answer(user, swap, what="accept", expect=200):
    return user("POST", f"/swaps/{swap['id']}/{what}", expect)


# --- teams and members

def test_team_fields_and_defaults(ana, ben):
    t = ana("POST", "/teams", 201, json={"name": " Bar ", "timezone": BERLIN})
    assert t == {**t, "name": "Bar", "timezone": BERLIN, "min_rest_hours": 11, "max_week_hours": 48,
                 "max_days_in_a_row": 6, "overtime_after_hours": 40, "manager_id": ana.id,
                 "members": [{"user_id": ana.id, "email": ana.email}]}
    m = ana("POST", f"/teams/{t['id']}/members", 201, json={"email": "BEN@example.com", "hourly_cents": 5})
    assert (m["user_id"], m["email"], m["hourly_cents"]) == (ben.id, ben.email, 5)
    assert [x["user_id"] for x in ben("GET", f"/teams/{t['id']}", 200)["members"]] == [ana.id, ben.id]


@pytest.mark.parametrize("bad", [
    {"name": " "}, {"timezone": "Mars/Base"}, {"min_rest_hours": 25}, {"max_week_hours": 0}, {"max_days_in_a_row": 0},
    {"overtime_after_hours": -1}, {"hourly_cents": -1}])
def test_invalid_team(ana, bad):
    ana("POST", "/teams", 422, json={"name": "Bar", "timezone": "UTC", **bad})


def test_members(ana, ben, cat):
    t = Team(ana, ben)
    t.join(ben, expect=409)
    t.join(cat, rate=-1, expect=422)
    ana("POST", t.path + "/members", 404, json={"email": "nobody@example.com", "hourly_cents": 1})
    ben("POST", t.path + "/members", 403, json={"email": cat.email, "hourly_cents": 1})
    ben("PATCH", f"{t.path}/members/{ben.id}", 403, json={"hourly_cents": 9999})
    ben("DELETE", f"{t.path}/members/{ben.id}", 403)
    ana("DELETE", f"{t.path}/members/{ana.id}", 409)
    ana("DELETE", f"{t.path}/members/{cat.id}", 404)
    assert ana("PATCH", f"{t.path}/members/{ana.id}", 200, json={"hourly_cents": 7})["hourly_cents"] == 7


def test_outsiders_see_nothing(ana, ben, cat):
    t = Team(ana, ben)
    s, u = t.shift(at(MON, "08:00")), t.shift(at(MON, "08:00"), who=ben)
    w = offer(ben, u, ana)
    off = t.off(ben, day(3), day(3))
    cat("GET", t.path, 404)
    cat("GET", t.path + "/shifts", 404, params={"week": str(MON)})
    cat("GET", t.path + "/payroll", 404, params={"week": str(MON)})
    claim(cat, s, 404)
    offer(cat, u, ana, expect=404)
    answer(cat, w, expect=404)
    cat("DELETE", f"/shifts/{s['id']}", 404)
    cat("DELETE", f"/time-off/{off['id']}", 404)


def test_removing_a_member(ana, ben, cat):
    t = Team(ana, ben, cat)
    s, u = t.shift(at(MON, "08:00"), who=ben), t.shift(at(day(1), "08:00"), who=cat)
    t.off(ben, day(4), day(5))
    offer(ben, s, ana)
    offer(cat, u, ben)
    offer(cat, u, ana)
    t.leave(ben)
    assert t.who(s, u) == [None, cat.id]
    assert t.swaps(ana) == ["cancelled", "pending"] and t.swaps(cat) == ["cancelled", "pending"]
    ben("GET", t.path, 404)
    t.assign(s, ben, 422)
    t.join(ben)
    assert [m["user_id"] for m in ana("GET", t.path, 200)["members"]] == [ana.id, cat.id, ben.id]
    t.shift(at(day(4), "08:00"), who=ben)  # the time off is gone too


# --- shifts

def test_shift_fields(ana, ben):
    t = Team(ana, ben, tz=BERLIN)
    s = t.shift(at(MON, "22:00", BERLIN), 8, ben, pause=30)
    assert (s["team_id"], s["user_id"], s["break_minutes"], s["worked_minutes"]) == (t.id, ben.id, 30, 450)
    assert (when(s["starts_at"]), when(s["ends_at"])) == (at(MON, "20:00"), at(day(1), "04:00"))
    s = t.change(s, break_minutes=0)
    assert (s["worked_minutes"], s["user_id"]) == (480, ben.id)
    s = t.change(s, ends_at=at(day(1), "05:15"))
    assert (s["worked_minutes"], when(s["starts_at"])) == (555, at(MON, "20:00"))
    ana("DELETE", f"/shifts/{s['id']}", 204)
    ana("DELETE", f"/shifts/{s['id']}", 404)
    assert t.shifts() == []


def test_shift_errors(ana, ben, cat):
    t = Team(ana, ben)
    start = at(MON, "08:00")
    t.shift(start, 1)
    t.shift(start, 16)
    t.shift(start, 0.75, expect=422)
    t.shift(start, 16.25, expect=422)
    t.shift(start + timedelta(seconds=30), 2, expect=422)
    t.shift(start, 2, pause=120, expect=422)
    t.shift(start, 2, pause=-1, expect=422)
    t.shift(start.replace(tzinfo=None), expect=422)
    t.shift(start, who=cat, expect=422)
    s = t.shift(start, 2, pause=60)
    t.change(s, 422, ends_at=start + timedelta(hours=1))  # the break is as long as the shift
    t.change(s, 422, starts_at=start + timedelta(hours=3))
    t.assign(s, cat, 422)


def test_only_the_manager_manages_shifts(ana, ben):
    t = Team(ana, ben)
    s = t.shift(at(MON, "08:00"))
    body = {"starts_at": s["starts_at"], "ends_at": s["ends_at"], "user_id": ben.id}
    ben("POST", t.path + "/shifts", 403, json=body)
    ben("PATCH", f"/shifts/{s['id']}", 403, json={"break_minutes": 5})
    ben("PUT", f"/shifts/{s['id']}/assignee", 403, json={"user_id": ben.id})
    ben("DELETE", f"/shifts/{s['id']}", 403)
    ben("POST", t.path + "/fill", 403, json={"week": str(MON)})
    ben("POST", t.path + "/approvals", 403, json={"week": str(day(7))})
    t.approve(day(7))
    ben("DELETE", f"{t.path}/approvals/{day(7)}", 403)


def test_a_week_starts_on_monday_in_local_time(ana, ben):
    t = Team(ana, ben, tz=BERLIN)
    second = t.shift(at(MON, "12:00", BERLIN))
    first = t.shift(at(MON, "00:00", BERLIN))  # Sunday 22:00 UTC
    third = t.shift(at(MON, "12:00", BERLIN), 1)
    last = t.shift(at(day(6), "23:59", BERLIN))
    t.shift(at(day(-1), "23:59", BERLIN))
    t.shift(at(day(7), "00:00", BERLIN))
    got = ben("GET", t.path + "/shifts", 200, params={"week": str(MON)})
    assert [s["id"] for s in got] == [x["id"] for x in (first, second, third, last)]
    ana("GET", t.path + "/shifts", 422, params={"week": str(day(1))})


# --- working rules

def test_no_overlap_but_touching_is_fine_without_a_rest_rule(ana, ben):
    t = Team(ana, ben)
    t.shift(at(MON, "08:00"), 4, ben)
    t.shift(at(MON, "11:59"), 4, ben, expect=409)
    t.shift(at(MON, "06:00"), 8, ben, expect=409)
    t.shift(at(MON, "09:00"), 1, ben, expect=409)
    t.shift(at(MON, "12:00"), 4, ben)
    t.shift(at(MON, "07:00"), 1, ben)
    t.shift(at(MON, "08:00"), 4, ana)
    assert len(t.shifts()) == 4


def test_rest_before_and_after(ana, ben):
    t = Team(ana, ben, min_rest_hours=11)
    t.shift(at(day(1), "08:00"), 8, ben)  # until 16:00
    t.shift(at(day(2), "02:59"), 4, ben, expect=409)
    s = t.shift(at(day(2), "03:00"), 4, ben)
    t.shift(at(MON, "13:01"), 8, ben, expect=409)
    t.shift(at(MON, "13:00"), 8, ben)
    t.change(s, 409, starts_at=at(day(2), "02:00"))
    t.change(s, starts_at=at(day(2), "04:00"))


def test_rest_is_real_time_when_clocks_change(ana, ben):
    t = Team(ana, ben, tz=BERLIN, min_rest_hours=10)
    sat, sun = date(2025, 3, 29), date(2025, 3, 30)
    t.shift(at(sat, "14:00", BERLIN), 8, ben)  # until 22:00
    t.shift(at(sun, "08:00", BERLIN), 4, ben, expect=409)  # only nine hours later
    t.shift(at(sun, "09:00", BERLIN), 4, ben)


def test_max_week_hours(ana, ben):
    t = Team(ana, ben, max_week_hours=20)
    t.shift(at(day(-1), "20:00"), 8, ben)  # belongs to the week before
    a = t.shift(at(MON, "08:00"), 10, ben, pause=60)
    b = t.shift(at(day(6), "20:00"), 11, ben)  # belongs to this week as a whole
    c = t.shift(at(day(3), "08:00"), 1, expect=201)
    claim(ben, c, 409)
    t.change(b, 409, ends_at=at(day(7), "07:01"))
    t.change(a, 409, break_minutes=59)
    t.change(a, break_minutes=120)
    claim(ben, c)
    t.shift(at(day(7), "08:00"), 12, ben)


def test_max_days_in_a_row(ana, ben):
    t = Team(ana, ben, max_days_in_a_row=3)
    for d in (0, 1, 3):
        t.shift(at(day(d), "08:00"), 2, ben)
    t.shift(at(day(2), "08:00"), 2, ben, expect=409)  # joins them to four
    t.shift(at(day(1), "20:00"), 8, ben)  # reaches into day 2 but belongs to day 1
    s = t.shift(at(day(4), "08:00"), 2, ben)
    t.shift(at(day(5), "08:00"), 2, ben)
    t.shift(at(day(6), "08:00"), 2, ben, expect=409)
    t.change(s, starts_at=at(day(3), "20:00"), ends_at=at(day(3), "22:00"))
    t.shift(at(day(6), "08:00"), 2, ben)
    t.shift(at(day(4), "08:00"), 2, ben, expect=409)


def test_days_in_a_row_are_local_days(ana, ben):
    t = Team(ana, ben, tz="America/New_York", max_days_in_a_row=1)
    t.shift(at(MON, "09:00", "America/New_York"), 2, ben)
    t.shift(at(MON, "22:00", "America/New_York"), 2, ben)  # Tuesday in UTC, but Monday there
    t.shift(at(day(1), "09:00", "America/New_York"), 2, ben, expect=409)
    t.shift(at(day(2), "09:00", "America/New_York"), 2, ben)


def test_rules_hold_when_assigning(ana, ben):
    t = Team(ana, ben, min_rest_hours=8)
    s, u = t.shift(at(MON, "08:00"), who=ben), t.shift(at(MON, "20:00"))
    t.assign(u, ben, 409)
    assert t.assign(u, ana)["user_id"] == ana.id
    claim(ben, u, 409)  # it is not open
    assert t.assign(s, None)["user_id"] is None
    assert t.assign(u, ben)["user_id"] == ben.id
    claim(ben, s, 409)
    assert claim(ana, s)["user_id"] == ana.id


# --- time off

def test_time_off_opens_overlapping_shifts(ana, ben):
    t = Team(ana, ben, tz=BERLIN)
    late = t.shift(at(day(3), "23:00", BERLIN), 8, ben)
    night = t.shift(at(day(1), "22:00", BERLIN), 8, ben)  # reaches into day 2
    before = t.shift(at(day(1), "08:00", BERLIN), 8, ben)
    after = t.shift(at(day(4), "08:00", BERLIN), 8, ben)
    other = t.shift(at(day(2), "08:00", BERLIN), 8, ana)
    off = t.off(ben, day(2), day(3))
    assert off == {**off, "team_id": t.id, "user_id": ben.id, "starts_on": str(day(2)), "ends_on": str(day(3)),
                   "released_shifts": [night["id"], late["id"]]}
    assert t.who(late, night, before, after, other) == [None, None, ben.id, ben.id, ana.id]
    t.off(ben, day(2), day(1), expect=422)


def test_time_off_blocks_shifts_until_it_is_taken_back(ana, ben):
    t = Team(ana, ben, tz=BERLIN)
    off = t.off(ben, day(2), day(2))
    assert off["released_shifts"] == []
    t.off(ben, day(2), day(4))
    t.shift(at(day(1), "16:00", BERLIN), 8, ben)  # until midnight, when it begins
    t.shift(at(day(5), "00:00", BERLIN), 8, ben)
    s = t.shift(at(day(4), "23:00", BERLIN), 1)
    claim(ben, s, 409)
    early = t.shift(at(day(2), "00:00", BERLIN), 1)
    ana("DELETE", f"/time-off/{off['id']}", 403)
    ben("DELETE", f"/time-off/{off['id']}", 204)
    ben("DELETE", f"/time-off/{off['id']}", 404)
    claim(ben, early, 409)  # the other one still covers it


# --- swaps

def test_giving_a_shift_away(ana, ben, cat):
    t = Team(ana, ben, cat)
    s = t.shift(at(MON, "08:00"), who=ben)
    w = offer(ben, s, cat)
    assert w == {**w, "shift_id": s["id"], "from_user_id": ben.id, "to_user_id": cat.id, "for_shift_id": None,
                 "status": "pending"}
    answer(ben, w, expect=403)
    answer(ana, w, expect=403)
    answer(cat, w, "cancel", 403)
    out = answer(cat, w)
    assert out == {**w, "status": "accepted"}
    assert t.who(s) == [cat.id]
    for user, what in ((cat, "accept"), (cat, "decline"), (ben, "cancel")):
        answer(user, w, what, 409)
    assert (t.swaps(ben), t.swaps(cat), t.swaps(ana)) == (["accepted"], ["accepted"], [])


def test_declining_and_cancelling(ana, ben):
    t = Team(ana, ben)
    s = t.shift(at(MON, "08:00"), who=ben)
    assert answer(ana, offer(ben, s, ana), "decline")["status"] == "declined"
    assert answer(ben, offer(ben, s, ana), "cancel")["status"] == "cancelled"
    assert t.who(s) == [ben.id]
    assert t.swaps(ana) == ["declined", "cancelled"]


def test_swap_errors(ana, ben, cat):
    t = Team(ana, ben)
    s, u, free = t.shift(at(MON, "08:00"), who=ben), t.shift(at(day(1), "08:00"), who=ana), t.shift(at(day(2), "08:00"))
    offer(ana, s, ben, expect=403)
    offer(ben, free, ana, expect=403)
    offer(ben, s, ben, expect=422)
    offer(ben, s, cat, expect=422)
    offer(ben, s, ana, free, expect=422)
    offer(ben, s, ana, s, expect=422)
    offer(ben, s, ana, {"id": str(uuid.uuid4())}, expect=422)
    offer(ben, {"id": str(uuid.uuid4())}, ana, expect=404)
    offer(ben, s, ana, u)


def test_exchange_looks_at_the_situation_afterwards(ana, ben):
    t = Team(ana, ben, min_rest_hours=11, max_week_hours=10)
    s, u = t.shift(at(MON, "08:00"), 10, ben), t.shift(at(MON, "09:00"), 8, ana)
    answer(ana, offer(ben, s, ana), expect=409)
    answer(ana, offer(ben, s, ana, u))
    assert t.who(s, u) == [ana.id, ben.id]
    assert t.swaps(ana) == ["cancelled", "accepted"]


def test_exchange_checks_both_people(ana, ben):
    t = Team(ana, ben, min_rest_hours=11)
    s, u = t.shift(at(day(1), "08:00"), who=ben), t.shift(at(day(3), "08:00"), who=ana)
    t.shift(at(day(3), "18:00"), 4, ben)  # ben can't take u
    w = offer(ben, s, ana, u)
    answer(ana, w, expect=409)
    assert t.who(s, u) == [ben.id, ana.id] and t.swaps(ana) == ["pending"]
    w = offer(ana, u, ben, s)
    answer(ben, w, expect=409)
    assert t.who(s, u) == [ben.id, ana.id] and t.swaps(ana) == ["pending", "pending"]


def test_a_swap_ends_the_other_offers(ana, ben, cat):
    t = Team(ana, ben, cat)
    s, u, v = (t.shift(at(day(i), "08:00"), who=p) for i, p in enumerate((ana, ben, cat)))
    offer(ana, s, cat)
    offer(cat, v, ben, u)
    offer(cat, v, ana)
    answer(ben, offer(ana, s, ben, u))
    assert t.swaps(ana) == ["cancelled", "pending", "accepted"]
    assert t.swaps(ben) == ["cancelled", "accepted"]


@pytest.mark.parametrize("how", ["assign", "open", "time", "break", "delete", "time off"])
def test_a_changed_shift_ends_its_offers(ana, ben, cat, how):
    t = Team(ana, ben, cat)
    s, u = t.shift(at(MON, "08:00"), who=ben), t.shift(at(day(1), "08:00"), who=cat)
    offer(ben, s, ana)
    offer(cat, u, ben, s)
    offer(cat, u, ben)
    if how in ("assign", "open"):
        t.assign(s, ana if how == "assign" else None)
    elif how == "time":
        t.change(s, starts_at=at(MON, "09:00"))
    elif how == "break":
        t.change(s, break_minutes=10)
    elif how == "delete":
        ana("DELETE", f"/shifts/{s['id']}", 204)
    else:
        t.off(ben, MON, MON)
    assert t.swaps(ben) == ["cancelled", "cancelled", "pending"]


# --- filling

def test_fill_gives_to_who_has_least(ana, ben, cat):
    t = Team(ana, ben, cat)
    t.shift(at(day(6), "08:00"), 6, ana)
    t.shift(at(day(7), "08:00"), 16, ben)  # another week does not count
    d = t.shift(at(day(3), "08:00"), 1)
    a, b, c = (t.shift(at(day(i), "08:00"), h) for i, h in enumerate((8, 4, 3)))
    out = t.fill()
    # ben and cat have nothing: ben joined first. Then cat has 4, then 7; ana has 6 all the while.
    assert out["assigned"] == [
        {"shift_id": a["id"], "user_id": ben.id}, {"shift_id": b["id"], "user_id": cat.id},
        {"shift_id": c["id"], "user_id": cat.id}, {"shift_id": d["id"], "user_id": ana.id}]
    assert out["unfilled"] == []
    assert t.who(a, b, c, d) == [ben.id, cat.id, cat.id, ana.id]


def test_fill_keeps_to_the_rules(ana, ben):
    t = Team(ana, ben, min_rest_hours=11, max_week_hours=16)
    t.off(ana, day(1), day(1))
    s = [t.shift(at(MON, "08:00")) for _ in range(3)]
    night, u, v = t.shift(at(MON, "20:00")), t.shift(at(day(1), "12:00")), t.shift(at(day(2), "12:00"))
    out = t.fill()
    assert [(x["shift_id"], x["user_id"]) for x in out["assigned"]] == [
        (s[0]["id"], ana.id), (s[1]["id"], ben.id), (u["id"], ben.id), (v["id"], ana.id)]
    assert out["unfilled"] == [s[2]["id"], night["id"]]
    assert t.fill() == {"assigned": [], "unfilled": [s[2]["id"], night["id"]]}


# --- payroll

def test_payroll_overtime(ana, ben, cat):
    t = Team(ana, ben, cat, overtime_after_hours=20)
    t.shift(at(MON, "08:00"), 11, ben, pause=60)  # 8 regular, 2 over
    t.shift(at(day(1), "08:00"), 8, ben)  # 8 regular
    t.shift(at(day(2), "08:00"), 9, ben)  # 4 regular, 5 over
    t.shift(at(day(2), "08:00"), 8.5, cat, pause=30)
    t.shift(at(day(7), "08:00"), 8, cat)
    assert t.pay() == [(ana.id, 0, 0, 0), (ben.id, 1200, 420, 30500), (cat.id, 480, 0, 8000)]
    assert t.pay(by=ben) == [(ben.id, 1200, 420, 30500)]
    assert t.pay(day(7)) == [(ana.id, 0, 0, 0), (ben.id, 0, 0, 0), (cat.id, 480, 0, 8000)]
    ana("GET", t.path + "/payroll", 422, params={"week": str(day(6))})


def test_pay_is_rounded_once(ana, ben, cat):
    t = Team(ana, rate=1001)
    t.join(ben, 1001)
    t.join(cat, 1)
    t.shift(at(MON, "08:00"), 8 + 1 / 60, ana)  # 8008 + 25.025
    t.shift(at(MON, "08:00"), 1.5, ben)  # 1501.5
    t.shift(at(MON, "08:00"), 1.25, cat)
    t.shift(at(day(1), "08:00"), 1.25, cat)  # 2.5 in all
    assert t.pay() == [(ana.id, 480, 1, 8033), (ben.id, 90, 0, 1502), (cat.id, 150, 0, 3)]


def test_payroll_counts_real_time_when_clocks_change(ana):
    t = Team(ana, tz=BERLIN)
    for sat, minutes in ((date(2025, 3, 29), (420, 0)), (date(2025, 10, 25), (480, 60))):
        start, end = at(sat, "22:00", BERLIN), at(sat + timedelta(days=1), "06:00", BERLIN)
        t.shift(start, (end - start).total_seconds() / 3600, ana)
        assert t.pay(sat - timedelta(days=5))[0][1:3] == minutes


# --- approved weeks

def test_approved_payroll_never_changes(ana, ben, cat):
    t = Team(ana, ben)
    s = t.shift(at(MON, "08:00"), who=ben)
    t.approve(day(1), 422)
    out = t.approve()
    assert (out["week"], out["approved"]) == (str(MON), True)
    before = [(ana.id, 0, 0, 0), (ben.id, 480, 0, 8000)]
    assert [(x["user_id"], x["pay_cents"]) for x in out["lines"]] == [(ana.id, 0), (ben.id, 8000)]
    t.approve(expect=409)
    ana("PATCH", f"{t.path}/members/{ben.id}", 200, json={"hourly_cents": 2000})
    t.join(cat)
    assert t.pay() == before and t.pay(by=cat) == [] and t.pay(by=ben) == before[1:]
    t.leave(ben)
    assert t.pay() == before and t.who(s) == [ben.id]
    t.join(ben, 3000)
    t.reopen()
    t.reopen(expect=404)
    assert ana("GET", t.path + "/payroll", 200, params={"week": str(MON)})["approved"] is False
    assert t.pay() == [(ana.id, 0, 0, 0), (cat.id, 0, 0, 0), (ben.id, 480, 0, 24000)]


def test_open_shifts_prevent_approval(ana, ben):
    t = Team(ana, ben)
    s = t.shift(at(day(6), "23:00"))
    t.shift(at(day(7), "08:00"))  # another week
    t.approve(expect=409)
    claim(ben, s)
    t.approve()


def test_nothing_changes_in_an_approved_week(ana, ben):
    t = Team(ana, ben)
    s, u = t.shift(at(MON, "08:00"), who=ben), t.shift(at(day(7), "08:00"), who=ana)
    w, x = offer(ben, s, ana), offer(ana, u, ben, s)
    t.approve()
    t.shift(at(day(2), "08:00"), expect=409)
    t.change(s, 409, break_minutes=5)
    t.change(s, 409, starts_at=at(day(8), "08:00"), ends_at=at(day(8), "12:00"))
    t.change(u, 409, starts_at=at(day(6), "23:59"), ends_at=at(day(7), "08:00"))
    t.assign(s, ana, 409)
    t.assign(s, None, 409)
    ana("DELETE", f"/shifts/{s['id']}", 409)
    t.fill(expect=409)
    offer(ben, s, ana, expect=409)
    offer(ana, u, ben, s, expect=409)
    answer(ana, w, expect=409)
    answer(ben, x, expect=409)
    assert t.swaps(ana) == ["pending", "pending"]
    answer(ana, w, "decline")
    assert t.off(ben, MON, day(9))["released_shifts"] == []
    assert t.who(s) == [ben.id]
    t.reopen()
    t.assign(s, None)
    assert t.swaps(ana) == ["declined", "cancelled"]


def test_approved_shifts_still_count_for_the_rules(ana, ben):
    t = Team(ana, ben, min_rest_hours=11)
    t.shift(at(day(6), "14:00"), who=ben)  # until 22:00
    t.approve()
    s = t.shift(at(day(7), "08:00"))
    claim(ben, s, 409)


def test_reopening_opens_shifts_of_people_who_left(ana, ben):
    t = Team(ana, ben)
    s, u = t.shift(at(MON, "08:00"), who=ben), t.shift(at(MON, "08:00"), who=ana)
    t.approve()
    t.leave(ben)
    assert t.who(s, u) == [ben.id, ana.id]
    t.reopen()
    assert t.who(s, u) == [None, ana.id]


# --- the rest

def together(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return sorted(r.result().status_code for r in [pool.submit(c) for c in calls])


def test_simultaneous_claims(ana, ben, cat):
    t = Team(ana, ben, cat, max_week_hours=16)
    for d in range(2):
        s = t.shift(at(day(d), "08:00"))
        got = together(*[lambda u=u: u("POST", f"/shifts/{s['id']}/claim") for u in (ana, ben, cat) * 2])
        assert got == [200] + [409] * 5
    week = [t.shift(at(day(d), "08:00")) for d in range(7, 13)]
    got = together(*[lambda s=s: ben("POST", f"/shifts/{s['id']}/claim") for s in week])
    assert got == [200] * 2 + [409] * 4  # sixteen hours at most


@pytest.mark.parametrize("method,path", [
    ("GET", f"/teams/{uuid.uuid4()}"), ("GET", f"/teams/{uuid.uuid4()}/payroll"), ("POST", "/teams"),
    ("POST", f"/swaps/{uuid.uuid4()}/accept"), ("DELETE", f"/shifts/{uuid.uuid4()}")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated("""
t = ana("POST", "/teams", 201, json={"name": "T", "timezone": "Europe/Berlin", "hourly_cents": 1000})
p = f"/teams/{t['id']}"
ana("POST", p + "/members", 201, json={"email": "ben@example.com", "hourly_cents": 2000})
def shift(d, who):
    return ana("POST", p + "/shifts", 201, json={"starts_at": d + "T08:00:00Z", "ends_at": d + "T16:00:00Z", "user_id": who})
s, u = shift("2025-06-02", ana.id), shift("2025-06-04", ben.id)
w = ana("POST", f"/shifts/{s['id']}/swaps", 201, json={"to_user_id": ben.id, "for_shift_id": u["id"]})
ben("POST", f"/swaps/{w['id']}/accept", 200)
off = ben("POST", p + "/time-off", 201, json={"starts_on": "2025-06-02", "ends_on": "2025-06-02"})
assert off["released_shifts"] == [s["id"]]
assert len(ana("POST", p + "/fill", 200, json={"week": "2025-06-02"})["assigned"]) == 1
ana("POST", p + "/approvals", 201, json={"week": "2025-06-02"})
assert [x["pay_cents"] for x in ana("GET", p + "/payroll", 200, params={"week": "2025-06-02"})["lines"]] == [16000, 0]
ana("DELETE", p + "/approvals/2025-06-02", 204)
ana("DELETE", f"{p}/members/{ben.id}", 204)
""")
