"""Reference solution. One module on purpose: it exists to validate the hidden tests.

The whole board is one JSON document, so a change is a pair of documents and undo is a swap.
"""
import asyncio
import copy
import uuid
from collections import Counter
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User

State = dict[str, Any]


class Board(Base):
    __tablename__ = "boards"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    revision: Mapped[int] = mapped_column(default=0)
    state: Mapped[State] = mapped_column(JSON)


class Member(Base):
    __tablename__ = "board_members"
    __table_args__ = (UniqueConstraint("board_id", "user_id"),)
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    board_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("boards.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class Item(Base):
    """Which board a task or column id belongs to; stays when the item is deleted."""

    __tablename__ = "board_items"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    board_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("boards.id"))


class Change(Base):
    __tablename__ = "board_changes"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    board_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("boards.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    before: Mapped[State] = mapped_column(JSON)
    after: Mapped[State] = mapped_column(JSON)
    undone: Mapped[bool] = mapped_column(default=False)


class Activity(Base):
    __tablename__ = "board_activity"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    board_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("boards.id"), index=True)
    revision: Mapped[int]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(10))


TABLES = [m.__table__ for m in (Board, Member, Item, Change, Activity)]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
ColumnName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Limit = Annotated[int, Field(ge=1)] | None


class ColumnIn(BaseModel):
    name: ColumnName
    limit: Limit = None


class BoardIn(BaseModel):
    name: Name
    columns: Annotated[list[ColumnIn], Field(min_length=2, max_length=10)]
    person_limit: Limit = None

    @model_validator(mode="after")
    def check(self) -> "BoardIn":
        if len({c.name.lower() for c in self.columns}) < len(self.columns):
            raise ValueError("column names must differ")
        return self


class Patch(BaseModel):
    """Fields may be left out; those in `required` may not be null."""

    @model_validator(mode="after")
    def check(self) -> "Patch":
        for f in ("name", "title", "estimate"):
            if f in self.model_fields_set and getattr(self, f) is None:
                raise ValueError(f"{f} can't be null")
        return self


class BoardPatch(Patch):
    name: Name | None = None
    person_limit: Limit = None


class ColumnPatch(Patch):
    name: ColumnName | None = None
    limit: Limit = None


class ColumnAdd(ColumnIn):
    index: int


class MemberIn(BaseModel):
    email: str


class TaskPatch(Patch):
    title: Title | None = None
    description: Annotated[str, Field(max_length=2000)] | None = None
    assignee_id: uuid.UUID | None = None
    estimate: Annotated[int, Field(ge=0, le=1000)] | None = None


class TaskIn(BaseModel):
    title: Title
    description: Annotated[str, Field(max_length=2000)] | None = None
    assignee_id: uuid.UUID | None = None
    estimate: Annotated[int, Field(ge=0, le=1000)] = 0
    column_id: uuid.UUID | None = None
    position: int | None = None


class Move(BaseModel):
    column_id: uuid.UUID
    position: int | None = None


class BulkMove(Move):
    task_id: uuid.UUID


class Moves(BaseModel):
    moves: Annotated[list[BulkMove], Field(min_length=1, max_length=50)]


class DependencyIn(BaseModel):
    depends_on_id: uuid.UUID


# --- the board as a document: {name, person_limit, columns: [{id, name, limit, tasks: [id]}],
#     tasks: [{id, title, description, assignee_id, estimate, depends_on: [id]}]} by creation

def find(items: list[State], id: Any, status: int = 404) -> State:
    for x in items:
        if x["id"] == str(id):
            return x
    raise HTTPException(status, "Not found on this board")


def done(state: State) -> set[str]:
    return set(state["columns"][-1]["tasks"])


def place(state: State, task_id: str, column_id: Any, position: int | None) -> None:
    """Take a task out of its column, if it is in one, and put it in its new place."""
    target = find(state["columns"], column_id, 422)
    for c in state["columns"]:
        if task_id in c["tasks"]:
            c["tasks"].remove(task_id)
    end = len(target["tasks"])
    at = end if position is None else position
    if not 0 <= at <= end:
        raise HTTPException(422, "No such position")
    target["tasks"].insert(at, task_id)


