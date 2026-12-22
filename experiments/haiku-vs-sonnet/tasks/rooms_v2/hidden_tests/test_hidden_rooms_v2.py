import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from hidden_support import Api

UTC = timezone.utc
YEAR = datetime.now(UTC).year + 1  # always in the future
DAY = date(YEAR, 7, 14)
DAY += timedelta(days=-DAY.weekday())  # a Monday in summer
BERLIN = "Europe/Berlin"


def last_sunday(month):
    d = date(YEAR, month, 31)
    return d - timedelta(days=(d.weekday() + 1) % 7)


SPRING, AUTUMN = last_sunday(3), last_sunday(10)  # clock changes in Berlin


def days(n):
    return timedelta(days=n)


def room(user, name="Blue", tz="UTC", opens="08:00", closes="18:00", capacity=10, expect=201, **kw):
    body = {"name": name, "timezone": tz, "opens_at": opens, "closes_at": closes, "capacity": capacity, **kw}
    return user("POST", "/rooms", expect, json=body)


def at(day, hhmm, tz="UTC"):
    return datetime.combine(day, time.fromisoformat(hhmm), ZoneInfo(tz)).astimezone(UTC)


def fields(start, end, attendees=2, title="Standup", **kw):
    return {"title": title, "starts_at": start.isoformat(), "ends_at": end.isoformat(), "attendees": attendees, **kw}


def book(user, r, start, end, expect=201, **kw):
    return user("POST", f"/rooms/{r['id']}/bookings", expect, json=fields(start, end, **kw))


def series(user, r, start, end, n, expect=201, **kw):
    return user("POST", f"/rooms/{r['id']}/series", expect, json=fields(start, end, occurrences=n, **kw))


def wait(user, r, start, end, expect=201, **kw):
    return user("POST", f"/rooms/{r['id']}/waitlist", expect, json=fields(start, end, **kw))


def close(user, r, start, end, expect=201, reason="Works"):
    body = {"starts_at": start.isoformat(), "ends_at": end.isoformat(), "reason": reason}
    return user("POST", f"/rooms/{r['id']}/closures", expect, json=body)


def cancel(user, b, expect=200, **params):
    return user("POST", f"/bookings/{b['id']}/cancel", expect, params=params)


def move(user, b, expect=200, **kw):
    body = {k: v.isoformat() if isinstance(v, datetime) else v for k, v in kw.items()}
    return user("PATCH", f"/bookings/{b['id']}", expect, json=body)


def when(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    assert d.utcoffset() == timedelta(0), f"not explicit UTC: {s}"
    return d


def span(b):
    return when(b["starts_at"]), when(b["ends_at"])


def starts(bookings):
    return [when(b["starts_at"]) for b in bookings]


def mine(user, **params):
    return user("GET", "/bookings", 200, params=params)


def free(user, r, day):
    out = user("GET", f"/rooms/{r['id']}/availability", 200, params={"date": day.isoformat()})
    return [span(f) for f in out["free"]]


def entries(user):
    return [e["status"] for e in user("GET", "/waitlist", 200)]


def soon(hours):
    d = datetime.now(UTC) + timedelta(hours=hours)
    return d.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)


ALWAYS = {"opens": "00:00", "closes": "00:00"}


# --- rooms and opening periods

def test_room_fields_and_defaults(ana):
    r = room(ana, name=" Blue ", tz=BERLIN, open_days=[0, 4])
    assert (r["name"], r["timezone"], r["opens_at"], r["closes_at"], r["capacity"], r["owner_id"]) == (
        "Blue", BERLIN, "08:00", "18:00", 10, ana.id)
    assert sorted(r["open_days"]) == [0, 4]
    assert sorted(room(ana, name="Any")["open_days"]) == list(range(7))
    room(ana, name="bLUE", expect=409)
    assert [x["name"] for x in ana("GET", "/rooms", 200)] == ["Any", "Blue"]


@pytest.mark.parametrize("bad", [
    {"open_days": []}, {"open_days": [7]}, {"open_days": [-1]}, {"open_days": [1, 1]},
    {"tz": "Mars/Base"}, {"capacity": 0}, {"name": " "}, {"opens": "24:00"},
])
def test_invalid_room(ana, bad):
    room(ana, expect=422, **bad)


