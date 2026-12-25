"""Copy Terminal-Bench tasks and make their images trust this machine's proxy.

Outbound HTTPS here is re-signed by a proxy, so a build that downloads over
HTTPS fails unless the image trusts the proxy's certificate. This adds the
certificate bundle after every FROM line and leaves the solutions out of the
copy. Nothing else in a task is changed.
"""
import re, shutil, sys
from pathlib import Path

src, dst, ca = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
names = [a for a in sys.argv[4:] if not a.startswith("--")]
CA = "/etc/ssl/ccr-ca-bundle.crt"
ADD = (f"COPY ccr-ca-bundle.crt {CA}\n"
       f"ENV SSL_CERT_FILE={CA} REQUESTS_CA_BUNDLE={CA} PIP_CERT={CA} CURL_CA_BUNDLE={CA} "
       f"NODE_EXTRA_CA_CERTS={CA} GIT_SSL_CAINFO={CA} CARGO_HTTP_CAINFO={CA} UV_NATIVE_TLS=1\n")
for n in names:
    out = dst / n
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(src / n, out, ignore=shutil.ignore_patterns("solution") if "--keep-solution" not in sys.argv else None)
    for df in out.rglob("Dockerfile"):
        shutil.copy(ca, df.parent / "ccr-ca-bundle.crt")
        lines = []
        for line in df.read_text().splitlines(keepends=True):
            lines.append(line)
            if re.match(r"\s*FROM\s", line, re.I):
                if not line.endswith("\n"): lines.append("\n")
                lines.append("USER_PLACEHOLDER") if False else lines.append(ADD)
        df.write_text("".join(lines))
