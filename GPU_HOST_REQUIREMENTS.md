# GPU Host Requirements — Rich Gang Room UE5 Pixel Streaming (SPEC ONLY, 2026-10-30)

## Status — read this first

This document is a **requirements spec, not a deployment**. Nothing in it
has been provisioned, rented, bought, or built:

- No GPU host exists. No UE5 editor is installed in this environment.
  No packaged render node, no signalling server, and no stream exist.
- No LiveKit or Deepgram keys exist for this room.
- No price in this document is a quote. Every price cell says
  "to be quoted" on purpose — no current public price was verified
  for this spec, and inventing one would violate the project's
  no-mock-data rule. The price is Richard's provider choice, recorded
  at decision time, not assumed here.
- No performance figure in this document is a measurement. Resolution,
  frame rate, and latency are targets from `ROOM_SCENE_SPEC.md` (1080p60
  target) and must be reported as measured numbers — or "NOT MEASURED"
  — on the first real render pass. No 4K60 claim is made here, and no
  sub-100ms latency claim is made here.

What this spec does: it names exactly what Richard must decide and what
the operator must supply before any build can start, so the decision is
one choice, not a rediscovery.

## The stack this host serves (as recorded)

- Unreal Engine 5.4 scene (`RichGangRoom.uproject`, PixelStreaming
  plugin enabled) — the Room from `ROOM_SCENE_SPEC.md`.
- WebRTC Pixel Streaming video from the render node to the phone's
  thin client.
- LiveKit rooms for multi-agent voice; Deepgram for speech in/out
  (Nova-3 STT / Aura TTS per the existing app record). Voice is a
  separate path from the video stream and is NOT supplied by the GPU
  host — see "What the host does NOT supply".
- Flutter client contract: `flutter_app/lib/core/pixel_stream_client.dart`
  (currently `UnavailablePixelStreamClient` only). The client is
  deliberately unchanged by this spec — it keeps reporting UNAVAILABLE
  until a real stream exists. See `SIGNALLING_STREAM_CONTRACT.md`.

## Decision table — GPU host options

Choose ONE row. "Fits" is a judgement about fit, not a benchmark.

| Option | What it is | Fits this room if… | Open question / Richard's decision | Price |
|---|---|---|---|---|
| A. Single-GPU dedicated host | One dedicated server / workstation-class machine with one discrete GPU, hardware video encoder, and the UE5 packaged build running on it | The room is one persistent stream for one phone client at a time, which is the recorded use case. Start here unless a render pass proves one GPU insufficient. | Provider, region, and whether the machine is rented monthly or Richard-owned hardware. | To be quoted — Richard's provider choice |
| B. Cloud GPU VM | A cloud virtual machine with a GPU attached, same single-GPU shape as A but billed by the cloud provider | Richard prefers a cloud account over a dedicated host, or needs the host in a region a dedicated provider does not serve. | Cloud provider, GPU class offered by that provider, region, and billing model (on-demand vs reserved). | To be quoted — Richard's provider choice |
| C. Richard-owned workstation as render node | A physical machine Richard already controls, running the packaged build and signalling server | He wants no new recurring host bill and accepts that uptime, power, and network depend on that machine being on and reachable. | Which machine, its GPU, its network (static IP or dynamic DNS), and who restarts it after a power/network outage. | To be quoted — Richard's provider choice (or no new host spend if an existing machine is used; that is his call to record, not assumed here) |
| D. Multi-GPU / multi-node | More than one GPU, or more than one render node behind a matchmaker | A real render pass proves one GPU cannot hold the scene at the target, or more than one simultaneous viewer is a stated requirement. NOT the default. | Proof from a render pass, and a matchmaker/queue design. Do not choose this row on speculation. | To be quoted — Richard's provider choice |

