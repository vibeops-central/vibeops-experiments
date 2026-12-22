"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import asyncio
import re
import uuid
from collections.abc import AsyncIterator, Iterable
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo, available_timezones

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    Field,
    StringConstraints,
    model_validator,
)
from sqlalchemy import JSON, DateTime, ForeignKey, String, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User

UTC = timezone.utc
WEEK = timedelta(days=7)


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(200), unique=True)
    timezone: Mapped[str] = mapped_column(String(64))
    opens_at: Mapped[str] = mapped_column(String(5))
    closes_at: Mapped[str] = mapped_column(String(5))
    open_days: Mapped[list[int]] = mapped_column(JSON)
    capacity: Mapped[int]


class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    series_id: Mapped[uuid.UUID | None]
    title: Mapped[str] = mapped_column(String(200))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attendees: Mapped[int]
    status: Mapped[str] = mapped_column(String(10), default="active")
    cancel_reason: Mapped[str | None] = mapped_column(String(10))
    late_cancellation: Mapped[bool] = mapped_column(default=False)


class Closure(Base):
    __tablename__ = "closures"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(String(200))


class Waiting(Base):
    __tablename__ = "waitlist"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attendees: Mapped[int]
    status: Mapped[str] = mapped_column(String(10), default="waiting")
    booking_id: Mapped[uuid.UUID | None]


TABLES = [m.__table__ for m in (Room, Booking, Closure, Waiting)]


def utc(d: datetime) -> datetime:
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


def check_tz(v: str) -> str:
    if v not in available_timezones():
        raise ValueError("unknown time zone")
    return v


def check_hhmm(v: str) -> str:
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
        raise ValueError("must be HH:MM")
    return v


def check_days(v: list[int]) -> list[int]:
    if not v or len(set(v)) < len(v) or not set(v) <= set(range(7)):
        raise ValueError("bad open days")
    return v


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Text200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
HHMM = Annotated[str, AfterValidator(check_hhmm)]
Scope = Literal["one", "following"]


class RoomIn(BaseModel):
    name: Name
    timezone: Annotated[str, AfterValidator(check_tz)]
    opens_at: HHMM
    closes_at: HHMM
    open_days: Annotated[list[int], AfterValidator(check_days)] = list(range(7))
    capacity: Annotated[int, Field(ge=1)]


class BookingIn(BaseModel):
    title: Text200
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    attendees: int


class SeriesIn(BookingIn):
    occurrences: Annotated[int, Field(ge=2, le=26)]
    on_conflict: Literal["fail", "skip"] = "fail"


class Reschedule(BaseModel):
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    scope: Scope = "one"

    @model_validator(mode="after")
    def check(self) -> "Reschedule":
        if self.starts_at is None and self.ends_at is None:
            raise ValueError("nothing to change")
        return self


