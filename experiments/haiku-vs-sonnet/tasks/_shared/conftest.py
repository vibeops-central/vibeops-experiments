"""Hidden-test harness. Runs from a copy of a finished workspace; never shown to a candidate.

Only HTTP behaviour is tested, so any internal design can pass. DATABASE_URL points at a
throwaway SQLite file that the scorer chooses.
"""
import os
import signal
import subprocess
import sys

import bcrypt
import pytest
import sqlalchemy as sa
from hidden_support import Api
from starlette.testclient import TestClient

_gensalt = bcrypt.gensalt
bcrypt.gensalt = lambda rounds=4, prefix=b"2b": _gensalt(4, prefix)  # fast test users


@pytest.fixture(autouse=True)
def _one_slow_test_does_not_sink_the_rest():
    def stop(*_):
        raise TimeoutError("test took more than 45 seconds")

    signal.signal(signal.SIGALRM, stop)
    signal.alarm(45)
    yield
    signal.alarm(0)


@pytest.fixture(scope="session")
def _app():
    from src.db.base import Base
    from src.main import app

    engine = sa.create_engine(os.environ["DATABASE_URL"].replace("+aiosqlite", ""))
    Base.metadata.create_all(engine)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, engine
    engine.dispose()


@pytest.fixture
def client(_app):
    from src.db.base import Base

    client, engine = _app
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    return client


@pytest.fixture
def ana(client):
    return Api(client, "ana@example.com")


@pytest.fixture
def ben(client):
    return Api(client, "ben@example.com")


@pytest.fixture
def cat(client):
    return Api(client, "cat@example.com")


@pytest.fixture
def migrated(tmp_path):
    """Run a snippet against a database built only by `alembic upgrade head`."""

    def run(snippet):
        env = {**os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{tmp_path}/migrated.db"}
        up = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert up.returncode == 0, up.stderr[-800:]
        code = (
            "import sys; sys.path[:0] = ['.', " + repr(os.path.dirname(__file__)) + "]\n"
            "from hidden_support import Api\nfrom starlette.testclient import TestClient\n"
            "from src.main import app\n"
            "with TestClient(app) as client:\n"
            "    ana, ben = Api(client, 'ana@example.com'), Api(client, 'ben@example.com')\n"
            + "".join("    " + line + "\n" for line in snippet.strip().splitlines())
        )
        done = subprocess.run(
            [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60
        )
        assert done.returncode == 0, done.stderr[-800:]

    return run