What is NOT in the table, on purpose: no specific GPU model, no VRAM
number, and no vendor SKU. The scene's actual GPU demand has never been
measured (no editor build has run), so any model/VRAM figure would be
a guess dressed as a requirement. The first render pass on the chosen
host measures it; the table is then updated with the measured figure,
not the other way round.

## Host requirements (all rows)

### GPU and encoding
- One discrete GPU with a hardware video encoder (the encoder is what
  makes real-time WebRTC video from the render possible; a CPU-only
  encode is not assumed to hold the scene).
- GPU driver installed and matched to the GPU and OS (driver version
  recorded at build time; a driver newer than the one the build was
  tested against is a re-test, not a free upgrade).
- No GPU exists in this VM, so none of this can be verified here.
  The first verification happens on the chosen host, with the packaged
  build running.

### Operating system
- Windows for the packaged render node, following the UE 5.4 Pixel
  Streaming host convention. Linux is NOT assumed: a Linux host is
  only an option if the UE 5.4 Pixel Streaming infrastructure chosen
  for this build is confirmed to support it at build time.
- The OS choice, version, and update policy are recorded at build
  time. Automatic OS/driver updates on a persistent room host must be
  scheduled or disabled by the operator — an unattended reboot during
  a session is an operator decision, not an accident to discover.

### UE5 build
- Engine: Unreal Engine 5.4, matching the scaffold's
  `EngineAssociation`. A different engine version is a re-spec, not a
  silent substitution.
- Build: a packaged (not editor) build of `RichGangRoom` from
  `ROOM_SCENE_SPEC.md`, with the PixelStreaming plugin enabled.
- The packaged build is launched with the signalling server address
  supplied at deploy time (see the contract doc). No signalling URL,
  stream id, or host address is hard-coded in the project or in this
  spec — every address in the current tree is empty on purpose.
- Build artefacts (packaged build + signalling server config) are
  stored where the operator can reproduce the exact build. "It worked
  on the host once" is not a build record.

### Signalling server (Pixel Streaming)
- The Pixel Streaming signalling server shipped with the UE 5.4
  Pixel Streaming infrastructure (Node.js-based in the documented
  setup), running on the host or on a machine reachable from both
  the render node and the phone client.
- The signalling server is the meeting point, not the video path:
  it exchanges WebRTC session descriptions and ICE candidates between
  the render node (streamer) and the client (player); the video then
  flows peer-to-peer over WebRTC.
- If players are behind NATs or mobile networks, a STUN server and,
  where direct peer-to-peer fails, a TURN relay are required. Their
  addresses and credentials are deploy-time operator values, never
  guessed in source. A public STUN address is not assumed to be
  available or appropriate for a production room.
- See `SIGNALLING_STREAM_CONTRACT.md` for the full contract, message
  flow, and UNAVAILABLE states.

### Network and ports — to confirm against the deploy-time config
The port numbers below are Epic's documented Pixel Streaming defaults
(player HTTP/WS 80, HTTPS/WSS 443, streamer WS 8888), listed here so
the operator knows what to open — they are **not measured in this
environment**, and the UE 5.4 signalling server's own config file at
deploy time is the source of truth. If that config says different
numbers, the config wins and this section is updated.

| Path | Default (confirm at deploy) | Notes |
|---|---|---|
| Player → signalling server (HTTP/WS, or HTTPS/WSS over the internet) | 80 / 443 | The phone client connects here. Internet deployment requires HTTPS/WSS: a domain and a TLS certificate for the signalling host. |
| Render node (streamer) → signalling server (WS) | 8888 | The packaged UE build connects here, launched with the signalling address as a launch argument. |
| WebRTC media (UDP, ICE/STUN/TURN) | Provider/relay-dependent | UDP range and TURN port come from the ICE/TURN config at deploy time; they are not fixed numbers in this spec. |
| LiveKit / Deepgram (voice) | Separate from video | Voice traffic does not go through the Pixel Streaming signalling server. Its hosts, ports, and keys are a separate deploy-time record. |

