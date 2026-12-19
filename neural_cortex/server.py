"""Local HTTP API and static UI server (Python standard library only).

Security posture of this prototype:
* Binds to 127.0.0.1 only.
* Rejects requests whose Host header is not localhost/127.0.0.1 (DNS-rebinding guard).
* Every write needs the creator token (``X-Creator-Token``), compared in constant time.
* No CORS headers are sent, so other origins cannot read responses.
This is not a production authentication system; see docs/STATUS.md.
"""

from __future__ import annotations

import hmac
import json
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .directory import CREATOR, AgentDirectory, AuthorizationError, DirectoryError
from .directory.divisions import DIVISIONS
from .runtime import Runtime, RuntimeError_
from .safety.auth import Authenticator, DevTokenAuthenticator
from .safety.readiness import report as readiness_report
from .usage_stats import creator_usage

WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
_AGENT = re.compile(r"^/api/agents/(agt_[0-9a-f]{32})(?:/([a-z-]+))?$")


def make_handler(directory: AgentDirectory, creator_token: str, port: int,
                 runtime: Runtime | None = None, gateway=None, latch=None,
                 authenticator: Authenticator | None = None):
    auth = authenticator or DevTokenAuthenticator(creator_token)
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        server_version = "NeuralCortex/0.1"

        def log_message(self, fmt, *args):  # quieter logs
            pass

        # -------------------------------------------------------- helpers
        def _send(self, status: int, body: dict | list):
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _host_ok(self) -> bool:
            if self.headers.get("Host") not in allowed_hosts:
                self._send(HTTPStatus.FORBIDDEN, {"error": "bad host"})
                return False
            return True

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 64_000:
                raise DirectoryError("request too large")
            raw = self.rfile.read(n) if n else b"{}"
            try:
                body = json.loads(raw)
            except json.JSONDecodeError as e:
                raise DirectoryError(f"invalid JSON: {e}") from None
            if not isinstance(body, dict):
                raise DirectoryError("body must be a JSON object")
            return body

        # ------------------------------------------------------------ GET
        def do_GET(self):
            if not self._host_ok():
                return
            path = self.path.split("?", 1)[0]
            try:
                if path == "/api/summary":
                    summ = directory.summary()
                    if runtime is not None:
                        summ["runtime"] = runtime.summary(capacity=summ["capacity"])
                    return self._send(200, summ)
                if path == "/api/activity":
                    if runtime is None:
                        return self._send(200, {"runtime": None, "messages": [], "tasks": [],
                                                "events": [], "agent_states": {}})
                    q = dict(p.split("=", 1) for p in self.path.partition("?")[2].split("&")
                             if "=" in p)
                    try:
                        since = int(q.get("since", "0"))
                    except ValueError:
                        since = 0
                    return self._send(200, runtime.activity(since_seq=since))
                if path == "/api/health":
                    if runtime is None:
                        return self._send(200, {"status": "no-runtime", "checks": []})
                    return self._send(200, runtime.health())
                if path == "/api/models":
                    if gateway is None:
                        return self._send(200, {"gateway": None})
                    return self._send(200, {"policy": gateway.policy(), "models": gateway.models(),
                                            "usage": gateway.usage_report()})
                if path == "/api/readiness":
                    return self._send(200, readiness_report(
                        auth=auth.describe() if hasattr(auth, "describe") else None,
                        estop=None if latch is None else {**latch.status(),
                                                          "kind": "development latch",
                                                          "production_ready": False}))
                if path == "/api/usage/creator":
                    return self._send(200, creator_usage(directory.ledger_entries()))
                if path == "/api/divisions":
                    return self._send(200, DIVISIONS)
                if path == "/api/agents":
                    return self._send(200, [a.to_dict() for a in directory.list()])
                if path == "/api/relationships":
                    return self._send(200, directory.relationships())
                if path == "/api/ledger/verify":
                    r = directory.verify_ledger()
                    return self._send(200, {"ok": r.ok, "entries": r.entries,
                                            "first_bad_seq": r.first_bad_seq, "reason": r.reason})
                m = _AGENT.match(path)
                if m:
                    agent_id, sub = m.groups()
                    if sub is None:
                        return self._send(200, directory.get(agent_id).to_dict())
                    if sub == "history":
                        return self._send(200, directory.history(agent_id))
                    if sub == "name-suggestions":
                        return self._send(200, directory.name_suggestions(agent_id))
                    return self._send(404, {"error": "not found"})
            except DirectoryError as e:
                return self._send(404, {"error": str(e)})
            return self._static(path)

        def _static(self, path: str):
            rel = "index.html" if path in ("/", "") else path.lstrip("/")
            target = (WEB_ROOT / rel).resolve()
            if WEB_ROOT not in target.parents or not target.is_file():
                return self._send(404, {"error": "not found"})
            data = target.read_bytes()
            self.send_response(200)
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'self'; script-src 'self'")
            self.end_headers()
            self.wfile.write(data)

        # ----------------------------------------------------------- POST
        def do_POST(self):
            if not self._host_ok():
                return
            who = auth.verify(self.headers)
            if who is None:
                return self._send(HTTPStatus.UNAUTHORIZED, {"error": "creator token required"})
            path = self.path.split("?", 1)[0]
            try:
                b = self._body()
                if path == "/api/auth/check":
                    return self._send(200, who.to_dict())
                if path == "/api/emergency-stop":
                    if latch is None:
                        return self._send(409, {"error": "no emergency-stop latch configured"})
                    return self._send(200, latch.engage(by=CREATOR, reason=b.get("reason", ""),
                                                        directory=directory))
                if path == "/api/emergency-resume":
                    if latch is None:
                        return self._send(409, {"error": "no emergency-stop latch configured"})
                    latch.resume(actor=CREATOR, directory=directory)
                    return self._send(200, latch.status())
                ev = b.get("expected_version")
                if path == "/api/agents":
                    r = directory.create(
                        actor=CREATOR, name=b.get("name", ""),
                        specialisation=b.get("specialisation", ""),
                        division=b.get("division", ""), description=b.get("description", ""),
                        responsibilities=b.get("responsibilities"),
                        capabilities=b.get("capabilities"),
                        permitted_tools=b.get("permitted_tools"),
                        proposal_scope=b.get("proposal_scope"),
                        permission_level=b.get("permission_level", "READ"),
                        communication_style=b.get("communication_style", "formal"),
                        wave=b.get("wave"), model=b.get("model", "unassigned"))
                    return self._send(201, {"agent": r.agent.to_dict(), "warnings": r.warnings})
                if path == "/api/tasks":
                    if runtime is None:
                        return self._send(409, {"error": "no runtime attached"})
                    pipeline = b.get("pipeline")
                    t = runtime.submit_task(actor=CREATOR, title=b.get("title", ""),
                                            pipeline=pipeline if isinstance(pipeline, list) else [],
                                            work_units=b.get("work_units", 4),
                                            side_effects=bool(b.get("side_effects", False)))
                    return self._send(201, t)
                if path == "/api/relationships":
                    directory.relate(actor=CREATOR, source_id=b.get("source", ""),
                                     target_id=b.get("target", ""), kind=b.get("kind", ""))
                    return self._send(201, {"ok": True})
                m = _AGENT.match(path)
                if not m or m.group(2) is None:
                    return self._send(404, {"error": "not found"})
                agent_id, sub = m.groups()
                if sub == "rename":
                    r = directory.rename(actor=CREATOR, agent_id=agent_id,
                                         new_name=b.get("name", ""), expected_version=ev)
                elif sub == "configure":
                    r = directory.configure(actor=CREATOR, agent_id=agent_id,
                                            changes=b.get("changes", {}), expected_version=ev)
                elif sub == "permission":
                    r = directory.set_permission_level(actor=CREATOR, agent_id=agent_id,
                                                       level=b.get("level", ""),
                                                       expected_version=ev)
                elif sub == "status":
                    r = directory.set_status(actor=CREATOR, agent_id=agent_id,
                                             status=b.get("status", ""), expected_version=ev)
                elif sub == "role":
                    r = directory.assign_role(actor=CREATOR, agent_id=agent_id,
                                              role=b.get("role", ""))
                elif sub == "from-template":
                    r = directory.create_from_template(actor=CREATOR, template_id=agent_id,
                                                       name=b.get("name", ""))
                    return self._send(201, {"agent": r.agent.to_dict(), "warnings": r.warnings})
                else:
                    return self._send(404, {"error": "not found"})
                return self._send(200, {"agent": r.agent.to_dict(), "warnings": r.warnings})
            except AuthorizationError as e:
                return self._send(403, {"error": str(e)})
            except (DirectoryError, RuntimeError_, ValueError) as e:
                return self._send(400, {"error": str(e)})

    return Handler


def serve(directory: AgentDirectory, creator_token: str, port: int = 8250,
          runtime: Runtime | None = None, gateway=None, latch=None) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer(("127.0.0.1", port),
                                make_handler(directory, creator_token, port, runtime, gateway,
                                             latch))
    return httpd
