"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, field_validator
from sqlalchemy import JSON, DateTime, ForeignKey, String, UniqueConstraint, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User

UTC = timezone.utc


class Event(Base):
    __tablename__ = "events"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organizer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(100))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sales_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sales_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    capacity: Mapped[int]
    max_per_user: Mapped[int]
    hold_minutes: Mapped[int]
    cancelled: Mapped[bool] = mapped_column(default=False)


class TicketType(Base):
    __tablename__ = "ticket_types"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id"), index=True)
    position: Mapped[int]
    name: Mapped[str] = mapped_column(String(50))
    price_cents: Mapped[int]
    quantity: Mapped[int]


class Code(Base):
    __tablename__ = "discount_codes"
    __table_args__ = (UniqueConstraint("event_id", "code_key"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id"), index=True)
    code: Mapped[str] = mapped_column(String(30))
    code_key: Mapped[str] = mapped_column(String(90))
    percent: Mapped[int]
    max_uses: Mapped[int]
    ticket_type_ids: Mapped[list[str] | None] = mapped_column(JSON)


class Order(Base):
    __tablename__ = "orders"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(10))  # "held" also when it has expired since
    code: Mapped[str | None] = mapped_column(String(30))
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    refunded_cents: Mapped[int] = mapped_column(default=0)


TABLES = [m.__table__ for m in (Event, TicketType, Code, Order)]


def utc(d: datetime) -> datetime:
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


def half_up(a: int, b: int) -> int:
    return (2 * a + b) // (2 * b)


def trimmed(n: int) -> Any:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=n)


Positive = Annotated[int, Field(ge=1)]
Price = Annotated[int, Field(ge=0)]
Hold = Annotated[int, Field(ge=1, le=60)]
Name = Annotated[str, trimmed(100)]


class TypeIn(BaseModel):
    name: Annotated[str, trimmed(50)]
    price_cents: Price
    quantity: Positive


class EventIn(BaseModel):
    name: Name
    starts_at: AwareDatetime
    sales_start: AwareDatetime
    sales_end: AwareDatetime
    capacity: Positive
    max_per_user: Positive = 10
    hold_minutes: Hold = 10
    ticket_types: Annotated[list[TypeIn], Field(min_length=1)]

    @field_validator("ticket_types")
    @classmethod
    def distinct(cls, v: list[TypeIn]) -> list[TypeIn]:
        if len({t.name.casefold() for t in v}) < len(v):
            raise ValueError("ticket type named twice")
        return v


class NoNulls(BaseModel):
    @field_validator("*")
    @classmethod
    def not_null(cls, v: Any) -> Any:
        if v is None:
            raise ValueError("can't be null")
        return v


class EventPatch(NoNulls):
    name: Name | None = None
    starts_at: AwareDatetime | None = None
    sales_start: AwareDatetime | None = None
    sales_end: AwareDatetime | None = None
    capacity: Positive | None = None
    max_per_user: Positive | None = None
    hold_minutes: Hold | None = None


class TypePatch(NoNulls):
    price_cents: Price | None = None
    quantity: Positive | None = None


class CodeIn(BaseModel):
    code: Annotated[str, trimmed(30)]
    percent: Annotated[int, Field(ge=1, le=100)]
    max_uses: Positive
    ticket_type_ids: Annotated[list[uuid.UUID], Field(min_length=1)] | None = None


class ItemIn(BaseModel):
    ticket_type_id: uuid.UUID
    quantity: Positive


def distinct_items(v: list[ItemIn] | None) -> list[ItemIn] | None:
    if v is not None and len({i.ticket_type_id for i in v}) < len(v):
        raise ValueError("ticket type listed twice")
    return v


class OrderIn(BaseModel):
    items: Annotated[list[ItemIn], Field(min_length=1)]
    code: str | None = None
    _distinct = field_validator("items")(distinct_items)


class RefundIn(BaseModel):
    items: Annotated[list[ItemIn], Field(min_length=1)] | None = None
    _distinct = field_validator("items")(distinct_items)


LOCK = asyncio.Lock()


async def one_at_a_time() -> AsyncIterator[None]:
    """Serialises every request that writes. Enough for one process, which is all the tests use."""
    async with LOCK:
        yield


async def current_time(now: Annotated[AwareDatetime, Query()]) -> datetime:
    return utc(now)


