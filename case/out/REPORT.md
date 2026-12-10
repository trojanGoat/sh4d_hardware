# Case build report

Built 2026-12-10 06:55 from params.toml (2a6d84a9).

## Size

- Outline 181 × 140 mm, depth 37 mm (bezel 4 + spacer 15 + back 18)
- Display window 165.5 × 102.5 mm
- Knobs: 5 at 34.65 mm pitch, 15 mm under the glass

## Parts

| Part | Volume | Print |
|---|---|---|
| bezel | 29.7 cm³ | front face down |
| encoder_strip | 15.1 cm³ | flat |
| spacer | 63.1 cm³ | front face down |
| back | 100.3 cm³ | back face down |
| pi_standoff | 0.2 cm³ | upright, print 4 |
| cradle | 158.9 cm³ | base down |

## Bought parts

- 14 × M3 × 20 socket head cap screw (ISO 4762), from the back
- 18 × M3 hex nut (5.5 AF × 2.4, ISO 4032), in the bezel's pockets
- 5 × EC11 rotary encoder with push switch, M7 bushing, + knobs ≤ 15.2 mm
- 4 × M2.5 screws for the Pi through the 9 mm printed standoffs
- 4 × M2 self-tapping screws for the knob-module board

## Fastener geometry

- Nut pocket 6.50 mm across corners × 3.00 deep, opening in the front face
- Screw head seat 20.60 mm behind the front face: 1.60 mm of shell under the head, counterbore Ø6.3 in Ø8.7 bosses
- Screws left out where a port window crosses the screw line: (-17.2, 54.5), (17.2, 54.5), (86.0, -11.0), (86.0, 21.8)

## Checks

- All parameter checks pass, every part is one valid solid, and nothing collides (printed parts with each other and with the display, Pi, knob module, encoders, screws and nuts).
