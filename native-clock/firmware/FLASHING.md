# Installing and reflashing U20 — with the chip on the board

U20 programs over **UPDI**, Microchip's one-wire interface, and the board
carries the whole hookup: **TP86** is the UPDI pad at (39.2, −49.4) and
**TP87** is its programming ground at (42.8, −58.85), both 1.0 mm pads in the
clock pocket. Two clips, no header, works forever — first install and every
reflash after, U20 soldered the whole time.

## What you need

Either of:

- **SerialUPDI** (the cheap way): any 3.3 V USB-serial adapter (CH340, FT232,
  CP2102 — *set to 3.3 V*) plus one ~1 kΩ resistor. Wire: adapter **TX →
  1 kΩ → UPDI**, adapter **RX → UPDI** directly (RX joins on the pad side of
  the resistor), adapter **GND → TP87**. That is the whole programmer.
- **Microchip SNAP / PICkit 4** in UPDI mode (TP86 = DAT, TP87 = GND), if you
  already own one.

And `pymcuprog` on the host: `pip install pymcuprog`.

## Powering the board during programming

UPDI needs the target powered. Two ways, pick either:

1. **Console powered (the normal way).** Batteries in, power switch on. Clip
   TP86 + TP87, program. During the UPDI session U20 sits in reset, its
   open-drain hold on `/~{RESET}` releases, and the console keeps running on
   whatever the Si5351 was doing; when the session ends U20 reboots, holds the
   console in reset for a few milliseconds, re-inits the clock and the console
   restarts at 1×. A mid-game reflash therefore reboots the game — expected.
2. **Bench supply, console off.** Batteries out, feed **3.3 V into TP21**
   (VDD3, at (42.7, −42.0)) with its return on TP87. This powers the board's
   3.3 V logic rail including U20 and the Si5351.

**3.3 V logic only.** VDD3 is a 3.3 V rail; a 5 V adapter on UPDI is out.

## The commands

From `native-clock/firmware/`:

```
pymcuprog ping -t uart -u /dev/ttyUSB0 -d attiny1626   # should answer with the device ID
make fuses PORT=/dev/ttyUSB0    # once per chip: SYSCFG1.SUT = 0 (0 ms start-up)
make flash PORT=/dev/ttyUSB0    # erase + write + verify ncb-clock.hex
```

`make fuses` is **mandatory once**: the factory 64 ms start-up delay is, per
the study's boot-order analysis, the difference between a board that boots
every time and one that boots nine times in ten. It survives reflashes —
`make flash` never touches fuses.

**Never write SYSCFG0.** Its RSTPINCFG field is what keeps PA0 being UPDI;
change it and the chip needs a high-voltage programmer to ever talk again.
Nothing in this Makefile goes near it.

## What the LED tells you

| Pattern | Meaning |
|---|---|
| one blip at power-on | init succeeded, console released, running 1× |
| N quick blinks after a combo | speed changed to table row N (1…8; 5 = 1×) |
| endless groups of 2 | Si5351 never cleared SYS_INIT — check U19 power |
| endless groups of 3 | I²C failure — check SDA/SCL and pull-ups |
| endless groups of 4 | PLL never locked — check Y1 |

A fault pattern comes with the console held in reset, deliberately: the
firmware refuses to release a CPU into an unproven clock.

The **console's own green power LED** is the second indicator: solid at
stock, strobing slowly when underclocked (0.4–1 Hz), fast when overclocked
(2–5 Hz). It needs Q11/R85 and the NCB_BLINK line routed; unrouted or
faulted, it simply behaves stock. The red low-battery indication is
hardware-driven and unaffected either way.

**The lock strap (JP6)**: fitted, the firmware ignores every speed combo and
the block stays at 1× — and none of this affects programming. UPDI flashing
works exactly the same with JP6 fitted, open, or the satellites unrouted.

## First-power checklist

1. `make fuses`, then `make flash` (order does not matter).
2. JP4 bridged, JP5 fitted (the board's standing build conditions); JP6
   open unless you want the block locked at 1×.
3. Power on: one LED blip, console boots at stock speed.
4. Hold L+R+Start, tap D-pad Right/Left to step speed, Down to return to 1×.
5. If Q11/R85/NCB_BLINK are routed: the power LED strobes at any non-stock
   speed and sits solid at 1×.
