"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import asyncio
import base64
import hashlib
import json
import re
import uuid
from collections import Counter
from collections.abc import AsyncIterator, Callable
from datetime import datetime, timezone
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)
from sqlalchemy import JSON, DateTime, ForeignKey, String, UniqueConstraint, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User

MAX_DEPTH = 5


def now() -> datetime:
    return datetime.now(timezone.utc)


class Folder(Base):
    __tablename__ = "bookmark_folders"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    parent_id: Mapped[uuid.UUID | None]
    name: Mapped[str] = mapped_column(String(100))


class Share(Base):
    __tablename__ = "bookmark_folder_shares"
    __table_args__ = (UniqueConstraint("folder_id", "user_id"),)
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    folder_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookmark_folders.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class Bookmark(Base):
    __tablename__ = "bookmarks"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    folder_id: Mapped[uuid.UUID | None]
    url: Mapped[str] = mapped_column(String(2048))
    url_key: Mapped[str] = mapped_column(String(2100))
    title: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(String(2000))
    tags: Mapped[list[str]] = mapped_column(JSON)
    is_archived: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


TABLES = [Folder.__table__, Share.__table__, Bookmark.__table__]


def url_key(url: str) -> str:
    p = urlsplit(url)
    scheme = p.scheme.lower()
    path = p.path[:-1] if p.path.endswith("/") else p.path
    userinfo, sign, host = p.netloc.rpartition("@")
    host = host.lower().removesuffix({"http": ":80", "https": ":443"}[scheme])
    return urlunsplit((scheme, userinfo + sign + host, path, p.query, ""))


def check_url(v: str) -> str:
    p = urlsplit(v)
    if p.scheme.lower() not in ("http", "https") or not p.hostname or " " in v:
        raise ValueError("must be an http or https URL")
    return v


def clean_tag(v: str) -> str:
    v = v.strip().lower()
    if not 1 <= len(v) <= 30:
        raise ValueError("tags must be 1 to 30 characters")
    return v


def clean_tags(v: list[str]) -> list[str]:
    tags = list(dict.fromkeys(clean_tag(t) for t in v))
    if len(tags) > 10:
        raise ValueError("at most 10 tags")
    return tags


Url = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=2048), AfterValidator(check_url)
]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Notes = Annotated[str, Field(max_length=2000)]
Tags = Annotated[list[str], AfterValidator(clean_tags)]
Tag = Annotated[str, AfterValidator(clean_tag)]


class Create(BaseModel):
    url: Url
    title: Title
    notes: Notes | None = None
    tags: Tags = []
    folder_id: uuid.UUID | None = None


