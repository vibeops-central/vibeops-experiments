import uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

UTC = timezone.utc
# A summer and a winter day, always in the future, to cross daylight saving changes.
YEAR = datetime.now(UTC).year + 1
SUMMER, WINTER = date(YEAR, 7, 15), date(YEAR, 12, 15)


def room(user, name="Blue", tz="UTC", opens="08:00", closes="18:00", capacity=10, expect=201):
    body = {"name": name, "timezone": tz, "opens_at": opens, "closes_at": closes, "capacity": capacity}
    return user("POST", "/rooms", expect, json=body)


def at(day, hhmm, tz="UTC"):
    return datetime.combine(day, time.fromisoformat(hhmm), ZoneInfo(tz))


def book(user, r, start, end, expect=201, title="Standup", attendees=2):
    body = {"title": title, "starts_at": start.isoformat(), "ends_at": end.isoformat(), "attendees": attendees}
    return user("POST", f"/rooms/{r['id']}/bookings", expect, json=body)


def when(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    assert d.utcoffset() == timedelta(0), f"not explicit UTC: {s}"
    return d


def span(b):
    return when(b["starts_at"]), when(b["ends_at"])


def free(user, r, day):
    out = user("GET", f"/rooms/{r['id']}/availability", 200, params={"date": day.isoformat()})
    assert out["date"] == day.isoformat() and out["room_id"] == r["id"]
    return [span(f) for f in out["free"]]


def soon(hours):
    """A quarter-hour time about `hours` from now."""
    d = datetime.now(UTC) + timedelta(hours=hours)
    return d.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)


def test_create_room_returns_fields(ana):
    r = room(ana, name="  Blue ", tz="Europe/Berlin", opens="08:30", closes="17:45", capacity=1)
    assert (r["name"], r["timezone"], r["opens_at"], r["closes_at"], r["capacity"]) == (
        "Blue", "Europe/Berlin", "08:30", "17:45", 1)
    uuid.UUID(str(r["id"])) if isinstance(r["id"], str) else r["id"]


@pytest.mark.parametrize("bad", [
    {"tz": "Mars/Base"}, {"opens": "18:00", "closes": "08:00"}, {"opens": "08:00", "closes": "08:00"},
    {"capacity": 0}, {"name": "  "}, {"name": "x" * 101}, {"opens": "25:00"}, {"opens": "noon"},
])
def test_invalid_room(ana, bad):
    room(ana, expect=422, **bad)


def test_room_names_unique_ignoring_case_and_sorted(ana, ben):
    for n in ("beta", "Alpha", "Gamma"):
        room(ana, name=n)
    room(ben, name=" ALPHA ", expect=409)
    assert [r["name"] for r in ben("GET", "/rooms", 200)] == ["Alpha", "beta", "Gamma"]


def test_booking_fields_and_utc(ana):
    r = room(ana, tz="America/New_York")
    b = book(ana, r, at(SUMMER, "09:00", "America/New_York"), at(SUMMER, "10:00", "America/New_York"), title=" Plan ")
    assert (b["title"], b["room_id"], b["user_id"], b["attendees"]) == ("Plan", r["id"], ana.id, 2)
    assert (b["status"], b["late_cancellation"]) == ("active", False)
    assert span(b) == (at(SUMMER, "13:00"), at(SUMMER, "14:00"))
    assert span(ana("GET", "/bookings", 200)[0]) == span(b)


def test_unknown_room(ana):
    book(ana, {"id": str(uuid.uuid4())}, at(SUMMER, "09:00"), at(SUMMER, "10:00"), 404)


def test_offset_is_required(ana):
    r = room(ana)
    book(ana, r, datetime.combine(SUMMER, time(9)), datetime.combine(SUMMER, time(10)), 422)


@pytest.mark.parametrize("start,end,ok", [
    ("09:00", "09:15", 201), ("09:00", "13:00", 201),
    ("09:00", "13:15", 422), ("09:00", "09:00", 422), ("10:00", "09:00", 422),
])
def test_length_limits(ana, start, end, ok):
    book(ana, room(ana), at(SUMMER, start), at(SUMMER, end), ok)