class ClosureIn(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    reason: Text200

    @model_validator(mode="after")
    def check(self) -> "ClosureIn":
        if self.ends_at <= self.starts_at or self.ends_at <= datetime.now(UTC):
            raise ValueError("bad period")
        return self


def pick(row: Any, *names: str) -> dict[str, Any]:
    return {n: getattr(row, n) for n in names}


def room_out(r: Room) -> dict[str, Any]:
    return pick(r, "id", "owner_id", "name", "timezone", "opens_at", "closes_at", "open_days",
                "capacity")


def times(row: Any) -> dict[str, Any]:
    return {"starts_at": utc(row.starts_at), "ends_at": utc(row.ends_at)}


def booking_out(b: Booking) -> dict[str, Any]:
    return times(b) | pick(b, "id", "room_id", "user_id", "series_id", "title", "attendees",
                           "status", "cancel_reason", "late_cancellation")


def waiting_out(w: Waiting) -> dict[str, Any]:
    return times(w) | pick(w, "id", "room_id", "user_id", "title", "attendees", "status",
                           "booking_id")


def instant(local: datetime, room: Room) -> datetime:
    """The moment of a naive local time. fold=0 gives exactly the rules for skipped and doubled."""
    return local.replace(tzinfo=ZoneInfo(room.timezone), fold=0).astimezone(UTC)


def local(d: datetime, room: Room) -> datetime:
    return utc(d).astimezone(ZoneInfo(room.timezone)).replace(tzinfo=None, fold=0)


def opening(room: Room, day: date) -> tuple[datetime, datetime] | None:
    if day.weekday() not in room.open_days:
        return None
    ends = day if room.closes_at > room.opens_at else day + timedelta(days=1)
    return (
        instant(datetime.combine(day, time.fromisoformat(room.opens_at)), room),
        instant(datetime.combine(ends, time.fromisoformat(room.closes_at)), room),
    )


def time_problem(room: Room, start: datetime, end: datetime) -> str | None:
    if start <= datetime.now(UTC):
        return "must start in the future"
    if not timedelta(minutes=15) <= end - start <= timedelta(hours=4):
        return "must last 15 minutes to 4 hours"
    if any(d.minute % 15 or d.second or d.microsecond for d in (start, end)):
        return "must be on a quarter hour"
    day = local(start, room).date()
    for d in (day, day - timedelta(days=1)):
        period = opening(room, d)
        if period and period[0] <= start and end <= period[1]:
            return None
    return "outside opening hours"


LOCK = asyncio.Lock()


async def one_at_a_time() -> AsyncIterator[None]:
    """Serialises every request that writes. Enough for one process, which is all the tests use."""
    async with LOCK:
        yield


router = APIRouter(tags=["rooms"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
SERIAL = [Depends(one_at_a_time)]


async def room_or_404(db: AsyncSession, id: uuid.UUID) -> Room:
    room = await db.get(Room, id)
    if room is None:
        raise HTTPException(404, "Room not found")
    return room


async def busy(
    db: AsyncSession, room_id: uuid.UUID, ignore: Iterable[uuid.UUID] = ()
) -> list[tuple[datetime, datetime]]:
    skip = set(ignore)
    q = select(Booking).where(Booking.room_id == room_id, Booking.status == "active")
    out = [(utc(b.starts_at), utc(b.ends_at)) for b in await db.scalars(q) if b.id not in skip]
    closed = await db.scalars(select(Closure).where(Closure.room_id == room_id))
    return sorted(out + [(utc(c.starts_at), utc(c.ends_at)) for c in closed])


def overlaps(taken: list[tuple[datetime, datetime]], start: datetime, end: datetime) -> bool:
    return any(s < end and start < e for s, e in taken)


async def at_limit(db: AsyncSession, user_id: uuid.UUID) -> bool:
    q = select(Booking).where(Booking.user_id == user_id, Booking.status == "active")
    now = datetime.now(UTC)
    return len({b.series_id or b.id for b in await db.scalars(q) if utc(b.ends_at) > now}) >= 3


async def problem(
    db: AsyncSession, room: Room, start: datetime, end: datetime, attendees: int
) -> tuple[int, str] | None:
    """Time, capacity and conflict rules for something new."""
    if not 1 <= attendees <= room.capacity:
        return 422, "Bad number of attendees"
    if text := time_problem(room, start, end):
        return 422, text
    if overlaps(await busy(db, room.id), start, end):
        return 409, "Room is taken"
    return None


def new_booking(room: Room, user_id: uuid.UUID, src: Any, start: datetime, end: datetime,
                series: uuid.UUID | None = None) -> Booking:
    return Booking(
        id=uuid.uuid4(), room_id=room.id, user_id=user_id, series_id=series, title=src.title,
        attendees=src.attendees, starts_at=start, ends_at=end, status="active",
        cancel_reason=None, late_cancellation=False,
    )


async def promote(db: AsyncSession, room: Room) -> None:
    await db.flush()
    q = select(Waiting).where(Waiting.room_id == room.id, Waiting.status == "waiting")
    for w in list(await db.scalars(q.order_by(Waiting.seq))):
        start, end = utc(w.starts_at), utc(w.ends_at)
        if await problem(db, room, start, end, w.attendees) or await at_limit(db, w.user_id):
            continue
        b = new_booking(room, w.user_id, w, start, end)
        db.add(b)
        w.status, w.booking_id = "booked", b.id
        await db.flush()


@router.post("/rooms", status_code=201, dependencies=SERIAL)
async def create_room(body: RoomIn, db: Db, me: Me) -> dict[str, Any]:
    key = body.name.lower()
    if await db.scalar(select(Room).where(Room.name_key == key)):
        raise HTTPException(409, "Name taken")
    room = Room(name_key=key, owner_id=me.id, **body.model_dump())
    db.add(room)
    await db.commit()
    return room_out(room)


@router.get("/rooms")
async def list_rooms(db: Db, me: Me) -> list[dict[str, Any]]:
    return [room_out(r) for r in await db.scalars(select(Room).order_by(Room.name_key))]


@router.get("/rooms/free")
async def find_room(
    starts_at: AwareDatetime, ends_at: AwareDatetime, attendees: int, db: Db, me: Me
) -> list[dict[str, Any]]:
    rooms = list(await db.scalars(select(Room).order_by(Room.capacity, Room.name_key)))
    return [
        room_out(r) for r in rooms
        if not await problem(db, r, utc(starts_at), utc(ends_at), attendees)
    ]


@router.post("/rooms/{room_id}/bookings", status_code=201, dependencies=SERIAL)
async def book(room_id: uuid.UUID, body: BookingIn, db: Db, me: Me) -> dict[str, Any]:
    room = await room_or_404(db, room_id)
    start, end = utc(body.starts_at), utc(body.ends_at)
    if bad := await problem(db, room, start, end, body.attendees):
        raise HTTPException(*bad)
    if await at_limit(db, me.id):
        raise HTTPException(409, "Too many upcoming bookings")
    b = new_booking(room, me.id, body, start, end)
    db.add(b)
    await db.commit()
    return booking_out(b)


@router.post("/rooms/{room_id}/series", status_code=201, dependencies=SERIAL)
async def book_series(room_id: uuid.UUID, body: SeriesIn, db: Db, me: Me) -> dict[str, Any]:
    room = await room_or_404(db, room_id)
    if not 1 <= body.attendees <= room.capacity:
        raise HTTPException(422, "Bad number of attendees")
    first, length = utc(body.starts_at), body.ends_at - body.starts_at
    starts = [first] + [
        instant(local(first, room) + WEEK * i, room) for i in range(1, body.occurrences)
    ]
    for s in starts:
        if text := time_problem(room, s, s + length):
            raise HTTPException(422, text)
    taken = await busy(db, room.id)
    skipped = [s for s in starts if overlaps(taken, s, s + length)]
    if len(skipped) == len(starts) or (skipped and body.on_conflict == "fail"):
        raise HTTPException(409, "Room is taken")
    if await at_limit(db, me.id):
        raise HTTPException(409, "Too many upcoming bookings")
    series = uuid.uuid4()
    made = [new_booking(room, me.id, body, s, s + length, series)
            for s in starts if s not in skipped]
    db.add_all(made)
    await db.commit()
    return {"id": series, "room_id": room.id, "bookings": [booking_out(b) for b in made],
            "skipped": skipped}


async def own_active(db: AsyncSession, me: User, id: uuid.UUID) -> Booking:
    b = await db.get(Booking, id)
    if b is None:
        raise HTTPException(404, "Booking not found")
    if b.user_id != me.id:
        raise HTTPException(403, "Not your booking")
    if b.status == "cancelled":
        raise HTTPException(409, "Booking is cancelled")
    return b


async def in_scope(db: AsyncSession, b: Booking, scope: str) -> list[Booking]:
    """The booking itself first, then, for "following", the later active ones of its series."""
    if scope == "one" or b.series_id is None:
        return [b]
    q = select(Booking).where(Booking.series_id == b.series_id, Booking.status == "active")
    later = [x for x in await db.scalars(q) if utc(x.starts_at) > utc(b.starts_at)]
    return [b, *sorted(later, key=lambda x: utc(x.starts_at))]


@router.patch("/bookings/{id}", dependencies=SERIAL)
async def reschedule(id: uuid.UUID, body: Reschedule, db: Db, me: Me) -> dict[str, Any]:
    b = await own_active(db, me, id)
    room = await room_or_404(db, b.room_id)
    old_start, old_end = utc(b.starts_at), utc(b.ends_at)
    start = utc(body.starts_at) if body.starts_at else old_start
    end = utc(body.ends_at) if body.ends_at else (
        start + (old_end - old_start) if body.starts_at else old_end
    )
    moving = await in_scope(db, b, body.scope)
    shift = local(start, room) - local(old_start, room)
    new = [(start, end)]
    for x in moving[1:]:
        s = instant(local(x.starts_at, room) + shift, room)
        new.append((s, s + (end - start)))
    for s, e in new:
        if text := time_problem(room, s, e):
            raise HTTPException(422, text)
    taken = await busy(db, room.id, [x.id for x in moving])
    for s, e in new:
        if overlaps(taken, s, e):
            raise HTTPException(409, "Room is taken")
        taken.append((s, e))
    for x, (s, e) in zip(moving, new, strict=True):
        x.starts_at, x.ends_at = s, e
    await promote(db, room)
    await db.commit()
    return booking_out(b)


@router.post("/bookings/{id}/cancel", dependencies=SERIAL)
async def cancel(id: uuid.UUID, db: Db, me: Me, scope: Scope = "one") -> dict[str, Any]:
    b = await own_active(db, me, id)
    for x in await in_scope(db, b, scope):
        x.status, x.cancel_reason = "cancelled", "user"
        x.late_cancellation = utc(x.starts_at) - datetime.now(UTC) < timedelta(hours=24)
    await promote(db, await room_or_404(db, b.room_id))
    await db.commit()
    return booking_out(b)


@router.get("/bookings")
async def my_bookings(db: Db, me: Me, include_cancelled: bool = False) -> list[dict[str, Any]]:
    rows = await db.scalars(select(Booking).where(Booking.user_id == me.id))
    keep = [b for b in rows if include_cancelled or b.status == "active"]
    return [booking_out(b) for b in sorted(keep, key=lambda b: utc(b.starts_at))]


@router.post("/rooms/{room_id}/closures", status_code=201, dependencies=SERIAL)
async def close(room_id: uuid.UUID, body: ClosureIn, db: Db, me: Me) -> dict[str, Any]:
    room = await room_or_404(db, room_id)
    if room.owner_id != me.id:
        raise HTTPException(403, "Owner only")
    start, end = utc(body.starts_at), utc(body.ends_at)
    c = Closure(id=uuid.uuid4(), room_id=room.id, starts_at=start, ends_at=end, reason=body.reason)
    db.add(c)
    q = select(Booking).where(Booking.room_id == room.id, Booking.status == "active")
    hit = [b for b in await db.scalars(q)
           if utc(b.starts_at) < end and start < utc(b.ends_at)
           and utc(b.ends_at) > datetime.now(UTC)]
    hit.sort(key=lambda b: utc(b.starts_at))
    for b in hit:
        b.status, b.cancel_reason = "cancelled", "closure"
    await promote(db, room)
    await db.commit()
    return times(c) | pick(c, "id", "room_id", "reason") | {"cancelled_bookings": [b.id for b in hit]}


@router.delete("/closures/{id}", status_code=204, dependencies=SERIAL)
async def reopen(id: uuid.UUID, db: Db, me: Me) -> Response:
    c = await db.get(Closure, id)
    if c is None:
        raise HTTPException(404, "Closure not found")
    room = await room_or_404(db, c.room_id)
    if room.owner_id != me.id:
        raise HTTPException(403, "Owner only")
    await db.delete(c)
    await promote(db, room)
    await db.commit()
    return Response(status_code=204)


@router.post("/rooms/{room_id}/waitlist", status_code=201, dependencies=SERIAL)
async def wait(room_id: uuid.UUID, body: BookingIn, db: Db, me: Me) -> dict[str, Any]:
    room = await room_or_404(db, room_id)
    start, end = utc(body.starts_at), utc(body.ends_at)
    bad = await problem(db, room, start, end, body.attendees)
    if bad is None:
        raise HTTPException(409, "This time is free, book it instead")
    if bad[0] == 422:
        raise HTTPException(*bad)
    q = select(Waiting).where(Waiting.room_id == room.id, Waiting.user_id == me.id,
                              Waiting.status == "waiting")
    if overlaps([(utc(w.starts_at), utc(w.ends_at)) for w in await db.scalars(q)], start, end):
        raise HTTPException(409, "Already waiting")
    w = Waiting(id=uuid.uuid4(), room_id=room.id, user_id=me.id, title=body.title,
                attendees=body.attendees, starts_at=start, ends_at=end, status="waiting")
    db.add(w)
    await db.commit()
    return waiting_out(w)


@router.get("/waitlist")
async def my_waitlist(db: Db, me: Me) -> list[dict[str, Any]]:
    q = select(Waiting).where(Waiting.user_id == me.id).order_by(Waiting.seq)
    return [waiting_out(w) for w in await db.scalars(q)]


@router.delete("/waitlist/{id}", status_code=204, dependencies=SERIAL)
async def leave(id: uuid.UUID, db: Db, me: Me) -> Response:
    w = await db.scalar(select(Waiting).where(Waiting.id == id))
    if w is None:
        raise HTTPException(404, "Entry not found")
    if w.user_id != me.id:
        raise HTTPException(403, "Not your entry")
    if w.status != "waiting":
        raise HTTPException(409, "Not waiting any more")
    w.status = "left"
    await db.commit()
    return Response(status_code=204)


@router.get("/rooms/{room_id}/availability")
async def availability(
    room_id: uuid.UUID, day: Annotated[date, Query(alias="date")], db: Db, me: Me
) -> dict[str, Any]:
    room = await room_or_404(db, room_id)
    free: list[dict[str, datetime]] = []
    if period := opening(room, day):
        cursor, closes = period
        for s, e in await busy(db, room.id):
            if s >= closes:
                break
            if s > cursor:
                free.append({"starts_at": cursor, "ends_at": s})
            cursor = max(cursor, e)
        if cursor < closes:
            free.append({"starts_at": cursor, "ends_at": closes})
    return {"room_id": room.id, "date": day, "free": free}
