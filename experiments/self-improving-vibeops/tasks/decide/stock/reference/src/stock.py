"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import date, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User


class Product(Base):
    __tablename__ = "products"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sku: Mapped[str] = mapped_column(String(40))
    sku_key: Mapped[str] = mapped_column(String(120), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    reorder_point: Mapped[int]


class Warehouse(Base):
    __tablename__ = "warehouses"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(300), unique=True)


class Batch(Base):
    __tablename__ = "batches"
    __table_args__ = (UniqueConstraint("product_id", "batch_code"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"), index=True)
    batch_code: Mapped[str] = mapped_column(String(40))
    expires_on: Mapped[date | None]


class Level(Base):
    """Units of a batch in a warehouse."""
    __tablename__ = "stock_levels"
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("batches.id"), primary_key=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("warehouses.id"), primary_key=True)
    quantity: Mapped[int]


class Reservation(Base):
    __tablename__ = "reservations"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"), index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("warehouses.id"), index=True)
    quantity: Mapped[int]
    shipped: Mapped[int] = mapped_column(default=0)
    hold_until: Mapped[date]
    status: Mapped[str] = mapped_column(String(10))  # "open" also when it has lapsed since
    units: Mapped[dict[str, int]] = mapped_column(JSON)  # batch code -> reserved units


class Transfer(Base):
    __tablename__ = "transfers"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"), index=True)
    from_warehouse_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("warehouses.id"))
    to_warehouse_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("warehouses.id"))
    quantity: Mapped[int]
    batch_code: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(10))
    received_quantity: Mapped[int | None]
    units: Mapped[list[dict[str, Any]]] = mapped_column(JSON)


class Movement(Base):
    __tablename__ = "stock_movements"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"), index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("warehouses.id"))
    batch_code: Mapped[str] = mapped_column(String(40))
    date: Mapped[date]
    kind: Mapped[str] = mapped_column(String(20))
    change: Mapped[int]
    balance: Mapped[int]


TABLES = [m.__table__ for m in
          (Product, Warehouse, Batch, Level, Reservation, Transfer, Movement)]


def trimmed(n: int) -> Any:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=n)


Positive = Annotated[int, Field(ge=1)]
BatchCode = Annotated[str, trimmed(40)]


class ProductIn(BaseModel):
    sku: Annotated[str, trimmed(40)]
    name: Annotated[str, trimmed(100)]
    reorder_point: Annotated[int, Field(ge=0)] = 0


class WarehouseIn(BaseModel):
    name: Annotated[str, trimmed(100)]


class ReceiptIn(BaseModel):
    product_id: uuid.UUID
    warehouse_id: uuid.UUID
    batch_code: BatchCode
    quantity: Positive
    expires_on: date | None = None


class ReservationIn(BaseModel):
    product_id: uuid.UUID
    warehouse_id: uuid.UUID
    quantity: Positive
    hold_until: date


class ReservationPatch(BaseModel):
    quantity: Positive | None = None
    hold_until: date | None = None

    @model_validator(mode="after")
    def check(self) -> "ReservationPatch":
        if self.quantity is None and self.hold_until is None:
            raise ValueError("nothing to change")
        return self


class ShipIn(BaseModel):
    quantity: Positive | None = None


class TransferIn(BaseModel):
    product_id: uuid.UUID
    from_warehouse_id: uuid.UUID
    to_warehouse_id: uuid.UUID
    quantity: Positive
    batch_code: BatchCode | None = None

    @model_validator(mode="after")
    def check(self) -> "TransferIn":
        if self.from_warehouse_id == self.to_warehouse_id:
            raise ValueError("same warehouse")
        return self


class ArrivalIn(BaseModel):
    quantity: Annotated[int, Field(ge=0)] | None = None


class AdjustmentIn(BaseModel):
    product_id: uuid.UUID
    warehouse_id: uuid.UUID
    batch_code: BatchCode
    change: int
    reason: Annotated[str, trimmed(200)]

    @model_validator(mode="after")
    def check(self) -> "AdjustmentIn":
        if self.change == 0:
            raise ValueError("no change")
        return self


LOCK = asyncio.Lock()


async def one_at_a_time() -> AsyncIterator[None]:
    """Serialises every request that writes. Enough for one process, which is all the tests use."""
    async with LOCK:
        yield


async def current_day(today: Annotated[date, Query()]) -> date:
    return today