@pytest.mark.parametrize("start,end", [("09:05", "10:00"), ("09:00", "10:10"), ("09:00:30", "10:00:30"), ("09:00", "10:00:01")])
def test_quarter_hours_only(ana, start, end):
    book(ana, room(ana), at(SUMMER, start), at(SUMMER, end), 422)


def test_start_must_be_in_the_future(ana):
    r = room(ana, opens="00:00", closes="23:45")
    day = datetime.now(UTC).date() - timedelta(days=1)
    book(ana, r, at(day, "09:00"), at(day, "10:00"), 422)


@pytest.mark.parametrize("n,ok", [(0, 422), (-1, 422), (5, 422), (4, 201), (1, 201)])
def test_attendees_within_capacity(ana, n, ok):
    book(ana, room(ana, capacity=4), at(SUMMER, "09:00"), at(SUMMER, "10:00"), ok, attendees=n)


@pytest.mark.parametrize("start,end,ok", [
    ("08:00", "09:00", 201), ("17:00", "18:00", 201), ("07:45", "09:00", 422),
    ("17:00", "18:15", 422), ("06:00", "07:00", 422), ("19:00", "20:00", 422),
])
def test_opening_hours(ana, start, end, ok):
    book(ana, room(ana), at(SUMMER, start), at(SUMMER, end), ok)


@pytest.mark.parametrize("day,utc_open", [(SUMMER, "13:00"), (WINTER, "14:00")])
def test_opening_hours_follow_daylight_saving(ana, day, utc_open):
    r = room(ana, tz="America/New_York", opens="09:00", closes="17:00")
    opens = at(day, utc_open)
    book(ana, r, opens - timedelta(minutes=15), opens + timedelta(hours=1), 422)
    book(ana, r, opens, opens + timedelta(hours=1))
    book(ana, r, opens + timedelta(hours=7), opens + timedelta(hours=8))
    book(ana, r, opens + timedelta(hours=8), opens + timedelta(hours=9), 422)


def test_opening_hours_when_local_day_spans_two_utc_days(ana):
    # 08:00-18:00 in Los Angeles in summer is 15:00-01:00 UTC.
    r = room(ana, tz="America/Los_Angeles")
    b = book(ana, r, at(SUMMER, "16:00", "America/Los_Angeles"), at(SUMMER, "18:00", "America/Los_Angeles"))
    assert span(b)[1] == at(SUMMER + timedelta(days=1), "01:00")


def test_booking_may_not_run_into_the_next_local_day(ana):
    r = room(ana, opens="00:00", closes="23:45")
    book(ana, r, at(SUMMER, "23:00"), at(SUMMER + timedelta(days=1), "01:00"), 422)


@pytest.mark.parametrize("start,end,ok", [
    ("09:00", "10:00", 201), ("12:00", "13:00", 201), ("09:00", "10:15", 409), ("11:45", "13:00", 409),
    ("10:30", "11:00", 409), ("09:30", "12:30", 409), ("10:00", "12:00", 409),
])
def test_overlaps(ana, ben, start, end, ok):
    r = room(ana)
    book(ana, r, at(SUMMER, "10:00"), at(SUMMER, "12:00"))
    book(ben, r, at(SUMMER, start), at(SUMMER, end), ok)


def test_overlap_compares_instants_not_text(ana, ben):
    r = room(ana)
    book(ana, r, at(SUMMER, "10:00"), at(SUMMER, "11:00"))
    other = timezone(timedelta(hours=5, minutes=30))
    book(ben, r, at(SUMMER, "10:30").astimezone(other), at(SUMMER, "11:30").astimezone(other), 409)
    book(ben, r, at(SUMMER, "11:00").astimezone(other), at(SUMMER, "12:00").astimezone(other))


def test_other_rooms_do_not_conflict(ana):
    a, b = room(ana), room(ana, name="Red")
    book(ana, a, at(SUMMER, "10:00"), at(SUMMER, "11:00"))
    book(ana, b, at(SUMMER, "10:00"), at(SUMMER, "11:00"))


def test_three_upcoming_bookings_per_user(ana, ben):
    a, b = room(ana), room(ana, name="Red")
    first = book(ana, a, at(SUMMER, "08:00"), at(SUMMER, "09:00"))
    book(ana, a, at(SUMMER, "09:00"), at(SUMMER, "10:00"))
    book(ana, b, at(SUMMER, "08:00"), at(SUMMER, "09:00"))
    book(ana, b, at(WINTER, "09:00"), at(WINTER, "10:00"), 409)
    book(ben, b, at(SUMMER, "09:00"), at(SUMMER, "10:00"))
    ana("POST", f"/bookings/{first['id']}/cancel", 200)
    book(ana, b, at(WINTER, "09:00"), at(WINTER, "10:00"))