@pytest.mark.parametrize("a,b,ok", [
    ((0, "22:00"), (1, "02:00"), 201), ((1, "04:00"), (1, "06:00"), 201), ((0, "21:45"), (0, "23:00"), 422),
    ((1, "05:00"), (1, "06:15"), 422), ((0, "04:00"), (0, "05:00"), 422), ((1, "22:00"), (1, "23:00"), 422),
    ((1, "12:00"), (1, "13:00"), 422),
])
def test_overnight_opening_belongs_to_the_day_it_starts(ana, a, b, ok):
    r = room(ana, opens="22:00", closes="06:00", open_days=[0])  # Monday night only
    book(ana, r, at(DAY + days(a[0]), a[1]), at(DAY + days(b[0]), b[1]), ok)


def test_round_the_clock_room_is_a_new_period_each_day(ana):
    r = room(ana, opens="09:00", closes="09:00", open_days=[0, 1])
    book(ana, r, at(DAY, "23:00"), at(DAY + days(1), "02:00"))
    book(ana, r, at(DAY + days(1), "08:00"), at(DAY + days(1), "09:00"))
    book(ana, r, at(DAY + days(1), "08:30"), at(DAY + days(1), "09:30"), 422)  # crosses two periods
    book(ana, r, at(DAY + days(2), "08:00"), at(DAY + days(2), "09:00"))
    book(ana, r, at(DAY + days(2), "09:00"), at(DAY + days(2), "10:00"), 422)


def test_opening_hours_across_clock_changes(ana):
    r = room(ana, tz=BERLIN, opens="22:00", closes="06:00")
    # The night before the change starts in winter time and ends in summer time.
    assert free(ana, r, SPRING - days(1)) == [(at(SPRING - days(1), "21:00"), at(SPRING, "04:00"))]
    assert free(ana, r, AUTUMN - days(1)) == [(at(AUTUMN - days(1), "20:00"), at(AUTUMN, "05:00"))]


def test_opening_at_a_skipped_or_doubled_local_time(ana):
    r = room(ana, tz=BERLIN, opens="02:30", closes="10:00")
    assert free(ana, r, SPRING) == [(at(SPRING, "01:30"), at(SPRING, "08:00"))]  # 03:30 summer time
    assert free(ana, r, AUTUMN) == [(at(AUTUMN, "00:30"), at(AUTUMN, "09:00"))]  # the first 02:30


# --- single bookings

def test_booking_fields(ana):
    r = room(ana, tz=BERLIN)
    b = book(ana, r, at(DAY, "09:00", BERLIN), at(DAY, "10:00", BERLIN), title=" Plan ")
    assert (b["title"], b["room_id"], b["user_id"], b["attendees"], b["status"]) == ("Plan", r["id"], ana.id, 2, "active")
    assert (b["series_id"], b["cancel_reason"], b["late_cancellation"]) == (None, None, False)
    assert span(b) == (at(DAY, "07:00"), at(DAY, "08:00"))


@pytest.mark.parametrize("a,b,ok", [
    ("09:00", "09:15", 201), ("09:00", "13:00", 201), ("09:00", "13:15", 422), ("10:00", "09:00", 422),
    ("09:05", "10:00", 422), ("09:00:30", "10:00:30", 422), ("17:00", "18:00", 201), ("07:45", "09:00", 422),
])
def test_time_rules(ana, a, b, ok):
    book(ana, room(ana), at(DAY, a), at(DAY, b), ok)


def test_other_booking_errors(ana):
    r = room(ana, capacity=4)
    a, b = at(DAY, "09:00"), at(DAY, "10:00")
    book(ana, r, a, b, 422, attendees=5)
    book(ana, r, a, b, 422, attendees=0)
    book(ana, r, a.replace(tzinfo=None), b.replace(tzinfo=None), 422)
    book(ana, r, a - days(800), b - days(800), 422)
    book(ana, {"id": str(uuid.uuid4())}, a, b, 404)