def in_progress(state: State) -> Counter[str]:
    who = {t["id"]: t["assignee_id"] for t in state["tasks"]}
    return Counter(who[t] for c in state["columns"][1:-1] for t in c["tasks"] if who[t])


def check_rules(before: State, after: State) -> None:
    had = {c["id"]: len(c["tasks"]) for c in before["columns"]}
    for c in after["columns"]:
        if c["limit"] and len(c["tasks"]) > max(c["limit"], had.get(c["id"], 0)):
            raise HTTPException(409, f"Column {c['name']} is full")
    busy = in_progress(before)
    if after["person_limit"]:
        for who, n in in_progress(after).items():
            if n > max(after["person_limit"], busy[who]):
                raise HTTPException(409, "Too many tasks in progress for this person")
    finished = done(after)
    for t in after["tasks"]:
        if t["id"] in finished and not set(t["depends_on"]) <= finished:
            raise HTTPException(409, "A done task can't depend on one that is not done")


def reaches(state: State, start: str, goal: str) -> bool:
    deps = {t["id"]: t["depends_on"] for t in state["tasks"]}
    todo, seen = [start], set()
    while todo:
        x = todo.pop()
        if x == goal:
            return True
        if x not in seen:
            seen.add(x)
            todo += deps[x]
    return False


def task_out(board: Board, id: str) -> dict[str, Any]:
    state = board.state
    t = find(state["tasks"], id)
    column = next(c for c in state["columns"] if id in c["tasks"])
    return t | {
        "board_id": board.id, "column_id": column["id"], "position": column["tasks"].index(id),
        "blocks": [x["id"] for x in state["tasks"] if id in x["depends_on"]],
        "is_blocked": not set(t["depends_on"]) <= done(state),
    }


async def board_out(db: AsyncSession, b: Board) -> dict[str, Any]:
    q = select(User.id, User.email).join(Member, Member.user_id == User.id).where(
        Member.board_id == b.id).order_by(Member.seq)
    return {
        "id": b.id, "owner_id": b.owner_id, "revision": b.revision, "name": b.state["name"],
        "person_limit": b.state["person_limit"],
        "members": [{"user_id": i, "email": e} for i, e in (await db.execute(q)).all()],
        "columns": [{"id": c["id"], "name": c["name"], "limit": c["limit"],
                     "tasks": [task_out(b, t) for t in c["tasks"]]} for c in b.state["columns"]],
    }


LOCK = asyncio.Lock()


async def one_at_a_time() -> AsyncIterator[None]:
    """Serialises every request that writes. Enough for one process, which is all the tests use."""
    async with LOCK:
        yield


