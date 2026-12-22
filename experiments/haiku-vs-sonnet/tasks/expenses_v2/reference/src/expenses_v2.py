"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import asyncio
import math
import uuid
from collections.abc import AsyncIterator, Iterable
from datetime import date, datetime, timezone
from decimal import Decimal
from fractions import Fraction
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User


def today() -> date:
    return datetime.now(timezone.utc).date()


class Group(Base):
    __tablename__ = "groups"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    currency: Mapped[str] = mapped_column(String(3))
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    closed_through: Mapped[date | None]


class Member(Base):
    __tablename__ = "group_members"
    __table_args__ = (UniqueConstraint("group_id", "user_id"),)
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("groups.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class Expense(Base):
    __tablename__ = "expenses"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("groups.id"))
    spent_on: Mapped[date]
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    version: Mapped[int] = mapped_column(default=1)
    deleted: Mapped[bool] = mapped_column(default=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSON)  # the expense as it is returned


class Version(Base):
    __tablename__ = "expense_versions"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    expense_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("expenses.id"), index=True)
    version: Mapped[int]
    action: Mapped[str] = mapped_column(String(10))
    changed_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    expense: Mapped[Any | None] = mapped_column(JSON(none_as_null=True))


class Settlement(Base):
    __tablename__ = "settlements"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("groups.id"))
    from_user: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    to_user: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    amount_cents: Mapped[int]
    settled_on: Mapped[date]


