"""Command line: ``python -m neural_cortex <command>``.

  init [--demo]   create data/directory.db and data/creator.token
  serve [--port]  start the local API + UI on 127.0.0.1
  verify          verify the audit ledger hash chain
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

from .directory import AgentDirectory
from .seed import seed_demo, seed_foundation

DATA = Path(os.environ.get("NEURAL_CORTEX_DATA", Path.cwd() / "data"))


def _token_path() -> Path:
    return DATA / "creator.token"


def cmd_init(args) -> int:
    DATA.mkdir(parents=True, exist_ok=True)
    db = DATA / "directory.db"
    if db.exists():
        print(f"{db} already exists; refusing to overwrite.", file=sys.stderr)
        return 1
    d = AgentDirectory(db)
    found = seed_foundation(d)
    n = seed_demo(d, found) if args.demo else 0
    d.close()
    tp = _token_path()
    fd = os.open(tp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(secrets.token_urlsafe(32))
    print(f"Created {db} (2 organisational agents, {n} demo agents).")
    print(f"Creator token written to {tp} (permissions 600).")
    return 0


def cmd_serve(args) -> int:
    from .server import serve
    db = DATA / "directory.db"
    if not db.exists():
        print("Run `python -m neural_cortex init` first.", file=sys.stderr)
        return 1
    token = _token_path().read_text().strip()
    httpd = serve(AgentDirectory(db), token, args.port)
    print(f"NEURAL CORTEX on http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def cmd_verify(args) -> int:
    r = AgentDirectory(DATA / "directory.db").ledger.verify()
    print(f"ledger ok={r.ok} entries={r.entries} {r.reason}")
    return 0 if r.ok else 2


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="neural_cortex")
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--demo", action="store_true", help="add clearly marked demo agents")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8250)
    sub.add_parser("verify")
    args = p.parse_args(argv)
    return {"init": cmd_init, "serve": cmd_serve, "verify": cmd_verify}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