def test_overlap_and_touching(ana, ben):
    r = room(ana)
    book(ana, r, at(DAY, "10:00"), at(DAY, "12:00"))
    book(ben, r, at(DAY, "09:00"), at(DAY, "10:15"), 409)
    book(ben, r, at(DAY, "10:30"), at(DAY, "11:00"), 409)
    book(ben, r, at(DAY, "09:00"), at(DAY, "10:00"))
    book(ben, r, at(DAY, "12:00"), at(DAY, "13:00"))


# --- series

def test_series_repeats_weekly(ana):
    r = room(ana)
    s = series(ana, r, at(DAY, "09:00"), at(DAY, "10:30"), 3)
    assert s["room_id"] == r["id"] and s["skipped"] == []
    assert [span(b) for b in s["bookings"]] == [
        (at(DAY + days(7 * i), "09:00"), at(DAY + days(7 * i), "10:30")) for i in range(3)]
    assert {b["series_id"] for b in s["bookings"]} == {s["id"]}
    assert [b["id"] for b in mine(ana)] == [b["id"] for b in s["bookings"]]


def test_series_keeps_local_time_across_a_clock_change(ana):
    r = room(ana, tz=BERLIN)
    first = AUTUMN - days(6)  # the Monday before the change
    s = series(ana, r, at(first, "09:00", BERLIN), at(first, "10:00", BERLIN), 2)
    assert starts(s["bookings"]) == [at(first, "07:00"), at(first + days(7), "08:00")]


def test_series_start_in_the_skipped_hour(ana):
    r = room(ana, tz=BERLIN, **ALWAYS)
    first = SPRING - days(7)
    s = series(ana, r, at(first, "02:30", BERLIN), at(first, "03:30", BERLIN), 3)
    assert [span(b) for b in s["bookings"]] == [
        (at(first, "01:30"), at(first, "02:30")), (at(SPRING, "01:30"), at(SPRING, "02:30")),
        (at(SPRING + days(7), "00:30"), at(SPRING + days(7), "01:30"))]


@pytest.mark.parametrize("bad", [{"n": 1}, {"n": 27}, {"on_conflict": "maybe"}, {"attendees": 11}])
def test_invalid_series(ana, bad):
    n = bad.pop("n", 2) if "n" in bad else 2
    series(ana, room(ana), at(DAY, "09:00"), at(DAY, "10:00"), n, 422, **bad)
    assert mine(ana) == []


def test_series_time_rule_checked_for_every_occurrence(ana):
    # 00:30-04:30 local is 4 hours. On the night of the spring change a 4-hour booking from
    # 00:30 ends at 05:30 local, after closing.
    r = room(ana, tz=BERLIN, opens="00:00", closes="05:00")
    first = SPRING - days(7)
    a, b = at(first, "00:30", BERLIN), at(first, "04:30", BERLIN)
    for how in ("fail", "skip"):
        series(ana, r, a, b, 2, 422, on_conflict=how)
    assert mine(ana) == []


def test_series_conflict_fails_as_a_whole(ana, ben):
    r = room(ana)
    book(ben, r, at(DAY + days(7), "09:30"), at(DAY + days(7), "11:00"))
    series(ana, r, at(DAY, "09:00"), at(DAY, "10:00"), 3, 409)
    assert mine(ana) == []


def test_series_can_skip_conflicts(ana, ben):
    r = room(ana)
    book(ben, r, at(DAY + days(7), "09:30"), at(DAY + days(7), "11:00"))
    close(ana, r, at(DAY + days(14), "00:00"), at(DAY + days(14), "09:01"))
    s = series(ben, r, at(DAY, "09:00"), at(DAY, "10:00"), 4, on_conflict="skip")
    assert starts(s["bookings"]) == [at(DAY, "09:00"), at(DAY + days(21), "09:00")]
    assert [when(x) for x in s["skipped"]] == [at(DAY + days(7), "09:00"), at(DAY + days(14), "09:00")]
    close(ana, r, at(DAY, "12:00"), at(DAY + days(30), "12:00"))
    series(ana, r, at(DAY + days(7), "09:00"), at(DAY + days(7), "10:00"), 2, 409, on_conflict="skip")


