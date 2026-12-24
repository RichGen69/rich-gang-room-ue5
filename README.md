# Rich Gang Room — UE5 Pixel-Streaming Build (STARTED 2026-10-25)

## What this is
The Room as Richard directed it: one persistent, highly polished room
that is simultaneously the Freak Show midway, the WTF Zone neon
backroom, and the Twilight Zone — streamed to the phone, not rendered
on it. Unreal Engine 5 scene on GPU edge nodes, WebRTC Pixel
Streaming video to a thin client, LiveKit rooms for multi-agent
voice, Deepgram for speech in/out.

## What exists today (honest)
- This scaffold: `RichGangRoom.uproject` (target UE 5.4, PixelStreaming
  plugin enabled, Blueprint-only — no C++ module is declared until a
  real `Source/` tree lands) + `Config/DefaultEngine.ini` (starting
  render values). `tools/validate_scaffold.py` checks scaffold
  consistency without an editor (it does not claim a build).
- `ROOM_SCENE_SPEC.md`: the room's look, layout, seats, and lighting.
- The Flutter-side contract: `flutter_app/lib/core/pixel_stream_client.dart`
  — states, config, and the only implementation that exists, which
  reports UNAVAILABLE with the reason. No frame is faked anywhere.
- The cast it seats: the merged registry — 10 configured + 32
  registry-only = 42 (see `flutter_app/assets/characters.json`).

## What does NOT exist (do not claim otherwise)
- No UE5 editor is installed in this environment; no editor build,
  no packaged render node, and no GPU host exist.
- No signalling server, no stream URL, no LiveKit/Deepgram keys for
  this room.
- No portraits for the 19 multiverse characters, no voice IDs for
  any uncast character. The scene spec seats characters by name and
  role; their visual/voice casting is still Richard's to supply.

## GPU host + signalling specs (2026-10-30, spec only — nothing provisioned)
- `GPU_HOST_REQUIREMENTS.md`: GPU host decision table (no verified
  prices — every price cell is "to be quoted"), OS/driver, UE5 build,
  signalling, network/ports, and mandatory shutdown/cost-stop controls.
- `SIGNALLING_STREAM_CONTRACT.md`: the signalling + stream contract
  a future real implementation builds against, with distinct
  UNAVAILABLE reasons (no host, no editor build, no signalling
  server, no stream configured, no streamer connected, no voice
  keys). The Flutter client is unchanged and still reports
  UNAVAILABLE.

## Architecture (the build order, each verified before the next)
1. **GPU host decision** (Richard's): provider + budget. Pixel
   streaming is a server bill — the render node runs 24/7 only if
   he wants a persistent room; otherwise it spins up per session.
2. **UE5 scene build** on that host: the room from ROOM_SCENE_SPEC.md,
   10 configured characters seated at the boardroom table, the 32
   registry-only as gallery/alcove presences (labelled honestly as
   unconfigured until portraits/voices land).
3. **Signalling + WebRTC**: Pixel Streaming signalling server on the
   host; the Flutter client implements the signalling protocol
   (flutter_webrtc — NOT currently a dependency) against the real
   stream, replacing `UnavailablePixelStreamClient`.
4. **Voice path**: LiveKit rooms (who speaks, who is on stage) +
   Deepgram Nova-3 STT / Aura TTS. The app already has a Deepgram
   client (Nova-3 + Aura-2) and LiveKit token code; mic capture is
   NOT yet wired — that wiring is part of this slice, and the
   on-device LiveKit token minting carries the open SEC-01 finding
   (server minting preferred).
5. **Live pass**: a real streamed session, verified frame + voice,
   before anything is called done or shown to a buyer.

## Seat map (from the spec)
- Boardroom table (seated, speaking): the 10 configured — Danny
  (flagship, head of table), Dan, Rich, Crazy Kelly, Freddy, Tammy,
  Sally, Leo, Capricorn, Aquarius.
- Midway gallery (present, labelled unconfigured): the 19 multiverse
  + the 13 Tier-10 registry-only, arranged by universe — WTF Zone
  corner, Twilight Zone door, Freak Show midway, Salon Annex,
  Neon-Beach window, Anime alcove.
- The Twilight Zone door never opens. That is a design decision,
  not a missing feature.

---

## Rights reserved

© Rich Gang AI Productions. All rights reserved. Viewing this repository grants no right to use the code, IP, characters, brand, or artwork. Those rights transfer only through a sale.
