"""Run a command as an unprivileged user that sees one run folder and (at most) the Claude API.

Own mount, PID, IPC and network namespaces. /home, /root, /srv, /tmp, /mnt and the like are
replaced by empty folders, so this repository, the hidden tests, other runs and the signed-in
user's settings do not exist inside. All capabilities are dropped.
"""
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import config as c

UID = 4242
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
exec setpriv --reuid 4242 --regid 4242 --clear-groups --no-new-privs \
  --bounding-set=-all --inh-caps=-all -- bash -c '
    if [ -S /work/net/proxy.sock ]; then
      python3 -I /opt/candidate-toolchain/netproxy.py forward /work/net/proxy.sock &
      for i in $(seq 50); do (exec 3<>/dev/tcp/127.0.0.1/8080) 2>/dev/null && break; sleep 0.1; done
    fi
    "$@"' bash "$@"
"""

BASE_ENV = {
    "PATH": f"{c.TOOLCHAIN}/venv/bin:/usr/local/bin:/usr/bin:/bin",
    "HOME": "/work/home",
    "TMPDIR": "/work/tmp",
    "LANG": "C.UTF-8",
    "UV_OFFLINE": "1",
    "UV_NO_SYNC": "1",
    "UV_PROJECT_ENVIRONMENT": f"{c.TOOLCHAIN}/venv",
    "PYTHONDONTWRITEBYTECODE": "1",
}
CLAUDE_ENV = {
    "HTTPS_PROXY": "http://127.0.0.1:8080",
    "NODE_EXTRA_CA_CERTS": f"{c.TOOLCHAIN}/ca.crt",
    "SSL_CERT_FILE": f"{c.TOOLCHAIN}/ca.crt",
    "CLAUDE_CONFIG_DIR": "/work/home/.claude",
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "1",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    "DISABLE_AUTOUPDATER": "1",
}


def prepare_toolchain(app_checkout: Path) -> None:
    """A read-only virtualenv with the template's locked dependencies, shared by every run."""
    if not (c.TOOLCHAIN / "venv").exists():
        c.TOOLCHAIN.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "UV_PROJECT_ENVIRONMENT": str(c.TOOLCHAIN / "venv")}
        subprocess.run(["uv", "sync", "--frozen", "--no-install-project", "-q",
                        "--python", "/usr/local/bin/python3.13", "--link-mode", "copy"],
                       cwd=app_checkout, env=env, check=True)
        uv = shutil.which("uv")
        shutil.copy(uv, c.TOOLCHAIN / "venv/bin/uv")
    shutil.copy(c.HERE / "netproxy.py", c.TOOLCHAIN)
    shutil.copy(os.environ["NODE_EXTRA_CA_CERTS"], c.TOOLCHAIN / "ca.crt")
    subprocess.run(["chmod", "-R", "a+rX,go-w", str(c.TOOLCHAIN)], check=True)


def make_run_folder(root: Path) -> None:
    for d in ("app", "home", "tmp", "net"):
        (root / d).mkdir(parents=True, exist_ok=True)


def give_to_candidate(root: Path) -> None:
    subprocess.run(["chown", "-R", f"{UID}:{UID}", str(root)], check=True)


def run(root: Path, argv: list[str], *, claude=False, env=None, stdin="", timeout=600,
        stdout=None) -> tuple[int | None, str, float]:
    """Returns (exit code or None on timeout, combined output or '' if redirected, seconds)."""
    full = {**BASE_ENV, **(CLAUDE_ENV if claude else {}), **(env or {})}
    proxy = None
    sock = root / "net/proxy.sock"
    if claude:
        sock.unlink(missing_ok=True)
        proxy = subprocess.Popen([sys.executable, "-I", str(c.HERE / "netproxy.py"), "serve",
                                  str(sock), str(root.parent / f"{root.name}.net.log")])
        while not sock.exists():
            time.sleep(0.05)
    started = time.monotonic()
    proc = subprocess.Popen(
        ["unshare", "--mount", "--net", "--ipc", "--pid", "--fork", "--kill-child",
         "--mount-proc", "--propagation", "private", "bash", "-c", SETUP, "sandbox",
         str(root), *argv],
        env=full, stdin=subprocess.PIPE, stdout=stdout or subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        out, _ = proc.communicate(stdin, timeout=timeout)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        code = None
    finally:
        if proxy:
            proxy.kill()
            proxy.wait()
            sock.unlink(missing_ok=True)
    return code, out or "", time.monotonic() - started
