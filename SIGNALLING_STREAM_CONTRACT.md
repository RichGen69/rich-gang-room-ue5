# Signalling + Stream Contract — Rich Gang Room UE5 Pixel Streaming (SPEC ONLY, 2026-10-30)

## Status — read this first

This is the contract a future real stream implementation will be built
against. It is **not** an implementation:

- No render node, no signalling server, no GPU host, and no stream
  exist. The only client implementation in the app is
  `UnavailablePixelStreamClient`, and this document deliberately does
  **not** change it — the client keeps reporting UNAVAILABLE until a
  real stream exists.
- No frame, video view, or "streaming" state is faked anywhere in this
  contract. A state is only ever entered when its entry condition has
  actually happened.
- No latency, resolution, or frame-rate figure in this document is a
  measurement. Where a number appears (for example the scene spec's
  1080p60 target), it is a target to measure against, and the client
  HUD rule from `ROOM_SCENE_SPEC.md` applies: show the measured
  number, or "NOT MEASURED".
- No signalling URL, stream id, host address, STUN/TURN address, or
  credential appears in this contract. Every address and credential
  is a deploy-time operator value, supplied at deploy time, never
  guessed in source. An empty address means unconfigured — never
  defaulted to a guessed host.

## Parties

| Party | Role |
|---|---|
| Render node (streamer) | The packaged UE 5.4 `RichGangRoom` build running on the GPU host. Renders the room, encodes video, and speaks WebRTC. |
| Signalling server | The Pixel Streaming signalling server (UE 5.4 Pixel Streaming infrastructure). Exchanges session descriptions and ICE candidates. It carries no video. |
| Phone client (player) | The Flutter app, speaking the signalling protocol over WebSocket and receiving WebRTC video. Today this is `UnavailablePixelStreamClient` only; a future implementation speaks this contract and nothing else is assumed about it here. |
| ICE / STUN / TURN | NAT traversal helpers. STUN discovers the public address; TURN relays media only when direct peer-to-peer fails. Addresses and credentials are deploy-time values. |
| Voice path (separate) | LiveKit rooms + Deepgram speech. Voice does NOT go through this signalling server and is NOT part of this contract's message flow. It is listed here only so nobody wires voice into the video signalling path by mistake. |

## Configuration the future implementation requires

All of these must be present and non-empty before a connect is even
attempted. Missing any one of them is an UNAVAILABLE state (see below),
not a fallback to a guessed value.

| Field | Meaning | Source |
|---|---|---|
| `signallingUrl` | WebSocket URL of the signalling server (ws/wss). | Deploy-time operator value. |
| `streamId` | The stream id on that signalling server. | Deploy-time operator value. |
| ICE servers | STUN and, if needed, TURN addresses + TURN credentials. | Deploy-time operator value, from the signalling server's ICE config. |
| TLS | HTTPS/WSS for internet deployment. | Domain + certificate for the signalling host, deploy-time. |

This matches the existing client contract exactly:
`PixelStreamConfig(signallingUrl, streamId)` with
`isConfigured` true only when both are non-empty. The future
implementation adds ICE/TLS as deploy-time configuration alongside
those two fields; it does not weaken `isConfigured`.

## Message flow (happy path, when everything exists)

This is the sequence the future implementation must follow. Each step
is gated on the previous step actually succeeding.

1. **Client checks configuration.** If `signallingUrl` or `streamId`
   is empty → UNAVAILABLE (`NO_STREAM_CONFIGURED`, below). No
   WebSocket is opened.
2. **Client opens a WebSocket to the signalling server** as a player,
   for `streamId`. State: `connecting`.
3. **Signalling server pairs player with streamer.** The render node
   must already be connected to the same signalling server as a
   streamer for the same `streamId`. If no streamer is connected →
   the client waits only as long as the implementation's stated
   timeout, then moves to `error` with the reason
   `NO_STREAMER_CONNECTED` — it does not pretend a stream exists,
   and it does not loop forever.
4. **WebRTC negotiation.** Session descriptions (offer/answer) and
   ICE candidates are exchanged through the signalling server.
   ICE gathering uses the configured STUN/TURN servers.
