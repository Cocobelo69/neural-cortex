"""Command line: ``python -m neural_cortex <command>``.

  init [--empty]  create data/directory.db (Document 4 roster) and data/creator.token
  serve [--port] [--runtime]
                  start the local API + UI on 127.0.0.1; --runtime also runs the
                  stub agent runtime (real tasks and messages, no language model)
  stub-session    as the creator, move Wave 1 agents DRAFT -> TESTING -> ACTIVE in the
                  local directory so the stub runtime has agents to run (ledgered)
  verify          verify the audit ledger hash chain
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

from .directory import AgentDirectory
from .seed import seed_roster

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
    n = 0 if args.empty else len(seed_roster(d))
    d.close()
    tp = _token_path()
    fd = os.open(tp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(secrets.token_urlsafe(32))
    print(f"Created {db} with {n} agents (Document 4 roster, all DRAFT).")
    print(f"Creator token written to {tp} (permissions 600).")
    return 0


def cmd_serve(args) -> int:
    from .server import serve
    db = DATA / "directory.db"
    if not db.exists():
        print("Run `python -m neural_cortex init` first.", file=sys.stderr)
        return 1
    token = _token_path().read_text().strip()
    directory = AgentDirectory(db)
    runtime = loop = None
    if args.runtime:
        from .runtime import Runtime, RuntimeLoop
        runtime = Runtime(directory, DATA / "operational.db")
        loop = RuntimeLoop(runtime)
        loop.start()
    from .models.gateway import ModelGateway
    gateway = ModelGateway(directory, DATA / "models.db")  # paid usage off until a budget is approved
    httpd = serve(directory, token, args.port, runtime, gateway)
    print(f"NEURAL CORTEX on http://127.0.0.1:{args.port}  (Ctrl+C to stop)"
          + ("  [stub runtime running]" if runtime else ""))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if loop:
            loop.stop()
    return 0


def cmd_stub_session(args) -> int:
    d = AgentDirectory(DATA / "directory.db")
    n = 0
    for a in d.list(include_archived=False):
        if a.wave == args.wave and a.status in ("DRAFT", "TESTING"):
            if a.status == "DRAFT":
                d.set_status(actor="creator", agent_id=a.id, status="TESTING")
            d.set_status(actor="creator", agent_id=a.id, status="ACTIVE")
            n += 1
    print(f"Activated {n} wave-{args.wave} agents for the stub runtime (recorded in the ledger).")
    return 0


def cmd_verify(args) -> int:
    r = AgentDirectory(DATA / "directory.db").ledger.verify()
    print(f"ledger ok={r.ok} entries={r.entries} {r.reason}")
    return 0 if r.ok else 2


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="neural_cortex")
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--empty", action="store_true", help="start with no agents")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8250)
    s.add_argument("--runtime", action="store_true", help="run the stub agent runtime")
    ss = sub.add_parser("stub-session")
    ss.add_argument("--wave", type=int, default=1)
    sub.add_parser("verify")
    args = p.parse_args(argv)
    return {"init": cmd_init, "serve": cmd_serve, "verify": cmd_verify,
            "stub-session": cmd_stub_session}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
