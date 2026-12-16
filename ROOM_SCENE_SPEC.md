# Room Scene Spec — The Freak Show / WTF Zone / Twilight Zone Room

Target (not a measurement): 60fps streamed video, triple-A lighting
and materials, from a GPU render node. Every number here is a target
for the first real render pass, not a result.

## The room in one paragraph
A boardroom that is also a midway. Velvet drapes and gilt marquee
bulbs on one wall, neon beer signs and a backroom haze on another,
and a black-and-white doorway at the far end that never opens and
never explains itself. The boardroom table from the existing Room
render sits at the center under a ring light. Off one side: the
Salon Annex (pink chairs, a dryer dome that watches). Off the
other: a neon-beach window (the gang's dimension, visible, not
entered). An anime alcove glows quietly in the corner. Smoke drifts
through the salon side on its own schedule.

## Layout
- **Center:** boardroom table, 10 seats (the configured cast).
  Danny at the head. A holographic globe above the table (the
  existing Room render's centerpiece, kept).
- **WTF Zone corner:** Babs's hosting perch, Carl's witness chair,
  Undra's hooded alcove, Buck's barstool at the end of a short bar.
- **Twilight Zone door:** far wall, monochrome, slightly ajar,
  light spilling in black-and-white. Jack Thrill performs in front
  of it; Mister Smoke drifts near it. It does not open.
- **Freak Show midway:** Chrome Grin's chrome booth, Pearl's
  matron's table, Sterling and Asher's deal corner.
- **Salon Annex:** pink chairs, Gilda's mirror station, Madame
  Dryer's dome chair, Mop's backroom corner, Octavia's eight-armed
  station (all eight arms animated, or the station is labelled
  as awaiting its animation pass — never faked with a static pose
  presented as animated).
- **Neon-Beach window:** the gang visible through glass — Ricco,
  Houston, Verso, Jinx — in their dimension, not seated at the
  table until configured.
- **Anime alcove:** Cel, still, battlefield haze behind glass.

## Lighting and materials (targets)
- Midway: warm marquee bulbs, velvet, brass, gilt.
- Neon: saturated pink/cyan, wet-look floor reflections.
- Twilight Zone: hard monochrome key light, film grain at the door.
- Salon: pastel pink, chrome, mirror reflections.
- Global: soft shadows, no strobing, reduced-motion respected
  (the app's restraint canon: DND/silent/reduced-motion honored,
  quiet hours 22:00–08:00, thermal/battery throttling applies to
  the client, not the render node).

## Performance targets (to verify, not claims)
- Stream: 1080p60 target, adaptive bitrate down, input latency
  visible in the client HUD as a measured number or "NOT MEASURED".
- The client shows stream state from `pixel_stream_client.dart`:
  idle / connecting / streaming / unavailable / error — with the
  reason attached. No state is shown that wasn't measured.
