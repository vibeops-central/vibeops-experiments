"""Reference solution. One module on purpose: it exists to validate the hidden tests."""
import asyncio
import re
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import (
    AwareDatetime,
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

UTC = timezone.utc


class Quiz(Base):
    __tablename__ = "quizzes"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(200))
    opens_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    time_limit_minutes: Mapped[int]
    max_attempts: Mapped[int]
    pass_percent: Mapped[int]
    scoring: Mapped[str] = mapped_column(String(10))
    show_results: Mapped[str] = mapped_column(String(15))


class Question(Base):
    __tablename__ = "quiz_questions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    quiz_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("quizzes.id"), index=True)
    position: Mapped[int]
    data: Mapped[dict[str, Any]] = mapped_column(JSON)  # the fields of QuestionIn
    void: Mapped[bool] = mapped_column(default=False)


class Attempt(Base):
    __tablename__ = "quiz_attempts"
    __table_args__ = (UniqueConstraint("quiz_id", "user_id", "number"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    quiz_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("quizzes.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    number: Mapped[int]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answers: Mapped[dict[str, Any]] = mapped_column(JSON)
    # Scores that differ from what grading with the current questions gives.
    kept: Mapped[dict[str, str]] = mapped_column(JSON)
    overrides: Mapped[dict[str, str]] = mapped_column(JSON)


class Extension(Base):
    __tablename__ = "quiz_extensions"
    quiz_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("quizzes.id"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    extra_minutes: Mapped[int]
    extra_attempts: Mapped[int]


TABLES = [m.__table__ for m in (Quiz, Question, Attempt, Extension)]


def utc(d: datetime) -> datetime:
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


def two(x: Fraction | Decimal | int) -> Decimal:
    """Rounded to two decimals, halves up. Never called with a negative fraction of a cent."""
    f = Fraction(x) * 100 + Fraction(1, 2)
    return Decimal(f.numerator // f.denominator) / 100


def show(x: Decimal) -> str:
    return str(x.quantize(Decimal("0.01"), ROUND_HALF_UP))


def trimmed(n: int) -> Any:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=n)


def is_number(v: Any) -> bool:
    return isinstance(v, str) and bool(re.fullmatch(r"-?[0-9]{1,9}(\.[0-9]{1,6})?", v))


def is_index(v: Any, options: list[str]) -> bool:
    return type(v) is int and 0 <= v < len(options)


def are_indexes(v: Any, options: list[str]) -> bool:
    return (isinstance(v, list) and all(is_index(i, options) for i in v)
            and len(set(v)) == len(v))


def words(s: str) -> str:
    return " ".join(s.split()).casefold()


class QuestionIn(BaseModel):
    type: Literal["single", "multiple", "number", "text"]
    text: Annotated[str, trimmed(1000)]
    points: Annotated[int, Field(ge=1, le=1000)]
    penalty: Annotated[int, Field(ge=0)] = 0
    options: Annotated[list[str], Field(min_length=2, max_length=10)] | None = None
    correct: Any
    tolerance: str | None = None

    @model_validator(mode="after")
    def check(self) -> "QuestionIn":
        c, options = self.correct, self.options or []
        if self.type == "number" and self.tolerance is None:
            self.tolerance = "0"
        fine = {
            "single": lambda: is_index(c, options),
            "multiple": lambda: are_indexes(c, options) and c and self.penalty == 0,
            "number": lambda: is_number(c) and is_number(self.tolerance)
            and Decimal(self.tolerance or 0) >= 0,
            "text": lambda: isinstance(c, list) and c
            and all(isinstance(s, str) and s.strip() for s in c),
        }[self.type]()
        if not fine or self.penalty > self.points:
            raise ValueError("bad question")
        return self


class QuizIn(BaseModel):
    title: Annotated[str, trimmed(200)]
    opens_at: AwareDatetime
    closes_at: AwareDatetime
    time_limit_minutes: Annotated[int, Field(ge=1, le=600)]
    max_attempts: Annotated[int, Field(ge=1, le=10)] = 1
    pass_percent: Annotated[int, Field(ge=0, le=100)] = 50
    scoring: Literal["best", "last", "average"] = "best"
    show_results: Literal["immediately", "after_close"] = "immediately"
    questions: Annotated[list[QuestionIn], Field(min_length=1)]

    @model_validator(mode="after")
    def check(self) -> "QuizIn":
        if self.closes_at <= self.opens_at:
            raise ValueError("closes before it opens")
        return self


class ExtensionIn(BaseModel):
    extra_minutes: Annotated[int, Field(ge=0, le=600)] = 0
    extra_attempts: Annotated[int, Field(ge=0, le=10)] = 0


class RegradeIn(BaseModel):
    correct: Any = None
    tolerance: str | None = None
    points: int | None = None
    penalty: int | None = None
    void: bool | None = None
    keep_better: bool = False

    @model_validator(mode="after")
    def check(self) -> "RegradeIn":
        if self.keep_better and self.points is not None:
            raise ValueError("keep_better can't be combined with points")
        return self


class AnswerIn(BaseModel):
    answer: Any


class OverrideIn(BaseModel):
    score: Annotated[str, StringConstraints(pattern=r"^[0-9]{1,4}(\.[0-9]{1,2})?$")]


LOCK = asyncio.Lock()


async def one_at_a_time() -> AsyncIterator[None]:
    """Serialises every request that writes. Enough for one process, which is all the tests use."""
    async with LOCK:
        yield


async def current_time(now: Annotated[AwareDatetime, Query()]) -> datetime:
    return utc(now)


router = APIRouter(tags=["quizzes"])
Db = Annotated[AsyncSession, Depends(get_db)]
Me = Annotated[User, Depends(get_current_user)]
Now = Annotated[datetime, Depends(current_time)]
SERIAL = [Depends(one_at_a_time)]


def fits(q: dict[str, Any], answer: Any) -> bool:
    if q["type"] == "single":
        return is_index(answer, q["options"])
    if q["type"] == "multiple":
        return are_indexes(answer, q["options"])
    if q["type"] == "number":
        return is_number(answer)
    return isinstance(answer, str) and len(answer) <= 500


def grade(q: dict[str, Any], answer: Any) -> Decimal:
    if answer is None:
        return Decimal(0)
    c = q["correct"]
    if q["type"] == "multiple":
        net = len(set(answer) & set(c)) - len(set(answer) - set(c))
        return two(Fraction(q["points"] * max(net, 0), len(c)))
    if q["type"] == "single":
        right = answer == c
    elif q["type"] == "number":
        right = abs(Decimal(answer) - Decimal(c)) <= Decimal(q["tolerance"])
    else:
        right = words(answer) in {words(s) for s in c}
    return Decimal(q["points"] if right else -q["penalty"])


def status_at(a: Attempt, now: datetime) -> str:
    if a.submitted_at is not None:
        return "submitted"
    return "timed_out" if now >= utc(a.deadline) else "in_progress"


def question_score(a: Attempt, q: Question) -> Decimal:
    key = str(q.id)
    if key in a.overrides:
        return Decimal(a.overrides[key])
    if key in a.kept:
        return Decimal(a.kept[key])
    return grade(q.data, a.answers.get(key))


def total(a: Attempt, questions: list[Question]) -> Decimal:
    return max(Decimal(0), sum((question_score(a, q) for q in questions if not q.void), Decimal(0)))


def best_possible(questions: list[Question]) -> int:
    return sum(q.data["points"] for q in questions if not q.void)


def verdict(quiz: Quiz, questions: list[Question], score: Decimal) -> dict[str, Any]:
    most = best_possible(questions)
    exact = Fraction(score) * 100 / most if most else Fraction(0)
    return {"score": show(score), "percent": show(two(exact)),
            "passed": bool(most) and exact >= quiz.pass_percent}


def attempt_out(
    a: Attempt, quiz: Quiz, questions: list[Question], me: User, now: datetime
) -> dict[str, Any]:
    status = status_at(a, now)
    visible = status != "in_progress" and (
        me.id == quiz.owner_id or quiz.show_results == "immediately" or now >= utc(quiz.closes_at))
    finished = {"submitted": a.submitted_at, "timed_out": a.deadline}.get(status)
    out = {
        "id": a.id, "quiz_id": a.quiz_id, "user_id": a.user_id, "number": a.number,
        "started_at": utc(a.started_at), "deadline": utc(a.deadline), "status": status,
        "finished_at": utc(finished) if finished else None,
        "max_score": show(Decimal(best_possible(questions))),
        "answers": [{"question_id": q.id, "answer": a.answers.get(str(q.id)),
                     "score": show(question_score(a, q)) if visible else None} for q in questions],
        "score": None, "percent": None, "passed": None,
    }
    return out | (verdict(quiz, questions, total(a, questions)) if visible else {})


def question_out(q: Question, full: bool) -> dict[str, Any]:
    out = {"id": q.id, "void": q.void} | q.data
    return out if full else {k: v for k, v in out.items() if k not in ("correct", "tolerance")}


def quiz_out(quiz: Quiz, questions: list[Question], me: User) -> dict[str, Any]:
    names = ("id", "owner_id", "title", "time_limit_minutes", "max_attempts", "pass_percent",
             "scoring", "show_results")
    return {n: getattr(quiz, n) for n in names} | {
        "opens_at": utc(quiz.opens_at), "closes_at": utc(quiz.closes_at),
        "questions": [question_out(q, me.id == quiz.owner_id) for q in questions]}


async def quiz_or_404(db: AsyncSession, id: uuid.UUID) -> Quiz:
    quiz = await db.get(Quiz, id)
    if quiz is None:
        raise HTTPException(404, "Quiz not found")
    return quiz


async def own_quiz(db: AsyncSession, id: uuid.UUID, me: User) -> Quiz:
    quiz = await quiz_or_404(db, id)
    if quiz.owner_id != me.id:
        raise HTTPException(403, "Owner only")
    return quiz


async def questions_of(db: AsyncSession, quiz_id: uuid.UUID) -> list[Question]:
    q = select(Question).where(Question.quiz_id == quiz_id).order_by(Question.position)
    return list(await db.scalars(q))


async def attempts_of(
    db: AsyncSession, quiz_id: uuid.UUID, user_id: uuid.UUID | None = None
) -> list[Attempt]:
    q = select(Attempt).where(Attempt.quiz_id == quiz_id).order_by(Attempt.number)
    return list(await db.scalars(q if user_id is None else q.where(Attempt.user_id == user_id)))


async def attempt_or_404(db: AsyncSession, id: uuid.UUID) -> Attempt:
    a = await db.get(Attempt, id)
    if a is None:
        raise HTTPException(404, "Attempt not found")
    return a


async def extension(db: AsyncSession, quiz_id: uuid.UUID, user_id: uuid.UUID) -> tuple[int, int]:
    x = await db.get(Extension, (quiz_id, user_id))
    return (x.extra_minutes, x.extra_attempts) if x else (0, 0)


def deadline(quiz: Quiz, started: datetime, extra_minutes: int) -> datetime:
    limit = timedelta(minutes=quiz.time_limit_minutes + extra_minutes)
    return min(utc(started) + limit, utc(quiz.closes_at))


@router.post("/quizzes", status_code=201, dependencies=SERIAL)
async def create_quiz(body: QuizIn, db: Db, me: Me, now: Now) -> dict[str, Any]:
    data = body.model_dump(exclude={"questions"})
    data |= {k: utc(data[k]) for k in ("opens_at", "closes_at")}
    quiz = Quiz(id=uuid.uuid4(), owner_id=me.id, **data)
    db.add(quiz)
    await db.flush()
    questions = [Question(id=uuid.uuid4(), quiz_id=quiz.id, position=i, void=False,
                          data=q.model_dump()) for i, q in enumerate(body.questions)]
    db.add_all(questions)
    await db.commit()
    return quiz_out(quiz, questions, me)


@router.get("/quizzes/{quiz_id}")
async def get_quiz(quiz_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    quiz = await quiz_or_404(db, quiz_id)
    return quiz_out(quiz, await questions_of(db, quiz.id), me)


@router.post("/quizzes/{quiz_id}/attempts", status_code=201, dependencies=SERIAL)
async def start(quiz_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    quiz = await quiz_or_404(db, quiz_id)
    if quiz.owner_id == me.id:
        raise HTTPException(403, "You can't take your own quiz")
    if not utc(quiz.opens_at) <= now < utc(quiz.closes_at):
        raise HTTPException(409, "Quiz is not open")
    before = await attempts_of(db, quiz.id, me.id)
    if any(status_at(a, now) == "in_progress" for a in before):
        raise HTTPException(409, "Another attempt is in progress")
    extra_minutes, extra_attempts = await extension(db, quiz.id, me.id)
    if len(before) >= quiz.max_attempts + extra_attempts:
        raise HTTPException(409, "No attempts left")
    a = Attempt(id=uuid.uuid4(), quiz_id=quiz.id, user_id=me.id, number=len(before) + 1,
                started_at=now, deadline=deadline(quiz, now, extra_minutes), submitted_at=None,
                answers={}, kept={}, overrides={})
    db.add(a)
    await db.commit()
    return attempt_out(a, quiz, await questions_of(db, quiz.id), me, now)


@router.get("/quizzes/{quiz_id}/attempts")
async def list_attempts(quiz_id: uuid.UUID, db: Db, me: Me, now: Now) -> list[dict[str, Any]]:
    quiz = await quiz_or_404(db, quiz_id)
    questions = await questions_of(db, quiz.id)
    rows = await attempts_of(db, quiz.id, None if me.id == quiz.owner_id else me.id)
    emails = {u.id: u.email.lower() for u in await db.scalars(select(User))}
    rows.sort(key=lambda a: (emails[a.user_id], a.number))
    return [attempt_out(a, quiz, questions, me, now) for a in rows]


@router.get("/attempts/{attempt_id}")
async def get_attempt(attempt_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    a = await attempt_or_404(db, attempt_id)
    quiz = await quiz_or_404(db, a.quiz_id)
    if me.id not in (a.user_id, quiz.owner_id):
        raise HTTPException(403, "Not your attempt")
    return attempt_out(a, quiz, await questions_of(db, quiz.id), me, now)


async def running(db: AsyncSession, id: uuid.UUID, me: User, now: datetime) -> Attempt:
    a = await attempt_or_404(db, id)
    if a.user_id != me.id:
        raise HTTPException(403, "Not your attempt")
    if status_at(a, now) != "in_progress":
        raise HTTPException(409, "Attempt is finished")
    return a


def find(questions: list[Question], id: uuid.UUID) -> Question:
    for q in questions:
        if q.id == id:
            return q
    raise HTTPException(404, "Question not found")


@router.put("/attempts/{attempt_id}/answers/{question_id}", dependencies=SERIAL)
async def answer(
    attempt_id: uuid.UUID, question_id: uuid.UUID, body: AnswerIn, db: Db, me: Me, now: Now
) -> dict[str, Any]:
    a = await running(db, attempt_id, me, now)
    questions = await questions_of(db, a.quiz_id)
    q = find(questions, question_id)
    if body.answer is not None and not fits(q.data, body.answer):
        raise HTTPException(422, "This is no answer to this question")
    a.answers = {**a.answers, str(q.id): body.answer}
    await db.commit()
    return attempt_out(a, await quiz_or_404(db, a.quiz_id), questions, me, now)


@router.post("/attempts/{attempt_id}/submit", dependencies=SERIAL)
async def submit(attempt_id: uuid.UUID, db: Db, me: Me, now: Now) -> dict[str, Any]:
    a = await running(db, attempt_id, me, now)
    a.submitted_at = now
    await db.commit()
    quiz = await quiz_or_404(db, a.quiz_id)
    return attempt_out(a, quiz, await questions_of(db, quiz.id), me, now)


@router.put("/quizzes/{quiz_id}/extensions/{user_id}", dependencies=SERIAL)
async def extend(
    quiz_id: uuid.UUID, user_id: uuid.UUID, body: ExtensionIn, db: Db, me: Me, now: Now
) -> dict[str, Any]:
    quiz = await own_quiz(db, quiz_id, me)
    if await db.get(User, user_id) is None:
        raise HTTPException(404, "User not found")
    await db.merge(Extension(quiz_id=quiz.id, user_id=user_id, **body.model_dump()))
    for a in await attempts_of(db, quiz.id, user_id):
        if status_at(a, now) == "in_progress":
            a.deadline = deadline(quiz, a.started_at, body.extra_minutes)
    await db.commit()
    return {"quiz_id": quiz.id, "user_id": user_id} | body.model_dump()


@router.patch("/quizzes/{quiz_id}/questions/{question_id}", dependencies=SERIAL)
async def regrade(
    quiz_id: uuid.UUID, question_id: uuid.UUID, body: RegradeIn, db: Db, me: Me, now: Now
) -> dict[str, Any]:
    quiz = await own_quiz(db, quiz_id, me)
    questions = await questions_of(db, quiz.id)
    q = find(questions, question_id)
    sent = body.model_dump(exclude_unset=True, exclude={"keep_better", "void"})
    try:
        data = QuestionIn(**{**q.data, **sent}).model_dump()
    except ValidationError as e:
        raise HTTPException(422, "Bad question") from e
    done = [a for a in await attempts_of(db, quiz.id) if status_at(a, now) != "in_progress"]
    old_totals = [total(a, questions) for a in done]
    key = str(q.id)
    old = [Decimal(a.kept[key]) if key in a.kept else grade(q.data, a.answers.get(key))
           for a in done]
    q.data = data
    if body.void is not None:
        q.void = body.void
    for a, before in zip(done, old, strict=True):
        a.kept = {k: v for k, v in a.kept.items() if k != key}
        if body.keep_better and before > grade(data, a.answers.get(key)):
            a.kept = {**a.kept, key: str(before)}
    changed = sum(total(a, questions) != t for a, t in zip(done, old_totals, strict=True))
    await db.commit()
    return {"question": question_out(q, True), "changed": changed}


async def finished_attempt(
    db: AsyncSession, id: uuid.UUID, me: User, now: datetime
) -> tuple[Attempt, Quiz, list[Question]]:
    a = await attempt_or_404(db, id)
    quiz = await own_quiz(db, a.quiz_id, me)
    if status_at(a, now) == "in_progress":
        raise HTTPException(409, "Attempt is in progress")
    return a, quiz, await questions_of(db, quiz.id)


@router.put("/attempts/{attempt_id}/overrides/{question_id}", dependencies=SERIAL)
async def override(
    attempt_id: uuid.UUID, question_id: uuid.UUID, body: OverrideIn, db: Db, me: Me, now: Now
) -> dict[str, Any]:
    a, quiz, questions = await finished_attempt(db, attempt_id, me, now)
    q = find(questions, question_id)
    if Decimal(body.score) > q.data["points"]:
        raise HTTPException(422, "More than the question's points")
    a.overrides = {**a.overrides, str(q.id): body.score}
    await db.commit()
    return attempt_out(a, quiz, questions, me, now)


@router.delete("/attempts/{attempt_id}/overrides/{question_id}", dependencies=SERIAL)
async def remove_override(
    attempt_id: uuid.UUID, question_id: uuid.UUID, db: Db, me: Me, now: Now
) -> dict[str, Any]:
    a, quiz, questions = await finished_attempt(db, attempt_id, me, now)
    if str(question_id) not in a.overrides:
        raise HTTPException(404, "No score set by hand")
    a.overrides = {k: v for k, v in a.overrides.items() if k != str(question_id)}
    await db.commit()
    return attempt_out(a, quiz, questions, me, now)


@router.get("/quizzes/{quiz_id}/results")
async def results(quiz_id: uuid.UUID, db: Db, me: Me, now: Now) -> list[dict[str, Any]]:
    quiz = await own_quiz(db, quiz_id, me)
    questions = await questions_of(db, quiz.id)
    scores: dict[uuid.UUID, list[Decimal]] = {}
    for a in await attempts_of(db, quiz.id):
        if status_at(a, now) != "in_progress":
            scores.setdefault(a.user_id, []).append(total(a, questions))
    rows = []
    for user in await db.scalars(select(User).where(User.id.in_(scores))):
        s = scores[user.id]
        if quiz.scoring == "best":
            score = max(s)
        elif quiz.scoring == "last":
            score = s[-1]
        else:
            score = two(Fraction(sum(s)) / len(s))
        rows.append((score, user, len(s)))
    rows.sort(key=lambda r: (-r[0], r[1].email.lower()))
    return [{"rank": 1 + sum(other[0] > score for other in rows), "user_id": user.id,
             "email": user.email, "attempts": n} | verdict(quiz, questions, score)
            for score, user, n in rows]