def test_a_series_counts_once_towards_the_limit(ana):
    r = room(ana)
    s = series(ana, r, at(DAY, "09:00"), at(DAY, "10:00"), 5)
    book(ana, r, at(DAY, "10:00"), at(DAY, "11:00"))
    series(ana, r, at(DAY, "11:00"), at(DAY, "12:00"), 2)
    book(ana, r, at(DAY, "13:00"), at(DAY, "14:00"), 409)
    series(ana, r, at(DAY, "13:00"), at(DAY, "14:00"), 2, 409)
    cancel(ana, s["bookings"][0])
    book(ana, r, at(DAY, "13:00"), at(DAY, "14:00"), 409)  # the series still has upcoming bookings
    cancel(ana, s["bookings"][1], scope="following")
    book(ana, r, at(DAY, "13:00"), at(DAY, "14:00"))


# --- rescheduling

def test_reschedule_one(ana, ben):
    r = room(ana)
    s = series(ana, r, at(DAY, "10:00"), at(DAY, "11:30"), 2)
    b = s["bookings"][0]
    assert span(move(ana, b, starts_at=at(DAY, "10:30"))) == (at(DAY, "10:30"), at(DAY, "12:00"))
    assert span(move(ana, b, ends_at=at(DAY, "13:00"))) == (at(DAY, "10:30"), at(DAY, "13:00"))
    assert span(mine(ana)[1]) == (at(DAY + days(7), "10:00"), at(DAY + days(7), "11:30"))
    book(ben, r, at(DAY, "14:00"), at(DAY, "15:00"))
    move(ana, b, 409, ends_at=at(DAY, "14:15"))
    move(ana, b, 422)
    move(ana, b, 422, scope="following")
    move(ana, b, 422, starts_at=at(DAY, "17:00"))
    move(ben, b, 403, starts_at=at(DAY, "08:00"))
    assert span(mine(ana)[0]) == (at(DAY, "10:30"), at(DAY, "13:00"))


def test_reschedule_following_moves_later_ones_only(ana):
    r = room(ana)
    bs = series(ana, r, at(DAY, "09:00"), at(DAY, "10:00"), 4)["bookings"]
    cancel(ana, bs[2])
    out = move(ana, bs[1], starts_at=at(DAY + days(8), "13:30"), ends_at=at(DAY + days(8), "14:00"), scope="following")
    assert out["id"] == bs[1]["id"]
    assert [span(b) for b in mine(ana)] == [
        (at(DAY, "09:00"), at(DAY, "10:00")), (at(DAY + days(8), "13:30"), at(DAY + days(8), "14:00")),
        (at(DAY + days(22), "13:30"), at(DAY + days(22), "14:00"))]
    gone = [b for b in mine(ana, include_cancelled="true") if b["id"] == bs[2]["id"]]
    assert span(gone[0]) == span(bs[2])


def test_reschedule_following_shifts_each_from_its_own_time(ana):
    r = room(ana)
    bs = series(ana, r, at(DAY, "09:00"), at(DAY, "10:00"), 3)["bookings"]
    move(ana, bs[1], starts_at=at(DAY + days(7), "12:00"))
    move(ana, bs[0], starts_at=at(DAY, "10:00"), scope="following")
    assert starts(mine(ana)) == [at(DAY, "10:00"), at(DAY + days(7), "13:00"), at(DAY + days(14), "10:00")]


def test_reschedule_following_gives_all_the_new_length(ana):
    r = room(ana)
    bs = series(ana, r, at(DAY, "09:00"), at(DAY, "10:00"), 3)["bookings"]
    move(ana, bs[2], ends_at=at(DAY + days(14), "12:00"))
    move(ana, bs[0], ends_at=at(DAY, "09:30"), scope="following")
    assert [e - s for s, e in map(span, mine(ana))] == [timedelta(minutes=30)] * 3


def test_reschedule_following_uses_local_time(ana):
    r = room(ana, tz=BERLIN)
    first = AUTUMN - days(6)
    bs = series(ana, r, at(first, "09:00", BERLIN), at(first, "10:00", BERLIN), 2)["bookings"]
    move(ana, bs[0], starts_at=at(first + days(7), "11:00", BERLIN), scope="following")  # to after the change
    assert starts(mine(ana)) == [at(first + days(7), "10:00"), at(first + days(14), "10:00")]