def test_reschedule_start_keeps_length(ana):
    b = book(ana, room(ana), at(SUMMER, "10:00"), at(SUMMER, "11:30"))
    p = ana("PATCH", f"/bookings/{b['id']}", 200, json={"starts_at": at(SUMMER, "13:00").isoformat()})
    assert span(p) == (at(SUMMER, "13:00"), at(SUMMER, "14:30"))
    assert span(ana("GET", "/bookings", 200)[0]) == span(p)


def test_reschedule_end_keeps_start_and_ignores_itself(ana):
    b = book(ana, room(ana), at(SUMMER, "10:00"), at(SUMMER, "11:00"))
    p = ana("PATCH", f"/bookings/{b['id']}", 200, json={"ends_at": at(SUMMER, "11:30").isoformat()})
    assert span(p) == (at(SUMMER, "10:00"), at(SUMMER, "11:30"))


def test_reschedule_follows_the_rules(ana, ben):
    r = room(ana)
    b = book(ana, r, at(SUMMER, "10:00"), at(SUMMER, "11:00"))
    book(ben, r, at(SUMMER, "12:00"), at(SUMMER, "13:00"))
    path = f"/bookings/{b['id']}"
    ana("PATCH", path, 409, json={"starts_at": at(SUMMER, "11:30").isoformat()})
    for bad in ({"starts_at": at(SUMMER, "17:30").isoformat()}, {"ends_at": at(SUMMER, "14:15").isoformat()},
                {"starts_at": at(SUMMER, "10:05").isoformat()}, {"starts_at": f"{SUMMER}T10:00:00"}, {}):
        ana("PATCH", path, 422, json=bad)
    assert span(ana("GET", "/bookings", 200)[0]) == (at(SUMMER, "10:00"), at(SUMMER, "11:00"))
    ana("PATCH", path, 200, json={"starts_at": at(SUMMER, "11:00").isoformat()})


def test_reschedule_works_at_the_limit(ana):
    r = room(ana)
    bs = [book(ana, r, at(SUMMER, f"{h:02}:00"), at(SUMMER, f"{h + 1:02}:00")) for h in (8, 9, 10)]
    ana("PATCH", f"/bookings/{bs[0]['id']}", 200, json={"starts_at": at(SUMMER, "15:00").isoformat()})


def test_cancel_frees_the_slot(ana, ben):
    r = room(ana)
    b = book(ana, r, at(SUMMER, "10:00"), at(SUMMER, "11:00"))
    c = ana("POST", f"/bookings/{b['id']}/cancel", 200)
    assert (c["status"], c["late_cancellation"]) == ("cancelled", False)
    book(ben, r, at(SUMMER, "10:00"), at(SUMMER, "11:00"))


@pytest.mark.parametrize("hours,late", [(3, True), (20, True), (25, False)])
def test_late_cancellation(ana, hours, late):
    start = soon(hours)
    if start.hour == 23:
        start -= timedelta(hours=1) if late else timedelta(hours=-2)
    b = book(ana, room(ana, opens="00:00", closes="23:45"), start, start + timedelta(minutes=30))
    assert ana("POST", f"/bookings/{b['id']}/cancel", 200)["late_cancellation"] is late


def test_cancelled_booking_cannot_change(ana):
    b = book(ana, room(ana), at(SUMMER, "10:00"), at(SUMMER, "11:00"))
    ana("POST", f"/bookings/{b['id']}/cancel", 200)
    ana("POST", f"/bookings/{b['id']}/cancel", 409)
    ana("PATCH", f"/bookings/{b['id']}", 409, json={"starts_at": at(SUMMER, "12:00").isoformat()})


def test_only_the_booker_can_change_it(ana, ben):
    b = book(ana, room(ana), at(SUMMER, "10:00"), at(SUMMER, "11:00"))
    move = {"starts_at": at(SUMMER, "12:00").isoformat()}
    ben("POST", f"/bookings/{b['id']}/cancel", 403)
    ben("PATCH", f"/bookings/{b['id']}", 403, json=move)
    ben("POST", f"/bookings/{uuid.uuid4()}/cancel", 404)
    ben("PATCH", f"/bookings/{uuid.uuid4()}", 404, json=move)


