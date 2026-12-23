"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import asyncio
import uuid
from collections.abc import AsyncIterator, Collection
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Any
from zoneinfo import ZoneInfo, available_timezones

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, StringConstraints
from sqlalchemy import JSON, DateTime, ForeignKey, String, UniqueConstraint, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User

UTC = timezone.utc
DAY = timedelta(days=1)


class Team(Base):
    __tablename__ = "teams"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    manager_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(100))
    timezone: Mapped[str] = mapped_column(String(64))
    min_rest_hours: Mapped[int]
    max_week_hours: Mapped[int]
    max_days_in_a_row: Mapped[int]
    overtime_after_hours: Mapped[int]


class TeamMember(Base):
    __tablename__ = "team_members"
    __table_args__ = (UniqueConstraint("team_id", "user_id"),)
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    hourly_cents: Mapped[int]


class Shift(Base):
    __tablename__ = "shifts"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    break_minutes: Mapped[int]


class TimeOff(Base):
    __tablename__ = "time_off"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    starts_on: Mapped[date]
    ends_on: Mapped[date]


class Swap(Base):
    """The shift ids are no foreign keys: a swap outlives a deleted shift."""

    __tablename__ = "swaps"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), index=True)
    shift_id: Mapped[uuid.UUID]
    for_shift_id: Mapped[uuid.UUID | None]
    from_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    to_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(10), default="pending")


class Approval(Base):
    __tablename__ = "week_approvals"
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), primary_key=True)
    week: Mapped[date] = mapped_column(primary_key=True)
    lines: Mapped[list[dict[str, Any]]] = mapped_column(JSON)


TABLES = [m.__table__ for m in (Team, TeamMember, Shift, TimeOff, Swap, Approval)]


def utc(d: datetime) -> datetime:
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


def check_tz(v: str) -> str:
    if v not in available_timezones():
        raise ValueError("unknown time zone")
    return v


def check_monday(v: date) -> date:
    if v.weekday():
        raise ValueError("a week is given by its Monday")
    return v


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Week = Annotated[date, AfterValidator(check_monday)]
Cents = Annotated[int, Field(ge=0)]
Minutes = Annotated[int, Field(ge=0)]


class TeamIn(BaseModel):
    name: Name
    timezone: Annotated[str, AfterValidator(check_tz)]
    min_rest_hours: Annotated[int, Field(ge=0, le=24)] = 11
    max_week_hours: Annotated[int, Field(ge=1, le=168)] = 48
    max_days_in_a_row: Annotated[int, Field(ge=1, le=14)] = 6
    overtime_after_hours: Annotated[int, Field(ge=0, le=168)] = 40
    hourly_cents: Cents = 0


class MemberIn(BaseModel):
    email: str
    hourly_cents: Cents


class MemberPatch(BaseModel):
    hourly_cents: Cents