def test_reschedule_following_is_all_or_nothing(ana, ben):
    r = room(ana)
    bs = series(ana, r, at(DAY, "09:00"), at(DAY, "10:00"), 3)["bookings"]
    book(ben, r, at(DAY + days(14), "15:00"), at(DAY + days(14), "16:00"))
    move(ana, bs[0], 409, starts_at=at(DAY, "14:30"), scope="following")
    assert starts(mine(ana)) == starts(bs)
    move(ana, bs[0], starts_at=at(DAY, "14:30"))


def test_moved_bookings_do_not_block_each_other(ana):
    r = room(ana)
    bs = series(ana, r, at(DAY, "09:00"), at(DAY, "10:00"), 3)["bookings"]
    move(ana, bs[0], starts_at=at(DAY + days(7), "09:30"), scope="following")
    assert starts(mine(ana)) == [at(DAY + days(7 * i), "09:30") for i in (1, 2, 3)]


# --- cancelling

def test_cancel_following(ana, ben):
    r = room(ana)
    bs = series(ana, r, at(DAY, "09:00"), at(DAY, "10:00"), 3)["bookings"]
    cancel(ben, bs[1], 403)
    c = cancel(ana, bs[1], scope="following")
    assert (c["id"], c["status"], c["cancel_reason"], c["late_cancellation"]) == (bs[1]["id"], "cancelled", "user", False)
    assert [b["id"] for b in mine(ana)] == [bs[0]["id"]]
    cancel(ana, bs[2], 409)
    move(ana, bs[2], 409, starts_at=at(DAY, "12:00"))
    single = book(ana, r, at(DAY, "12:00"), at(DAY, "13:00"))
    cancel(ana, single, scope="following")
    assert len(mine(ana)) == 1


def test_late_cancellation_is_decided_for_each_booking(ana):
    r = room(ana, **ALWAYS)
    start = soon(3)
    if start.hour == 23:
        start += timedelta(hours=1)
    bs = series(ana, r, start, start + timedelta(minutes=30), 2)["bookings"]
    cancel(ana, bs[0], scope="following")
    assert [b["late_cancellation"] for b in mine(ana, include_cancelled="true")] == [True, False]


# --- closures

def test_closure_cancels_overlapping_bookings(ana, ben):
    r = room(ana)
    before = book(ben, r, at(DAY, "09:00"), at(DAY, "10:00"))
    late = book(ana, r, at(DAY, "11:30"), at(DAY, "13:00"))
    early = book(ben, r, at(DAY, "10:00"), at(DAY, "11:00"))
    c = close(ana, r, at(DAY, "10:00"), at(DAY, "11:31"), reason=" Paint ")
    assert (c["reason"], c["room_id"], c["cancelled_bookings"]) == ("Paint", r["id"], [early["id"], late["id"]])
    assert span(c) == (at(DAY, "10:00"), at(DAY, "11:31"))
    assert [b["id"] for b in mine(ben)] == [before["id"]]
    gone = mine(ana, include_cancelled="true")[0]
    assert (gone["status"], gone["cancel_reason"], gone["late_cancellation"]) == ("cancelled", "closure", False)


def test_closure_is_never_a_late_cancellation(ana):
    r = room(ana, **ALWAYS)
    start = soon(3)
    if start.hour == 23:
        start += timedelta(hours=1)
    book(ana, r, start, start + timedelta(minutes=30))
    close(ana, r, start, start + timedelta(hours=1))
    assert mine(ana, include_cancelled="true")[0]["late_cancellation"] is False


def test_closure_blocks_booking_and_moving(ana, ben):
    r = room(ana)
    b = book(ben, r, at(DAY, "14:00"), at(DAY, "15:00"))
    c = close(ana, r, at(DAY, "10:00"), at(DAY, "12:00"))
    close(ana, r, at(DAY, "11:00"), at(DAY, "13:00"))
    book(ben, r, at(DAY, "11:45"), at(DAY, "12:15"), 409)
    move(ben, b, 409, starts_at=at(DAY, "12:30"))
    book(ben, r, at(DAY, "13:00"), at(DAY, "14:00"))
    ana("DELETE", f"/closures/{c['id']}", 204)
    book(ben, r, at(DAY, "10:00"), at(DAY, "11:00"))
    ana("DELETE", f"/closures/{c['id']}", 404)