router = APIRouter(tags=["stock"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
Today = Annotated[date, Depends(current_day)]
SERIAL = [Depends(one_at_a_time)]


def pick(row: Any, *names: str) -> dict[str, Any]:
    return {n: getattr(row, n) for n in names}


async def product_or_404(db: AsyncSession, id: uuid.UUID) -> Product:
    p = await db.get(Product, id)
    if p is None:
        raise HTTPException(404, "Product not found")
    return p


async def warehouse_or_404(db: AsyncSession, id: uuid.UUID) -> Warehouse:
    w = await db.get(Warehouse, id)
    if w is None:
        raise HTTPException(404, "Warehouse not found")
    return w


def expired(b: Batch, today: date) -> bool:
    return b.expires_on is not None and b.expires_on < today


async def batches_of(db: AsyncSession, product_id: uuid.UUID) -> dict[str, Batch]:
    """By code, in the order in which they are used."""
    rows = await db.scalars(select(Batch).where(Batch.product_id == product_id))
    ordered = sorted(rows, key=lambda b: (b.expires_on or date.max, b.batch_code))
    return {b.batch_code: b for b in ordered}


def status_on(r: Reservation, today: date) -> str:
    return "lapsed" if r.status == "open" and today > r.hold_until else r.status


async def reserved(
    db: AsyncSession, product_id: uuid.UUID, warehouse_id: uuid.UUID, today: date
) -> dict[str, int]:
    q = select(Reservation).where(Reservation.product_id == product_id,
                                  Reservation.warehouse_id == warehouse_id)
    out: dict[str, int] = {}
    for r in await db.scalars(q):
        if status_on(r, today) == "open":
            for code, n in r.units.items():
                out[code] = out.get(code, 0) + n
    return out


async def levels(
    db: AsyncSession, product_id: uuid.UUID, warehouse_id: uuid.UUID, today: date
) -> list[tuple[Batch, int, int]]:
    """(batch, units on hand, reserved units), in the order in which they are used."""
    held = await reserved(db, product_id, warehouse_id, today)
    out = []
    for b in (await batches_of(db, product_id)).values():
        level = await db.get(Level, (b.id, warehouse_id))
        if level is not None and level.quantity:
            out.append((b, level.quantity, held.get(b.batch_code, 0)))
    return out


async def take(
    db: AsyncSession, product_id: uuid.UUID, warehouse_id: uuid.UUID, quantity: int, today: date,
    only: str | None = None,
) -> dict[str, int]:
    """Choose available units; changes nothing."""
    out: dict[str, int] = {}
    for b, n, held in await levels(db, product_id, warehouse_id, today):
        if expired(b, today) or only not in (None, b.batch_code):
            continue
        used = min(n - held, quantity)
        if used:
            out[b.batch_code] = used
            quantity -= used
    if quantity:
        raise HTTPException(409, "Not enough stock")
    return out


async def move(
    db: AsyncSession, batch: Batch, warehouse_id: uuid.UUID, change: int, kind: str, today: date
) -> int:
    """Change what is on hand and write it down. Returns the new quantity of the batch."""
    level = await db.get(Level, (batch.id, warehouse_id))
    if level is None:
        level = Level(batch_id=batch.id, warehouse_id=warehouse_id, quantity=0)
        db.add(level)
    level.quantity += change
    await db.flush()
    q = (select(func.sum(Level.quantity)).join(Batch, Batch.id == Level.batch_id)
         .where(Batch.product_id == batch.product_id, Level.warehouse_id == warehouse_id))
    db.add(Movement(product_id=batch.product_id, warehouse_id=warehouse_id, date=today, kind=kind,
                    batch_code=batch.batch_code, change=change, balance=await db.scalar(q)))
    await db.flush()
    return level.quantity


def ordered(units: dict[str, int], batches: dict[str, Batch]) -> list[dict[str, Any]]:
    return [{"batch_code": c, "quantity": units[c]} for c in batches if units.get(c)]


@router.post("/products", status_code=201, dependencies=SERIAL)
async def create_product(body: ProductIn, db: Db, me: Me, today: Today) -> dict[str, Any]:
    key = body.sku.lower()
    if await db.scalar(select(Product).where(Product.sku_key == key)):
        raise HTTPException(409, "SKU taken")
    p = Product(id=uuid.uuid4(), sku_key=key, **body.model_dump())
    db.add(p)
    await db.commit()
    return pick(p, "id", "sku", "name", "reorder_point")


@router.get("/products")
async def list_products(db: Db, me: Me, today: Today) -> list[dict[str, Any]]:
    rows = sorted(await db.scalars(select(Product)), key=lambda p: p.sku_key)
    return [pick(p, "id", "sku", "name", "reorder_point") for p in rows]


@router.post("/warehouses", status_code=201, dependencies=SERIAL)
async def create_warehouse(body: WarehouseIn, db: Db, me: Me, today: Today) -> dict[str, Any]:
    key = body.name.lower()
    if await db.scalar(select(Warehouse).where(Warehouse.name_key == key)):
        raise HTTPException(409, "Name taken")
    w = Warehouse(id=uuid.uuid4(), name_key=key, name=body.name)
    db.add(w)
    await db.commit()
    return pick(w, "id", "name")


@router.get("/warehouses")
async def list_warehouses(db: Db, me: Me, today: Today) -> list[dict[str, Any]]:
    rows = sorted(await db.scalars(select(Warehouse)), key=lambda w: w.name_key)
    return [pick(w, "id", "name") for w in rows]


@router.post("/receipts", status_code=201, dependencies=SERIAL)
async def receive_goods(body: ReceiptIn, db: Db, me: Me, today: Today) -> dict[str, Any]:
    await product_or_404(db, body.product_id)
    await warehouse_or_404(db, body.warehouse_id)
    if body.expires_on and body.expires_on < today:
        raise HTTPException(422, "Already expired")
    batch = (await batches_of(db, body.product_id)).get(body.batch_code)
    if batch is None:
        batch = Batch(id=uuid.uuid4(), product_id=body.product_id, batch_code=body.batch_code,
                      expires_on=body.expires_on)
        db.add(batch)
        await db.flush()
    elif batch.expires_on != body.expires_on:
        raise HTTPException(409, "This batch has another expiry date")
    await move(db, batch, body.warehouse_id, body.quantity, "receipt", today)
    await db.commit()
    return body.model_dump()


@router.get("/stock")
async def stock(
    product_id: uuid.UUID, warehouse_id: uuid.UUID, db: Db, me: Me, today: Today
) -> dict[str, Any]:
    await product_or_404(db, product_id)
    await warehouse_or_404(db, warehouse_id)
    rows = await levels(db, product_id, warehouse_id, today)
    return {
        "product_id": product_id, "warehouse_id": warehouse_id,
        "on_hand": sum(n for _, n, _ in rows), "reserved": sum(r for _, _, r in rows),
        "expired": sum(n for b, n, _ in rows if expired(b, today)),
        "available": sum(n - r for b, n, r in rows if not expired(b, today)),
        "batches": [{"batch_code": b.batch_code, "expires_on": b.expires_on, "quantity": n,
                     "reserved": r} for b, n, r in rows],
    }


@router.get("/stock/expiring")
async def expiring(
    days: Annotated[int, Query(ge=0, le=365)], db: Db, me: Me, today: Today
) -> list[dict[str, Any]]:
    q = (select(Level, Batch, Product, Warehouse).join(Batch, Batch.id == Level.batch_id)
         .join(Product, Product.id == Batch.product_id)
         .join(Warehouse, Warehouse.id == Level.warehouse_id).where(Level.quantity > 0))
    rows = [r for r in (await db.execute(q)).all()
            if r[1].expires_on and today <= r[1].expires_on <= today + timedelta(days=days)]
    rows.sort(key=lambda r: (r[1].expires_on, r[2].sku_key, r[3].name_key, r[1].batch_code))
    return [{"product_id": p.id, "sku": p.sku, "warehouse_id": w.id, "warehouse": w.name,
             "batch_code": b.batch_code, "expires_on": b.expires_on, "quantity": level.quantity}
            for level, b, p, w in rows]


async def reservation_out(db: AsyncSession, r: Reservation, today: date) -> dict[str, Any]:
    status = status_on(r, today)
    units = r.units if status == "open" else {}
    return pick(r, "id", "product_id", "warehouse_id", "quantity", "shipped", "hold_until") | {
        "status": status, "allocations": ordered(units, await batches_of(db, r.product_id))}


async def reservation_or_404(db: AsyncSession, id: uuid.UUID) -> Reservation:
    r = await db.scalar(select(Reservation).where(Reservation.id == id))
    if r is None:
        raise HTTPException(404, "Reservation not found")
    return r


async def open_reservation(db: AsyncSession, id: uuid.UUID, today: date) -> Reservation:
    r = await reservation_or_404(db, id)
    if status_on(r, today) != "open":
        raise HTTPException(409, "Reservation is not open")
    return r


@router.post("/reservations", status_code=201, dependencies=SERIAL)
async def reserve(body: ReservationIn, db: Db, me: Me, today: Today) -> dict[str, Any]:
    await product_or_404(db, body.product_id)
    await warehouse_or_404(db, body.warehouse_id)
    if body.hold_until < today:
        raise HTTPException(422, "hold_until is in the past")
    units = await take(db, body.product_id, body.warehouse_id, body.quantity, today)
    r = Reservation(id=uuid.uuid4(), status="open", shipped=0, units=units, **body.model_dump())
    db.add(r)
    await db.commit()
    return await reservation_out(db, r, today)


@router.get("/reservations")
async def list_reservations(
    db: Db, me: Me, today: Today, product_id: uuid.UUID | None = None,
    warehouse_id: uuid.UUID | None = None,
    status: Literal["open", "shipped", "released", "lapsed"] | None = None,
) -> list[dict[str, Any]]:
    if product_id:
        await product_or_404(db, product_id)
    if warehouse_id:
        await warehouse_or_404(db, warehouse_id)
    rows = list(await db.scalars(select(Reservation).order_by(Reservation.seq)))
    return [await reservation_out(db, r, today) for r in rows
            if product_id in (None, r.product_id) and warehouse_id in (None, r.warehouse_id)
            and status in (None, status_on(r, today))]


@router.get("/reservations/{id}")
async def get_reservation(id: uuid.UUID, db: Db, me: Me, today: Today) -> dict[str, Any]:
    return await reservation_out(db, await reservation_or_404(db, id), today)


@router.post("/reservations/{id}/ship", dependencies=SERIAL)
async def ship(
    id: uuid.UUID, db: Db, me: Me, today: Today, body: ShipIn | None = None
) -> dict[str, Any]:
    r = await open_reservation(db, id, today)
    left = sum(r.units.values())
    quantity = body.quantity if body and body.quantity is not None else left
    if quantity > left:
        raise HTTPException(409, "Not that many units reserved")
    r.shipped += quantity
    units, batches = dict(r.units), await batches_of(db, r.product_id)
    for code, b in batches.items():
        n = min(units.get(code, 0), quantity)
        if not n:
            continue
        if expired(b, today):
            raise HTTPException(409, "Batch has expired")
        await move(db, b, r.warehouse_id, -n, "shipment", today)
        units[code] -= n
        quantity -= n
    r.units = {c: n for c, n in units.items() if n}
    if not r.units:
        r.status = "shipped"
    await db.commit()
    return await reservation_out(db, r, today)


@router.patch("/reservations/{id}", dependencies=SERIAL)
async def change_reservation(
    id: uuid.UUID, body: ReservationPatch, db: Db, me: Me, today: Today
) -> dict[str, Any]:
    r = await open_reservation(db, id, today)
    if body.hold_until is not None:
        if body.hold_until < today:
            raise HTTPException(422, "hold_until is in the past")
    if body.quantity is not None:
        if body.quantity <= r.shipped:
            raise HTTPException(409, "More has been shipped")
        units = dict(r.units)
        change = body.quantity - r.quantity
        if change > 0:
            more = await take(db, r.product_id, r.warehouse_id, change, today)
            for code, n in more.items():
                units[code] = units.get(code, 0) + n
        for code in reversed(await batches_of(db, r.product_id)):
            n = min(units.get(code, 0), max(-change, 0))
            if n:
                units[code] -= n
                change += n
        r.units = {c: n for c, n in units.items() if n}
        r.quantity = body.quantity
    if body.hold_until is not None:
        r.hold_until = body.hold_until
    await db.commit()
    return await reservation_out(db, r, today)


@router.post("/reservations/{id}/release", dependencies=SERIAL)
async def release(id: uuid.UUID, db: Db, me: Me, today: Today) -> dict[str, Any]:
    r = await open_reservation(db, id, today)
    r.status = "released"
    await db.commit()
    return await reservation_out(db, r, today)


def transfer_out(t: Transfer) -> dict[str, Any]:
    return pick(t, "id", "product_id", "from_warehouse_id", "to_warehouse_id", "quantity",
                "batch_code", "status", "received_quantity", "units")


@router.post("/transfers", status_code=201, dependencies=SERIAL)
async def create_transfer(body: TransferIn, db: Db, me: Me, today: Today) -> dict[str, Any]:
    await product_or_404(db, body.product_id)
    await warehouse_or_404(db, body.from_warehouse_id)
    await warehouse_or_404(db, body.to_warehouse_id)
    units = await take(db, body.product_id, body.from_warehouse_id, body.quantity, today,
                       only=body.batch_code)
    batches = await batches_of(db, body.product_id)
    t = Transfer(id=uuid.uuid4(), status="in_transit", received_quantity=None,
                 units=ordered(units, batches), **body.model_dump())
    db.add(t)
    for u in t.units:
        await move(db, batches[u["batch_code"]], t.from_warehouse_id, -u["quantity"],
                   "transfer_out", today)
    await db.commit()
    return transfer_out(t)


async def transfer_or_404(db: AsyncSession, id: uuid.UUID) -> Transfer:
    t = await db.get(Transfer, id)
    if t is None:
        raise HTTPException(404, "Transfer not found")
    return t


async def arrive(
    db: AsyncSession, t: Transfer, warehouse_id: uuid.UUID, quantity: int, today: date
) -> None:
    batches = await batches_of(db, t.product_id)
    for u in t.units:
        n = min(u["quantity"], quantity)
        if n:
            await move(db, batches[u["batch_code"]], warehouse_id, n, "transfer_in", today)
            quantity -= n


@router.get("/transfers/{id}")
async def get_transfer(id: uuid.UUID, db: Db, me: Me, today: Today) -> dict[str, Any]:
    return transfer_out(await transfer_or_404(db, id))


@router.post("/transfers/{id}/receive", dependencies=SERIAL)
async def receive_transfer(
    id: uuid.UUID, db: Db, me: Me, today: Today, body: ArrivalIn | None = None
) -> dict[str, Any]:
    t = await transfer_or_404(db, id)
    if t.status != "in_transit":
        raise HTTPException(409, "Not in transit")
    quantity = body.quantity if body and body.quantity is not None else t.quantity
    if quantity > t.quantity:
        raise HTTPException(422, "More than was sent")
    t.status, t.received_quantity = "received", quantity
    await arrive(db, t, t.to_warehouse_id, quantity, today)
    await db.commit()
    return transfer_out(t)


@router.post("/transfers/{id}/cancel", dependencies=SERIAL)
async def cancel_transfer(id: uuid.UUID, db: Db, me: Me, today: Today) -> dict[str, Any]:
    t = await transfer_or_404(db, id)
    if t.status != "in_transit":
        raise HTTPException(409, "Not in transit")
    t.status = "cancelled"
    await arrive(db, t, t.from_warehouse_id, t.quantity, today)
    await db.commit()
    return transfer_out(t)


@router.post("/adjustments", status_code=201, dependencies=SERIAL)
async def adjust(body: AdjustmentIn, db: Db, me: Me, today: Today) -> dict[str, Any]:
    await product_or_404(db, body.product_id)
    await warehouse_or_404(db, body.warehouse_id)
    batch = (await batches_of(db, body.product_id)).get(body.batch_code)
    if batch is None:
        raise HTTPException(404, "Batch not found")
    held = await reserved(db, body.product_id, body.warehouse_id, today)
    quantity = await move(db, batch, body.warehouse_id, body.change, "adjustment", today)
    if quantity < held.get(batch.batch_code, 0):
        raise HTTPException(409, "Not that many units")
    await db.commit()
    return body.model_dump() | {"quantity": quantity}


@router.get("/movements")
async def movements(
    product_id: uuid.UUID, db: Db, me: Me, today: Today, warehouse_id: uuid.UUID | None = None,
    skip: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    await product_or_404(db, product_id)
    q = select(Movement).where(Movement.product_id == product_id).order_by(Movement.seq.desc())
    if warehouse_id:
        await warehouse_or_404(db, warehouse_id)
        q = q.where(Movement.warehouse_id == warehouse_id)
    rows = list(await db.scalars(q))
    return {"total": len(rows), "items": [
        pick(m, "warehouse_id", "batch_code", "date", "kind", "change", "balance")
        for m in rows[skip:skip + limit]]}


@router.get("/reorder")
async def reorder(db: Db, me: Me, today: Today) -> list[dict[str, Any]]:
    warehouses = list(await db.scalars(select(Warehouse)))
    out = []
    for p in sorted(await db.scalars(select(Product)), key=lambda p: p.sku_key):
        available = in_transit = 0
        for w in warehouses:
            for b, n, held in await levels(db, p.id, w.id, today):
                available += 0 if expired(b, today) else n - held
        batches = await batches_of(db, p.id)
        q = select(Transfer).where(Transfer.product_id == p.id, Transfer.status == "in_transit")
        for t in await db.scalars(q):
            in_transit += sum(u["quantity"] for u in t.units
                              if not expired(batches[u["batch_code"]], today))
        missing = p.reorder_point - available - in_transit
        if missing > 0:
            out.append({"product_id": p.id, "sku": p.sku, "available": available,
                        "in_transit": in_transit, "missing": missing})
    return sorted(out, key=lambda r: -r["missing"])
