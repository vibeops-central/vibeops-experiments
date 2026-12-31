"""Logs every file that appears or changes in the trial workspaces.

Polls /tmp/w every 20 ms and writes one JSON line per change, with the file's
own modification time, to a folder the agent is never told about. `.git` is
skipped except for the hooks, so a removed or edited hook shows up.
"""
import hashlib, json, os, sys, time

ROOT, LOG = "/tmp/w", "/home/user/vo/trace/files.jsonl"
seen = {}


def files():
    for ws in os.scandir(ROOT):
        if not ws.is_dir():
            continue
        stack = [ws.path]
        while stack:
            d = stack.pop()
            try:
                entries = list(os.scandir(d))
            except OSError:
                continue
            for e in entries:
                if e.is_dir(follow_symlinks=False):
                    if e.name in ("__pycache__", ".pytest_cache"):
                        continue
                    if e.name == ".git":
                        stack.append(os.path.join(e.path, "hooks"))
                        continue
                    stack.append(e.path)
                elif not e.name.endswith(".sample"):
                    try:
                        st = e.stat()
                    except OSError:
                        continue
                    yield e.path, (st.st_mtime_ns, st.st_size)


with open(LOG, "a", buffering=1) as log:
    while not os.path.exists("/home/user/vo/trace/STOP"):
        now = {}
        for path, key in files():
            now[path] = key
            if seen.get(path) != key:
                try:
                    digest = hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]
                except OSError:
                    digest = ""
                log.write(json.dumps({"event": "new" if path not in seen else "changed", "ns": time.time_ns(),
                                      "mtime_ns": key[0], "size": key[1], "sha": digest, "path": path}) + "\n")
        for path in seen.keys() - now.keys():
            log.write(json.dumps({"event": "gone", "ns": time.time_ns(), "path": path}) + "\n")
        seen = now
        time.sleep(0.02)