- The host must be reachable from the phone client at the signalling
  address. A host behind a NAT without port forwarding, a domain, or
  a static/reachable address is not a deployable host — that is a
  deployment blocker to name, not a detail to skip.
- No firewall rule, domain, certificate, or TURN credential is
  created by this spec. Each is an operator action at deploy time.

### Storage, uptime, and operating mode
- The host stores: the packaged UE build, the signalling server and
  its config, and build/operator logs. No user data, conversation
  history, or voice audio is stored on the render node by this spec —
  persistence stays with the app's existing stores (see the
  Rust rusqlite / Room decision, which is separate from this host).
- Operating mode is Richard's decision, recorded before provisioning:
  - **Persistent room:** the render node runs continuously; the
    Room is always available. This is a continuous bill.
  - **Per-session:** the node starts on demand and stops when the
    session ends. This is cheaper when idle and slower to first
    frame. The start/stop trigger and its timeout are part of the
    decision, not an afterthought.
- Either way, the operator must be able to answer: is the node up,
  is the signalling server up, and is a stream currently being
  served — from logs and process state, not from a dashboard that
  guesses.

### Shutdown and cost-stop controls (mandatory, not optional)
A GPU host without a stop control is an open-ended bill. Before any
provisioning, the operator record must name all of these:

1. **Manual stop:** the exact command / console action that stops
   the render node and the signalling server, and who may run it.
2. **Idle stop:** if per-session mode is chosen, the idle timeout
   after which the node stops itself, and what counts as idle
   (no connected player for N minutes — N is Richard's number).
3. **Spend guard:** the provider's budget alert and/or hard cap, if
   the provider offers one, and who receives the alert. If the
   provider offers no hard cap, that fact is recorded — "no hard
   cap available" is a decision input, not a gap to hide.
4. **Failure stop:** if the packaged build crashes or the signalling
   server dies, the node does not restart in a loop and bill
   indefinitely. Restart policy (how many attempts, then stop and
   alert) is recorded at deploy time.
5. **Decommission:** the exact steps to delete the host, its disks,
   and its public address when the room is retired or moved. No
   orphaned GPU host is left running by default.

## What the host does NOT supply
- LiveKit rooms, Deepgram keys, or voice processing. Those are
  provider accounts and keys Richard controls separately (see the
  open SEC-01 note in the room README: server-side LiveKit token
  minting is preferred over on-device minting).
- Portraits or voice IDs for the 19 multiverse characters, or for
  any uncast character. The scene seats characters by name and role;
  casting is Richard's to supply, and unconfigured characters are
  labelled unconfigured in the scene, never faked.
- Any user data, any conversation store, or any inference provider.
  The render node renders the room; it does not run the agents'
  inference or hold their memory.
- Any claim about latency, resolution, or frame rate. Those are
  measured on the first live pass and reported as measured, or as
  "NOT MEASURED" until then.

## Open decisions — Richard's, in order
1. **Provider and host row (A–D above), and region.**
2. **Operating mode:** persistent room vs per-session, with the
   idle timeout if per-session.
3. **Budget:** monthly ceiling and spend guard (see cost-stop
   controls), recorded before provisioning — not after the first bill.
4. **GPU class:** only after the provider is chosen; no model is
   pre-selected in this spec because no render pass has measured
   demand.
5. **Domain and TLS:** signalling host domain + certificate for
   internet deployment, or a LAN-only scope if the room is never
   exposed to the internet.
6. **Voice accounts:** LiveKit and Deepgram provider choices and
   keys (separate from the host; server-side token minting per
   SEC-01).

## What is NOT done by this document
- No host provisioned, no account created, no money spent, no key
  generated, no domain bought, no editor build run, no stream live.
- The Flutter client is unchanged and still reports UNAVAILABLE.
- The next step after Richard's decisions is the first real build
  on the chosen host — not a claim that the room streams.