class Replay(Base):
    __tablename__ = "idempotency_keys"
    __table_args__ = (UniqueConstraint("group_id", "user_id", "endpoint", "key"),)
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("groups.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    endpoint: Mapped[str] = mapped_column(String(20))
    key: Mapped[str] = mapped_column(String(100))
    body: Mapped[Any] = mapped_column(JSON)
    response: Mapped[Any] = mapped_column(JSON)


TABLES = [m.__table__ for m in (Group, Member, Expense, Version, Settlement, Replay)]


class GroupIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


class MemberIn(BaseModel):
    email: str


Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Cents = Annotated[int, Field(gt=0)]


def twice(ids: list[uuid.UUID]) -> bool:
    return len(set(ids)) < len(ids)


class Entry(BaseModel):
    user_id: uuid.UUID
    value: Decimal | None = None


class Item(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    amount_cents: Cents
    user_ids: Annotated[list[uuid.UUID], Field(min_length=1)]

    @model_validator(mode="after")
    def check(self) -> "Item":
        if twice(self.user_ids):
            raise ValueError("user listed twice")
        return self


class Payer(BaseModel):
    user_id: uuid.UUID
    amount_cents: Cents


class Split(BaseModel):
    method: Literal["equal", "shares", "percent", "exact"]
    entries: Annotated[list[Entry], Field(min_length=1)]

    @model_validator(mode="after")
    def check(self) -> "Split":
        values = [e.value for e in self.entries]
        if twice([e.user_id for e in self.entries]):
            raise ValueError("user listed twice")
        if self.method == "equal":
            if any(v is not None for v in values):
                raise ValueError("equal takes no value")
            return self
        for v in values:
            if v is None or v < 0 or (v == 0 and self.method != "exact"):
                raise ValueError("bad value")
            if self.method == "percent" and v * 100 % 1 or self.method != "percent" and v % 1:
                raise ValueError("bad value")
        if self.method == "percent" and sum(v or 0 for v in values) != 100:
            raise ValueError("percentages must add up to 100")
        return self

    def total(self) -> Any:
        """What the parts add up to, where that has to be the amount."""
        return sum(e.value or 0 for e in self.entries) if self.method == "exact" else None

    def parts(self) -> dict[uuid.UUID, Fraction]:
        return {e.user_id: Fraction(1 if e.value is None else e.value) for e in self.entries}


class Bill(BaseModel):
    method: Literal["items"]
    items: Annotated[list[Item], Field(min_length=1)]
    extra_cents: Annotated[int, Field(ge=0)] = 0

    def total(self) -> Any:
        return sum(i.amount_cents for i in self.items) + self.extra_cents

    def parts(self) -> dict[uuid.UUID, Fraction]:
        # The extra is in proportion to the items, so it does not change anyone's part.
        out: dict[uuid.UUID, Fraction] = {}
        for i in self.items:
            for u in i.user_ids:
                out[u] = out.get(u, Fraction(0)) + Fraction(i.amount_cents, len(i.user_ids))
        return out


class ExpenseIn(BaseModel):
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    amount_cents: Cents
    spent_on: date = Field(default_factory=today)
    currency: Currency | None = None
    rate: Annotated[Decimal, Field(gt=0)] | None = None
    paid_by: Annotated[list[Payer], Field(min_length=1)] | None = None
    split: Annotated[Split | Bill, Field(discriminator="method")]

    @model_validator(mode="after")
    def check(self) -> "ExpenseIn":
        if self.split.total() not in (None, self.amount_cents):
            raise ValueError("the split must add up to the amount")
        if self.rate is not None and (not self.rate.is_finite() or self.rate * 1_000_000 % 1):
            raise ValueError("at most 6 decimals")
        if self.paid_by is not None:
            if twice([p.user_id for p in self.paid_by]):
                raise ValueError("payer listed twice")
            if sum(p.amount_cents for p in self.paid_by) != self.amount_cents:
                raise ValueError("payers must add up to the amount")
        return self


class ExpensePut(ExpenseIn):
    version: int


class Revert(BaseModel):
    to_version: int
    version: int


class CloseIn(BaseModel):
    through: date


class SettlementIn(BaseModel):
    from_user: uuid.UUID
    to_user: uuid.UUID
    amount_cents: Annotated[int, Field(gt=0)]
    settled_on: date = Field(default_factory=today)


def apportion(amount: int, parts: dict[uuid.UUID, Fraction]) -> list[dict[str, Any]]:
    total = sum(parts.values())
    exact = [amount * p / total for p in parts.values()]
    cents = [int(x) for x in exact]
    by_loss = sorted(range(len(exact)), key=lambda i: (cents[i] - exact[i], i))
    for i in by_loss[: amount - sum(cents)]:
        cents[i] += 1
    return [{"user_id": str(u), "amount_cents": c} for u, c in zip(parts, cents, strict=True)]


LOCK = asyncio.Lock()


async def one_at_a_time() -> AsyncIterator[None]:
    """Serialises every request that writes. Enough for one process, which is all the tests use."""
    async with LOCK:
        yield


router = APIRouter(prefix="/groups", tags=["groups"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
SERIAL = [Depends(one_at_a_time)]
IdemKey = Annotated[str | None, Header(min_length=1, max_length=100)]


async def member_ids(db: AsyncSession, gid: uuid.UUID) -> list[uuid.UUID]:
    q = select(Member.user_id).where(Member.group_id == gid).order_by(Member.seq)
    return list(await db.scalars(q))


async def load(db: AsyncSession, me: User, gid: uuid.UUID) -> tuple[Group, list[uuid.UUID]]:
    group = await db.get(Group, gid)
    members = await member_ids(db, gid)
    if group is None or me.id not in members:
        raise HTTPException(404, "Group not found")
    return group, members


async def group_out(db: AsyncSession, g: Group) -> dict[str, Any]:
    q = (
        select(User.id, User.email)
        .join(Member, Member.user_id == User.id)
        .where(Member.group_id == g.id)
        .order_by(Member.seq)
    )
    members = [{"user_id": i, "email": e} for i, e in await db.execute(q)]
    return {
        "id": g.id, "name": g.name, "currency": g.currency, "owner_id": g.owner_id,
        "closed_through": g.closed_through,
        "members": members,
    }


def people(data: dict[str, Any]) -> set[uuid.UUID]:
    return {uuid.UUID(x["user_id"]) for x in data["paid_by"] + data["shares"]}


def change_for(uid: uuid.UUID, data: dict[str, Any]) -> int:
    def of(rows: Any) -> int:
        return sum(x["amount_cents"] for x in rows if x["user_id"] == str(uid))

    return of(data["paid_by"]) - of(data["shares"])


def live(gid: uuid.UUID) -> Any:
    return select(Expense).where(Expense.group_id == gid, Expense.deleted.is_(False))


def check_open(g: Group, *days: date) -> None:
    if g.closed_through and min(days) <= g.closed_through:
        raise HTTPException(409, "The books are closed for that day")


def build(
    g: Group, members: list[uuid.UUID], body: ExpenseIn, me: User, eid: uuid.UUID,
    created_by: uuid.UUID, version: int,
) -> dict[str, Any]:
    """Validate against the group and work out the expense as it is returned."""
    currency = body.currency or g.currency
    if (currency == g.currency) != (body.rate is None):
        raise HTTPException(422, "A rate is needed for other currencies only")
    rate = body.rate if body.rate is not None else Decimal(1)
    amount = math.floor(body.amount_cents * Fraction(rate) + Fraction(1, 2))
    if amount == 0:
        raise HTTPException(422, "Worth nothing in the group's currency")
    payers = {p.user_id: Fraction(p.amount_cents) for p in body.paid_by or []} or {
        me.id: Fraction(1)
    }
    parts = body.split.parts()
    if not {*payers, *parts} <= set(members):
        raise HTTPException(422, "Everyone must be a member")
    out: dict[str, Any] = jsonable_encoder({
        "id": eid, "description": body.description, "amount_cents": body.amount_cents,
        "currency": currency, "rate": f"{rate:.6f}", "group_amount_cents": amount,
        "spent_on": body.spent_on, "paid_by": apportion(amount, payers),
        "shares": apportion(amount, parts), "created_by": created_by, "version": version,
    })
    return out


def record(db: AsyncSession, e: Expense, action: str, me: User) -> None:
    db.add(Version(expense_id=e.id, version=e.version, action=action, changed_by=me.id,
                   expense=None if action == "deleted" else e.data))


async def compute_balances(
    db: AsyncSession, gid: uuid.UUID, as_of: date | None = None
) -> dict[uuid.UUID, int]:
    bal = {uid: 0 for uid in await member_ids(db, gid)}

    def add(uid: uuid.UUID, cents: int) -> None:
        bal[uid] = bal.get(uid, 0) + cents

    for e in await db.scalars(live(gid)):
        if as_of is None or e.spent_on <= as_of:
            for uid in people(e.data):
                add(uid, change_for(uid, e.data))
    for s in await db.scalars(select(Settlement).where(Settlement.group_id == gid)):
        if as_of is None or s.settled_on <= as_of:
            add(s.from_user, s.amount_cents)
            add(s.to_user, -s.amount_cents)
    return bal


@router.post("", status_code=201, dependencies=SERIAL)
async def create_group(body: GroupIn, db: Db, me: Me) -> dict[str, Any]:
    g = Group(id=uuid.uuid4(), owner_id=me.id, **body.model_dump())
    db.add(g)
    await db.flush()
    db.add(Member(group_id=g.id, user_id=me.id))
    await db.commit()
    return await group_out(db, g)


@router.get("/{gid}")
async def read_group(gid: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    g, _ = await load(db, me, gid)
    return await group_out(db, g)


@router.post("/{gid}/members", status_code=201, dependencies=SERIAL)
async def add_member(gid: uuid.UUID, body: MemberIn, db: Db, me: Me) -> dict[str, Any]:
    g, members = await load(db, me, gid)
    if g.owner_id != me.id:
        raise HTTPException(403, "Owner only")
    user = await db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user is None:
        raise HTTPException(404, "No such user")
    if user.id in members:
        raise HTTPException(409, "Already a member")
    db.add(Member(group_id=gid, user_id=user.id))
    await db.commit()
    return await group_out(db, g)


@router.delete("/{gid}/members/{uid}", status_code=204, dependencies=SERIAL)
async def remove_member(gid: uuid.UUID, uid: uuid.UUID, db: Db, me: Me) -> Response:
    g, members = await load(db, me, gid)
    if me.id not in (g.owner_id, uid):
        raise HTTPException(403, "Not allowed")
    if uid not in members:
        raise HTTPException(404, "Not a member")
    if uid == g.owner_id:
        raise HTTPException(409, "The owner cannot leave")
    if (await compute_balances(db, gid))[uid] != 0:
        raise HTTPException(409, "Balance is not zero")
    q = select(Member).where(Member.group_id == gid, Member.user_id == uid)
    await db.delete((await db.scalars(q)).one())
    await db.commit()
    return Response(status_code=204)


async def replayed(
    db: AsyncSession, gid: uuid.UUID, me: User, endpoint: str, key: str | None, body: Any
) -> Response | None:
    if key is None:
        return None
    q = select(Replay).where(
        Replay.group_id == gid, Replay.user_id == me.id,
        Replay.endpoint == endpoint, Replay.key == key,
    )
    seen = await db.scalar(q)
    if seen is None:
        return None
    if seen.body != body:
        raise HTTPException(409, "Key used with a different body")
    return JSONResponse(seen.response, 200)


def remember(
    db: AsyncSession, gid: uuid.UUID, me: User, endpoint: str, key: str | None, body: Any, out: Any
) -> None:
    if key is not None:
        db.add(Replay(
            group_id=gid, user_id=me.id, endpoint=endpoint, key=key, body=body,
            response=jsonable_encoder(out),
        ))


@router.post("/{gid}/expenses", status_code=201, dependencies=SERIAL)
async def add_expense(
    gid: uuid.UUID, body: ExpenseIn, db: Db, me: Me, idempotency_key: IdemKey = None
) -> Any:
    g, members = await load(db, me, gid)
    sent = body.model_dump(mode="json", exclude_unset=True)
    if again := await replayed(db, gid, me, "expenses", idempotency_key, sent):
        return again
    eid = uuid.uuid4()
    out = build(g, members, body, me, eid, me.id, 1)
    check_open(g, body.spent_on)
    e = Expense(id=eid, group_id=gid, spent_on=body.spent_on, created_by=me.id, version=1,
                deleted=False, data=out)
    db.add(e)
    record(db, e, "created", me)
    remember(db, gid, me, "expenses", idempotency_key, sent, out)
    await db.commit()
    return out


@router.get("/{gid}/expenses")
async def list_expenses(
    gid: uuid.UUID,
    db: Db,
    me: Me,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    await load(db, me, gid)
    q = (
        live(gid)
        .order_by(Expense.spent_on.desc(), Expense.seq.desc())
    )
    rows = list(await db.scalars(q))
    items = [e.data for e in rows[skip : skip + limit]]
    return {"items": items, "total": len(rows), "skip": skip, "limit": limit}


async def expense_or_404(
    db: AsyncSession, gid: uuid.UUID, eid: uuid.UUID, even_deleted: bool = False
) -> Expense:
    e = await db.scalar(select(Expense).where(Expense.id == eid, Expense.group_id == gid))
    if e is None or (e.deleted and not even_deleted):
        raise HTTPException(404, "Expense not found")
    return e


def check_can_change(e: Expense, g: Group, me: User) -> None:
    if me.id not in (e.created_by, g.owner_id):
        raise HTTPException(403, "Not allowed")


def check_present(members: list[uuid.UUID], involved: Iterable[uuid.UUID]) -> None:
    if not set(involved) <= set(members):
        raise HTTPException(409, "Someone involved has left the group")


@router.get("/{gid}/expenses/{eid}")
async def read_expense(gid: uuid.UUID, eid: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    await load(db, me, gid)
    return (await expense_or_404(db, gid, eid)).data


@router.put("/{gid}/expenses/{eid}", dependencies=SERIAL)
async def replace_expense(
    gid: uuid.UUID, eid: uuid.UUID, body: ExpensePut, db: Db, me: Me
) -> dict[str, Any]:
    g, members = await load(db, me, gid)
    e = await expense_or_404(db, gid, eid)
    check_can_change(e, g, me)
    check_present(members, people(e.data))
    if body.version != e.version:
        raise HTTPException(409, "Version is out of date")
    out = build(g, members, body, me, e.id, e.created_by, e.version + 1)
    check_open(g, e.spent_on, body.spent_on)
    e.spent_on, e.version, e.data = body.spent_on, e.version + 1, out
    record(db, e, "replaced", me)
    await db.commit()
    return out


@router.delete("/{gid}/expenses/{eid}", status_code=204, dependencies=SERIAL)
async def delete_expense(gid: uuid.UUID, eid: uuid.UUID, db: Db, me: Me) -> Response:
    g, members = await load(db, me, gid)
    e = await expense_or_404(db, gid, eid)
    check_can_change(e, g, me)
    check_present(members, people(e.data))
    check_open(g, e.spent_on)
    e.deleted, e.version = True, e.version + 1
    record(db, e, "deleted", me)
    await db.commit()
    return Response(status_code=204)


async def versions(db: AsyncSession, eid: uuid.UUID) -> list[Version]:
    q = select(Version).where(Version.expense_id == eid).order_by(Version.version)
    return list(await db.scalars(q))


@router.get("/{gid}/expenses/{eid}/history")
async def history(gid: uuid.UUID, eid: uuid.UUID, db: Db, me: Me) -> list[dict[str, Any]]:
    await load(db, me, gid)
    e = await expense_or_404(db, gid, eid, even_deleted=True)
    names = ("version", "action", "changed_by", "expense")
    return [{n: getattr(v, n) for n in names} for v in await versions(db, e.id)]


@router.post("/{gid}/expenses/{eid}/revert", dependencies=SERIAL)
async def revert(
    gid: uuid.UUID, eid: uuid.UUID, body: Revert, db: Db, me: Me
) -> dict[str, Any]:
    g, members = await load(db, me, gid)
    e = await expense_or_404(db, gid, eid, even_deleted=True)
    check_can_change(e, g, me)
    if body.version != e.version:
        raise HTTPException(409, "Version is out of date")
    old = {v.version: v.expense for v in await versions(db, e.id)}.get(body.to_version)
    if old is None or body.to_version == e.version:
        raise HTTPException(422, "Can't revert to that version")
    now_involved = set() if e.deleted else people(e.data)
    check_present(members, now_involved | people(old))
    day = date.fromisoformat(old["spent_on"])
    check_open(g, day, *([] if e.deleted else [e.spent_on]))
    e.version, e.deleted, e.spent_on = e.version + 1, False, day
    e.data = {**old, "version": e.version}
    record(db, e, "reverted", me)
    await db.commit()
    return e.data


@router.post("/{gid}/close", dependencies=SERIAL)
async def close_books(gid: uuid.UUID, body: CloseIn, db: Db, me: Me) -> dict[str, Any]:
    g, _ = await load(db, me, gid)
    if g.owner_id != me.id:
        raise HTTPException(403, "Owner only")
    if body.through >= today():
        raise HTTPException(422, "Must be before today")
    if g.closed_through and body.through <= g.closed_through:
        raise HTTPException(409, "Already closed")
    g.closed_through = body.through
    await db.commit()
    return await group_out(db, g)


@router.post("/{gid}/settlements", status_code=201, dependencies=SERIAL)
async def settle(
    gid: uuid.UUID, body: SettlementIn, db: Db, me: Me, idempotency_key: IdemKey = None
) -> Any:
    g, members = await load(db, me, gid)
    sent = body.model_dump(mode="json", exclude_unset=True)
    if again := await replayed(db, gid, me, "settlements", idempotency_key, sent):
        return again
    if body.from_user == body.to_user or not {body.from_user, body.to_user} <= set(members):
        raise HTTPException(422, "Must be two different members")
    if me.id not in (body.from_user, body.to_user):
        raise HTTPException(403, "Not your settlement")
    check_open(g, body.settled_on)
    bal = await compute_balances(db, gid)
    if body.amount_cents > min(-bal[body.from_user], bal[body.to_user]):
        raise HTTPException(409, "More than is owed")
    s = Settlement(id=uuid.uuid4(), group_id=gid, **body.model_dump())
    db.add(s)
    out = {"id": s.id, **body.model_dump()}
    remember(db, gid, me, "settlements", idempotency_key, sent, out)
    await db.commit()
    return out


@router.get("/{gid}/balances")
async def balances(gid: uuid.UUID, db: Db, me: Me, as_of: date | None = None) -> dict[str, Any]:
    _, members = await load(db, me, gid)
    bal = await compute_balances(db, gid, as_of)
    left = {uid: bal[uid] for uid in members}
    transfers = []
    while True:
        debtor = min(left, key=lambda u: left[u])  # first joined wins ties
        creditor = max(left, key=lambda u: left[u])
        cents = min(-left[debtor], left[creditor])
        if cents <= 0:
            break
        left[debtor] += cents
        left[creditor] -= cents
        transfers.append({"from_user": debtor, "to_user": creditor, "amount_cents": cents})
    return {
        "balances": [{"user_id": u, "balance_cents": bal[u]} for u in members],
        "transfers": transfers,
    }


@router.get("/{gid}/statement")
async def statement(
    gid: uuid.UUID,
    user_id: uuid.UUID,
    start: Annotated[date, Query(alias="from")],
    end: Annotated[date, Query(alias="to")],
    db: Db,
    me: Me,
) -> dict[str, Any]:
    _, members = await load(db, me, gid)
    if start > end:
        raise HTTPException(422, "from is after to")
    if user_id not in members:
        raise HTTPException(404, "Not a member")
    rows = [
        (e.spent_on, "expense", e.seq, e.id, change_for(user_id, e.data))
        for e in await db.scalars(live(gid)) if user_id in people(e.data)
    ]
    for s in await db.scalars(select(Settlement).where(Settlement.group_id == gid)):
        if user_id in (s.from_user, s.to_user):
            sign = 1 if user_id == s.from_user else -1
            rows.append((s.settled_on, "settlement", s.seq, s.id, sign * s.amount_cents))
    opening = balance = sum(r[4] for r in rows if r[0] < start)
    lines = []
    for day, kind, _, id, change in sorted(r for r in rows if start <= r[0] <= end):
        balance += change
        lines.append({"date": day, "kind": kind, "id": id, "change_cents": change,
                      "balance_cents": balance})
    return {"opening_cents": opening, "lines": lines, "closing_cents": balance}