def test_closure_errors(ana, ben):
    r = room(ana)
    close(ben, r, at(DAY, "10:00"), at(DAY, "12:00"), 403)
    close(ana, r, at(DAY, "10:00"), at(DAY, "10:00"), 422)
    close(ana, r, at(DAY, "10:00") - days(900), at(DAY, "10:00") - days(899), 422)
    close(ana, r, at(DAY, "10:00"), at(DAY, "12:00"), 422, reason="  ")
    c = close(ana, r, datetime.now(UTC) - days(2), at(DAY, "12:00"))
    ben("DELETE", f"/closures/{c['id']}", 403)


# --- waiting list

def test_waitlist_entry(ana, ben):
    r = room(ana)
    a, b = at(DAY, "09:00"), at(DAY, "10:00")
    wait(ben, r, a, b, 409)  # the time is free
    book(ana, r, a, b)
    w = wait(ben, r, a, b, title=" Mine ")
    assert (w["title"], w["room_id"], w["user_id"], w["status"], w["booking_id"], w["attendees"]) == (
        "Mine", r["id"], ben.id, "waiting", None, 2)
    assert span(w) == (a, b)
    wait(ben, r, at(DAY, "09:30"), at(DAY, "10:30"), 409)  # already waiting for an overlapping time
    wait(ana, r, at(DAY, "09:30"), at(DAY, "10:30"))
    wait(ben, r, a, b, 422, attendees=11)
    wait(ben, r, at(DAY, "07:00"), b, 422)
    assert entries(ben) == ["waiting"]


def test_cancelling_books_the_first_that_waits(ana, ben, cat):
    r = room(ana)
    a, b = at(DAY, "09:00"), at(DAY, "10:00")
    x = book(ana, r, a, b)
    wait(ben, r, a, b, title="Ben")
    wait(cat, r, a, b)
    cancel(ana, x)
    got = mine(ben)
    assert [(g["title"], span(g), g["series_id"]) for g in got] == [("Ben", (a, b), None)]
    e = ben("GET", "/waitlist", 200)[0]
    assert (e["status"], e["booking_id"]) == ("booked", got[0]["id"])
    assert mine(cat) == [] and entries(cat) == ["waiting"]
    cancel(ben, got[0])
    assert len(mine(cat)) == 1


def test_an_entry_that_does_not_fit_does_not_block_others(ana, ben, cat):
    r = room(ana)
    x = book(ana, r, at(DAY, "09:00"), at(DAY, "10:00"))
    book(ana, r, at(DAY, "10:00"), at(DAY, "11:00"))
    wait(ben, r, at(DAY, "09:00"), at(DAY, "10:30"))
    wait(cat, r, at(DAY, "09:00"), at(DAY, "09:30"))
    wait(ben, r, at(DAY, "10:30"), at(DAY, "11:00"))
    cancel(ana, x)
    assert entries(ben) == ["waiting", "waiting"] and entries(cat) == ["booked"]


def test_several_entries_can_be_booked_at_once(ana, ben, cat):
    r = room(ana)
    x = book(ana, r, at(DAY, "09:00"), at(DAY, "12:00"))
    wait(ben, r, at(DAY, "09:00"), at(DAY, "10:00"))
    wait(cat, r, at(DAY, "09:30"), at(DAY, "10:30"))  # clashes with ben's once that is booked
    wait(cat, r, at(DAY, "10:30"), at(DAY, "11:00"))
    cancel(ana, x)
    assert entries(ben) == ["booked"] and entries(cat) == ["waiting", "booked"]


def test_waiting_users_at_their_limit_are_passed_over(ana, ben, cat):
    r, other = room(ana), room(ana, name="Red")
    a, b = at(DAY, "09:00"), at(DAY, "10:00")
    x = book(ana, r, a, b)
    three = [book(ben, other, at(DAY, f"{h}:00"), at(DAY, f"{h + 1}:00")) for h in (11, 12, 13)]
    wait(ben, r, a, b)
    wait(cat, r, a, b)
    cancel(ana, x)
    assert entries(ben) == ["waiting"] and entries(cat) == ["booked"]
    cancel(ben, three[0])
    cancel(cat, mine(cat)[0])
    assert entries(ben) == ["booked"]


