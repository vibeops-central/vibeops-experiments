"""Logs every Python process that starts inside a trial workspace.

Installed as a .pth file in each interpreter's site-packages for the length of
the trial, so the log does not depend on what the agent says it ran. One JSON
line when the process starts and one when it ends, in a folder the agent is
never told about.
"""
import atexit, json, os, sys, time

ROOT = "/tmp/w/"
LOG = "/home/user/vo/trace/python.jsonl"


def _write(row):
    try:
        with open(LOG, "a") as f:
            f.write(json.dumps(row) + "\n")
    except OSError:
        pass


def _start():
    try:
        cwd = os.getcwd()
    except OSError:
        return
    if not cwd.startswith(ROOT) or os.environ.get("VO_SKIP"):
        return
    argv = getattr(sys, "orig_argv", sys.argv)
    base = {"pid": os.getpid(), "cwd": cwd, "argv": argv, "hook": bool(os.environ.get("VO_HOOK"))}
    _write({"event": "start", "ns": time.time_ns(), **base})
    state = {"code": 0}
    real_exit = sys.exit

    def exit_(code=0):
        state["code"] = code
        real_exit(code)

    sys.exit = exit_
    real_hook = sys.excepthook

    def hook(*a):
        state["code"] = 1
        real_hook(*a)

    sys.excepthook = hook
    atexit.register(lambda: _write({"event": "end", "ns": time.time_ns(), "code": state["code"], **base}))


_start()
