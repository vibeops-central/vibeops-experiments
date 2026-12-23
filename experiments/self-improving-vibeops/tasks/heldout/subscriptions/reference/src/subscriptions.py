"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import asyncio
import uuid
from calendar import monthrange
from collections.abc import AsyncIterator
from datetime import date, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User


class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(300), unique=True)
    price_cents: Mapped[int]
    interval: Mapped[str] = mapped_column(String(5))
    trial_days: Mapped[int]
    archived: Mapped[bool] = mapped_column(default=False)


class Account(Base):
    __tablename__ = "billing_accounts"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    credit_cents: Mapped[int] = mapped_column(default=0)
    today: Mapped[date | None]


class Subscription(Base):
    __tablename__ = "subscriptions"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id"))
    seats: Mapped[int]
    status: Mapped[str] = mapped_column(String(10))
    period_start: Mapped[date | None]
    period_end: Mapped[date | None]
    trial_end: Mapped[date | None]
    cancel_at_period_end: Mapped[bool] = mapped_column(default=False)
    planned_plan_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("plans.id"))
    planned_seats: Mapped[int | None]
    resume_on: Mapped[date | None]
    ended_on: Mapped[date | None]
    billing_day: Mapped[int | None]
    period_amount: Mapped[int] = mapped_column(default=0)
    paused_on: Mapped[date | None]
    paused_days: Mapped[int] = mapped_column(default=0)


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = (UniqueConstraint("user_id", "number"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    subscription_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subscriptions.id"))
    number: Mapped[int]
    date: Mapped[date]
    reason: Mapped[str] = mapped_column(String(10))
    lines: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    subtotal_cents: Mapped[int]
    credit_used_cents: Mapped[int]
    total_cents: Mapped[int]


TABLES = [m.__table__ for m in (Plan, Account, Subscription, Invoice)]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Seats = Annotated[int, Field(ge=1, le=1000)]
Cents = Annotated[int, Field(ge=0)]


class PlanIn(BaseModel):
    name: Name
    price_cents: Cents
    interval: Literal["month", "year"]
    trial_days: Annotated[int, Field(ge=0, le=90)] = 0


class PlanPatch(BaseModel):
    price_cents: Cents | None = None
    archived: bool | None = None


class On(BaseModel):
    on: date


class SubscribeIn(On):
    plan_id: uuid.UUID
    seats: Seats = 1


class ChangeIn(On):
    plan_id: uuid.UUID | None = None
    seats: Seats | None = None

    @model_validator(mode="after")
    def check(self) -> "ChangeIn":
        if self.plan_id is None and self.seats is None:
            raise ValueError("nothing to change")
        return self


class PauseIn(On):
    resume_on: date | None = None

    @model_validator(mode="after")
    def check(self) -> "PauseIn":
        if self.resume_on is not None and self.resume_on <= self.on:
            raise ValueError("resume_on must be later")
        return self


class CancelIn(On):
    immediately: bool = False


def pick(row: Any, *names: str) -> dict[str, Any]:
    return {n: getattr(row, n) for n in names}


def plan_out(p: Plan) -> dict[str, Any]:
    return pick(p, "id", "owner_id", "name", "price_cents", "interval", "trial_days", "archived")


def sub_out(s: Subscription) -> dict[str, Any]:
    planned = None
    if s.planned_plan_id:
        planned = {"plan_id": s.planned_plan_id, "seats": s.planned_seats}
    return pick(s, "id", "user_id", "plan_id", "seats", "status", "period_start", "period_end",
                "trial_end", "cancel_at_period_end", "resume_on", "ended_on",
                ) | {"planned_change": planned}


INVOICE = ("subscription_id", "date", "reason", "lines", "subtotal_cents", "credit_used_cents",
           "total_cents")


def next_end(start: date, billing_day: int, interval: str) -> date:
    months = start.year * 12 + start.month - 1 + (1 if interval == "month" else 12)
    year, month = months // 12, months % 12 + 1
    return date(year, month, min(billing_day, monthrange(year, month)[1]))


def share(amount: int, left: int, days: int) -> int:
    return (2 * amount * left + days) // (2 * days)


LOCK = asyncio.Lock()


async def one_at_a_time() -> AsyncIterator[None]:
    """Serialises every request that writes. Enough for one process, which is all the tests use."""
    async with LOCK:
        yield


router = APIRouter(tags=["subscriptions"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
SERIAL = [Depends(one_at_a_time)]


class Billing:
    """Everything that happens to one user's subscription on one day. Nothing is committed here."""

    def __init__(self, db: AsyncSession, account: Account):
        self.db, self.account = db, account

    async def plan(self, id: uuid.UUID) -> Plan:
        plan = await self.db.get(Plan, id)
        if plan is None:
            raise HTTPException(404, "Plan not found")
        return plan

    async def invoice(self, s: Subscription, day: date, reason: str,
                      credit: tuple[uuid.UUID, int, int] | None = None,
                      charge: tuple[uuid.UUID, int, int] | None = None) -> Invoice:
        lines = [{"kind": kind, "plan_id": str(x[0]), "seats": x[1], "amount_cents": x[2]}
                 for kind, x in (("credit", credit), ("charge", charge)) if x]
        subtotal = (charge[2] if charge else 0) - (credit[2] if credit else 0)
        used = min(max(subtotal, 0), self.account.credit_cents)
        self.account.credit_cents -= used + min(subtotal, 0)
        last = await self.db.scalar(
            select(func.max(Invoice.number)).where(Invoice.user_id == s.user_id))
        made = Invoice(
            id=uuid.uuid4(), user_id=s.user_id, subscription_id=s.id, number=(last or 0) + 1,
            date=day, reason=reason, lines=lines, subtotal_cents=subtotal,
            credit_used_cents=used, total_cents=max(subtotal, 0) - used)
        self.db.add(made)
        await self.db.flush()
        return made

    async def start_period(self, s: Subscription, day: date, reason: str,
                           credit: tuple[uuid.UUID, int, int] | None = None) -> Invoice:
        plan = await self.plan(s.plan_id)
        if reason != "renewal":
            s.billing_day = day.day
        assert s.billing_day
        s.status = "active"
        s.period_start, s.period_end = day, next_end(day, s.billing_day, plan.interval)
        s.period_amount, s.paused_days = plan.price_cents * s.seats, 0
        return await self.invoice(s, day, reason, credit, (s.plan_id, s.seats, s.period_amount))

    def end(self, s: Subscription, day: date) -> None:
        s.status, s.ended_on = "ended", day
        s.cancel_at_period_end, s.resume_on, s.paused_on = False, None, None
        s.planned_plan_id = s.planned_seats = None

    def resume(self, s: Subscription, day: date) -> None:
        assert s.paused_on and s.period_end
        days = (day - s.paused_on).days
        if days:
            s.period_end += timedelta(days=days)
            s.billing_day = s.period_end.day
            s.paused_days += days
        s.status, s.paused_on, s.resume_on = "active", None, None

    async def catch_up(self, s: Subscription, day: date) -> None:
        while s.status != "ended":
            if s.status == "paused":
                if s.resume_on is None or s.resume_on > day:
                    return
                self.resume(s, s.resume_on)
                continue
            due = s.trial_end if s.status == "trialing" else s.period_end
            assert due
            if due > day:
                return
            if s.cancel_at_period_end:
                self.end(s, due)
            elif s.status == "trialing":
                await self.start_period(s, due, "start")
            else:
                if s.planned_plan_id and s.planned_seats:
                    s.plan_id, s.seats = s.planned_plan_id, s.planned_seats
                    s.planned_plan_id = s.planned_seats = None
                await self.start_period(s, due, "renewal")

    def unused(self, s: Subscription, day: date) -> tuple[int, int]:
        """Days left and days in the period."""
        assert s.period_start and s.period_end
        days = (s.period_end - s.period_start).days - s.paused_days
        return (s.period_end - (s.paused_on or day)).days, days

    async def change(self, s: Subscription, body: ChangeIn) -> tuple[date, Invoice | None]:
        if s.status == "paused" or s.cancel_at_period_end:
            raise HTTPException(409, "Can't be changed now")
        plan = await self.plan(body.plan_id or s.plan_id)
        seats = body.seats or s.seats
        if plan.archived and plan.id != s.plan_id:
            raise HTTPException(409, "Plan is archived")
        if (plan.id, seats) == (s.plan_id, s.seats):
            if s.planned_plan_id is None:
                raise HTTPException(409, "Nothing would change")
            s.planned_plan_id = s.planned_seats = None
            return body.on, None
        if s.status == "trialing":
            s.plan_id, s.seats = plan.id, seats
            return body.on, None
        present, amount = await self.plan(s.plan_id), plan.price_cents * seats
        left, days = self.unused(s, body.on)
        credit = (s.plan_id, s.seats, share(s.period_amount, left, days))
        to_yearly = present.interval == "month" and plan.interval == "year"
        if to_yearly or (present.interval == plan.interval and amount > s.period_amount):
            s.plan_id, s.seats = plan.id, seats
            s.planned_plan_id = s.planned_seats = None
            if to_yearly:
                return body.on, await self.start_period(s, body.on, "change", credit)
            s.period_amount = amount
            charge = (plan.id, seats, share(amount, left, days))
            return body.on, await self.invoice(s, body.on, "change", credit, charge)
        s.planned_plan_id, s.planned_seats = plan.id, seats
        assert s.period_end
        return s.period_end, None


async def open_day(db: AsyncSession, me: User, day: date) -> tuple[Billing, Subscription | None]:
    """Let time pass for the user up to `day`; returns the subscription that is still running."""
    account = await db.get(Account, me.id)
    if account is None:
        account = Account(user_id=me.id, credit_cents=0)
        db.add(account)
    if account.today and day < account.today:
        raise HTTPException(409, "Dates can't go back")
    account.today = day
    billing = Billing(db, account)
    q = select(Subscription).where(Subscription.user_id == me.id, Subscription.status != "ended")
    s = await db.scalar(q)
    if s:
        await billing.catch_up(s, day)
        await db.flush()
    return billing, s if s and s.status != "ended" else None


async def own(db: AsyncSession, me: User, id: uuid.UUID) -> Subscription:
    s = await db.scalar(select(Subscription).where(Subscription.id == id))
    if s is None or s.user_id != me.id:
        raise HTTPException(404, "Subscription not found")
    return s


async def begin(db: AsyncSession, me: User, id: uuid.UUID, day: date) -> tuple[Billing, Subscription]:
    s = await own(db, me, id)
    billing, _ = await open_day(db, me, day)
    if s.status == "ended":
        raise HTTPException(409, "Subscription has ended")
    return billing, s


@router.post("/plans", status_code=201, dependencies=SERIAL)
async def create_plan(body: PlanIn, db: Db, me: Me) -> dict[str, Any]:
    key = body.name.lower()
    if await db.scalar(select(Plan).where(Plan.name_key == key)):
        raise HTTPException(409, "Name taken")
    plan = Plan(id=uuid.uuid4(), owner_id=me.id, name_key=key, archived=False, **body.model_dump())
    db.add(plan)
    await db.commit()
    return plan_out(plan)


@router.patch("/plans/{id}", dependencies=SERIAL)
async def update_plan(id: uuid.UUID, body: PlanPatch, db: Db, me: Me) -> dict[str, Any]:
    plan = await db.get(Plan, id)
    if plan is None:
        raise HTTPException(404, "Plan not found")
    if plan.owner_id != me.id:
        raise HTTPException(403, "Not your plan")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(plan, k, v)
    await db.commit()
    return plan_out(plan)


@router.get("/plans")
async def list_plans(db: Db, me: Me) -> list[dict[str, Any]]:
    q = select(Plan).where(Plan.archived.is_(False)).order_by(Plan.name_key)
    return [plan_out(p) for p in await db.scalars(q)]


@router.post("/subscriptions", status_code=201, dependencies=SERIAL)
async def subscribe(body: SubscribeIn, db: Db, me: Me) -> dict[str, Any]:
    billing, running = await open_day(db, me, body.on)
    plan = await billing.plan(body.plan_id)
    if running:
        raise HTTPException(409, "Already subscribed")
    if plan.archived:
        raise HTTPException(409, "Plan is archived")
    before = await db.scalar(select(Subscription).where(Subscription.user_id == me.id).limit(1))
    s = Subscription(id=uuid.uuid4(), user_id=me.id, plan_id=plan.id, seats=body.seats,
                     status="trialing", cancel_at_period_end=False, period_amount=0, paused_days=0)
    db.add(s)
    if plan.trial_days and before is None:
        s.trial_end = body.on + timedelta(days=plan.trial_days)
    else:
        await billing.start_period(s, body.on, "start")
    await db.commit()
    return sub_out(s)


@router.get("/subscriptions")
async def list_subscriptions(db: Db, me: Me) -> list[dict[str, Any]]:
    q = select(Subscription).where(Subscription.user_id == me.id).order_by(Subscription.seq.desc())
    return [sub_out(s) for s in await db.scalars(q)]


@router.get("/subscriptions/{id}")
async def get_subscription(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    return sub_out(await own(db, me, id))


@router.post("/subscriptions/{id}/advance", dependencies=SERIAL)
async def advance(id: uuid.UUID, body: On, db: Db, me: Me) -> dict[str, Any]:
    s = await own(db, me, id)
    await open_day(db, me, body.on)
    await db.commit()
    return sub_out(s)


@router.post("/subscriptions/{id}/change", dependencies=SERIAL)
async def change(id: uuid.UUID, body: ChangeIn, db: Db, me: Me) -> dict[str, Any]:
    billing, s = await begin(db, me, id, body.on)
    await billing.change(s, body)
    await db.commit()
    return sub_out(s)


@router.post("/subscriptions/{id}/change/preview", dependencies=SERIAL)
async def preview(id: uuid.UUID, body: ChangeIn, db: Db, me: Me) -> dict[str, Any]:
    billing, s = await begin(db, me, id, body.on)
    day, invoice = await billing.change(s, body)
    out = {"effective_on": day, "invoice": pick(invoice, *INVOICE) if invoice else None}
    await db.rollback()
    return out


@router.post("/subscriptions/{id}/pause", dependencies=SERIAL)
async def pause(id: uuid.UUID, body: PauseIn, db: Db, me: Me) -> dict[str, Any]:
    _, s = await begin(db, me, id, body.on)
    if s.status != "active":
        raise HTTPException(409, "Not active")
    s.status, s.paused_on, s.resume_on = "paused", body.on, body.resume_on
    await db.commit()
    return sub_out(s)


@router.post("/subscriptions/{id}/resume", dependencies=SERIAL)
async def resume(id: uuid.UUID, body: On, db: Db, me: Me) -> dict[str, Any]:
    billing, s = await begin(db, me, id, body.on)
    if s.status != "paused":
        raise HTTPException(409, "Not paused")
    billing.resume(s, body.on)
    await db.commit()
    return sub_out(s)


@router.post("/subscriptions/{id}/cancel", dependencies=SERIAL)
async def cancel(id: uuid.UUID, body: CancelIn, db: Db, me: Me) -> dict[str, Any]:
    billing, s = await begin(db, me, id, body.on)
    if body.immediately:
        if s.status != "trialing":
            credit = (s.plan_id, s.seats, share(s.period_amount, *billing.unused(s, body.on)))
            await billing.invoice(s, body.on, "cancel", credit)
        billing.end(s, body.on)
    else:
        if s.status == "paused" or s.cancel_at_period_end:
            raise HTTPException(409, "Can't be cancelled that way now")
        s.cancel_at_period_end = True
        s.planned_plan_id = s.planned_seats = None
    await db.commit()
    return sub_out(s)


@router.post("/subscriptions/{id}/reactivate", dependencies=SERIAL)
async def reactivate(id: uuid.UUID, body: On, db: Db, me: Me) -> dict[str, Any]:
    _, s = await begin(db, me, id, body.on)
    if s.status == "paused" or not s.cancel_at_period_end:
        raise HTTPException(409, "No cancellation to take back")
    s.cancel_at_period_end = False
    await db.commit()
    return sub_out(s)


@router.get("/invoices")
async def list_invoices(db: Db, me: Me) -> list[dict[str, Any]]:
    q = select(Invoice).where(Invoice.user_id == me.id).order_by(Invoice.number.desc())
    return [pick(i, "id", "number", *INVOICE) for i in await db.scalars(q)]


@router.get("/invoices/credit")
async def credit(db: Db, me: Me) -> dict[str, int]:
    account = await db.get(Account, me.id)
    return {"credit_cents": account.credit_cents if account else 0}