def test_own_cancellation_makes_room_under_the_limit(ana):
    r = room(ana)
    bs = [book(ana, r, at(DAY, f"{h}:00"), at(DAY, f"{h + 1}:00")) for h in (11, 12, 13)]
    wait(ana, r, at(DAY, "11:30"), at(DAY, "12:00"))
    cancel(ana, bs[0])
    assert entries(ana) == ["booked"]


def test_rescheduling_frees_the_old_time(ana, ben):
    r = room(ana)
    x = book(ana, r, at(DAY, "09:00"), at(DAY, "11:00"))
    wait(ben, r, at(DAY, "09:00"), at(DAY, "10:00"))
    move(ana, x, starts_at=at(DAY, "09:30"))
    assert entries(ben) == ["waiting"]
    move(ana, x, starts_at=at(DAY, "10:00"))
    assert entries(ben) == ["booked"]
    y = book(ana, r, at(DAY, "14:00"), at(DAY, "16:00"))
    wait(ben, r, at(DAY, "15:00"), at(DAY, "16:00"))
    move(ana, y, ends_at=at(DAY, "15:00"))
    assert entries(ben) == ["booked", "booked"]


def test_series_changes_free_time_for_waiting_users(ana, ben):
    r = room(ana)
    bs = series(ana, r, at(DAY, "09:00"), at(DAY, "10:00"), 3)["bookings"]
    wait(ben, r, at(DAY + days(7), "09:00"), at(DAY + days(7), "10:00"))
    wait(ben, r, at(DAY + days(14), "09:00"), at(DAY + days(14), "10:00"))
    move(ana, bs[2], starts_at=at(DAY + days(14), "12:00"), scope="following")
    assert entries(ben) == ["waiting", "booked"]
    cancel(ana, bs[0], scope="following")
    assert entries(ben) == ["booked", "booked"]


def test_removing_a_closure_books_waiting_users(ana, ben):
    r = room(ana)
    c = close(ana, r, at(DAY, "08:00"), at(DAY, "12:00"))
    wait(ben, r, at(DAY, "09:00"), at(DAY, "10:00"))
    ana("DELETE", f"/closures/{c['id']}", 204)
    assert entries(ben) == ["booked"]


def test_a_closure_can_free_time_around_it(ana, ben):
    r = room(ana)
    book(ana, r, at(DAY, "09:00"), at(DAY, "12:00"))
    wait(ben, r, at(DAY, "11:00"), at(DAY, "12:00"))
    wait(ben, r, at(DAY, "09:00"), at(DAY, "10:00"))
    close(ana, r, at(DAY, "08:00"), at(DAY, "10:00"))  # cancels ana's booking, so 10-12 is free
    assert entries(ben) == ["booked", "waiting"]


def test_leaving_the_waitlist(ana, ben):
    r = room(ana)
    x = book(ana, r, at(DAY, "09:00"), at(DAY, "10:00"))
    w = wait(ben, r, at(DAY, "09:00"), at(DAY, "10:00"))
    ana("DELETE", f"/waitlist/{w['id']}", 403)
    ben("DELETE", f"/waitlist/{uuid.uuid4()}", 404)
    ben("DELETE", f"/waitlist/{w['id']}", 204)
    ben("DELETE", f"/waitlist/{w['id']}", 409)
    wait(ben, r, at(DAY, "09:15"), at(DAY, "10:00"))  # no longer waiting, so this is allowed
    assert entries(ben) == ["left", "waiting"]
    cancel(ana, x)
    assert [span(b)[0] for b in mine(ben)] == [at(DAY, "09:15")]


# --- looking things up

def test_availability(ana, ben):
    r = room(ana, open_days=[0])
    book(ana, r, at(DAY, "08:00"), at(DAY, "09:00"))
    book(ben, r, at(DAY, "11:00"), at(DAY, "12:00"))
    close(ana, r, at(DAY, "11:30"), at(DAY, "13:07"))
    close(ana, r, at(DAY, "12:00"), at(DAY, "12:30"))
    close(ana, r, at(DAY, "17:00"), at(DAY + days(1), "17:00"))
    assert free(ana, r, DAY) == [(at(DAY, "09:00"), at(DAY, "11:30")), (at(DAY, "13:07"), at(DAY, "17:00"))]
    assert free(ana, r, DAY + days(1)) == []
    assert free(ana, r, DAY - days(700)) == [(at(DAY - days(700), "08:00"), at(DAY - days(700), "18:00"))]


