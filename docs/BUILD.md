# Building one

The parts, the knob module, how it goes together, and how to check the power. The case itself (print files,
drawings, CAD) is in [`case/`](../case/README.md).

## 1. Parts

| Part | What we use | Notes |
|---|---|---|
| Computer | Raspberry Pi 5, 8 GB | 4 GB works. A Pi 4 is not tested (its ports are in other places, so the case would need changes). |
| Cooling | Raspberry Pi Active Cooler | It idles around 60 °C in the closed case; the back shell has vents over it. |
| Storage | microSD, 128 GB, A2 class | Reachable through a hole in the back, no need to open the case. An NVMe SSD on an M.2 HAT lasts longer (check it fits). |
| Screen | Raspberry Pi Touch Display (7", 800×480, DSI, the original version 1) | A Pi 5 needs the **Pi 5 display cable** (22-pin on the Pi side, 15-pin on the display side). |
| Knobs | The knob module (§2): 5 rotary encoders with push switches on an MCP23017 | Optional: everything also works by touch. |
| Case | 3D printed, [`case/`](../case/README.md) | PLA or PETG. The five case parts are about 210 cm³ of plastic, the stand another 160 cm³. |
| Screws | 14 × M3 × 20 socket head (ISO 4762), 18 × M3 hex nuts (ISO 4032) | 4 of the nuts have no screw behind them (they cross a port window): glue them for looks. |
| Power | Official 27 W (5.1 V, 5 A) USB-C supply | On a 3 A supply the Pi limits all its USB ports to 600 mA together. |
| USB hub | A **powered** USB hub | The SH-4d and a keyboard controller can draw up to 500 mA each. Give the hub its own power. |

What we plug into it: a Roland SH-4d (the synth it was built for), a Roland FP-E50 piano, a Novation Launchkey 37 MK4
and a Focusrite Scarlett 4i4. None of them are needed to build the box.

## 2. The knob module

Five rotary encoders with push switches, read by one **MCP23017** 16-bit I/O expander on the Pi's I2C bus. The
software polls the chip and turns on its internal pull-ups, so no resistors, capacitors or interrupt wires are needed:
every encoder pin and switch simply connects to **ground** when closed. (The module first ran under
[Zynthian](https://zynthian.org); this is its wiring.)

| Qty | Part |
|---|---|
| 1 | MCP23017 (DIP-28 or a breakout board) |
| 5 | Rotary encoders with push switch, EC11 type with an M7 bushing (3 pins A / C / B on one side, 2 switch pins on the other) |
| 1 | Perfboard or a small PCB, plus jumper wires to the Pi's 40-pin header |
| 5 | Knobs, 6 mm D shaft, at most 15 mm across (the bezel's recesses are 15.8 mm) |

### Pi side (40-pin header)

| Pi header pin | Signal | MCP23017 (DIP pin) |
|---|---|---|
| 1 | 3.3 V | VDD (9) and RESET (18) |
| 3 | GPIO2 / SDA1 | SDA (13) |
| 5 | GPIO3 / SCL1 | SCL (12) |
| 6 | GND | VSS (10), and A0 / A1 / A2 (15, 16, 17): address **0x20** |

Power the chip from **3.3 V, not 5 V**: the Pi's GPIO pins are 3.3 V only. The Pi already has pull-ups on SDA and SCL.
INTA (20) and INTB (19) can stay unconnected.

### Encoder side

Each encoder's **C** (middle) pin and **one switch pin** go to ground; **A**, **B** and the **other switch pin** each go
to an MCP23017 pin. Knob 0 is far left, seen from the front.

| Knob | A | B | Switch |
|---|---|---|---|
| 0 | GPB2 (DIP 3) | GPB1 (DIP 2) | GPB0 (DIP 1) |
| 1 | GPB5 (DIP 6) | GPB4 (DIP 5) | GPB3 (DIP 4) |
| 2 | GPA5 (DIP 26) | GPA4 (DIP 25) | GPA3 (DIP 24) |
| 3 | GPA2 (DIP 23) | GPA1 (DIP 22) | GPA0 (DIP 21) |
| 4 | GPB6 (DIP 7) | GPA7 (DIP 28) | GPA6 (DIP 27) |

GPB7 (DIP 8) is free. Any other layout works too, as long as the software is told which pin is which. If a knob turns
the wrong way, swap its A and B wires.

### Check it

```bash
sudo raspi-config nonint do_i2c 0      # I2C on (once)
sudo apt install -y i2c-tools
sudo i2cdetect -y 1                     # "20" must show in the grid
```

No address: check SDA and SCL (swapped more often than anything else), then 3.3 V and GND, then A0-A2.

## 3. Putting it together

![Exploded](../case/out/renders/exploded.png)

1. **Print** the parts in [`case/out/stl/`](../case/out/stl/), each already laid the way it prints best (the
   [case README](../case/README.md) lists the orientation of each).
2. **Nuts.** Press the 18 M3 nuts into the hex pockets in the bezel's front face. Glue the 4 that have no screw behind
   them (top row, the two middle ones; right column, the two middle ones).
3. **Encoders.** Push the encoders through the encoder strip and the bezel; their M7 nuts tighten in the bezel's front
   recesses. Knobs on.
4. **Display.** Lay the Touch Display face down into the bezel's window, the encoder strip beside it in the bottom band.
   The spacer goes over both: its four pads press on the display's back.
5. **Pi.** Mount the Pi 5 on the display's back with the four printed standoffs and M2.5 screws, USB and Ethernet
   towards the side window, USB-C power towards the top. Fit the Active Cooler. Connect the display ribbon to one of
   the Pi 5's two CAM/DISP connectors (if the screen stays black, try the other) and power the display from the Pi:
   display 5 V → header pin 2 (or 4), display GND → pin 6 (or 9, 14).
6. **Knob module.** Screw its board to the rails in the spacer (M2 × 6 self-tapping) and wire it to header pins 1, 3,
   5 and a GND (§2). Keep the I2C wires short, under 20 cm, away from the display ribbon.
7. **Close it.** Route the cables out through the port windows, put the back shell on and drive the 14 M3 × 20 screws
   in from the back. Snug them by hand: printed plastic cracks before an M3 thread strips.
8. **Power and USB.** Hub to a Pi **USB 3** port (the blue ones), the hub's own power in, instruments into the hub,
   the Pi's power last.

## 4. Check the power

```bash
vcgencmd get_throttled              # throttled=0x0: no under-voltage since boot
vcgencmd pmic_read_adc EXT5V_V      # about 5.0 V; under 4.8 V means the supply or cable is weak
journalctl -k -b | grep -iE "under-voltage|over-current"    # must print nothing
```

Check again after an hour of playing with every instrument on: a clean reading under load is the real test. Ours,
after the hub got its own power: `0x0`, 4.97-5.03 V, 63 °C, a clean log.