router = APIRouter(tags=["tickets"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
Now = Annotated[datetime, Depends(current_time)]
SERIAL = [Depends(one_at_a_time)]


def status_at(o: Order, now: datetime) -> str:
    return "expired" if o.status == "held" and now >= utc(o.expires_at) else o.status


def left(item: dict[str, Any]) -> int:
    return int(item["quantity"] - item["refunded_quantity"])


def order_out(o: Order, now: datetime) -> dict[str, Any]:
    return {
        "id": o.id, "event_id": o.event_id, "user_id": o.user_id, "code": o.code,
        "created_at": utc(o.created_at), "expires_at": utc(o.expires_at),
        "status": status_at(o, now), "items": o.items, "refunded_cents": o.refunded_cents,
        "discount_cents": sum(i["discount_cents"] for i in o.items),
        "total_cents": sum(i["total_cents"] for i in o.items),
    }


async def orders_of(db: AsyncSession, event_id: uuid.UUID) -> list[Order]:
    return list(await db.scalars(select(Order).where(Order.event_id == event_id)))


async def types_of(db: AsyncSession, event_id: uuid.UUID) -> list[TicketType]:
    q = select(TicketType).where(TicketType.event_id == event_id).order_by(TicketType.position)
    return list(await db.scalars(q))


def taken(orders: list[Order], now: datetime) -> dict[str, int]:
    """Tickets taken for each type id."""
    out: dict[str, int] = {}
    for o in orders:
        if status_at(o, now) in ("held", "paid"):
            for i in o.items:
                out[i["ticket_type_id"]] = out.get(i["ticket_type_id"], 0) + left(i)
    return out


async def event_out(db: AsyncSession, e: Event, now: datetime) -> dict[str, Any]:
    used = taken(await orders_of(db, e.id), now)
    room = e.capacity - sum(used.values())
    names = ("id", "organizer_id", "name", "capacity", "max_per_user", "hold_minutes", "cancelled")
    return {n: getattr(e, n) for n in names} | {
        "starts_at": utc(e.starts_at), "sales_start": utc(e.sales_start),
        "sales_end": utc(e.sales_end),
        "ticket_types": [
            {"id": t.id, "name": t.name, "price_cents": t.price_cents, "quantity": t.quantity,
             "available": min(t.quantity - used.get(str(t.id), 0), room)}
            for t in await types_of(db, e.id)
        ],
    }


async def event_or_404(db: AsyncSession, id: uuid.UUID) -> Event:
    e = await db.get(Event, id)
    if e is None:
        raise HTTPException(404, "Event not found")
    return e


async def own_event(db: AsyncSession, id: uuid.UUID, me: User) -> Event:
    e = await event_or_404(db, id)
    if e.organizer_id != me.id:
        raise HTTPException(403, "Organizer only")
    return e


async def open_event(db: AsyncSession, id: uuid.UUID, me: User) -> Event:
    e = await own_event(db, id, me)
    if e.cancelled:
        raise HTTPException(409, "Event is cancelled")
    return e


def check_times(e: Event) -> None:
    if not utc(e.sales_start) < utc(e.sales_end) <= utc(e.starts_at):
        raise HTTPException(422, "Bad sales period")


@router.post("/events", status_code=201, dependencies=SERIAL)
async def create_event(body: EventIn, db: Db, me: Me, now: Now) -> dict[str, Any]:
    data = body.model_dump(exclude={"ticket_types"})
    data |= {k: utc(data[k]) for k in ("starts_at", "sales_start", "sales_end")}
    e = Event(id=uuid.uuid4(), organizer_id=me.id, cancelled=False, **data)
    check_times(e)
    db.add(e)
    await db.flush()
    db.add_all([TicketType(event_id=e.id, position=i, **t.model_dump())
                for i, t in enumerate(body.ticket_types)])
    await db.commit()
    return await event_out(db, e, now)


@router.get("/events")
async def list_events(db: Db, me: Me, now: Now) -> list[dict[str, Any]]:
    rows = sorted(await db.scalars(select(Event)),
                  key=lambda e: (utc(e.starts_at), e.name.casefold()))
    return [await event_out(db, e, now) for e in rows]


@router.get("/events/{event_id}")
async def get_event(event_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    return await event_out(db, await event_or_404(db, event_id), now)


@router.patch("/events/{event_id}", dependencies=SERIAL)
async def change_event(
    event_id: uuid.UUID, body: EventPatch, db: Db, me: Me, now: Now
) -> dict[str, Any]:
    e = await open_event(db, event_id, me)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(e, k, utc(v) if isinstance(v, datetime) else v)
    check_times(e)
    if body.capacity and body.capacity < sum(taken(await orders_of(db, e.id), now).values()):
        raise HTTPException(409, "More tickets are taken")
    await db.commit()
    return await event_out(db, e, now)


@router.patch("/events/{event_id}/ticket-types/{type_id}", dependencies=SERIAL)
async def change_type(
    event_id: uuid.UUID, type_id: uuid.UUID, body: TypePatch, db: Db, me: Me, now: Now
) -> dict[str, Any]:
    e = await open_event(db, event_id, me)
    t = await db.get(TicketType, type_id)
    if t is None or t.event_id != e.id:
        raise HTTPException(404, "Ticket type not found")
    if body.quantity is not None:
        if body.quantity < taken(await orders_of(db, e.id), now).get(str(t.id), 0):
            raise HTTPException(409, "More tickets are taken")
        t.quantity = body.quantity
    if body.price_cents is not None:
        t.price_cents = body.price_cents
    await db.commit()
    return await event_out(db, e, now)


async def find_code(db: AsyncSession, event_id: uuid.UUID, code: str) -> Code | None:
    key = code.strip().casefold()
    return await db.scalar(select(Code).where(Code.event_id == event_id, Code.code_key == key))


@router.post("/events/{event_id}/codes", status_code=201, dependencies=SERIAL)
async def create_code(
    event_id: uuid.UUID, body: CodeIn, db: Db, me: Me, now: Now
) -> dict[str, Any]:
    e = await open_event(db, event_id, me)
    ids = body.ticket_type_ids
    if ids is not None and not set(ids) <= {t.id for t in await types_of(db, e.id)}:
        raise HTTPException(422, "Unknown ticket type")
    if await find_code(db, e.id, body.code):
        raise HTTPException(409, "Code exists")
    c = Code(id=uuid.uuid4(), event_id=e.id, code=body.code, code_key=body.code.casefold(),
             percent=body.percent, max_uses=body.max_uses,
             ticket_type_ids=None if ids is None else [str(i) for i in ids])
    db.add(c)
    await db.commit()
    return {n: getattr(c, n) for n in
            ("id", "event_id", "code", "percent", "max_uses", "ticket_type_ids")}


@router.post("/events/{event_id}/orders", status_code=201, dependencies=SERIAL)
async def create_order(
    event_id: uuid.UUID, body: OrderIn, db: Db, me: Me, now: Now
) -> dict[str, Any]:
    e = await event_or_404(db, event_id)
    types = {t.id: t for t in await types_of(db, e.id)}
    if any(i.ticket_type_id not in types for i in body.items):
        raise HTTPException(422, "Unknown ticket type")
    every = await orders_of(db, e.id)
    old = [o for o in every if o.user_id == me.id and status_at(o, now) == "held"]
    others = [o for o in every if o not in old]
    code = None
    if body.code is not None:
        code = await find_code(db, e.id, body.code)
        if code is None:
            raise HTTPException(422, "Unknown code")
    items = []
    applied = False
    for i in body.items:
        price = types[i.ticket_type_id].price_cents
        off = 0
        if code and (code.ticket_type_ids is None or str(i.ticket_type_id) in code.ticket_type_ids):
            applied = True
            off = half_up(i.quantity * price * code.percent, 100)
        items.append({"ticket_type_id": str(i.ticket_type_id), "quantity": i.quantity,
                      "unit_price_cents": price, "discount_cents": off,
                      "total_cents": i.quantity * price - off, "refunded_quantity": 0})
    if code and not applied:
        raise HTTPException(422, "Code does not apply")
    if e.cancelled or not utc(e.sales_start) <= now < utc(e.sales_end):
        raise HTTPException(409, "Not on sale")
    if code:
        counted = [o for o in others if o.code == code.code
                   and status_at(o, now) in ("held", "paid", "refunded")]
        if len(counted) >= code.max_uses:
            raise HTTPException(409, "Code is used up")
    used, wanted = taken(others, now), sum(i.quantity for i in body.items)
    if sum(used.values()) + wanted > e.capacity:
        raise HTTPException(409, "Sold out")
    for i in body.items:
        if used.get(str(i.ticket_type_id), 0) + i.quantity > types[i.ticket_type_id].quantity:
            raise HTTPException(409, "Sold out")
    mine = sum(taken([o for o in others if o.user_id == me.id], now).values())
    if mine + wanted > e.max_per_user:
        raise HTTPException(409, "Too many tickets for one user")
    for o in old:
        o.status = "cancelled"
    order = Order(id=uuid.uuid4(), event_id=e.id, user_id=me.id, created_at=now, status="held",
                  expires_at=now + timedelta(minutes=e.hold_minutes), items=items,
                  code=code.code if code else None, refunded_cents=0)
    db.add(order)
    await db.commit()
    return order_out(order, now)


@router.get("/orders")
async def my_orders(
    db: Db, me: Me, now: Now, event_id: uuid.UUID | None = None,
    status: Literal["held", "paid", "expired", "cancelled", "refunded"] | None = None,
) -> list[dict[str, Any]]:
    q = select(Order).where(Order.user_id == me.id).order_by(Order.seq.desc())
    out = [order_out(o, now) for o in await db.scalars(q)]
    return [o for o in out
            if event_id in (None, o["event_id"]) and status in (None, o["status"])]


async def order_or_404(db: AsyncSession, id: uuid.UUID) -> Order:
    o = await db.scalar(select(Order).where(Order.id == id))
    if o is None:
        raise HTTPException(404, "Order not found")
    return o


@router.get("/orders/{order_id}")
async def get_order(order_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    o = await order_or_404(db, order_id)
    if me.id not in (o.user_id, (await event_or_404(db, o.event_id)).organizer_id):
        raise HTTPException(403, "Not your order")
    return order_out(o, now)


async def own_order(
    db: AsyncSession, id: uuid.UUID, me: User, now: datetime, status: str
) -> Order:
    o = await order_or_404(db, id)
    if o.user_id != me.id:
        raise HTTPException(403, "Not your order")
    if status_at(o, now) != status:
        raise HTTPException(409, f"Order is not {status}")
    return o


@router.post("/orders/{order_id}/pay", dependencies=SERIAL)
async def pay(order_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    o = await own_order(db, order_id, me, now, "held")
    o.status = "paid"
    await db.commit()
    return order_out(o, now)


@router.post("/orders/{order_id}/cancel", dependencies=SERIAL)
async def cancel_order(order_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    o = await own_order(db, order_id, me, now, "held")
    o.status = "cancelled"
    await db.commit()
    return order_out(o, now)


def give_back(o: Order, wanted: dict[str, int], half: bool) -> int:
    """Refund this many tickets of each type. Returns the amount paid back."""
    amount, items = 0, []
    for i in o.items:
        r, n = i["refunded_quantity"], wanted.get(i["ticket_type_id"], 0)
        paid = [half_up(i["total_cents"] * k, i["quantity"]) for k in (r, r + n)]
        worth = paid[1] - paid[0]
        amount += half_up(worth, 2) if half else worth
        items.append({**i, "refunded_quantity": r + n})
    o.items = items
    o.refunded_cents += amount
    if all(left(i) == 0 for i in items):
        o.status = "refunded"
    return amount


@router.post("/orders/{order_id}/refund", dependencies=SERIAL)
async def refund(
    order_id: uuid.UUID, db: Db, me: Me, now: Now, body: RefundIn | None = None
) -> dict[str, Any]:
    o = await own_order(db, order_id, me, now, "paid")
    have = {i["ticket_type_id"]: left(i) for i in o.items}
    wanted = have
    if body and body.items is not None:
        wanted = {str(i.ticket_type_id): i.quantity for i in body.items}
        if not set(wanted) <= set(have):
            raise HTTPException(422, "Not in the order")
        if any(n > have[t] for t, n in wanted.items()):
            raise HTTPException(409, "Not that many tickets left")
    notice = utc((await event_or_404(db, o.event_id)).starts_at) - now
    if notice < timedelta(hours=24):
        raise HTTPException(409, "Too late")
    amount = give_back(o, wanted, half=notice < timedelta(days=7))
    await db.commit()
    return {"amount_cents": amount, "order": order_out(o, now)}


@router.post("/events/{event_id}/cancel", dependencies=SERIAL)
async def cancel_event(event_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    e = await open_event(db, event_id, me)
    if now >= utc(e.starts_at):
        raise HTTPException(409, "Event has started")
    e.cancelled = True
    count = cents = 0
    for o in await orders_of(db, e.id):
        status = status_at(o, now)
        if status == "held":
            o.status = "cancelled"
        elif status == "paid":
            count += 1
            cents += give_back(o, {i["ticket_type_id"]: left(i) for i in o.items}, half=False)
    await db.commit()
    return {"refunded_orders": count, "refunded_cents": cents}


@router.get("/events/{event_id}/sales")
async def sales(event_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    e = await own_event(db, event_id, me)
    rows = {str(t.id): {"ticket_type_id": t.id, "name": t.name, "held": 0, "sold": 0, "refunded": 0}
            for t in await types_of(db, e.id)}
    revenue = 0
    for o in await orders_of(db, e.id):
        status = status_at(o, now)
        if status in ("paid", "refunded"):
            revenue += sum(i["total_cents"] for i in o.items) - o.refunded_cents
        for i in o.items:
            row: dict[str, Any] = rows[i["ticket_type_id"]]
            if status == "held":
                row["held"] += i["quantity"]
            elif status in ("paid", "refunded"):
                row["sold"] += left(i)
                row["refunded"] += i["refunded_quantity"]
    return {"ticket_types": list(rows.values()), "revenue_cents": revenue}