def test_availability_overnight_lists_the_whole_period(ana):
    r = room(ana, opens="22:00", closes="06:00")
    book(ana, r, at(DAY + days(1), "01:00"), at(DAY + days(1), "02:00"))
    assert free(ana, r, DAY) == [
        (at(DAY, "22:00"), at(DAY + days(1), "01:00")), (at(DAY + days(1), "02:00"), at(DAY + days(1), "06:00"))]


def test_find_a_free_room(ana, ben):
    room(ana, name="big", capacity=20)
    room(ana, name="Zed", capacity=5)
    room(ana, name="alpha", capacity=5)
    room(ana, name="tiny", capacity=1)
    room(ana, name="tuesday", capacity=5, open_days=[1])
    taken, shut = room(ana, name="taken", capacity=5), room(ana, name="shut", capacity=5)
    room(ana, name="berlin", capacity=5, tz=BERLIN, closes="11:00")
    book(ben, taken, at(DAY, "09:00"), at(DAY, "09:30"))
    close(ana, shut, at(DAY, "09:59"), at(DAY, "10:30"))

    def names(a, b, n=2, expect=200):
        out = ben("GET", "/rooms/free", expect, params={"starts_at": a, "ends_at": b, "attendees": n})
        return [r["name"] for r in out] if expect == 200 else None

    a, b = at(DAY, "09:00").isoformat(), at(DAY, "10:00").isoformat()
    assert names(a, b) == ["alpha", "Zed", "big"]
    assert names(a, b, 6) == ["big"]
    assert names(at(DAY, "09:05").isoformat(), b) == []
    names(a[:19], b[:19], expect=422)


# --- requests at the same moment

def together(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return [f.result().status_code for f in [pool.submit(c) for c in calls]]


def test_simultaneous_bookings_of_one_time(client):
    users = [Api(client, f"u{i}@example.com") for i in range(6)]
    r = room(users[0])
    for h in range(8, 11):
        data = fields(at(DAY, f"{h:02}:00"), at(DAY, f"{h + 1:02}:00"))
        got = together(*[lambda u=u: u("POST", f"/rooms/{r['id']}/bookings", json=data) for u in users])
        assert sorted(got) == [201] + [409] * 5, got


def test_simultaneous_bookings_respect_the_limit(ana):
    rooms = [room(ana, name=f"r{i}") for i in range(6)]
    data = fields(at(DAY, "09:00"), at(DAY, "10:00"))
    got = together(*[lambda r=r: ana("POST", f"/rooms/{r['id']}/bookings", json=data) for r in rooms])
    assert sorted(got) == [201] * 3 + [409] * 3, got
    assert len(mine(ana)) == 3


# --- the rest

@pytest.mark.parametrize("method,path", [
    ("GET", "/rooms"), ("GET", "/rooms/free"), ("GET", "/waitlist"), ("POST", f"/rooms/{uuid.uuid4()}/series"),
    ("DELETE", f"/closures/{uuid.uuid4()}")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated(f"""
r = ana("POST", "/rooms", 201, json={{"name": "Blue", "timezone": "UTC", "opens_at": "08:00", "closes_at": "18:00", "capacity": 4}})
p = "/rooms/" + r["id"]
body = {{"title": "x", "starts_at": "{DAY}T09:00:00Z", "ends_at": "{DAY}T10:00:00Z", "attendees": 2}}
s = ana("POST", p + "/series", 201, json={{**body, "occurrences": 2}})
ben("POST", p + "/waitlist", 201, json=body)
ana("POST", "/bookings/" + s["bookings"][0]["id"] + "/cancel", 200)
assert len(ben("GET", "/bookings", 200)) == 1
c = ana("POST", p + "/closures", 201, json={{"starts_at": "{DAY}T09:00:00Z", "ends_at": "{DAY}T12:00:00Z", "reason": "x"}})
assert len(c["cancelled_bookings"]) == 1
ana("DELETE", "/closures/" + c["id"], 204)
""")
