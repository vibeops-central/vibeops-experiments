import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

UTC = timezone.utc
T0 = datetime(2031, 3, 3, 12, 0, tzinfo=UTC)  # when quizzes open; they close two hours later


def after(minutes=0, **kw):
    return T0 + timedelta(minutes=minutes, **kw)


def when(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    assert d.utcoffset() == timedelta(0), f"not explicit UTC: {s}"
    return d


DOCUMENTED = set("""id title opens_at closes_at time_limit_minutes max_attempts pass_percent scoring show_results questions type text
    points penalty options correct tolerance void owner_id quiz_id user_id number started_at deadline finished_at status
    answers score max_score percent passed question_id answer extra_minutes extra_attempts question changed rank email
    attempts""".split())


def tidy(x):
    """The same moment may be written in several ways, so date-times are brought into one form.
    Fields that the task does not mention are dropped."""
    if isinstance(x, list):
        return [tidy(i) for i in x]
    if isinstance(x, dict):
        return {k: when(v).isoformat() if isinstance(v, str) and (k.endswith("_at") or k == "deadline") else tidy(v)
                for k, v in x.items() if k in DOCUMENTED}
    return x


def ask(user, method, path, expect, now=0, body=None):
    """`now` is a moment, or a number of minutes after T0."""
    now = now if isinstance(now, datetime) else after(now)
    kw = {} if body is None else {"json": body}
    out = user(method, path, expect, params={"now": now.isoformat()}, **kw)
    return out if expect is None else tidy(out)


def single(points=10, correct=1, **kw):
    return {"type": "single", "text": "Pick", "points": points, "options": ["a", "b", "c"], "correct": correct, **kw}


def multiple(points=10, correct=(0, 1, 2), **kw):
    return {"type": "multiple", "text": "Pick all", "points": points, "options": list("abcdef"),
            "correct": list(correct), **kw}


def number(points=10, correct="2.5", **kw):
    return {"type": "number", "text": "How much", "points": points, "correct": correct, **kw}


def words(points=10, correct=("New York",), **kw):
    return {"type": "text", "text": "Where", "points": points, "correct": list(correct), **kw}


def quiz(user, *questions, expect=201, **kw):
    return ask(user, "POST", "/quizzes", expect, body={
        "title": "Quiz", "opens_at": T0.isoformat(), "closes_at": after(120).isoformat(), "time_limit_minutes": 30,
        "questions": list(questions) or [single()], **kw})


def start(user, q, now=0, expect=201):
    return ask(user, "POST", f"/quizzes/{q['id']}/attempts", expect, now)


def answer(user, q, a, i, value, now=0, expect=200):
    return ask(user, "PUT", f"/attempts/{a['id']}/answers/{q['questions'][i]['id']}", expect, now, {"answer": value})


def submit(user, a, now=0, expect=200):
    return ask(user, "POST", f"/attempts/{a['id']}/submit", expect, now)


def take(user, q, *answers, now=0):
    """A whole attempt. None leaves a question out."""
    a = start(user, q, now)
    for i, value in enumerate(answers):
        if value is not None:
            answer(user, q, a, i, value, now)
    return submit(user, a, now)


def look(user, a, now=0, expect=200):
    return ask(user, "GET", f"/attempts/{a['id']}", expect, now)


def extend(user, q, student, expect=200, now=0, **body):
    return ask(user, "PUT", f"/quizzes/{q['id']}/extensions/{student.id}", expect, now, body)


def regrade(user, q, i=0, expect=200, now=0, **body):
    out = ask(user, "PATCH", f"/quizzes/{q['id']}/questions/{q['questions'][i]['id']}", expect, now, body)
    return out["changed"] if expect == 200 else None


def override(user, q, a, i, score, expect=200, now=0):
    return ask(user, "PUT", f"/attempts/{a['id']}/overrides/{q['questions'][i]['id']}", expect, now, {"score": score})


def undo(user, q, a, i, expect=200, now=0):
    return ask(user, "DELETE", f"/attempts/{a['id']}/overrides/{q['questions'][i]['id']}", expect, now)


def results(user, q, now=0):
    out = ask(user, "GET", f"/quizzes/{q['id']}/results", 200, now)
    return [(r["rank"], r["email"].split("@")[0], r["attempts"], r["score"]) for r in out]


def each(a):
    return [x["score"] for x in a["answers"]]


# --- quizzes

def test_quiz_fields(ana, ben):
    q = quiz(ana, single(penalty=3), number(), words(), multiple(), title=" Quiz ")
    assert (q["title"], q["owner_id"], q["time_limit_minutes"], q["max_attempts"], q["pass_percent"], q["scoring"],
            q["show_results"]) == ("Quiz", ana.id, 30, 1, 50, "best", "immediately")
    assert (when(q["opens_at"]), when(q["closes_at"])) == (T0, after(120))
    assert [(x["type"], x["points"], x["penalty"], x["void"]) for x in q["questions"]] == [
        ("single", 10, 3, False), ("number", 10, 0, False), ("text", 10, 0, False), ("multiple", 10, 0, False)]
    keys = [x["correct"] for x in q["questions"]]
    assert (keys[0], Decimal(keys[1]), keys[2], sorted(keys[3])) == (1, Decimal("2.5"), ["New York"], [0, 1, 2])
    assert (q["questions"][0]["options"], q["questions"][0]["text"], Decimal(q["questions"][1]["tolerance"])) == (
        ["a", "b", "c"], "Pick", 0)
    assert ask(ana, "GET", f"/quizzes/{q['id']}", 200) == q


def test_students_do_not_see_the_solutions(ana, ben):
    q = quiz(ana, single(), number(tolerance="0.5"))
    seen = ask(ben, "GET", f"/quizzes/{q['id']}", 200)
    assert [x["id"] for x in seen["questions"]] == [x["id"] for x in q["questions"]]
    assert seen["questions"][0]["options"] == ["a", "b", "c"]
    for x in seen["questions"]:
        assert x.get("correct") is None and x.get("tolerance") is None


@pytest.mark.parametrize("bad", [
    {"title": " "}, {"questions": []}, {"closes_at": T0.isoformat()}, {"opens_at": "2031-03-03T10:00:00"},
    {"time_limit_minutes": 0}, {"max_attempts": 11}, {"pass_percent": 101}, {"scoring": "worst"},
])
def test_invalid_quiz(ana, bad):
    quiz(ana, expect=422, **bad)


@pytest.mark.parametrize("bad", [
    single(correct=3), single(options=["a"], correct=0), single(points=0), single(penalty=11), single(text=" "),
    multiple(correct=[]), multiple(correct=[1, 1]), multiple(correct=[6]), multiple(penalty=1),
    number(correct="x"), number(tolerance="-1"), words(correct=[]), words(correct=["a", " "]),
])
def test_invalid_question(ana, bad):
    quiz(ana, single(), bad, expect=422)


def test_now_is_required(ana, ben):
    q = quiz(ana)
    ben("GET", f"/quizzes/{q['id']}", 422)
    ben("POST", f"/quizzes/{q['id']}/attempts", 422)
    ben("GET", f"/quizzes/{q['id']}", 422, params={"now": "2031-03-03T12:00:00"})


# --- attempts

def test_attempt_fields(ana, ben):
    q = quiz(ana, single(), words(5))
    a = start(ben, q, 1)
    assert (a["quiz_id"], a["user_id"], a["number"], a["status"], a["finished_at"], a["max_score"]) == (
        q["id"], ben.id, 1, "in_progress", None, "15.00")
    assert (when(a["started_at"]), when(a["deadline"])) == (after(1), after(31))
    assert (a["score"], a["percent"], a["passed"]) == (None, None, None)
    assert [(x["question_id"], x["answer"], x["score"]) for x in a["answers"]] == [
        (x["id"], None, None) for x in q["questions"]]
    answer(ben, q, a, 1, "Paris", 2)
    out = answer(ben, q, a, 0, 1, 3)
    assert [(x["answer"], x["score"]) for x in out["answers"]] == [(1, None), ("Paris", None)]
    assert look(ana, a, 3) == out
    out = submit(ben, a, 4)
    assert (out["status"], when(out["finished_at"]), out["score"], out["max_score"], out["percent"], out["passed"]) == (
        "submitted", after(4), "10.00", "15.00", "66.67", True)
    assert each(out) == ["10.00", "0.00"]
    assert look(ben, a, 200) == out


def test_when_a_quiz_can_be_started(ana, ben, cat):
    q = quiz(ana)
    later = quiz(ana, opens_at=after(10).isoformat())
    start(ana, q, 0, 403)
    start(ben, {"id": uuid.uuid4()}, 0, 404)
    start(ben, q, 0)
    start(ben, later, after(10) - timedelta(seconds=1), 409)
    start(ben, later, 10)
    a = start(cat, q, after(120) - timedelta(seconds=1))
    assert when(a["deadline"]) == after(120)
    start(cat, later, 120, 409)


def test_number_of_attempts(ana, ben, cat):
    q = quiz(ana, max_attempts=2)
    first = start(ben, q)
    start(ben, q, 5, 409)
    submit(ben, first, 5)
    assert start(ben, q, 5)["number"] == 2
    start(ben, q, 40, 409)  # the second one timed out, and that was the last
    assert start(cat, q, 40)["number"] == 1


def test_an_attempt_times_out(ana, ben):
    q = quiz(ana, single(), single(penalty=5), max_attempts=2)
    a = start(ben, q)
    answer(ben, q, a, 0, 1, 10)
    assert look(ben, a, after(30) - timedelta(seconds=1))["status"] == "in_progress"
    answer(ben, q, a, 1, 0, 30, 409)
    submit(ben, a, 30, 409)
    out = look(ben, a, 50)
    assert (out["status"], when(out["finished_at"]), out["score"]) == ("timed_out", after(30), "10.00")
    assert results(ana, q, 50) == [(1, "ben", 1, "10.00")]
    assert start(ben, q, 50)["number"] == 2


def test_the_deadline_is_never_after_the_quiz_closes(ana, ben):
    q = quiz(ana)
    a = start(ben, q, 100)
    assert when(a["deadline"]) == after(120)
    answer(ben, q, a, 0, 1, 119)
    out = look(ben, a, 120)
    assert (out["status"], when(out["finished_at"]), out["score"]) == ("timed_out", after(120), "10.00")


def test_answers_can_be_changed_and_withdrawn(ana, ben):
    q = quiz(ana, single(), single(penalty=5))
    a = start(ben, q)
    answer(ben, q, a, 0, 0)
    answer(ben, q, a, 0, 1)
    answer(ben, q, a, 1, 0)
    assert answer(ben, q, a, 1, None)["answers"][1]["answer"] is None
    assert each(submit(ben, a)) == ["10.00", "0.00"]
    answer(ben, q, a, 0, 2, expect=409)
    submit(ben, a, expect=409)


@pytest.mark.parametrize("question,good,bad", [
    (single(), [0, 2], [3, -1, "b", [1]]), (multiple(), [[], [5, 0]], [[6], [1, 1], 1, ["a"]]),
    (number(), ["-3", "0.123456"], ["1,5", "", "0.1234567", "NaN"]), (words(), ["x" * 500], ["x" * 501, 7]),
])
def test_answers_must_fit_the_question(ana, ben, question, good, bad):
    q = quiz(ana, question)
    a = start(ben, q)

    def same(got, value):
        if question["type"] == "number":
            return Decimal(got) == Decimal(value)
        return sorted(got) == sorted(value) if question["type"] == "multiple" else got == value

    for value in good:
        assert same(answer(ben, q, a, 0, value)["answers"][0]["answer"], value)
    for value in bad:
        answer(ben, q, a, 0, value, expect=422)
    assert same(look(ben, a)["answers"][0]["answer"], good[-1])


def test_who_may_see_and_change_an_attempt(ana, ben, cat):
    q, other = quiz(ana), quiz(ana)
    a = start(ben, q)
    answer(cat, q, a, 0, 1, expect=403)
    submit(ana, a, expect=403)
    look(cat, a, expect=403)
    look(cat, {"id": uuid.uuid4()}, expect=404)
    answer(ben, other, a, 0, 1, expect=404)
    assert look(ben, a) == a


def test_lists_of_attempts(ana, ben, cat):
    q = quiz(ana, max_attempts=2)
    c = take(cat, q)
    b = [take(ben, q), take(ben, q)]

    def ids(user):
        return [x["id"] for x in ask(user, "GET", f"/quizzes/{q['id']}/attempts", 200)]

    assert ids(ana) == [b[0]["id"], b[1]["id"], c["id"]]
    assert ids(ben) == [x["id"] for x in b]


# --- grading

def test_wrong_answers_cost_the_penalty(ana, ben, cat):
    q = quiz(ana, single(10, penalty=4), number(10, penalty=3), words(10, penalty=10))
    out = take(ben, q, 1, "7", None)
    assert (each(out), out["score"], out["percent"], out["passed"]) == (["10.00", "-3.00", "0.00"], "7.00", "23.33", False)
    out = take(cat, q, 0, "2.5", "Rome")
    assert (each(out), out["score"], out["percent"]) == (["-4.00", "10.00", "-10.00"], "0.00", "0.00")


@pytest.mark.parametrize("chosen,score", [
    ([0], "3.33"), ([1, 0], "6.67"), ([2, 1, 0], "10.00"), ([0, 1, 2, 3], "6.67"), ([0, 3], "0.00"),
    ([3, 4, 5, 0], "0.00"), ([], "0.00"),
])
def test_partial_credit(ana, ben, chosen, score):
    out = take(ben, quiz(ana, multiple()), chosen)
    assert (each(out), out["score"]) == ([score], score)


def test_rounding_happens_for_each_question(ana, ben):
    q = quiz(ana, *[multiple(points=1) for _ in range(3)], multiple(points=1, correct=[0, 1, 2, 3, 4, 5, 6, 7],
                                                                    options=list("abcdefgh")))
    out = take(ben, q, [0], [1], [2], [3])
    assert (each(out), out["score"], out["percent"]) == (["0.33"] * 3 + ["0.13"], "1.12", "28.00")


@pytest.mark.parametrize("tolerance,given,right", [
    ("0.1", "0.4", True), ("0.1", "0.2", True), ("0.1", "0.400001", False), ("0", "0.300", True), ("0", "-0.3", False),
])
def test_numbers_and_their_tolerance(ana, ben, tolerance, given, right):
    out = take(ben, quiz(ana, number(correct="0.3", tolerance=tolerance)), given)
    assert out["score"] == ("10.00" if right else "0.00")


@pytest.mark.parametrize("given,right", [
    ("new york", True), ("  NEW \t  York ", True), ("nyc", True), ("NewYork", False), ("New York!", False),
])
def test_text_answers(ana, ben, given, right):
    out = take(ben, quiz(ana, words(correct=["New  York", " NYC"], penalty=1), single()), given, 1)
    assert out["score"] == ("20.00" if right else "9.00")


def test_passing_is_decided_before_rounding(ana, ben, cat):
    q = quiz(ana, words(200), pass_percent=50)
    a, b = take(ben, q, "x"), take(cat, q, "x")
    out = override(ana, q, a, 0, "99.99")  # 49.995 %
    assert (out["score"], out["percent"], out["passed"]) == ("99.99", "50.00", False)
    out = override(ana, q, b, 0, "100")
    assert (out["score"], out["percent"], out["passed"]) == ("100.00", "50.00", True)
    rows = ask(ana, "GET", f"/quizzes/{q['id']}/results", 200)
    assert [(r["percent"], r["passed"]) for r in rows] == [("50.00", True), ("50.00", False)]


def test_results_after_close(ana, ben):
    q = quiz(ana, show_results="after_close")
    a = take(ben, q, 1, now=5)
    for now in (5, after(120) - timedelta(seconds=1)):
        out = look(ben, a, now)
        assert (out["status"], out["score"], out["percent"], out["passed"], each(out), out["max_score"]) == (
            "submitted", None, None, None, [None], "10.00")
        listed = ask(ben, "GET", f"/quizzes/{q['id']}/attempts", 200, now)
        assert listed == [out]
        assert (look(ana, a, now)["score"], each(look(ana, a, now))) == ("10.00", ["10.00"])
    out = look(ben, a, 120)
    assert (out["score"], out["percent"], out["passed"], each(out)) == ("10.00", "100.00", True, ["10.00"])


# --- extra time

def test_extra_time_for_later_attempts(ana, ben, cat):
    q = quiz(ana)
    x = extend(ana, q, ben, extra_minutes=15)
    assert (x["quiz_id"], x["user_id"], x["extra_minutes"], x["extra_attempts"]) == (q["id"], ben.id, 15, 0)
    assert when(start(ben, q)["deadline"]) == after(45)
    assert when(start(cat, q)["deadline"]) == after(30)
    extend(ben, q, ben, 403, extra_minutes=15)
    extend(ana, q, ben, 422, extra_minutes=601)
    extend(ana, q, ben, 422, extra_attempts=-1)
    ask(ana, "PUT", f"/quizzes/{q['id']}/extensions/{uuid.uuid4()}", 404, body={"extra_minutes": 1})


def test_extra_time_for_the_attempt_in_progress(ana, ben):
    q = quiz(ana)
    a = start(ben, q, 10)
    extend(ana, q, ben, now=20, extra_minutes=20)
    assert when(look(ben, a, 20)["deadline"]) == after(60)
    extend(ana, q, ben, now=45, extra_minutes=30)  # instead of the 20, not on top
    answer(ben, q, a, 0, 1, 65)
    assert when(look(ben, a, 65)["deadline"]) == after(70)
    extend(ana, q, ben, now=65, extra_minutes=600)
    assert when(look(ben, a, 65)["deadline"]) == after(120)


def test_extra_time_does_not_reopen_an_attempt(ana, ben, cat):
    q = quiz(ana)
    a, b = start(ben, q), take(cat, q, now=5)
    for student in (ben, cat):
        extend(ana, q, student, now=30, extra_minutes=60)
    out = look(ben, a, 31)
    assert (out["status"], when(out["finished_at"])) == ("timed_out", after(30))
    assert look(cat, b, 31) == b
    answer(ben, q, a, 0, 1, 31, 409)


def test_extra_attempts(ana, ben, cat):
    q = quiz(ana)
    take(ben, q)
    start(ben, q, expect=409)
    extend(ana, q, ben, extra_attempts=1)
    assert take(ben, q)["number"] == 2
    start(ben, q, expect=409)
    take(cat, q)
    start(cat, q, expect=409)


# --- regrading

def test_a_new_key_regrades_finished_attempts(ana, ben, cat):
    q = quiz(ana, single(penalty=2), single())
    a, b = take(ben, q, 1, 1), take(cat, q, 0, 1)
    assert regrade(ana, q, 0, correct=0) == 2
    assert (look(ben, a)["score"], look(cat, b)["score"]) == ("8.00", "20.00")
    assert each(look(ben, a)) == ["-2.00", "10.00"]
    assert regrade(ana, q, 0, correct=0) == 0
    assert regrade(ana, q, 0, penalty=0) == 1
    assert look(ben, a)["score"] == "10.00"
    assert results(ana, q) == [(1, "cat", 1, "20.00"), (2, "ben", 1, "10.00")]


def test_regrade_answer_and_errors(ana, ben):
    q = quiz(ana, number(tolerance="0.1"), multiple())
    path = f"/quizzes/{q['id']}/questions/"
    first = q["questions"][0]["id"]
    out = ask(ana, "PATCH", f"{path}{first}", 200, body={"tolerance": "0.5", "points": 7})
    x = out["question"]
    assert (x["id"], x["type"], Decimal(x["correct"]), Decimal(x["tolerance"]), x["points"], x["void"], out["changed"]) == (
        first, "number", Decimal("2.5"), Decimal("0.5"), 7, False, 0)
    regrade(ben, q, 0, 403, points=5)
    regrade(ana, q, 0, 422, correct="abc")
    regrade(ana, q, 0, 422, penalty=8)
    regrade(ana, q, 0, 422, points=0)
    regrade(ana, q, 1, 422, correct=[7])
    regrade(ana, q, 1, 422, points=5, keep_better=True)
    ask(ana, "PATCH", f"{path}{uuid.uuid4()}", 404, body={"points": 5})
    assert ask(ana, "GET", f"/quizzes/{q['id']}", 200)["questions"][0] == x


def test_new_points_change_the_maximum(ana, ben):
    q = quiz(ana, single(10), multiple(10))
    a = take(ben, q, 1, [0])
    assert regrade(ana, q, 1, points=20) == 1
    out = look(ben, a)
    assert (each(out), out["score"], out["max_score"], out["percent"], out["passed"]) == (
        ["10.00", "6.67"], "16.67", "30.00", "55.57", True)


def test_changed_counts_scores_not_answers(ana, ben, cat):
    q = quiz(ana, single(penalty=5), words(5))
    take(ben, q, 0, None)  # -5, so the score is 0
    a = start(cat, q)
    answer(cat, q, a, 0, 0)
    assert regrade(ana, q, 0, penalty=3) == 0  # still 0, and cat has not finished
    assert regrade(ana, q, 0, now=40, correct=0) == 2  # by now cat's attempt has timed out
    assert look(cat, a, 40)["score"] == "10.00"


def test_attempts_in_progress_use_the_new_key(ana, ben):
    q = quiz(ana, single())
    a = start(ben, q)
    answer(ben, q, a, 0, 1)
    assert regrade(ana, q, 0, correct=2, keep_better=True) == 0
    assert submit(ben, a)["score"] == "0.00"


def test_keep_better(ana, ben, cat):
    q = quiz(ana, single(penalty=2), single(), max_attempts=2)
    a, b = take(ben, q, 1, 1), take(cat, q, 0, 1)
    assert regrade(ana, q, 0, correct=0, keep_better=True) == 1
    assert (look(ben, a)["score"], look(cat, b)["score"]) == ("20.00", "20.00")
    assert take(ben, q, 1, 1)["score"] == "8.00"  # finished later, so graded with the new key
    regrade(ana, q, 1, correct=0)
    assert each(look(ben, a)) == ["10.00", "0.00"]  # the other question does not matter here


def test_keep_better_again_and_then_not(ana, ben):
    q = quiz(ana, single())
    a = take(ben, q, 1)
    regrade(ana, q, 0, correct=0, keep_better=True)
    assert regrade(ana, q, 0, correct=2, keep_better=True) == 0
    assert look(ben, a)["score"] == "10.00"
    assert regrade(ana, q, 0, correct=0) == 1
    assert look(ben, a)["score"] == "0.00"


def test_void_questions(ana, ben):
    q = quiz(ana, single(penalty=4), single(30))
    a = take(ben, q, 0, 1)
    assert look(ben, a)["score"] == "26.00"
    assert regrade(ana, q, 0, void=True) == 1
    out = look(ben, a)
    assert (out["score"], out["max_score"], out["percent"]) == ("30.00", "30.00", "100.00")
    assert regrade(ana, q, 1, void=True) == 1
    out = look(ben, a)
    assert (out["score"], out["max_score"], out["percent"], out["passed"]) == ("0.00", "0.00", "0.00", False)
    regrade(ana, q, 0, void=False)
    regrade(ana, q, 1, void=False)
    assert look(ben, a)["score"] == "26.00"


# --- scores set by hand

def test_override(ana, ben):
    q = quiz(ana, words(10, penalty=2), single())
    a = start(ben, q)
    answer(ben, q, a, 0, "Big Apple")
    override(ana, q, a, 0, "5", 409)
    submit(ben, a)
    out = override(ana, q, a, 0, "7.5")
    assert (each(out), out["score"], out["percent"]) == (["7.50", "0.00"], "7.50", "37.50")
    override(ben, q, a, 0, "10", 403)
    for bad in ("10.01", "-1", "1.234", "x"):
        override(ana, q, a, 0, bad, 422)
    assert each(override(ana, q, a, 0, "0")) == ["0.00", "0.00"]
    assert each(look(ben, a)) == ["0.00", "0.00"]
    undo(ben, q, a, 0, 403)
    assert each(undo(ana, q, a, 0)) == ["-2.00", "0.00"]
    undo(ana, q, a, 0, 404)


def test_overrides_and_regrading(ana, ben):
    q = quiz(ana, single(), single())
    a = take(ben, q, 1, 1)
    override(ana, q, a, 0, "4")
    assert regrade(ana, q, 0, correct=0) == 0
    assert look(ben, a)["score"] == "14.00"
    regrade(ana, q, 0, void=True)
    assert look(ben, a)["score"] == "10.00"
    regrade(ana, q, 0, void=False)
    assert look(ben, a)["score"] == "14.00"
    assert each(undo(ana, q, a, 0)) == ["0.00", "10.00"]  # graded with the new key


# --- results

def test_results_fields(ana, ben, cat):
    q = quiz(ana, single(30), single(10))
    take(ben, q, 1, None)
    start(cat, q)
    ask(ben, "GET", f"/quizzes/{q['id']}/results", 403)
    out = ask(ana, "GET", f"/quizzes/{q['id']}/results", 200)
    assert [(r["rank"], r["user_id"], r["email"], r["attempts"], r["score"], r["percent"], r["passed"]) for r in out] == [
        (1, ben.id, "ben@example.com", 1, "30.00", "75.00", True)]


@pytest.mark.parametrize("scoring,score,percent", [("best", "20.00", "66.67"), ("last", "10.00", "33.33"),
                                                   ("average", "13.33", "44.43")])
def test_ways_of_scoring(ana, ben, scoring, score, percent):
    q = quiz(ana, single(20), single(10), scoring=scoring, max_attempts=4)
    take(ben, q, None, 1)
    take(ben, q, 1, None)
    take(ben, q, None, 1)
    start(ben, q)  # not finished, so it does not count
    out = ask(ana, "GET", f"/quizzes/{q['id']}/results", 200)
    assert [(r["attempts"], r["score"], r["percent"]) for r in out] == [(3, score, percent)]
    assert ask(ana, "GET", f"/quizzes/{q['id']}/results", 200, 60)[0]["attempts"] == 4


def test_ranks(client, ana):
    from hidden_support import Api
    q = quiz(ana, single(20), single(10))
    for name, answers in (("dora", (1, 0)), ("abel", (0, 1)), ("carl", (1, None)), ("bert", (1, 1)), ("emil", (0, 0))):
        take(Api(client, f"{name}@example.com"), q, *answers)
    assert results(ana, q) == [(1, "bert", 1, "30.00"), (2, "carl", 1, "20.00"), (2, "dora", 1, "20.00"),
                               (4, "abel", 1, "10.00"), (5, "emil", 1, "0.00")]


# --- requests at the same moment

def together(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return sorted(f.result().status_code for f in [pool.submit(c) for c in calls])


def test_simultaneous_starts(ana, ben):
    for _ in range(3):
        q = quiz(ana, max_attempts=5)
        got = together(*[lambda: start(ben, q, expect=None)] * 6)
        assert got == [201] + [409] * 5, got
        assert len(ask(ben, "GET", f"/quizzes/{q['id']}/attempts", 200)) == 1


# --- the rest

@pytest.mark.parametrize("method,path", [
    ("GET", f"/quizzes/{uuid.uuid4()}"), ("GET", f"/attempts/{uuid.uuid4()}"),
    ("POST", f"/quizzes/{uuid.uuid4()}/attempts"), ("GET", f"/quizzes/{uuid.uuid4()}/results")])
def test_needs_sign_in(client, method, path):
    assert client.request(method, "/api/v1" + path, params={"now": T0.isoformat()}).status_code == 401


def test_works_on_migrated_database(migrated):
    migrated("""
t = {"now": "2031-03-03T12:00:00Z"}
q = ana("POST", "/quizzes", 201, params=t, json={
    "title": "Q", "opens_at": "2031-03-03T10:00:00Z", "closes_at": "2031-03-03T14:00:00Z", "time_limit_minutes": 5,
    "questions": [{"type": "number", "text": "n", "points": 4, "correct": "1"},
                  {"type": "multiple", "text": "m", "points": 4, "options": ["a", "b"], "correct": [0, 1]}]})
p = f"/quizzes/{q['id']}"
one, two = [x["id"] for x in q["questions"]]
ana("PUT", f"{p}/extensions/{ben.id}", 200, params=t, json={"extra_minutes": 5, "extra_attempts": 1})
b = ben("POST", f"{p}/attempts", 201, params=t)
a = f"/attempts/{b['id']}"
ben("PUT", f"{a}/answers/{one}", 200, params=t, json={"answer": "2"})
ben("PUT", f"{a}/answers/{two}", 200, params=t, json={"answer": [1]})
assert ben("POST", f"{a}/submit", 200, params=t)["score"] == "2.00"
assert ana("PATCH", f"{p}/questions/{one}", 200, params=t, json={"correct": "2", "keep_better": True})["changed"] == 1
ana("PUT", f"{a}/overrides/{two}", 200, params=t, json={"score": "3"})
assert ana("GET", f"{p}/results", 200, params=t)[0]["score"] == "7.00"
""")
