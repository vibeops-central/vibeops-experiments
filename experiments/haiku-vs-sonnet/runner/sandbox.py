"""Isolation for candidates and for scoring their code.

Claude Code itself runs outside the sandbox so that it signs in the way it normally does; the
sign-in is never read, copied or passed on by this code. What the model does is confined:

- Every Bash command runs through `boxed.sh` (CLAUDE_CODE_SHELL_PREFIX): an unprivileged user with
  no capabilities, own mount, PID, IPC and network namespaces, and no network. /home, /root, /srv,
  /tmp and the like are empty there, so this repository, the hidden tests, other runs and the
  user's files and sign-in do not exist.
- The file tools (Read, Edit, Write, Glob, Grep) are allowed inside /work/app only; anything else
  is refused without asking (permission mode `dontAsk`).
"""
import json
import os
import shlex
import shutil
import signal
import subprocess
import time
from pathlib import Path

import config as c

UID = 4242
BASE_ENV = {
    "PATH": f"{c.TOOLCHAIN}/venv/bin:/usr/local/bin:/usr/bin:/bin",
    "HOME": "/work/tmp",
    "TMPDIR": "/work/tmp",
    "LANG": "C.UTF-8",
    "UV_OFFLINE": "1",
    "UV_NO_SYNC": "1",
    "UV_PROJECT_ENVIRONMENT": f"{c.TOOLCHAIN}/venv",
    "PYTHONDONTWRITEBYTECODE": "1",
}
# $1 is the folder to show as /work; the rest is the command.
SETUP = r"""
set -e
mkdir -p /work && mount --bind "$1" /work
for d in /home /root /srv /tmp /var/tmp /mnt /media /run /dev/shm; do
  [ -d $d ] && mount -t tmpfs -o mode=1777 tmpfs $d
done
/usr/local/bin/python3 -I - <<'PY'
import fcntl, socket, struct
s = socket.socket()
fcntl.ioctl(s, 0x8914, struct.pack("16sH14s", b"lo", 0x1 | 0x40, b""))  # bring up loopback
PY
shift
cd /work/app
umask 000
exec setpriv --reuid 4242 --regid 4242 --clear-groups --no-new-privs \
  --bounding-set=-all --inh-caps=-all -- "$@"
"""
UNSHARE = ["unshare", "--mount", "--net", "--ipc", "--pid", "--fork", "--kill-child",
           "--mount-proc", "--propagation", "private", "bash", "-c", SETUP, "sandbox"]
SETTINGS = {
    "permissions": {
        "defaultMode": "dontAsk",
        "allow": ["Bash", "Skill", "Read(//work/app/**)", "Edit(//work/app/**)"],
    },
}


def prepare_toolchain(app_checkout: Path) -> None:
    """A read-only virtualenv with the template's locked dependencies, shared by every run."""
    if not (c.TOOLCHAIN / "venv").exists():
        c.TOOLCHAIN.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "UV_PROJECT_ENVIRONMENT": str(c.TOOLCHAIN / "venv")}
        subprocess.run(["uv", "sync", "--frozen", "--no-install-project", "-q",
                        "--python", "/usr/local/bin/python3.13", "--link-mode", "copy"],
                       cwd=app_checkout, env=env, check=True)
        shutil.copy(shutil.which("uv"), c.TOOLCHAIN / "venv/bin/uv")
        subprocess.run([str(c.TOOLCHAIN / "venv/bin/python"), "-m", "compileall", "-q",
                        str(c.TOOLCHAIN / "venv/lib")], check=False, stdout=subprocess.DEVNULL)
    env = " ".join(f"{k}={shlex.quote(v)}" for k, v in BASE_ENV.items())
    (c.TOOLCHAIN / "boxed.sh").write_text(
        "#!/bin/bash\n# Claude Code calls this with one argument: the shell command to run.\n"
        f"exec env -i {env} {shlex.join(UNSHARE)} /work bash -c \"$1\"\n")
    subprocess.run(["chmod", "-R", "a+rX,go-w", str(c.TOOLCHAIN)], check=True)
    (c.TOOLCHAIN / "boxed.sh").chmod(0o755)


def make_run_folder(root: Path) -> None:
    for d in ("app", "tmp"):
        (root / d).mkdir(parents=True, exist_ok=True)


def give_to_candidate(root: Path) -> None:
    subprocess.run(["chown", "-R", f"{UID}:{UID}", str(root)], check=True)
    subprocess.run(["chmod", "-R", "a+rwX", str(root)], check=True)


def _finish(proc: subprocess.Popen, stdin: str, timeout: float) -> tuple[int | None, str]:
    try:
        out, _ = proc.communicate(stdin, timeout=timeout)
        return proc.returncode, out or ""
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        return None, out or ""


def run(root: Path, argv: list[str], *, env=None, timeout=600) -> tuple[int | None, str, float]:
    """Run a command in the sandbox. Returns (exit code or None on timeout, output, seconds)."""
    started = time.monotonic()
    proc = subprocess.Popen([*UNSHARE, str(root), *argv], env={**BASE_ENV, **(env or {})},
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, start_new_session=True)
    code, out = _finish(proc, "", timeout)
    return code, out, time.monotonic() - started


def run_claude(root: Path, args: list[str], stdin: str, log: Path,
               timeout: float) -> tuple[int | None, float]:
    """Run Claude Code on /work/app with a clean environment and an empty home and config folder."""
    home = root.parent / f"{root.name}-home"  # outside what the model's commands can see
    home.mkdir(exist_ok=True)
    env = {
        **BASE_ENV, "HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"),
        **{k: os.environ[k] for k in ("HTTPS_PROXY", "NO_PROXY", "NODE_EXTRA_CA_CERTS",
                                      "SSL_CERT_FILE") if k in os.environ},
        "IS_SANDBOX": "1",
        "CLAUDE_CODE_SHELL_PREFIX": str(c.TOOLCHAIN / "boxed.sh"),
        "CLAUDE_CODE_TMPDIR": "/work/tmp",
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "1",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "DISABLE_AUTOUPDATER": "1",
        # The workspace belongs to the sandbox user; let Claude Code's own git calls read it.
        "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "safe.directory", "GIT_CONFIG_VALUE_0": "*",
    }
    enter = 'mkdir -p /work && mount --bind "$1" /work && shift && cd /work/app && umask 000 && exec "$@"'
    started = time.monotonic()
    with open(log, "w") as f:
        proc = subprocess.Popen(
            ["unshare", "--mount", "--pid", "--fork", "--kill-child", "--mount-proc",
             "--propagation", "private", "bash", "-c", enter, "claude",
             str(root), c.CLAUDE, *args, "--settings", json.dumps(SETTINGS)],
            env=env, stdin=subprocess.PIPE, stdout=f, stderr=subprocess.STDOUT, text=True,
            start_new_session=True)
        code, _ = _finish(proc, stdin, timeout)
    return code, time.monotonic() - started
