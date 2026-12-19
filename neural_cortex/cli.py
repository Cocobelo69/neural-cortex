"""Command line: ``python -m neural_cortex <command>``.

  init [--empty]  create data/directory.db (Document 4 roster) and data/creator.token
  serve [--port] [--runtime]
                  start the local API + UI on 127.0.0.1; --runtime also runs the
                  stub agent runtime (real tasks and messages, no language model)
  stub-session    as the creator, move Wave 1 agents DRAFT -> TESTING -> ACTIVE in the
                  local directory so the stub runtime has agents to run (ledgered)
  verify          verify the audit ledger hash chain
  stop [reason]   EMERGENCY STOP: writes the latch file directly; works with the
                  server, coordinator and policy engine down (development latch)
  resume          the creator resumes after a stop (recorded in the ledger first)
  readiness       print which controls are development substitutes
  token           print the creator token to paste into "Modalità creatore"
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
        f.write(secrets.token_urlsafe(32) + "\n")
    print(f"Created {db} with {n} agents (Document 4 roster, all DRAFT).")
    print(f"Creator token written to {tp} (permissions 600).")
    _latch().initialise()
    print("Emergency-stop latch created in the RUN state (development substitute).")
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
        runtime = Runtime(directory, DATA / "operational.db", latch=_latch())
        loop = RuntimeLoop(runtime)
        loop.start()
    from .models.gateway import ModelGateway
    gateway = ModelGateway(directory, DATA / "models.db")  # paid usage off until a budget is approved
    if args.local_model:
        if runtime is None:
            print("--local-model needs --runtime.", file=sys.stderr)
            return 1
        if not args.model_licence:
            print("--model-licence is required (use is personal and commercial: check the "
                  "model's licence first).", file=sys.stderr)
            return 1
        from .models.local_backend import LocalChatBackend
        backend = LocalChatBackend(args.local_model, model=args.model_name)
        model_id = f"local:{args.model_name}"
        if not any(m["model_id"] == model_id for m in gateway.models()):
            gateway.register_model(actor="creator", model_id=model_id, kind="local",
                                   licence=args.model_licence,
                                   commercial_ok=args.model_licence_commercial)
        agent = next((a for a in directory.list(include_archived=False)
                      if a.name == args.model_agent or a.specialisation == args.model_agent), None)
        if agent is None:
            print(f"No agent named {args.model_agent!r}.", file=sys.stderr)
            return 1
        runtime.attach_model_agent(actor="creator", agent_id=agent.id, gateway=gateway,
                                   backend=backend, model_id=model_id,
                                   exception_note="creator exception: experimental local-model "
                                                  "agent before G0/G1, read-only, test data")
        print(f"EXPERIMENTAL: {agent.name} answers through {args.local_model} ({model_id}). "
              "Not production; recorded in the ledger.")
    httpd = serve(directory, token, args.port, runtime, gateway, _latch())
    print(f"Data folder: {DATA}  (creator token: python3 -m neural_cortex token)")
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


def _latch():
    from .safety.estop import StopLatch
    return StopLatch(DATA / "emergency-stop.latch")


def cmd_stop(args) -> int:
    d = None
    try:
        d = AgentDirectory(DATA / "directory.db")
    except Exception:
        pass        # the stop does not depend on the directory or the ledger
    info = _latch().engage(by="creator", reason=" ".join(args.reason), directory=d)
    print(f"EMERGENCY STOP engaged at {info['at']} (ledger recorded: {info['ledger_recorded']}).")
    return 0


def cmd_resume(args) -> int:
    _latch().resume(actor="creator", directory=AgentDirectory(DATA / "directory.db"))
    print("Resumed by the creator (recorded in the ledger).")
    return 0


def cmd_readiness(args) -> int:
    from .safety.readiness import report
    r = report()
    print(r["statement"])
    for c in r["controls"]:
        print(f"- {c['control']}: {c['current']}  ->  production: {c['production']}"
              + ("  [needs purchase]" if c["needs_purchase"] else ""))
    return 0


def cmd_token(args) -> int:
    tp = _token_path()
    if not tp.exists():
        print(f"No token at {tp}: run init in this folder first.", file=sys.stderr)
        return 1
    print(tp.read_text().strip())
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
    s.add_argument("--local-model", metavar="URL",
                   help="EXPERIMENTAL: loopback URL of llama-server or Ollama, e.g. http://127.0.0.1:8080")
    s.add_argument("--model-name", default="local", help="model name sent to the local server")
    s.add_argument("--model-agent", default="Technical documentation researcher",
                   help="name or specialisation of the READ/ANALYSE agent that uses the model")
    s.add_argument("--model-licence", help="licence of the model weights, e.g. Apache-2.0")
    s.add_argument("--model-licence-commercial", action="store_true",
                   help="the model licence allows commercial use")
    ss = sub.add_parser("stub-session")
    ss.add_argument("--wave", type=int, default=1)
    sub.add_parser("verify")
    st = sub.add_parser("stop")
    st.add_argument("reason", nargs="*")
    sub.add_parser("resume")
    sub.add_parser("readiness")
    sub.add_parser("token")
    args = p.parse_args(argv)
    return {"init": cmd_init, "serve": cmd_serve, "verify": cmd_verify,
            "stub-session": cmd_stub_session, "stop": cmd_stop, "resume": cmd_resume,
            "readiness": cmd_readiness, "token": cmd_token}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