def test_my_bookings(ana, ben):
    r = room(ana)
    late = book(ana, r, at(WINTER, "10:00"), at(WINTER, "11:00"))
    early = book(ana, r, at(SUMMER, "10:00"), at(SUMMER, "11:00"))
    gone = book(ana, r, at(SUMMER, "08:00"), at(SUMMER, "09:00"))
    ana("POST", f"/bookings/{gone['id']}/cancel", 200)
    assert [b["id"] for b in ana("GET", "/bookings", 200)] == [early["id"], late["id"]]
    every = ana("GET", "/bookings", 200, params={"include_cancelled": "true"})
    assert [b["id"] for b in every] == [gone["id"], early["id"], late["id"]]
    assert ben("GET", "/bookings", 200) == []


def test_availability_merges_and_skips_empty_gaps(ana, ben):
    r = room(ana)
    book(ana, r, at(SUMMER, "08:00"), at(SUMMER, "09:00"))
    book(ben, r, at(SUMMER, "12:00"), at(SUMMER, "13:00"))
    book(ana, r, at(SUMMER, "11:00"), at(SUMMER, "12:00"))
    c = book(ben, r, at(SUMMER, "15:00"), at(SUMMER, "16:00"))
    ben("POST", f"/bookings/{c['id']}/cancel", 200)
    assert free(ana, r, SUMMER) == [
        (at(SUMMER, "09:00"), at(SUMMER, "11:00")), (at(SUMMER, "13:00"), at(SUMMER, "18:00"))]


def test_availability_when_full_or_empty(ana):
    r = room(ana, opens="08:00", closes="12:00")
    assert free(ana, r, SUMMER) == [(at(SUMMER, "08:00"), at(SUMMER, "12:00"))]
    book(ana, r, at(SUMMER, "08:00"), at(SUMMER, "12:00"))
    assert free(ana, r, SUMMER) == []


def test_availability_uses_the_rooms_day(ana):
    r = room(ana, tz="America/Los_Angeles")
    # 16:00-18:00 local is 23:00-01:00 UTC, so it ends on the next UTC day.
    book(ana, r, at(SUMMER, "16:00", "America/Los_Angeles"), at(SUMMER, "18:00", "America/Los_Angeles"))
    next_day = SUMMER + timedelta(days=1)
    assert free(ana, r, SUMMER) == [(at(SUMMER, "15:00"), at(SUMMER, "23:00"))]
    assert free(ana, r, next_day) == [(at(next_day, "15:00"), at(next_day + timedelta(days=1), "01:00"))]


def test_availability_errors_and_past_days(ana):
    r = room(ana)
    ana("GET", f"/rooms/{uuid.uuid4()}/availability", 404, params={"date": str(SUMMER)})
    ana("GET", f"/rooms/{r['id']}/availability", 422, params={"date": "soon"})
    past = datetime.now(UTC).date() - timedelta(days=30)
    assert free(ana, r, past) == [(at(past, "08:00"), at(past, "18:00"))]


@pytest.mark.parametrize("method,path", [("GET", "/rooms"), ("POST", "/rooms"), ("GET", "/bookings"),
                                         ("POST", f"/bookings/{uuid.uuid4()}/cancel")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated(f"""
r = ana("POST", "/rooms", 201, json={{"name": "Blue", "timezone": "Europe/Berlin", "opens_at": "08:00", "closes_at": "18:00", "capacity": 4}})
b = ana("POST", "/rooms/" + r["id"] + "/bookings", 201, json={{"title": "x", "starts_at": "{SUMMER}T09:00:00+02:00", "ends_at": "{SUMMER}T10:00:00+02:00", "attendees": 2}})
assert len(ana("GET", "/rooms/" + r["id"] + "/availability", 200, params={{"date": "{SUMMER}"}})["free"]) == 2
ana("PATCH", "/bookings/" + b["id"], 200, json={{"starts_at": "{SUMMER}T11:00:00+02:00"}})
ana("POST", "/bookings/" + b["id"] + "/cancel", 200)
""")