5. **Media flows peer-to-peer.** Video (and the room's audio, if the
   scene carries it) flows over WebRTC directly between render node
   and client — not through the signalling server. Input (touch,
   mouse, keyboard events, as the room's controls require) flows
   back over the same WebRTC data path to the render node.
6. **State becomes `streaming` only when frames are arriving.**
   "WebRTC connected" alone is not `streaming`; the first real frame
   is the entry condition. Until then the state stays `connecting`.
7. **Disconnect.** On client disconnect, the WebSocket closes, the
   WebRTC connection closes, and the state returns to `idle`. On
   streamer disconnect mid-session, the state moves to `error` with
   the reason `STREAMER_DISCONNECTED`, and no stale frame is kept
   on screen as if the stream were still live.
8. **Measured HUD values only.** Once streaming, the client may
   display resolution, frame rate, and latency — but only as numbers
   measured from the live session. Before any measurement, each reads
   "NOT MEASURED". No target is ever displayed as a result.

## UNAVAILABLE states — the complete list

The client must be able to report each of these distinctly, with the
reason naming the missing piece. These are the ONLY unavailable
reasons this contract defines; a vague "failed" reason is a contract
violation. Each reason maps to the existing `PixelStreamState.unavailable`
state; `error` is reserved for failures after a real connection
attempt (see the error list below).

| Reason code | When it is reported | What it means / what fixes it |
|---|---|---|
| `NO_GPU_HOST` | No GPU host has been provisioned, or the host is known to be stopped. | There is no machine to render on. Fix: provision a host per `GPU_HOST_REQUIREMENTS.md` (Richard's provider/budget decision). |
| `NO_EDITOR_BUILD` | A host may exist, but no packaged UE 5.4 `RichGangRoom` build has been produced or deployed on it. | The scaffold (`.uproject`, scene spec, starting `DefaultEngine.ini`) is not a build. Fix: run the UE 5.4 editor/packaging build on the host and deploy the packaged build. |
| `NO_SIGNALLING_SERVER` | No signalling server is running at the configured address, or no signalling address is configured at all. | The player and streamer have no meeting point. Fix: start the UE 5.4 Pixel Streaming signalling server and supply its address at deploy time. |
| `NO_STREAM_CONFIGURED` | `signallingUrl` or `streamId` is empty. | The app has no stream to connect to. Fix: supply both values from the deployment; never guess them. |
| `NO_STREAMER_CONNECTED` | The signalling server is reachable but no streamer is connected for this `streamId` (covered under the timeout in step 3 for a live attempt; reported as unavailable when the absence is known before connecting). | The render node is not running or not registered. Fix: start the packaged build with the signalling address. |
| `NO_VOICE_KEYS` | The video path could exist, but LiveKit/Deepgram keys or accounts for the room's voice path are missing. | This reason is reported only for the voice path's unavailability; it must NOT be used to block or fake the video path, and video must not be reported as streaming on the strength of voice keys alone. Fix: Richard's LiveKit/Deepgram provider choices and keys (server-side token minting per SEC-01). |

Mapping to the existing client (unchanged by this spec):

- `UnavailablePixelStreamClient.connect()` with an empty config
  already reports unavailable with a "no signalling URL and no stream
  id" reason — that is `NO_STREAM_CONFIGURED` in this contract's
  terms, and the future implementation must keep that exact behaviour
  for empty configs.
- `UnavailablePixelStreamClient.connect()` with a non-empty config
  already reports unavailable with a "no implementation / no node /
  no host / no signalling server" reason — that is the umbrella
  under which `NO_GPU_HOST`, `NO_EDITOR_BUILD`, and
  `NO_SIGNALLING_SERVER` sit until the implementation can
  distinguish them. The future implementation must split that
  umbrella into the distinct reason codes above; it must not
  collapse distinct missing pieces back into one vague reason.

## Error states (after a real connection attempt)

`PixelStreamState.error` is for failures that happen only after a
connection was genuinely attempted. It is never used for a missing
configuration — that is unavailable, above.

| Reason | When |
|---|---|
| `SIGNALLING_UNREACHABLE` | The WebSocket to a configured signalling address could not be opened (host down, port closed, TLS failure). |
| `NEGOTIATION_FAILED` | Signalling succeeded but WebRTC negotiation failed (offer/answer or ICE failure, including no usable ICE candidate). |
| `STREAMER_DISCONNECTED` | A stream that was live (or negotiating) lost its streamer. |
| `MEDIA_TIMEOUT` | Negotiation completed but no frame arrived within the implementation's stated timeout. The state is error, not streaming. |

## What this contract forbids

- Fake frames, placeholder video, looped recordings, or still images
  presented as a live stream.
- A `streaming` state entered on WebSocket connection alone, before
  the first frame.
- Guessed signalling URLs, stream ids, ICE servers, or credentials.
- Latency, resolution, or frame-rate figures that were not measured
  in the live session — including the scene spec's targets, which
  are targets, not results.
- Wiring voice (LiveKit/Deepgram) through the video signalling
  server, or reporting video as available because voice keys exist.
- Changing `UnavailablePixelStreamClient` to claim a stream. The
  client changes only when a real render node and signalling server
  exist to build against, and the change is verified by a live pass
  (see below).

## Verification gate — when this contract is considered implemented

None of these are met today; listing them is the definition of done,
not a claim of progress:

1. A GPU host is provisioned per `GPU_HOST_REQUIREMENTS.md`
   (Richard's provider/budget decision recorded).
2. A packaged UE 5.4 build of the room runs on that host.
3. The signalling server runs and the packaged build registers as a
   streamer for a real `streamId`.
4. A Flutter implementation of this contract connects, receives a
   real first frame (state `streaming`), and disconnects cleanly
   (state `idle`).
5. The live pass reports measured resolution, frame rate, and
   latency — or "NOT MEASURED" for any value not measured — and
   the UNAVAILABLE reasons above are each demonstrated by removing
   the corresponding piece (host stopped, build absent, signalling
   down, config empty, keys absent) and observing the correct
   reason code.

Until all five are met, the room's honest state is UNAVAILABLE, and
the Room screen keeps showing its existing Flutter/glTF stage.
