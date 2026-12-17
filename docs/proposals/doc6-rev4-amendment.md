# Document 6 — Implementation Roadmap: Revision 4 amendment (proposed)

17 December 2026 · Status: **PROPOSED, not approved by the creator.**
This text amends only the affected sections of Document 6 Revision 3. Revisions 2 and 3 and
their change logs (Δ6.01–Δ6.12) stay as they are. Labels: **[C]** requested by the creator,
**[A]** recommended by the assistant, needs approval.

Requested by the creator on 17 Dec 2026 [C]: add the 3D visualisation to the roadmap. It must
cover architecture, rendering technology, node representation, connections, real-time data,
navigation, performance testing and verification against real activity. The particle cloud
stays illustrative, and no activity is ever invented.

## Phase 5 — new milestone 5.7 [A] Δ6.13

| # | Milestone | Deliverables | Depends on | Estimate | Exit test |
|---|---|---|---|---|---|
| 5.7 | Live 3D activity view | Read-only 3D view of the Agent Directory and live activity, inside the creator console; activity stream from the console backend; illustrative layer clearly labelled; table view with the same data | 5.5 (console, authentication), 5.6 (metrics) | 2–3 weeks | A recorded stream of N messages draws exactly N pulses; a seeded agent fault turns its node red within 2 s; with the runtime disconnected the view shows "disconnected" and no pulses; counts on screen match the ledger; performance targets met |

**Why after 5.5 and 5.6:** the view needs the console's authentication and the real message bus
(5.3), runtime (5.4) and metrics (5.6) as data sources. Before then it can show only the
directory and stub data, which the prototype already does.

**Effect on the schedule:** Phase 5 becomes 21–26 weeks (was 19–23); the total becomes 47–62
weeks (was 45–59); first usable system after about 25–32 weeks (was 23–29). The estimate is
lower than for a new console component because the prototype view (raw WebGL, no
dependencies) is reused. It has not been validated against real progress. Δ6.14

**Scope of milestone 5.7:**

1. **Architecture.** The view reads from one read-only endpoint of the console backend, which
   subscribes to the message bus (5.3) and the metrics store (5.6). It has no write path: every
   change (rename, suspend, permission) goes through the console and the approval gateway, as in
   5.5. It never reads databases directly.
2. **Rendering technology.** WebGL 2 in the browser, written without third-party libraries (as
   in the prototype), so no new dependency passes the admission gate. A library such as
   three.js would be a new dependency and would need admission first.
3. **Node representation.** One node per agent in the directory, with its immutable ID,
   name, division colour, wave and status. Runtime states are drawn distinctly: active, idle,
   error, unavailable, suspended. Empty capacity slots (up to the 250 target) are drawn as
   empty slots, never as agents.
4. **Connections.** Two kinds, never mixed: configured relationships from the directory
   (static lines) and real messages (pulses). Each pulse corresponds to one stored message,
   coloured by message type; selecting it shows its message ID and ledger entry.
5. **Real-time data.** Push from the backend (server-sent events or WebSocket), with a
   sequence cursor so nothing is skipped or duplicated after a reconnect. Shown: task progress,
   agent states, concurrency, resource use, system health, warnings and errors. If the stream
   stops, the view says so and stops drawing activity.
6. **Navigation.** Orbit, zoom and pan; cortex, division and grid layouts; filters by wave,
   division, state and permission level; search by name or ID; agent profile on selection;
   keyboard access and a reduced-motion mode; a table view carrying the same data.
7. **Performance testing.** Targets on the Stage 1 machine: 60 frames per second at 1080p with
   250 agent nodes and 1,000 messages a minute, and at least 30 frames per second at 4K; the view
   uses at most 10% of one CPU core while idle. Measured with a recorded load script, results in
   the ledger.
8. **Verification against real activity.** The exit tests above. In addition, every visual
   element carries its source (agent ID, message ID, ledger sequence or metric name). Anything
   without a source belongs to the illustrative layer, which is labelled on screen.

## Gate G1 (addition) Δ6.15
G1 also requires the 5.7 exit tests.

## Before G0 (clarification) Δ6.16
The prototype written on 17 Dec 2026 (standard-library Python, SQLite, raw WebGL, stub agents)
installs nothing and stays outside the gates. It satisfies no milestone and is not deployed.
Its use for 5.7 is described in the migration plan.

## Low-cost, incremental hardware path [C, A] Δ6.18
Requested by the creator on 17 Dec 2026 [C]: develop on the creator's existing Mac (M5,
16 GB), prioritise free software and local models, keep paid APIs disabled until a budget is
approved, and postpone hardware purchases. Proposed handling [A]:

- Phase 5 milestones may be built and exercised on the creator's Mac, with services in a
  Linux VM (free software). Every development substitute is declared on screen and in a
  readiness report, and is never represented as production-ready.
- Exit tests that need hardware (5.2: hardware keys, emergency-stop device, emergency stop
  unreachable) run first against the development substitutes (local token or platform passkey,
  file latch). They **must be re-run on the real hardware before G1**.
- The production architecture, the Five Laws, the permission ladder and creator authority do
  not change.

## Gate G1 (addition) Δ6.19
Before G1: two FIDO2 hardware keys, the emergency-stop device and offline escrow media are
in place, and the hardware-dependent 5.2 exit tests pass on them. A separate Linux host is
strongly recommended before any code-running agent handles real data or access.

## Costs (addition) Δ6.20
The minimum path becomes €0 until G1. Essential purchases before G1 are estimated at about
€40–200 (unverified, lower if the creator already owns suitable devices). The 64 GB host and
the GPU host become optional upgrades.

## Decisions for you, Sir (added) Δ6.17
- Approve milestone 5.7 and its place after 5.5 and 5.6, or move the view to Phase 6 alongside
  Wave 1 (this keeps Phase 5 at 19–23 weeks but leaves G1 without a live view).
- Confirm WebGL 2 without libraries for the view.

## Revision 4 change log (proposed)

| ID | Section | Correction | Type |
|---|---|---|---|
| Δ6.13 | Phase 5 | Milestone 5.7, live 3D activity view, added | Sequencing |
| Δ6.14 | Summary | Phase 5 21–26 weeks; total 47–62 weeks; first use 25–32 weeks | Precision |
| Δ6.15 | Gate tests | G1 includes the 5.7 exit tests | Consistency |
| Δ6.16 | Phase 5 | Status of the pre-G0 prototype stated | Precision |
| Δ6.17 | Decisions | Two decisions added | Consistency |
| Δ6.18 | Phase 5 | Development on the creator's Mac with declared substitutes; hardware exit tests re-run before G1 | Sequencing |
| Δ6.19 | Gate tests | G1 requires the hardware keys, stop device and escrow media in place | Consistency |
| Δ6.20 | Costs | Minimum path €0 until G1; essential and optional purchases separated | Precision |