router = APIRouter(tags=["boards"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
SERIAL = [Depends(one_at_a_time)]


async def is_member(db: AsyncSession, board_id: uuid.UUID, user_id: Any) -> bool:
    q = select(Member.seq).where(Member.board_id == board_id, Member.user_id == user_id)
    return await db.scalar(q) is not None


async def open_board(db: AsyncSession, me: User, id: uuid.UUID, owner: bool = False) -> Board:
    board = await db.scalar(select(Board).where(Board.id == id))
    if board is None or not await is_member(db, id, me.id):
        raise HTTPException(404, "Board not found")
    if owner and board.owner_id != me.id:
        raise HTTPException(403, "Owner only")
    return board


async def open_item(
    db: AsyncSession, me: User, id: uuid.UUID, kind: str, owner: bool = False
) -> Board:
    """The board that has this task or column at present."""
    item = await db.get(Item, str(id))
    if item is None:
        raise HTTPException(404, "Not found")
    board = await open_board(db, me, item.board_id)
    find(board.state[kind], id)
    return await open_board(db, me, item.board_id, owner)


def expect(board: Board, revision: int | None) -> State:
    """A copy of the present state to work on."""
    if revision is not None and revision != board.revision:
        raise HTTPException(409, "The board has changed")
    return copy.deepcopy(board.state)


def log(db: AsyncSession, board: Board, me: User, action: str) -> None:
    board.revision += 1
    db.add(Activity(board_id=board.id, revision=board.revision, user_id=me.id, action=action))


async def save(db: AsyncSession, board: Board, me: User, new: State) -> None:
    check_rules(board.state, new)
    if new == board.state:
        return
    await db.execute(delete(Change).where(Change.board_id == board.id, Change.undone.is_(True)))
    db.add(Change(board_id=board.id, user_id=me.id, before=board.state, after=new, undone=False))
    board.state = new
    log(db, board, me, "change")
    await db.commit()


@router.post("/boards", status_code=201, dependencies=SERIAL)
async def create_board(body: BoardIn, db: Db, me: Me) -> dict[str, Any]:
    columns = [{"id": str(uuid.uuid4()), "name": c.name, "limit": c.limit, "tasks": []}
               for c in body.columns]
    board = Board(id=uuid.uuid4(), owner_id=me.id, revision=0, state={
        "name": body.name, "person_limit": body.person_limit, "columns": columns, "tasks": []})
    db.add(board)
    await db.flush()
    db.add(Member(board_id=board.id, user_id=me.id))
    db.add_all([Item(id=c["id"], board_id=board.id) for c in columns])
    await db.commit()
    return await board_out(db, board)


@router.get("/boards")
async def list_boards(db: Db, me: Me) -> list[dict[str, Any]]:
    q = select(Board).join(Member, Member.board_id == Board.id).where(Member.user_id == me.id)
    return [{"id": b.id, "name": b.state["name"]} for b in await db.scalars(q.order_by(Board.seq))]


@router.get("/boards/{id}")
async def get_board(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    return await board_out(db, await open_board(db, me, id))


@router.patch("/boards/{id}", dependencies=SERIAL)
async def update_board(id: uuid.UUID, body: BoardPatch, db: Db, me: Me, revision: int | None = None
                       ) -> dict[str, Any]:
    board = await open_board(db, me, id, owner=True)
    await save(db, board, me, expect(board, revision) | body.model_dump(exclude_unset=True))
    return await board_out(db, board)


@router.post("/boards/{id}/members", status_code=201, dependencies=SERIAL)
async def add_member(id: uuid.UUID, body: MemberIn, db: Db, me: Me) -> dict[str, Any]:
    board = await open_board(db, me, id, owner=True)
    user = await db.scalar(select(User).where(func.lower(User.email) == body.email.strip().lower()))
    if user is None:
        raise HTTPException(404, "User not found")
    if await is_member(db, id, user.id):
        raise HTTPException(409, "Already a member")
    db.add(Member(board_id=id, user_id=user.id))
    await db.commit()
    return await board_out(db, board)


@router.delete("/boards/{id}/members/{user_id}", status_code=204, dependencies=SERIAL)
async def remove_member(id: uuid.UUID, user_id: uuid.UUID, db: Db, me: Me) -> Response:
    board = await open_board(db, me, id, owner=True)
    if not await is_member(db, id, user_id):
        raise HTTPException(404, "Not a member")
    if user_id == board.owner_id:
        raise HTTPException(409, "The owner can't be removed")
    state = copy.deepcopy(board.state)
    for t in state["tasks"]:
        if t["assignee_id"] == str(user_id):
            t["assignee_id"] = None
    board.state = state
    await db.execute(delete(Change).where(Change.board_id == id))
    await db.execute(delete(Member).where(Member.board_id == id, Member.user_id == user_id))
    await db.commit()
    return Response(status_code=204)


async def check_assignee(db: AsyncSession, board: Board, user_id: uuid.UUID | None) -> None:
    if user_id and not await is_member(db, board.id, user_id):
        raise HTTPException(422, "The assignee must be a member")


@router.post("/boards/{id}/tasks", status_code=201, dependencies=SERIAL)
async def create_task(id: uuid.UUID, body: TaskIn, db: Db, me: Me, revision: int | None = None
                      ) -> dict[str, Any]:
    board = await open_board(db, me, id)
    state = expect(board, revision)
    await check_assignee(db, board, body.assignee_id)
    task_id = str(uuid.uuid4())
    fields = body.model_dump(mode="json", include={"title", "description", "assignee_id", "estimate"})
    state["tasks"].append({"id": task_id, **fields, "depends_on": []})
    place(state, task_id, body.column_id or state["columns"][0]["id"], body.position)
    db.add(Item(id=task_id, board_id=board.id))
    await save(db, board, me, state)
    return task_out(board, task_id)


@router.get("/tasks/{id}")
async def get_task(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    return task_out(await open_item(db, me, id, "tasks"), str(id))


@router.patch("/tasks/{id}", dependencies=SERIAL)
async def update_task(id: uuid.UUID, body: TaskPatch, db: Db, me: Me, revision: int | None = None
                      ) -> dict[str, Any]:
    board = await open_item(db, me, id, "tasks")
    state = expect(board, revision)
    await check_assignee(db, board, body.assignee_id)
    find(state["tasks"], id).update(body.model_dump(mode="json", exclude_unset=True))
    await save(db, board, me, state)
    return task_out(board, str(id))


@router.post("/tasks/{id}/move", dependencies=SERIAL)
async def move_task(id: uuid.UUID, body: Move, db: Db, me: Me, revision: int | None = None
                    ) -> dict[str, Any]:
    board = await open_item(db, me, id, "tasks")
    state = expect(board, revision)
    place(state, str(id), body.column_id, body.position)
    await save(db, board, me, state)
    return task_out(board, str(id))


@router.delete("/tasks/{id}", status_code=204, dependencies=SERIAL)
async def delete_task(id: uuid.UUID, db: Db, me: Me, revision: int | None = None) -> Response:
    board = await open_item(db, me, id, "tasks")
    state, gone = expect(board, revision), str(id)
    state["tasks"] = [t for t in state["tasks"] if t["id"] != gone]
    for x in state["tasks"]:
        x["depends_on"] = [d for d in x["depends_on"] if d != gone]
    for c in state["columns"]:
        c["tasks"] = [t for t in c["tasks"] if t != gone]
    await save(db, board, me, state)
    return Response(status_code=204)


@router.post("/boards/{id}/moves", dependencies=SERIAL)
async def move_tasks(id: uuid.UUID, body: Moves, db: Db, me: Me, revision: int | None = None
                     ) -> dict[str, Any]:
    board = await open_board(db, me, id)
    state = expect(board, revision)
    for m in body.moves:
        find(state["tasks"], m.task_id, 422)
        place(state, str(m.task_id), m.column_id, m.position)
    await save(db, board, me, state)
    return await board_out(db, board)


@router.post("/tasks/{id}/dependencies", status_code=201, dependencies=SERIAL)
async def add_dependency(id: uuid.UUID, body: DependencyIn, db: Db, me: Me,
                         revision: int | None = None) -> dict[str, Any]:
    board = await open_item(db, me, id, "tasks")
    state, other = expect(board, revision), str(body.depends_on_id)
    task = find(state["tasks"], id)
    find(state["tasks"], other, 422)
    if other == str(id):
        raise HTTPException(422, "A task can't depend on itself")
    if other in task["depends_on"]:
        raise HTTPException(409, "Already there")
    if reaches(state, other, str(id)):
        raise HTTPException(409, "This would close a circle")
    task["depends_on"].append(other)
    await save(db, board, me, state)
    return task_out(board, str(id))


@router.delete("/tasks/{id}/dependencies/{other}", status_code=204, dependencies=SERIAL)
async def remove_dependency(id: uuid.UUID, other: uuid.UUID, db: Db, me: Me,
                            revision: int | None = None) -> Response:
    board = await open_item(db, me, id, "tasks")
    state = expect(board, revision)
    task = find(state["tasks"], id)
    if str(other) not in task["depends_on"]:
        raise HTTPException(404, "No such dependency")
    task["depends_on"].remove(str(other))
    await save(db, board, me, state)
    return Response(status_code=204)


def check_column_name(state: State, name: str, id: str | None = None) -> None:
    if any(c["name"].lower() == name.lower() and c["id"] != id for c in state["columns"]):
        raise HTTPException(409, "Column name taken")


@router.post("/boards/{id}/columns", status_code=201, dependencies=SERIAL)
async def add_column(id: uuid.UUID, body: ColumnAdd, db: Db, me: Me, revision: int | None = None
                     ) -> dict[str, Any]:
    board = await open_board(db, me, id, owner=True)
    state = expect(board, revision)
    if not 1 <= body.index <= len(state["columns"]) - 1:
        raise HTTPException(422, "Bad index")
    if len(state["columns"]) >= 10:
        raise HTTPException(409, "Too many columns")
    check_column_name(state, body.name)
    new = {"id": str(uuid.uuid4()), "name": body.name, "limit": body.limit, "tasks": []}
    state["columns"].insert(body.index, new)
    db.add(Item(id=new["id"], board_id=board.id))
    await save(db, board, me, state)
    return await board_out(db, board)


@router.patch("/columns/{id}", dependencies=SERIAL)
async def update_column(id: uuid.UUID, body: ColumnPatch, db: Db, me: Me,
                        revision: int | None = None) -> dict[str, Any]:
    board = await open_item(db, me, id, "columns", owner=True)
    state = expect(board, revision)
    if body.name:
        check_column_name(state, body.name, str(id))
    find(state["columns"], id).update(body.model_dump(exclude_unset=True))
    await save(db, board, me, state)
    return await board_out(db, board)


@router.delete("/columns/{id}", dependencies=SERIAL)
async def delete_column(id: uuid.UUID, db: Db, me: Me, move_to: uuid.UUID | None = None,
                        revision: int | None = None) -> dict[str, Any]:
    board = await open_item(db, me, id, "columns", owner=True)
    state = expect(board, revision)
    column = find(state["columns"], id)
    if column is state["columns"][0] or column is state["columns"][-1]:
        raise HTTPException(409, "The first and last column can't be deleted")
    if move_to == id or (move_to is None and column["tasks"]):
        raise HTTPException(422, "Where should the tasks go?")
    if move_to:
        find(state["columns"], move_to, 422)["tasks"] += column["tasks"]
    state["columns"].remove(column)
    await save(db, board, me, state)
    return await board_out(db, board)


async def step(db: AsyncSession, board: Board, me: User, redo: bool) -> dict[str, Any]:
    q = select(Change).where(Change.board_id == board.id, Change.undone.is_(redo))
    change = await db.scalar(q.order_by(Change.seq if redo else Change.seq.desc()).limit(1))
    if change is None:
        raise HTTPException(409, "Nothing left")
    if me.id not in (board.owner_id, change.user_id):
        raise HTTPException(403, "Someone else made this change")
    board.state = change.after if redo else change.before
    change.undone = not redo
    log(db, board, me, "redo" if redo else "undo")
    await db.commit()
    return await board_out(db, board)


@router.post("/boards/{id}/undo", dependencies=SERIAL)
async def undo(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    return await step(db, await open_board(db, me, id), me, redo=False)


@router.post("/boards/{id}/redo", dependencies=SERIAL)
async def redo(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    return await step(db, await open_board(db, me, id), me, redo=True)


@router.get("/boards/{id}/activity")
async def activity(id: uuid.UUID, db: Db, me: Me) -> list[dict[str, Any]]:
    await open_board(db, me, id)
    q = select(Activity).where(Activity.board_id == id).order_by(Activity.revision.desc())
    return [{"revision": a.revision, "user_id": a.user_id, "action": a.action}
            for a in await db.scalars(q)]


@router.get("/boards/{id}/schedule")
async def schedule(id: uuid.UUID, db: Db, me: Me) -> dict[str, Any]:
    state = (await open_board(db, me, id)).state
    finished = done(state)
    left = [t for t in state["tasks"] if t["id"] not in finished]
    deps = {t["id"]: [d for d in t["depends_on"] if d not in finished] for t in left}
    size = {t["id"]: t["estimate"] for t in left}
    finish: dict[str, int] = {}
    order: list[tuple[int, str]] = []
    while len(order) < len(left):
        ready = [(max([finish[d] for d in ds], default=0), t) for t, ds in deps.items()
                 if t not in finish and all(d in finish for d in ds)]
        start, t = min(ready, key=lambda x: x[0])  # the first created of those that start first
        finish[t] = start + size[t]
        order.append((start, t))
    total = max(finish.values(), default=0)
    after = dict.fromkeys(finish, 0)  # hours of work that must follow each task
    for _, t in reversed(order):
        for d in deps[t]:
            after[d] = max(after[d], size[t] + after[t])
    return {"total": total, "tasks": [
        {"task_id": t, "start": s, "finish": finish[t], "critical": finish[t] + after[t] == total}
        for s, t in order]}