class Patch(BaseModel):
    url: Url | None = None
    title: Title | None = None
    notes: Notes | None = None
    tags: Tags | None = None
    folder_id: uuid.UUID | None = None
    is_archived: bool | None = None

    @model_validator(mode="after")
    def no_nulls(self) -> "Patch":
        for name in self.model_fields_set - {"notes", "folder_id"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class FolderIn(BaseModel):
    name: Name
    parent_id: uuid.UUID | None = None


class FolderPatch(BaseModel):
    name: Name | None = None
    parent_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def check(self) -> "FolderPatch":
        if not self.model_fields_set or ("name" in self.model_fields_set and self.name is None):
            raise ValueError("nothing to change")
        return self


class ShareIn(BaseModel):
    email: str


class Rename(BaseModel):
    old: Annotated[Tag, Field(alias="from")]
    to: Tag

    @model_validator(mode="after")
    def check(self) -> "Rename":
        if self.old == self.to:
            raise ValueError("the same tag")
        return self


class Import(BaseModel):
    bookmarks: Annotated[list[Any], Field(min_length=1, max_length=200)]


def out(b: Bookmark, *more: str) -> dict[str, Any]:
    names = ("id", "url", "title", "notes", "tags", "folder_id", "is_archived", "created_at",
             "updated_at", *more)
    return {n: getattr(b, n) for n in names}


def folder_out(f: Folder) -> dict[str, Any]:
    return {"id": f.id, "name": f.name, "parent_id": f.parent_id}


# --- the search language

Test = Callable[[Bookmark], bool]
TOKEN = re.compile(r'\s*(-?)(?:(tag:|site:)?"([^"]*)"|(\S+))')


def term(minus: str, prefix: str, text: str) -> Test:
    if not text:
        raise ValueError("empty term")
    text = text.lower()
    if prefix == "tag:":
        def test(b: Bookmark) -> bool:
            return text.strip() in b.tags
    elif prefix == "site:":
        def test(b: Bookmark) -> bool:
            host = (urlsplit(b.url).hostname or "").lower()
            return host == text or host.endswith("." + text)
    else:
        def test(b: Bookmark) -> bool:
            return text in b.title.lower() or text in (b.notes or "").lower()
    return (lambda b: not test(b)) if minus else test


def parse(q: str) -> list[list[Test]]:
    """All groups must match; a group matches if any of its terms does."""
    groups: list[list[Test]] = []
    joined, pos, q = False, 0, q.strip()
    while pos < len(q):
        m = TOKEN.match(q, pos)
        if m is None:
            raise ValueError("bad search")
        pos = m.end()
        minus, prefix, quoted, word = m.groups()
        if word == "OR" and not minus:
            if joined or not groups:
                raise ValueError("OR needs a term on both sides")
            joined = True
            continue
        if quoted is None:
            word = word or ""
            if word == "-":
                raise ValueError("empty term")
            if re.match(r'(tag:|site:)?"', word):
                raise ValueError("quote not closed")
            prefix = next((p for p in ("tag:", "site:") if word.startswith(p)), "")
            quoted = word[len(prefix):]
        t = term(minus, prefix or "", quoted)
        if joined:
            groups[-1].append(t)
        else:
            groups.append([t])
        joined = False
    if joined:
        raise ValueError("OR needs a term on both sides")
    return groups


# --- shared helpers

LOCK = asyncio.Lock()


async def one_at_a_time() -> AsyncIterator[None]:
    """Serialises every request that writes. Enough for one process, which is all the tests use."""
    async with LOCK:
        yield


Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
SERIAL = [Depends(one_at_a_time)]


async def mine(db: AsyncSession, uid: uuid.UUID, trashed: bool = False) -> list[Bookmark]:
    q = select(Bookmark).where(Bookmark.user_id == uid).order_by(Bookmark.seq.desc())
    return [b for b in await db.scalars(q) if (b.deleted_at is not None) == trashed]


async def folders(db: AsyncSession, uid: uuid.UUID) -> dict[uuid.UUID, Folder]:
    return {f.id: f for f in await db.scalars(select(Folder).where(Folder.user_id == uid))}


def path_up(all_: dict[uuid.UUID, Folder], id: uuid.UUID | None) -> list[uuid.UUID]:
    path = []
    while id is not None:
        path.append(id)
        id = all_[id].parent_id
    return path


def height(all_: dict[uuid.UUID, Folder], id: uuid.UUID) -> int:
    return 1 + max((height(all_, f.id) for f in all_.values() if f.parent_id == id), default=0)


async def shared_with(db: AsyncSession, me: User, id: uuid.UUID | None) -> Folder | None:
    """The folder, if it or a folder above it is shared with this user."""
    folder = await db.get(Folder, id) if id else None
    if folder is None:
        return None
    path = path_up(await folders(db, folder.user_id), folder.id)
    q = select(Share).where(Share.user_id == me.id, Share.folder_id.in_(path))
    return folder if (await db.scalars(q)).first() else None


async def get_or_404(db: AsyncSession, me: User, id: uuid.UUID, write: bool = True) -> Bookmark:
    b = await db.scalar(select(Bookmark).where(Bookmark.id == id))
    if b is None or b.deleted_at is not None:
        raise HTTPException(404, "Bookmark not found")
    if b.user_id != me.id:
        if await shared_with(db, me, b.folder_id) is None:
            raise HTTPException(404, "Bookmark not found")
        if write:
            raise HTTPException(403, "Read only")
    return b


async def find_duplicate(
    db: AsyncSession, me: User, key: str, own: uuid.UUID | None = None
) -> Bookmark | None:
    return next((b for b in await mine(db, me.id) if b.url_key == key and b.id != own), None)


async def check_folder(db: AsyncSession, me: User, id: uuid.UUID | None) -> None:
    if id is not None and id not in await folders(db, me.id):
        raise HTTPException(422, "No such folder")


router = APIRouter()
marks = APIRouter(prefix="/bookmarks", tags=["bookmarks"])
dirs = APIRouter(prefix="/bookmark-folders", tags=["bookmark folders"])


# --- bookmarks

async def save(db: AsyncSession, me: User, body: Create) -> tuple[Bookmark, bool]:
    await check_folder(db, me, body.folder_id)
    key = url_key(body.url)
    if old := await find_duplicate(db, me, key):
        return old, False
    b = Bookmark(id=uuid.uuid4(), user_id=me.id, url_key=key, is_archived=False,
                 **body.model_dump())
    db.add(b)
    await db.flush()
    return b, True


@marks.post("", status_code=201, dependencies=SERIAL)
async def create(body: Create, db: Db, me: Me) -> Any:
    b, new = await save(db, me, body)
    if not new:
        raise HTTPException(409, "Already bookmarked")
    await db.commit()
    return out(b)


@marks.post("/import", dependencies=SERIAL)
async def import_(body: Import, db: Db, me: Me) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    for entry in body.bookmarks:
        try:
            b, new = await save(db, me, Create.model_validate(entry))
        except (ValidationError, HTTPException):
            results.append({"status": "invalid", "id": None})
        else:
            results.append({"status": "created" if new else "duplicate", "id": b.id})
    await db.commit()
    return {"created": sum(r["status"] == "created" for r in results), "results": results}


@marks.get("")
async def list_(
    db: Db,
    me: Me,
    folder: uuid.UUID | Literal["none"] | None = None,
    deep: bool = False,
    archived: Literal["true", "false", "all"] = "false",
    q: str = "",
    sort: Literal["newest", "oldest", "title"] = "newest",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
) -> dict[str, Any]:
    owner, wanted = me.id, None
    if isinstance(folder, uuid.UUID):
        f = await db.get(Folder, folder)
        if f is None or (f.user_id != me.id and not await shared_with(db, me, f.id)):
            raise HTTPException(404, "Folder not found")
        owner = f.user_id
        all_ = await folders(db, owner)
        wanted = {i for i in all_ if i == f.id or (deep and f.id in path_up(all_, i))}
    try:
        groups = parse(q)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    found = [
        b for b in await mine(db, owner)
        if (folder is None or (b.folder_id is None if wanted is None else b.folder_id in wanted))
        and (archived == "all" or b.is_archived == (archived == "true"))
        and all(any(t(b) for t in g) for g in groups)
    ]

    def key(b: Bookmark) -> list[Any]:
        return {"newest": [-b.seq], "oldest": [b.seq], "title": [b.title.lower(), -b.seq]}[sort]

    found.sort(key=key)
    same = hashlib.sha256(json.dumps([str(folder), deep, archived, q, sort]).encode()).hexdigest()
    left = found
    if cursor is not None:
        try:
            made_with, after = json.loads(base64.urlsafe_b64decode(cursor))
        except ValueError as e:
            raise HTTPException(422, "Bad cursor") from e
        if made_with != same:
            raise HTTPException(422, "The cursor belongs to another search")
        left = [b for b in found if key(b) > after]
    page = left[:limit]
    more = None
    if len(left) > limit:
        more = base64.urlsafe_b64encode(json.dumps([same, key(page[-1])]).encode()).decode()
    return {"items": [out(b) for b in page], "total": len(found), "next_cursor": more}


@marks.get("/tags")
async def tag_counts(db: Db, me: Me) -> list[dict[str, Any]]:
    counts = Counter(t for b in await mine(db, me.id) if not b.is_archived for t in b.tags)
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"tag": t, "count": n} for t, n in ordered]


