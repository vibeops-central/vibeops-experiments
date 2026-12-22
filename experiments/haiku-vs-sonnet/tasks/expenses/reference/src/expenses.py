"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import uuid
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
    description: Mapped[str] = mapped_column(String(200))
    amount_cents: Mapped[int]
    spent_on: Mapped[date]
    paid_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    version: Mapped[int] = mapped_column(default=1)
    shares: Mapped[list[Any]] = mapped_column(JSON)


class Settlement(Base):
    __tablename__ = "settlements"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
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


TABLES = [m.__table__ for m in (Group, Member, Expense, Settlement, Replay)]


class GroupIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


class MemberIn(BaseModel):
    email: str


class Entry(BaseModel):
    user_id: uuid.UUID
    value: Decimal | None = None


class Split(BaseModel):
    method: Literal["equal", "shares", "percent", "exact"]
    entries: Annotated[list[Entry], Field(min_length=1)]

    @model_validator(mode="after")
    def check(self) -> "Split":
        values = [e.value for e in self.entries]
        if len({e.user_id for e in self.entries}) < len(self.entries):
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


class ExpenseIn(BaseModel):
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    amount_cents: Annotated[int, Field(gt=0)]
    spent_on: date = Field(default_factory=today)
    paid_by: uuid.UUID | None = None
    split: Split

    @model_validator(mode="after")
    def check(self) -> "ExpenseIn":
        if self.split.method == "exact":
            if sum(e.value or 0 for e in self.split.entries) != self.amount_cents:
                raise ValueError("values must add up to the amount")
        return self


class ExpensePut(ExpenseIn):
    version: int


class SettlementIn(BaseModel):
    from_user: uuid.UUID
    to_user: uuid.UUID
    amount_cents: Annotated[int, Field(gt=0)]
    settled_on: date = Field(default_factory=today)


def split_cents(amount: int, split: Split) -> list[dict[str, Any]]:
    weights = [Fraction(1 if e.value is None else e.value) for e in split.entries]
    exact = [amount * w / sum(weights) for w in weights]
    cents = [int(x) for x in exact]
    by_loss = sorted(range(len(exact)), key=lambda i: (cents[i] - exact[i], i))
    for i in by_loss[: amount - sum(cents)]:
        cents[i] += 1
    return [
        {"user_id": str(e.user_id), "amount_cents": c}
        for e, c in zip(split.entries, cents, strict=True)
    ]


router = APIRouter(prefix="/groups", tags=["groups"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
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
        "members": members,
    }


def expense_out(e: Expense) -> dict[str, Any]:
    names = (
        "id", "description", "amount_cents", "spent_on", "paid_by", "created_by", "version",
        "shares",
    )
    return {n: getattr(e, n) for n in names}


async def compute_balances(
    db: AsyncSession, gid: uuid.UUID, as_of: date | None = None
) -> dict[uuid.UUID, int]:
    bal = {uid: 0 for uid in await member_ids(db, gid)}

    def add(uid: uuid.UUID, cents: int) -> None:
        bal[uid] = bal.get(uid, 0) + cents

    for e in await db.scalars(select(Expense).where(Expense.group_id == gid)):
        if as_of is None or e.spent_on <= as_of:
            add(e.paid_by, e.amount_cents)
            for s in e.shares:
                add(uuid.UUID(s["user_id"]), -s["amount_cents"])
    for s in await db.scalars(select(Settlement).where(Settlement.group_id == gid)):
        if as_of is None or s.settled_on <= as_of:
            add(s.from_user, s.amount_cents)
            add(s.to_user, -s.amount_cents)
    return bal


@router.post("", status_code=201)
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


@router.post("/{gid}/members", status_code=201)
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


@router.delete("/{gid}/members/{uid}", status_code=204)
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


def check_people(body: ExpenseIn, payer: uuid.UUID, members: list[uuid.UUID]) -> None:
    if not {payer, *(e.user_id for e in body.split.entries)} <= set(members):
        raise HTTPException(422, "Payer and entries must be members")


@router.post("/{gid}/expenses", status_code=201)
async def add_expense(
    gid: uuid.UUID, body: ExpenseIn, db: Db, me: Me, idempotency_key: IdemKey = None
) -> Any:
    _, members = await load(db, me, gid)
    sent = body.model_dump(mode="json", exclude_unset=True)
    if again := await replayed(db, gid, me, "expenses", idempotency_key, sent):
        return again
    payer = body.paid_by or me.id
    check_people(body, payer, members)
    e = Expense(
        id=uuid.uuid4(), group_id=gid, description=body.description,
        amount_cents=body.amount_cents, spent_on=body.spent_on, paid_by=payer,
        created_by=me.id, version=1, shares=split_cents(body.amount_cents, body.split),
    )
    db.add(e)
    out = expense_out(e)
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
        select(Expense).where(Expense.group_id == gid)
        .order_by(Expense.spent_on.desc(), Expense.seq.desc())
    )
    rows = list(await db.scalars(q))
    items = [expense_out(e) for e in rows[skip : skip + limit]]
    return {"items": items, "total": len(rows), "skip": skip, "limit": limit}


