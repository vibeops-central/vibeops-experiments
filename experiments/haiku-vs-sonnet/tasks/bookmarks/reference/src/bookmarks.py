"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import uuid
from collections import Counter
from datetime import datetime, timezone
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import JSON, DateTime, ForeignKey, String, UniqueConstraint, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.api.dependencies import get_current_user
from src.db.base import Base
from src.db.session import get_db
from src.models.user import User


def now() -> datetime:
    return datetime.now(timezone.utc)


class Bookmark(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "url_key"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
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


TABLES = [Bookmark.__table__]


def url_key(url: str) -> str:
    p = urlsplit(url)
    path = p.path[:-1] if p.path.endswith("/") else p.path
    userinfo, at, host = p.netloc.rpartition("@")
    return urlunsplit((p.scheme.lower(), userinfo + at + host.lower(), path, p.query, ""))


def check_url(v: str) -> str:
    p = urlsplit(v)
    if p.scheme.lower() not in ("http", "https") or not p.hostname or " " in v:
        raise ValueError("must be an http or https URL")
    return v


def clean_tags(v: list[str]) -> list[str]:
    tags = list(dict.fromkeys(t.strip().lower() for t in v))
    if any(not 1 <= len(t) <= 30 for t in tags):
        raise ValueError("tags must be 1 to 30 characters")
    if len(tags) > 10:
        raise ValueError("at most 10 tags")
    return tags


Url = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=2048), AfterValidator(check_url)
]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Notes = Annotated[str, Field(max_length=2000)]
Tags = Annotated[list[str], AfterValidator(clean_tags)]


class Create(BaseModel):
    url: Url
    title: Title
    notes: Notes | None = None
    tags: Tags = []


class Patch(BaseModel):
    url: Url | None = None
    title: Title | None = None
    notes: Notes | None = None
    tags: Tags | None = None
    is_archived: bool | None = None

    @model_validator(mode="after")
    def no_nulls(self) -> "Patch":
        for name in self.model_fields_set - {"notes"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class Out(BaseModel):
    id: uuid.UUID
    url: str
    title: str
    notes: str | None
    tags: list[str]
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]


async def mine(db: AsyncSession, me: User) -> list[Bookmark]:
    rows = await db.scalars(
        select(Bookmark).where(Bookmark.user_id == me.id).order_by(Bookmark.created_at.desc())
    )
    return list(rows)


async def get_or_404(db: AsyncSession, me: User, id: uuid.UUID) -> Bookmark:
    b = await db.get(Bookmark, id)
    if b is None or b.user_id != me.id:
        raise HTTPException(404, "Bookmark not found")
    return b


async def check_duplicate(db: AsyncSession, me: User, key: str, own: uuid.UUID | None) -> None:
    if any(b.url_key == key and b.id != own for b in await mine(db, me)):
        raise HTTPException(409, "Already bookmarked")


@router.post("", response_model=Out, status_code=201)
async def create(body: Create, db: Db, me: Me) -> Any:
    key = url_key(body.url)
    await check_duplicate(db, me, key, None)
    b = Bookmark(user_id=me.id, url_key=key, is_archived=False, **body.model_dump())
    db.add(b)
    await db.commit()
    return b


@router.get("")
async def list_(
    db: Db,
    me: Me,
    tag: Annotated[list[str], Query()] = [],
    q: str = "",
    archived: Literal["true", "false", "all"] = "false",
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    want = {t.strip().lower() for t in tag}
    needle = q.lower()
    found = [
        b
        for b in await mine(db, me)
        if want <= set(b.tags)
        and (needle in b.title.lower() or needle in (b.notes or "").lower())
        and (archived == "all" or b.is_archived == (archived == "true"))
    ]
    items = [Out.model_validate(b) for b in found[skip : skip + limit]]
    return {"items": items, "total": len(found), "skip": skip, "limit": limit}


@router.get("/tags")
async def tag_counts(db: Db, me: Me) -> list[dict[str, Any]]:
    counts = Counter(t for b in await mine(db, me) if not b.is_archived for t in b.tags)
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"tag": t, "count": n} for t, n in ordered]


@router.get("/{id}", response_model=Out)
async def read(id: uuid.UUID, db: Db, me: Me) -> Any:
    return await get_or_404(db, me, id)


@router.patch("/{id}", response_model=Out)
async def update(id: uuid.UUID, body: Patch, db: Db, me: Me) -> Any:
    b = await get_or_404(db, me, id)
    changes = body.model_dump(exclude_unset=True)
    if "url" in changes:
        changes["url_key"] = url_key(changes["url"])
        await check_duplicate(db, me, changes["url_key"], b.id)
    for name, value in changes.items():
        setattr(b, name, value)
    await db.commit()
    return b


@router.delete("/{id}", status_code=204)
async def delete(id: uuid.UUID, db: Db, me: Me) -> Response:
    await db.delete(await get_or_404(db, me, id))
    await db.commit()
    return Response(status_code=204)