@marks.post("/tags/rename", dependencies=SERIAL)
async def rename_tag(body: Rename, db: Db, me: Me) -> dict[str, int]:
    changed = 0
    for b in await mine(db, me.id) + await mine(db, me.id, trashed=True):
        if body.old in b.tags:
            b.tags = list(dict.fromkeys(body.to if t == body.old else t for t in b.tags))
            changed += 1
    if not changed:
        raise HTTPException(404, "No bookmark has this tag")
    await db.commit()
    return {"changed": changed}


@marks.get("/trash")
async def trash(db: Db, me: Me) -> list[dict[str, Any]]:
    rows = await mine(db, me.id, trashed=True)
    return [out(b, "deleted_at") for b in sorted(rows, key=lambda b: str(b.deleted_at))[::-1]]


async def trashed_or_404(db: AsyncSession, me: User, id: uuid.UUID) -> Bookmark:
    for b in await mine(db, me.id, trashed=True):
        if b.id == id:
            return b
    raise HTTPException(404, "Not in the trash")


@marks.delete("/trash/{id}", status_code=204, dependencies=SERIAL)
async def purge(id: uuid.UUID, db: Db, me: Me) -> Response:
    await db.delete(await trashed_or_404(db, me, id))
    await db.commit()
    return Response(status_code=204)