async def expense_or_404(db: AsyncSession, gid: uuid.UUID, eid: uuid.UUID) -> Expense:
    e = await db.scalar(select(Expense).where(Expense.id == eid, Expense.group_id == gid))
    if e is None:
        raise HTTPException(404, "Expense not found")
    return e


def check_can_change(e: Expense, g: Group, me: User, members: list[uuid.UUID]) -> None:
    if me.id not in (e.created_by, g.owner_id):
        raise HTTPException(403, "Not allowed")
    if not {e.paid_by, *(uuid.UUID(s["user_id"]) for s in e.shares)} <= set(members):
        raise HTTPException(409, "Someone involved has left the group")


@router.get("/{gid}/expenses/{eid}")
async def read_expense(gid: uuid.UUID, eid: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    await load(db, me, gid)
    return expense_out(await expense_or_404(db, gid, eid))


@router.put("/{gid}/expenses/{eid}")
async def replace_expense(
    gid: uuid.UUID, eid: uuid.UUID, body: ExpensePut, db: Db, me: Me
) -> dict[str, Any]:
    g, members = await load(db, me, gid)
    e = await expense_or_404(db, gid, eid)
    check_can_change(e, g, me, members)
    if body.version != e.version:
        raise HTTPException(409, "Version is out of date")
    payer = body.paid_by or me.id
    check_people(body, payer, members)
    e.description, e.amount_cents = body.description, body.amount_cents
    e.spent_on, e.paid_by = body.spent_on, payer
    e.shares = split_cents(body.amount_cents, body.split)
    e.version += 1
    await db.commit()
    return expense_out(e)


@router.delete("/{gid}/expenses/{eid}", status_code=204)
async def delete_expense(gid: uuid.UUID, eid: uuid.UUID, db: Db, me: Me) -> Response:
    g, members = await load(db, me, gid)
    e = await expense_or_404(db, gid, eid)
    check_can_change(e, g, me, members)
    await db.delete(e)
    await db.commit()
    return Response(status_code=204)


@router.post("/{gid}/settlements", status_code=201)
async def settle(
    gid: uuid.UUID, body: SettlementIn, db: Db, me: Me, idempotency_key: IdemKey = None
) -> Any:
    _, members = await load(db, me, gid)
    sent = body.model_dump(mode="json", exclude_unset=True)
    if again := await replayed(db, gid, me, "settlements", idempotency_key, sent):
        return again
    if body.from_user == body.to_user or not {body.from_user, body.to_user} <= set(members):
        raise HTTPException(422, "Must be two different members")
    if me.id not in (body.from_user, body.to_user):
        raise HTTPException(403, "Not your settlement")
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