class ShiftIn(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    break_minutes: Minutes = 0
    user_id: uuid.UUID | None = None


class ShiftPatch(BaseModel):
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    break_minutes: Minutes | None = None


class Assignee(BaseModel):
    user_id: uuid.UUID | None


class TimeOffIn(BaseModel):
    starts_on: date
    ends_on: date


class SwapIn(BaseModel):
    to_user_id: uuid.UUID
    for_shift_id: uuid.UUID | None = None


class WeekIn(BaseModel):
    week: Week


def pick(row: Any, *names: str) -> dict[str, Any]:
    return {n: getattr(row, n) for n in names}


def worked(s: Shift) -> int:
    return int((utc(s.ends_at) - utc(s.starts_at)).total_seconds()) // 60 - s.break_minutes


def shift_out(s: Shift) -> dict[str, Any]:
    return pick(s, "id", "team_id", "break_minutes", "user_id") | {
        "starts_at": utc(s.starts_at), "ends_at": utc(s.ends_at), "worked_minutes": worked(s)}


def swap_out(s: Swap) -> dict[str, Any]:
    return pick(s, "id", "shift_id", "from_user_id", "to_user_id", "for_shift_id", "status")


def day_of(team: Team, s: Shift) -> date:
    return utc(s.starts_at).astimezone(ZoneInfo(team.timezone)).date()


def monday(d: date) -> date:
    return d - DAY * d.weekday()


def week_of(team: Team, s: Shift) -> date:
    return monday(day_of(team, s))


def in_order(shifts: list[Shift]) -> list[Shift]:
    return sorted(shifts, key=lambda s: (utc(s.starts_at), s.seq))


def overlaps_days(team: Team, s: Shift, first: date, last: date) -> bool:
    zone = ZoneInfo(team.timezone)
    begin = datetime.combine(first, time(), zone).astimezone(UTC)
    end = datetime.combine(last + DAY, time(), zone).astimezone(UTC)
    return utc(s.starts_at) < end and begin < utc(s.ends_at)


def check_length(start: datetime, end: datetime, break_minutes: int) -> None:
    length = end - start
    if not timedelta(hours=1) <= length <= timedelta(hours=16):
        raise HTTPException(422, "A shift lasts 1 to 16 hours")
    if any(d.second or d.microsecond for d in (start, end)):
        raise HTTPException(422, "Whole minutes only")
    if timedelta(minutes=break_minutes) >= length:
        raise HTTPException(422, "The break is too long")


LOCK = asyncio.Lock()


async def one_at_a_time() -> AsyncIterator[None]:
    """Serialises every request that writes. Enough for one process, which is all the tests use."""
    async with LOCK:
        yield


router = APIRouter(tags=["rosters"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
SERIAL = [Depends(one_at_a_time)]


async def get_member(db: AsyncSession, team_id: uuid.UUID, user_id: uuid.UUID) -> TeamMember | None:
    q = select(TeamMember).where(TeamMember.team_id == team_id, TeamMember.user_id == user_id)
    member: TeamMember | None = await db.scalar(q)
    return member


async def members(db: AsyncSession, team: Team) -> list[TeamMember]:
    q = select(TeamMember).where(TeamMember.team_id == team.id).order_by(TeamMember.seq)
    return list(await db.scalars(q))


async def open_team(db: AsyncSession, me: User, id: uuid.UUID, manager: bool = False) -> Team:
    team = await db.get(Team, id)
    if team is None or await get_member(db, id, me.id) is None:
        raise HTTPException(404, "Not found")
    if manager and team.manager_id != me.id:
        raise HTTPException(403, "Manager only")
    return team


async def open_shift(
    db: AsyncSession, me: User, id: uuid.UUID, manager: bool = False
) -> tuple[Team, Shift]:
    shift = await db.scalar(select(Shift).where(Shift.id == id))
    if shift is None:
        raise HTTPException(404, "Shift not found")
    return await open_team(db, me, shift.team_id, manager), shift


async def team_out(db: AsyncSession, team: Team) -> dict[str, Any]:
    q = select(User.id, User.email).join(TeamMember, TeamMember.user_id == User.id).where(
        TeamMember.team_id == team.id).order_by(TeamMember.seq)
    return pick(team, "id", "manager_id", "name", "timezone", "min_rest_hours", "max_week_hours",
                "max_days_in_a_row", "overtime_after_hours",
                ) | {"members": [{"user_id": i, "email": e} for i, e in (await db.execute(q)).all()]}


async def is_approved(db: AsyncSession, team: Team, week: date) -> bool:
    return await db.get(Approval, (team.id, week)) is not None


async def must_be_open(db: AsyncSession, team: Team, *shifts: Shift) -> None:
    for s in shifts:
        if await is_approved(db, team, week_of(team, s)):
            raise HTTPException(409, "The week is approved")


async def shifts_of(db: AsyncSession, team: Team, user_id: uuid.UUID) -> list[Shift]:
    q = select(Shift).where(Shift.team_id == team.id, Shift.user_id == user_id)
    return list(await db.scalars(q))


async def problem(
    db: AsyncSession, team: Team, user_id: uuid.UUID, new: Shift, without: Collection[uuid.UUID] = ()
) -> str | None:
    """Which working rule the person would break with this shift, not counting `without`."""
    others = [s for s in await shifts_of(db, team, user_id) if s.id != new.id and s.id not in without]
    rest = timedelta(hours=team.min_rest_hours)
    start, end = utc(new.starts_at), utc(new.ends_at)
    for s in others:
        if start < utc(s.ends_at) + rest and utc(s.starts_at) < end + rest:
            return "Not enough rest"
    week = week_of(team, new)
    total = worked(new) + sum(worked(s) for s in others if week_of(team, s) == week)
    if total > team.max_week_hours * 60:
        return "Too many hours in the week"
    days = {day_of(team, s) for s in others} | {day_of(team, new)}
    first = last = day_of(team, new)
    while first - DAY in days:
        first -= DAY
    while last + DAY in days:
        last += DAY
    if (last - first).days + 1 > team.max_days_in_a_row:
        return "Too many days in a row"
    q = select(TimeOff).where(TimeOff.team_id == team.id, TimeOff.user_id == user_id)
    if any(overlaps_days(team, new, t.starts_on, t.ends_on) for t in await db.scalars(q)):
        return "Time off"
    return None


async def check_rules(
    db: AsyncSession, team: Team, user_id: uuid.UUID, new: Shift, without: Collection[uuid.UUID] = ()
) -> None:
    if text := await problem(db, team, user_id, new, without):
        raise HTTPException(409, text)


async def drop_swaps(db: AsyncSession, *shifts: Shift) -> None:
    """Cancel what is still pending for shifts that have changed."""
    ids = [s.id for s in shifts]
    q = select(Swap).where(Swap.status == "pending",
                           or_(Swap.shift_id.in_(ids), Swap.for_shift_id.in_(ids)))
    for swap in await db.scalars(q):
        swap.status = "cancelled"


async def release(db: AsyncSession, shifts: list[Shift]) -> None:
    for s in shifts:
        s.user_id = None
    await drop_swaps(db, *shifts)


@router.post("/teams", status_code=201, dependencies=SERIAL)
async def create_team(body: TeamIn, db: Db, me: Me) -> dict[str, Any]:
    team = Team(id=uuid.uuid4(), manager_id=me.id, **body.model_dump(exclude={"hourly_cents"}))
    db.add(team)
    await db.flush()
    db.add(TeamMember(team_id=team.id, user_id=me.id, hourly_cents=body.hourly_cents))
    await db.commit()
    return await team_out(db, team)


@router.get("/teams/{id}")
async def get_team(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    return await team_out(db, await open_team(db, me, id))


@router.post("/teams/{id}/members", status_code=201, dependencies=SERIAL)
async def add_member(id: uuid.UUID, body: MemberIn, db: Db, me: Me) -> dict[str, Any]:
    await open_team(db, me, id, manager=True)
    user = await db.scalar(select(User).where(func.lower(User.email) == body.email.strip().lower()))
    if user is None:
        raise HTTPException(404, "User not found")
    if await get_member(db, id, user.id):
        raise HTTPException(409, "Already a member")
    db.add(TeamMember(team_id=id, user_id=user.id, hourly_cents=body.hourly_cents))
    await db.commit()
    return {"user_id": user.id, "email": user.email, "hourly_cents": body.hourly_cents}


@router.patch("/teams/{id}/members/{user_id}", dependencies=SERIAL)
async def update_member(id: uuid.UUID, user_id: uuid.UUID, body: MemberPatch, db: Db, me: Me
                        ) -> dict[str, Any]:
    await open_team(db, me, id, manager=True)
    member, user = await get_member(db, id, user_id), await db.get(User, user_id)
    if member is None or user is None:
        raise HTTPException(404, "Not a member")
    member.hourly_cents = body.hourly_cents
    await db.commit()
    return {"user_id": user.id, "email": user.email, "hourly_cents": body.hourly_cents}


@router.delete("/teams/{id}/members/{user_id}", status_code=204, dependencies=SERIAL)
async def remove_member(id: uuid.UUID, user_id: uuid.UUID, db: Db, me: Me) -> Response:
    team = await open_team(db, me, id, manager=True)
    member = await get_member(db, id, user_id)
    if member is None:
        raise HTTPException(404, "Not a member")
    if user_id == team.manager_id:
        raise HTTPException(409, "The manager can't be removed")
    await release(db, [s for s in await shifts_of(db, team, user_id)
                       if not await is_approved(db, team, week_of(team, s))])
    q = select(Swap).where(Swap.team_id == id, Swap.status == "pending",
                           or_(Swap.from_user_id == user_id, Swap.to_user_id == user_id))
    for swap in await db.scalars(q):
        swap.status = "cancelled"
    await db.execute(delete(TimeOff).where(TimeOff.team_id == id, TimeOff.user_id == user_id))
    await db.delete(member)
    await db.commit()
    return Response(status_code=204)


async def check_person(db: AsyncSession, team: Team, user_id: uuid.UUID | None) -> None:
    if user_id and await get_member(db, team.id, user_id) is None:
        raise HTTPException(422, "Not a member")


@router.post("/teams/{id}/shifts", status_code=201, dependencies=SERIAL)
async def create_shift(id: uuid.UUID, body: ShiftIn, db: Db, me: Me) -> dict[str, Any]:
    team = await open_team(db, me, id, manager=True)
    start, end = utc(body.starts_at), utc(body.ends_at)
    check_length(start, end, body.break_minutes)
    await check_person(db, team, body.user_id)
    shift = Shift(id=uuid.uuid4(), team_id=id, starts_at=start, ends_at=end, user_id=body.user_id,
                  break_minutes=body.break_minutes)
    await must_be_open(db, team, shift)
    if body.user_id:
        await check_rules(db, team, body.user_id, shift)
    db.add(shift)
    await db.commit()
    return shift_out(shift)


async def week_shifts(db: AsyncSession, team: Team, week: date) -> list[Shift]:
    rows = await db.scalars(select(Shift).where(Shift.team_id == team.id))
    return in_order([s for s in rows if week_of(team, s) == week])


@router.get("/teams/{id}/shifts")
async def list_shifts(id: uuid.UUID, week: Week, db: Db, me: Me) -> list[dict[str, Any]]:
    team = await open_team(db, me, id)
    return [shift_out(s) for s in await week_shifts(db, team, week)]


@router.patch("/shifts/{id}", dependencies=SERIAL)
async def update_shift(id: uuid.UUID, body: ShiftPatch, db: Db, me: Me) -> dict[str, Any]:
    team, shift = await open_shift(db, me, id, manager=True)
    before = (utc(shift.starts_at), utc(shift.ends_at), shift.break_minutes)
    after = (utc(body.starts_at) if body.starts_at else before[0],
             utc(body.ends_at) if body.ends_at else before[1],
             before[2] if body.break_minutes is None else body.break_minutes)
    check_length(*after)
    await must_be_open(db, team, shift)
    if after != before:
        shift.starts_at, shift.ends_at, shift.break_minutes = after
        with db.no_autoflush:
            await must_be_open(db, team, shift)
            if shift.user_id:
                await check_rules(db, team, shift.user_id, shift)
        await drop_swaps(db, shift)
        await db.commit()
    return shift_out(shift)


@router.put("/shifts/{id}/assignee", dependencies=SERIAL)
async def assign(id: uuid.UUID, body: Assignee, db: Db, me: Me) -> dict[str, Any]:
    team, shift = await open_shift(db, me, id, manager=True)
    await check_person(db, team, body.user_id)
    await must_be_open(db, team, shift)
    if body.user_id != shift.user_id:
        if body.user_id:
            await check_rules(db, team, body.user_id, shift)
        shift.user_id = body.user_id
        await drop_swaps(db, shift)
        await db.commit()
    return shift_out(shift)


@router.delete("/shifts/{id}", status_code=204, dependencies=SERIAL)
async def delete_shift(id: uuid.UUID, db: Db, me: Me) -> Response:
    team, shift = await open_shift(db, me, id, manager=True)
    await must_be_open(db, team, shift)
    await drop_swaps(db, shift)
    await db.delete(shift)
    await db.commit()
    return Response(status_code=204)


@router.post("/shifts/{id}/claim", dependencies=SERIAL)
async def claim(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    team, shift = await open_shift(db, me, id)
    await must_be_open(db, team, shift)
    if shift.user_id:
        raise HTTPException(409, "The shift is taken")
    await check_rules(db, team, me.id, shift)
    shift.user_id = me.id
    await db.commit()
    return shift_out(shift)


@router.post("/teams/{id}/time-off", status_code=201, dependencies=SERIAL)
async def take_time_off(id: uuid.UUID, body: TimeOffIn, db: Db, me: Me) -> dict[str, Any]:
    team = await open_team(db, me, id)
    if body.ends_on < body.starts_on:
        raise HTTPException(422, "ends_on is before starts_on")
    off = TimeOff(id=uuid.uuid4(), team_id=id, user_id=me.id, **body.model_dump())
    db.add(off)
    hit = [s for s in in_order(await shifts_of(db, team, me.id))
           if overlaps_days(team, s, body.starts_on, body.ends_on)
           and not await is_approved(db, team, week_of(team, s))]
    await release(db, hit)
    await db.commit()
    return pick(off, "id", "team_id", "user_id", "starts_on", "ends_on") | {
        "released_shifts": [s.id for s in hit]}


@router.delete("/time-off/{id}", status_code=204, dependencies=SERIAL)
async def cancel_time_off(id: uuid.UUID, db: Db, me: Me) -> Response:
    off = await db.get(TimeOff, id)
    if off is None:
        raise HTTPException(404, "Not found")
    await open_team(db, me, off.team_id)
    if off.user_id != me.id:
        raise HTTPException(403, "Not yours")
    await db.delete(off)
    await db.commit()
    return Response(status_code=204)


@router.post("/shifts/{id}/swaps", status_code=201, dependencies=SERIAL)
async def offer(id: uuid.UUID, body: SwapIn, db: Db, me: Me) -> dict[str, Any]:
    team, shift = await open_shift(db, me, id)
    if shift.user_id != me.id:
        raise HTTPException(403, "Not your shift")
    if body.to_user_id == me.id:
        raise HTTPException(422, "Offer it to someone else")
    await check_person(db, team, body.to_user_id)
    involved = [shift]
    if body.for_shift_id:
        other = await db.scalar(select(Shift).where(Shift.id == body.for_shift_id))
        if other is None or other.team_id != team.id or other.user_id != body.to_user_id:
            raise HTTPException(422, "Not a shift of that person")
        involved.append(other)
    await must_be_open(db, team, *involved)
    swap = Swap(id=uuid.uuid4(), team_id=team.id, shift_id=id, for_shift_id=body.for_shift_id,
                from_user_id=me.id, to_user_id=body.to_user_id, status="pending")
    db.add(swap)
    await db.commit()
    return swap_out(swap)


async def pending_swap(db: AsyncSession, me: User, id: uuid.UUID, side: str) -> tuple[Team, Swap]:
    swap = await db.scalar(select(Swap).where(Swap.id == id))
    if swap is None:
        raise HTTPException(404, "Swap not found")
    team = await open_team(db, me, swap.team_id)
    if getattr(swap, side) != me.id:
        raise HTTPException(403, "Not for you to decide")
    if swap.status != "pending":
        raise HTTPException(409, "Not pending")
    return team, swap


@router.post("/swaps/{id}/accept", dependencies=SERIAL)
async def accept(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    team, swap = await pending_swap(db, me, id, "to_user_id")
    ids = [swap.shift_id] + ([swap.for_shift_id] if swap.for_shift_id else [])
    shifts = {s.id: s for s in await db.scalars(select(Shift).where(Shift.id.in_(ids)))}
    given = shifts[swap.shift_id]
    back = shifts[swap.for_shift_id] if swap.for_shift_id else None
    await must_be_open(db, team, *shifts.values())
    await check_rules(db, team, swap.to_user_id, given, ids)
    if back:
        await check_rules(db, team, swap.from_user_id, back, ids)
        back.user_id = swap.from_user_id
    given.user_id = swap.to_user_id
    swap.status = "accepted"
    await db.flush()
    await drop_swaps(db, *shifts.values())
    await db.commit()
    return swap_out(swap)


@router.post("/swaps/{id}/decline", dependencies=SERIAL)
async def decline(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    _, swap = await pending_swap(db, me, id, "to_user_id")
    swap.status = "declined"
    await db.commit()
    return swap_out(swap)


@router.post("/swaps/{id}/cancel", dependencies=SERIAL)
async def cancel_swap(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    _, swap = await pending_swap(db, me, id, "from_user_id")
    swap.status = "cancelled"
    await db.commit()
    return swap_out(swap)


@router.get("/teams/{id}/swaps")
async def list_swaps(id: uuid.UUID, db: Db, me: Me) -> list[dict[str, Any]]:
    await open_team(db, me, id)
    q = select(Swap).where(Swap.team_id == id,
                           or_(Swap.from_user_id == me.id, Swap.to_user_id == me.id))
    return [swap_out(s) for s in await db.scalars(q.order_by(Swap.seq))]


@router.post("/teams/{id}/fill", dependencies=SERIAL)
async def fill(id: uuid.UUID, body: WeekIn, db: Db, me: Me) -> dict[str, Any]:
    team = await open_team(db, me, id, manager=True)
    if await is_approved(db, team, body.week):
        raise HTTPException(409, "The week is approved")
    shifts, people = await week_shifts(db, team, body.week), await members(db, team)
    load = {m.user_id: sum(worked(s) for s in shifts if s.user_id == m.user_id) for m in people}
    assigned, unfilled = [], []
    for s in [s for s in shifts if s.user_id is None]:
        for who in sorted(load, key=lambda u: load[u]):  # stable, so by joining among equals
            if await problem(db, team, who, s) is None:
                s.user_id = who
                load[who] += worked(s)
                assigned.append({"shift_id": s.id, "user_id": who})
                await db.flush()
                break
        else:
            unfilled.append(s.id)
    await db.commit()
    return {"assigned": assigned, "unfilled": unfilled}


async def payroll_lines(db: AsyncSession, team: Team, week: date) -> list[dict[str, Any]]:
    shifts, lines = await week_shifts(db, team, week), []
    for m in await members(db, team):
        minutes = [worked(s) for s in shifts if s.user_id == m.user_id]
        normal = sum(min(x, 480) for x in minutes)
        regular = min(normal, team.overtime_after_hours * 60)
        overtime = sum(minutes) - regular
        lines.append({"user_id": str(m.user_id), "regular_minutes": regular,
                      "overtime_minutes": overtime,
                      "pay_cents": ((2 * regular + 3 * overtime) * m.hourly_cents + 60) // 120})
    return lines


@router.get("/teams/{id}/payroll")
async def payroll(id: uuid.UUID, week: Week, db: Db, me: Me) -> dict[str, Any]:
    team = await open_team(db, me, id)
    approval = await db.get(Approval, (id, week))
    lines = approval.lines if approval else await payroll_lines(db, team, week)
    if team.manager_id != me.id:
        lines = [x for x in lines if x["user_id"] == str(me.id)]
    return {"week": week, "approved": approval is not None, "lines": lines}


@router.post("/teams/{id}/approvals", status_code=201, dependencies=SERIAL)
async def approve(id: uuid.UUID, body: WeekIn, db: Db, me: Me) -> dict[str, Any]:
    team = await open_team(db, me, id, manager=True)
    if await is_approved(db, team, body.week):
        raise HTTPException(409, "Approved already")
    if any(s.user_id is None for s in await week_shifts(db, team, body.week)):
        raise HTTPException(409, "There are open shifts")
    lines = await payroll_lines(db, team, body.week)
    db.add(Approval(team_id=id, week=body.week, lines=lines))
    await db.commit()
    return {"week": body.week, "approved": True, "lines": lines}


@router.delete("/teams/{id}/approvals/{week}", status_code=204, dependencies=SERIAL)
async def reopen(id: uuid.UUID, week: date, db: Db, me: Me) -> Response:
    team = await open_team(db, me, id, manager=True)
    approval = await db.get(Approval, (id, week))
    if approval is None:
        raise HTTPException(404, "Not approved")
    await db.delete(approval)
    people = {m.user_id for m in await members(db, team)}
    await release(db, [s for s in await week_shifts(db, team, week)
                       if s.user_id and s.user_id not in people])
    await db.commit()
    return Response(status_code=204)