@marks.post("/{id}/restore", dependencies=SERIAL)
async def restore(id: uuid.UUID, db: Db, me: Me) -> Any:
    b = await trashed_or_404(db, me, id)
    if await find_duplicate(db, me, b.url_key):
        raise HTTPException(409, "Already bookmarked again")
    b.deleted_at = None
    await db.commit()
    return out(b)


@marks.get("/{id}")
async def read(id: uuid.UUID, db: Db, me: Me) -> Any:
    return out(await get_or_404(db, me, id, write=False))


@marks.patch("/{id}", dependencies=SERIAL)
async def update(id: uuid.UUID, body: Patch, db: Db, me: Me) -> Any:
    b = await get_or_404(db, me, id)
    changes = body.model_dump(exclude_unset=True)
    await check_folder(db, me, changes.get("folder_id"))
    if "url" in changes:
        changes["url_key"] = url_key(changes["url"])
        if await find_duplicate(db, me, changes["url_key"], b.id):
            raise HTTPException(409, "Already bookmarked")
    for name, value in changes.items():
        setattr(b, name, value)
    await db.commit()
    return out(b)


@marks.delete("/{id}", status_code=204, dependencies=SERIAL)
async def delete(id: uuid.UUID, db: Db, me: Me) -> Response:
    (await get_or_404(db, me, id)).deleted_at = now()
    await db.commit()
    return Response(status_code=204)


# --- folders

async def own_folder(
    db: AsyncSession, me: User, id: uuid.UUID
) -> tuple[Folder, dict[uuid.UUID, Folder]]:
    all_ = await folders(db, me.id)
    if id not in all_:
        raise HTTPException(404, "Folder not found")
    return all_[id], all_


def check_name(
    all_: dict[uuid.UUID, Folder], parent: uuid.UUID | None, name: str, *own: uuid.UUID
) -> None:
    if any(f.parent_id == parent and f.name.lower() == name.lower() and f.id not in own
           for f in all_.values()):
        raise HTTPException(409, "Name taken")


@dirs.post("", status_code=201, dependencies=SERIAL)
async def create_folder(body: FolderIn, db: Db, me: Me) -> dict[str, Any]:
    await check_folder(db, me, body.parent_id)
    all_ = await folders(db, me.id)
    if len(path_up(all_, body.parent_id)) >= MAX_DEPTH:
        raise HTTPException(409, "Too deep")
    check_name(all_, body.parent_id, body.name)
    f = Folder(id=uuid.uuid4(), user_id=me.id, **body.model_dump())
    db.add(f)
    await db.commit()
    return folder_out(f)


