"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import re
import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Any
from zoneinfo import ZoneInfo, available_timezones

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AfterValidator, AwareDatetime, BaseModel, StringConstraints, model_validator
from sqlalchemy import DateTime, ForeignKey, String, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User

UTC = timezone.utc


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(200), unique=True)
    timezone: Mapped[str] = mapped_column(String(64))
    opens_at: Mapped[str] = mapped_column(String(5))
    closes_at: Mapped[str] = mapped_column(String(5))
    capacity: Mapped[int]


class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attendees: Mapped[int]
    status: Mapped[str] = mapped_column(String(10), default="active")
    late_cancellation: Mapped[bool] = mapped_column(default=False)


TABLES = [Room.__table__, Booking.__table__]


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


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
HHMM = Annotated[str, AfterValidator(check_hhmm)]


class RoomIn(BaseModel):
    name: Name
    timezone: Annotated[str, AfterValidator(check_tz)]
    opens_at: HHMM
    closes_at: HHMM
    capacity: int

    @model_validator(mode="after")
    def check(self) -> "RoomIn":
        if self.closes_at <= self.opens_at or self.capacity < 1:
            raise ValueError("bad opening hours or capacity")
        return self


class BookingIn(BaseModel):
    title: Title
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    attendees: int


class Reschedule(BaseModel):
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check(self) -> "Reschedule":
        if self.starts_at is None and self.ends_at is None:
            raise ValueError("nothing to change")
        return self


def room_out(r: Room) -> dict[str, Any]:
    names = ("id", "name", "timezone", "opens_at", "closes_at", "capacity")
    return {n: getattr(r, n) for n in names}


def booking_out(b: Booking) -> dict[str, Any]:
    names = ("id", "room_id", "user_id", "title", "attendees", "status", "late_cancellation")
    out = {n: getattr(b, n) for n in names}
    return out | {"starts_at": utc(b.starts_at), "ends_at": utc(b.ends_at)}


def opening(room: Room, day: date) -> tuple[datetime, datetime]:
    tz = ZoneInfo(room.timezone)
    opens, closes = (
        datetime.combine(day, time.fromisoformat(t), tz).astimezone(UTC)
        for t in (room.opens_at, room.closes_at)
    )
    return opens, closes


def check_times(room: Room, start: datetime, end: datetime) -> None:
    problem = None
    if start <= datetime.now(UTC):
        problem = "must start in the future"
    elif not timedelta(minutes=15) <= end - start <= timedelta(hours=4):
        problem = "must last 15 minutes to 4 hours"
    elif any(d.minute % 15 or d.second or d.microsecond for d in (start, end)):
        problem = "must be on a quarter hour"
    else:
        opens, closes = opening(room, start.astimezone(ZoneInfo(room.timezone)).date())
        if start < opens or end > closes:
            problem = "outside opening hours"
    if problem:
        raise HTTPException(422, problem)


router = APIRouter(tags=["rooms"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]


async def room_or_404(db: AsyncSession, id: uuid.UUID) -> Room:
    room = await db.get(Room, id)
    if room is None:
        raise HTTPException(404, "Room not found")
    return room


async def active(db: AsyncSession, room_id: uuid.UUID) -> list[Booking]:
    q = select(Booking).where(Booking.room_id == room_id, Booking.status == "active")
    return sorted(await db.scalars(q), key=lambda b: utc(b.starts_at))


async def check_free(
    db: AsyncSession, room: Room, start: datetime, end: datetime, own: uuid.UUID | None
) -> None:
    for b in await active(db, room.id):
        if b.id != own and utc(b.starts_at) < end and start < utc(b.ends_at):
            raise HTTPException(409, "Room is taken")


@router.post("/rooms", status_code=201)
async def create_room(body: RoomIn, db: Db, me: Me) -> dict[str, Any]:
    key = body.name.lower()
    if await db.scalar(select(Room).where(Room.name_key == key)):
        raise HTTPException(409, "Name taken")
    room = Room(name_key=key, **body.model_dump())
    db.add(room)
    await db.commit()
    return room_out(room)


@router.get("/rooms")
async def list_rooms(db: Db, me: Me) -> list[dict[str, Any]]:
    return [room_out(r) for r in await db.scalars(select(Room).order_by(Room.name_key))]


@router.post("/rooms/{room_id}/bookings", status_code=201)
async def book(room_id: uuid.UUID, body: BookingIn, db: Db, me: Me) -> dict[str, Any]:
    room = await room_or_404(db, room_id)
    start, end = utc(body.starts_at), utc(body.ends_at)
    if not 1 <= body.attendees <= room.capacity:
        raise HTTPException(422, "Bad number of attendees")
    check_times(room, start, end)
    await check_free(db, room, start, end, None)
    mine = await db.scalars(
        select(Booking).where(Booking.user_id == me.id, Booking.status == "active")
    )
    if sum(utc(b.ends_at) > datetime.now(UTC) for b in mine) >= 3:
        raise HTTPException(409, "Too many upcoming bookings")
    b = Booking(
        room_id=room.id, user_id=me.id, title=body.title, attendees=body.attendees,
        starts_at=start, ends_at=end, status="active", late_cancellation=False,
    )
    db.add(b)
    await db.commit()
    return booking_out(b)


async def own_active(db: AsyncSession, me: User, id: uuid.UUID) -> Booking:
    b = await db.get(Booking, id)
    if b is None:
        raise HTTPException(404, "Booking not found")
    if b.user_id != me.id:
        raise HTTPException(403, "Not your booking")
    if b.status == "cancelled":
        raise HTTPException(409, "Booking is cancelled")
    return b


@router.patch("/bookings/{id}")
async def reschedule(id: uuid.UUID, body: Reschedule, db: Db, me: Me) -> dict[str, Any]:
    b = await own_active(db, me, id)
    length = b.ends_at - b.starts_at
    start = utc(body.starts_at or b.starts_at)
    end = utc(body.ends_at) if body.ends_at else (
        start + length if body.starts_at else utc(b.ends_at)
    )
    room = await room_or_404(db, b.room_id)
    check_times(room, start, end)
    await check_free(db, room, start, end, b.id)
    b.starts_at, b.ends_at = start, end
    await db.commit()
    return booking_out(b)


@router.post("/bookings/{id}/cancel")
async def cancel(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    b = await own_active(db, me, id)
    b.status = "cancelled"
    b.late_cancellation = utc(b.starts_at) - datetime.now(UTC) < timedelta(hours=24)
    await db.commit()
    return booking_out(b)


@router.get("/bookings")
async def my_bookings(db: Db, me: Me, include_cancelled: bool = False) -> list[dict[str, Any]]:
    rows = await db.scalars(select(Booking).where(Booking.user_id == me.id))
    keep = [b for b in rows if include_cancelled or b.status == "active"]
    return [booking_out(b) for b in sorted(keep, key=lambda b: utc(b.starts_at))]


@router.get("/rooms/{room_id}/availability")
async def availability(
    room_id: uuid.UUID, day: Annotated[date, Query(alias="date")], db: Db, me: Me
) -> dict[str, Any]:
    room = await room_or_404(db, room_id)
    cursor, closes = opening(room, day)
    free = []
    for b in await active(db, room.id):
        start, end = utc(b.starts_at), utc(b.ends_at)
        if end <= cursor or start >= closes:
            continue
        if start > cursor:
            free.append({"starts_at": cursor, "ends_at": start})
        cursor = end
    if cursor < closes:
        free.append({"starts_at": cursor, "ends_at": closes})
    return {"room_id": room.id, "date": day, "free": free}