@dirs.get("")
async def tree(db: Db, me: Me) -> list[dict[str, Any]]:
    all_ = await folders(db, me.id)
    counts = Counter(b.folder_id for b in await mine(db, me.id) if not b.is_archived)

    def level(parent: uuid.UUID | None) -> list[dict[str, Any]]:
        rows = []
        for f in sorted(all_.values(), key=lambda f: f.name.lower()):
            if f.parent_id == parent:
                below = level(f.id)
                total = counts[f.id] + sum(c["total_count"] for c in below)
                rows.append(folder_out(f) | {
                    "count": counts[f.id], "total_count": total, "children": below})
        return rows

    return level(None)


@dirs.get("/shared")
async def shared(db: Db, me: Me) -> list[dict[str, Any]]:
    q = (
        select(Folder, User.email)
        .join(Share, Share.folder_id == Folder.id)
        .join(User, User.id == Folder.user_id)
        .where(Share.user_id == me.id)
    )
    rows = sorted((await db.execute(q)).all(), key=lambda r: r[0].name.lower())
    return [{"id": f.id, "name": f.name, "owner_email": email} for f, email in rows]


@dirs.patch("/{id}", dependencies=SERIAL)
async def change_folder(id: uuid.UUID, body: FolderPatch, db: Db, me: Me) -> dict[str, Any]:
    f, all_ = await own_folder(db, me, id)
    parent = body.parent_id if "parent_id" in body.model_fields_set else f.parent_id
    await check_folder(db, me, parent)
    above = path_up(all_, parent)
    if f.id in above:
        raise HTTPException(409, "Can't move a folder into itself")
    if len(above) + height(all_, f.id) > MAX_DEPTH:
        raise HTTPException(409, "Too deep")
    name = body.name or f.name
    check_name(all_, parent, name, f.id)
    f.name, f.parent_id = name, parent
    await db.commit()
    return folder_out(f)


@dirs.delete("/{id}", status_code=204, dependencies=SERIAL)
async def delete_folder(id: uuid.UUID, db: Db, me: Me) -> Response:
    f, all_ = await own_folder(db, me, id)
    children = [c for c in all_.values() if c.parent_id == f.id]
    for c in children:
        check_name(all_, f.parent_id, c.name, f.id)
    for c in children:
        c.parent_id = f.parent_id
    for b in await db.scalars(select(Bookmark).where(Bookmark.folder_id == f.id)):
        b.folder_id = f.parent_id
    for s in await db.scalars(select(Share).where(Share.folder_id == f.id)):
        await db.delete(s)
    await db.flush()
    await db.delete(f)
    await db.commit()
    return Response(status_code=204)


@dirs.post("/{id}/shares", status_code=201, dependencies=SERIAL)
async def share(id: uuid.UUID, body: ShareIn, db: Db, me: Me) -> dict[str, Any]:
    f, _ = await own_folder(db, me, id)
    user = await db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user is None:
        raise HTTPException(404, "No such user")
    if user.id == me.id:
        raise HTTPException(422, "Can't share with yourself")
    q = select(Share).where(Share.folder_id == f.id, Share.user_id == user.id)
    if await db.scalar(q):
        raise HTTPException(409, "Already shared")
    db.add(Share(folder_id=f.id, user_id=user.id))
    await db.commit()
    return {"user_id": user.id, "email": user.email}


@dirs.delete("/{id}/shares/{uid}", status_code=204, dependencies=SERIAL)
async def unshare(id: uuid.UUID, uid: uuid.UUID, db: Db, me: Me) -> Response:
    f, _ = await own_folder(db, me, id)
    s = await db.scalar(select(Share).where(Share.folder_id == f.id, Share.user_id == uid))
    if s is None:
        raise HTTPException(404, "Not shared with this user")
    await db.delete(s)
    await db.commit()
    return Response(status_code=204)


router.include_router(marks)
router.include_router(dirs)
