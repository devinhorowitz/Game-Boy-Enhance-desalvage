# The Native Clock Block board (NCB)

`board/AGBM-02_AA_1-1_GBE-plus-NCB.kicad_pcb` — a second fork of MouseBiteLabs'
AGBM-02, with the ClockxControl module's architecture built into the board
itself. **The entire subassembly lives in the crystal pocket**: an Si5351A
clock generator, its 25 MHz reference crystal, the ATtiny1626 speed-control
MCU, and every service part, all in the space the 4.194304 MHz crystal
vacates. The module shelf below the RAM — where revision A parked the MCU —
is returned to MouseBiteLabs' stock state, reserved for whatever mod needs
that area unpopulated next.

Two things made the all-in-pocket build possible, and both are ledgered:

1. **The MCU is the VQFN-20 sibling.** The proposal's TSSOP-14 (7.2 × 5.0 mm
   with pads) provably cannot coexist with the clock core — an exhaustive
   enumeration of every legal site triple came back empty. The ATtiny1626-MU
   is the same tinyAVR 2-series core in a 3 × 3 mm VQFN whose land is a
   quarter the area, with the same port map for every function this design
   uses. With it, the same exhaustive search returns 377 feasible layouts.
2. **Two of the pocket's ten GND stitching vias are released** (they sat at
   (41.75, −57.4) and (44.0, −57.4), mid-pocket). The precedent is the fork's
   own: build_board drops two of MouseBiteLabs' VDD2 stitching vias for the
   module landing, ledgered the same way. The stitching comes back better in
   routing — U20's exposed GND pad takes thermal vias per its own land
   pattern (0.3 mm drills at 1.0 mm pitch).

The board file is **generated, not drawn**: `python3 scripts/build_native.py`
rebuilds it byte-for-byte (current digest `081e51a80a88c520`), and consistency
check [22] regenerates it on every run *and* re-reads the committed file with
independent readers — nets, islands, deletions, clearances — that share no
code with the solver that placed the parts. Edit the generator, never the
board.

## What is placed and what is not

**Placement is done and proven: every new pad is on its correct net and every
new part clears all foreign copper by ≥ 0.2 mm (tightest: C84 at 0.204 mm).
Nothing new is routed.** That split is deliberate — the ratsnest is the
handoff, and the routing is yours. Open the board in KiCad 9, refill zones,
and the unrouted airwires are exactly the worklist below. The silkscreen
reference designators overlap in the dense pocket; nudge them freely — no
check gates silk positions of the new parts.

## The three build conditions

This board **boots only as a clock build**. X1, C3 and C4 are deleted
outright — there is no crystal to fall back on. Before first power:

1. **Bridge JP4** (solder-blob the jumper at (45.0, −64.2)). It is the only
   path from the clock block to the CPU's CK1 input. Open = dead console;
   that is also what makes it the debug isolation point.
2. **Fit JP5** (0R). It is the block's only supply link. Unfitted, U19 and
   U20 are unpowered and the CPU has no clock.
3. **Leave R1 and R41 off** (marked DNP in the board file). R1 would couple
   the driven CK1 into U1's oscillator output pin and R41 hangs a stub off
   CK2; whether U1's on-chip inverter tolerates either with a driven clock
   is unknown, so neither is fitted. C7A (fitted, 0.1u) is the CPU's VDD35
   decoupler at MouseBiteLabs' own stock coordinate — the displaced C7 of
   the ClockxControl board is deleted along with its feed copper, which is
   what returns the shelf to stock.

## Bill of materials (new parts)

Every MPN verified against its datasheet *and* live distributor stock. The
proposal's crystal (Kyocera CX3225SB) is discontinued; the proposal's MCU
package (TSSOP-14) does not fit — both replacements were re-qualified from
the same datasheets before being adopted.

| Ref | Value | Part | Notes |
|-----|-------|------|-------|
| U19 | SI5351A-B-GT | Skyworks Si5351A, MSOP-10 | I2C 0x60, CLK0 used. Pinout per Si5351 Rev 1.3 Table 20; land = the board's own U6 MSOP-10 pattern. ~$2.19. |
| U20 | ATTINY1626-MU | Microchip tinyAVR 2-series, **VQFN-20 3×3 mm** | Pin map per DS40002234A Table 3-1, VQFN 20-pin column. Land per Microchip C04-23380 (0.4 mm pitch, 0.2×0.8 contacts, 1.8 mm centre pad, ~70% paste). ~$0.92, verified in stock at Digi-Key and Mouser 2026-08-24. |
| Y1 | 25.000 MHz | **ECS-250-8-33-JGN-TR** (ECX-32, 3225 4-pad, CL 8 pF, ESR ≤ 40 Ω) | Alternate: Kyocera CX3225GB25000D0HPQCC. Pads 1/3 are the crystal, interchangeable; 2/4 the lid ground. |
| DL3 | RED | Würth 150060RS75000, 0603 | 2.0–2.4 V forward drop leaves drive margin at 3.3 V. Pad 1 = cathode, matching DL1/DL2. |
| R80, R81 | 2.2k 0603 | I2C pull-ups | Si5351 requires ≥ 1 k on both lines. |
| R82 | 100k 0603 | LRST fail-safe pull-up | U15 absent/unpowered reads "not armed". |
| R83 | 33 0603 | CLK0 series termination | At the source, before the run to JP4. |
| R84 | 1k 0603 | LED series resistor | ~1.2 mA. |
| JP5 | 0R 0603 | Supply link | See build conditions. |
| C81, C82 | 0.1u 0603 | U19 VDD (pin 1) / VDDO (pin 7) decoupling | |
| C84 | 1u 0603 | Block bulk capacitance | |
| TP86, TP87 | — | UPDI + GND pads, 1.0 mm | The in-system programming pair — clip both, and U20 installs or reflashes with the chip on the board. `firmware/FLASHING.md` is the walkthrough. |
| Q11 | NDC7002N | TSOT-23-6, **back side** — same part and land as the board's Q5/Q9 | Console-LED shunt, both FET halves paralleled — see "The console LED speaks" below. |
| R85 | 100k 0603 | Q11 gate pulldown, **back side** | At the gate, so the stock-LED default holds even with the long gate line unrouted. |
| JP6 | 0R 0603, **DNP** | The hard lock | Open = switching works. Fit 0R (or blob it) = locked at 1× forever. See "The hard lock" below. |

Passives are the board's existing 0603 families. The VQFN is the one part
that wants hot air or an assembly line rather than an iron; PCBWay's line
places QFNs routinely.

## Where everything is

Fifteen footprints inside x 37.7–46.6, y −64.0..−48.3 — the crystal pocket —
plus three satellites: JP6 at the pocket's south rim beside JP4, and Q11/R85
on the **back side** of the LED corner. The back was chosen after checking
the original AGB-CPU-01: Nintendo populates the front band by the LEDs with
NOTHING, so no shell-headroom precedent exists there — while the back of
this corner is where MouseBiteLabs puts this circuit's own support parts
(R25, R10, Q5, R66, U14, U17). Q11 and R85 sit inside the envelope those
parts prove against the rear shell: nearest proven part 3.2 mm away, nearest
1.0–1.1 mm-tall precedents (Q5, U14) 4.9–8.2 mm, and Q11's TSOT-23-6 is the
same height class as Q5's own package. Both satellite sites were solved
against the obstacle field of their own copper side **plus** the board
outline, the routed cutouts, and the true custom-pad extents.

| Ref | At | Rot | | Ref | At | Rot |
|-----|----|----|-|-----|----|----|
| U19 | (43.700, −54.850) | 90 | | R81 | (40.698, −62.349) | 90 |
| Y1 | (40.250, −53.200) | 0 | | R82 | (39.200, −60.700) | 90 |
| U20 | (39.800, −57.250) | 0 | | R84 | (41.974, −63.220) | 90 |
| R83 | (44.721, −60.430) | 90 | | DL3 | (46.100, −51.200) | 90 |
| C81 | (42.625, −50.418) | 90 | | TP86 | (39.200, −49.400) | 0 |
| C82 | (45.989, −60.548) | 90 | | JP5 | (37.658, −49.718) | 90 |
| R80 | (40.700, −49.400) | 90 | | C84 | (45.162, −48.771) | 0 |
| TP87 | (42.800, −58.850) | 0 | | JP6 | (38.500, −64.500) | 90 |
| Q11 | (95.500, −62.900) | 90, B side | | R85 | (92.700, −61.600) | 180, B side |

## The routing list

Every airwire, net by net, with pad-centre endpoints. 0.25 mm signal /
≥ 0.3 mm for NCB_VDD matches the board's practice. Everything is local
except the two satellite lines at the end of the list — NCB_BLINK crosses
the board (~60 mm, DC-rate logic, route it anywhere convenient) and
NCB_LOCK runs ~5 mm off the pocket's rim.

**Clock-critical:**

- **NCB_XA**: U19.2 (43.2, −52.74) → Y1.1 (39.325, −52.05). ~3.9 mm.
- **NCB_XB**: U19.3 (43.7, −52.74) → Y1.3 (41.175, −54.35). ~3.0 mm.
  F.Cu, no vias, ground pour around them; short enough for a 25 MHz
  fundamental by a wide margin. Y1 pads 2/4 tie to the GND pour.
- **NCB_CLK0**: U19.10 (42.7, −56.96) → R83.1 (44.721, −59.61). ~3.3 mm.
- **CXC_CLK**: R83.2 (44.721, −61.26) → JP4.2 (45.65, −64.2). ~3.1 mm.
  Bridging JP4 then hands the clock to CK1, whose copper east of the splice
  is MouseBiteLabs' own and untouched.

**I2C (both ~5–6 mm):**

- **NCB_SDA**: U19.5 (44.7, −52.74) + R80.1 (40.7, −48.58) → U20.13 (41.3, −57.25).
- **NCB_SCL**: U19.4 (44.2, −52.74) + R81.1 (40.698, −61.52) → U20.14 (41.3, −57.65).

**Supply tree (NCB_VDD):** JP5.2 (37.658, −50.54) → C84.1 (44.387, −48.77),
C81.1 (42.625, −49.64), R80.2 (40.7, −50.23), U19.1 (42.7, −52.74),
U20.4 (38.3, −56.85), R82.2 (39.2, −61.53), R81.2 (40.698, −63.17),
C82.1 (45.989, −59.77), U19.7 (44.2, −56.96). Keep C81 in pin 1's loop and
C82 in pin 7's. **VDD3 tap**: JP5.1 (37.658, −48.89) into VDD3 copper —
TP4's old neighbourhood carries it on the inner layers; any clean tap works.

**MCU services:**

- **/CPU/LRST**: spur to U20.5 (38.3, −56.45) + R82.1 (39.2, −59.88). The
  net's existing copper is U15's output network, ~11 mm west.
- **/CPU/TP4 → U20.6** (39.0, −55.75); **/CPU/TP5 → U20.7** (39.4, −55.75);
  **/CPU/TP7 → U20.8** (39.8, −55.75). TP4 has vias in-pocket at
  (44.5, −50.7) and (38.159, −54.471).
- **/~{RESET}**: spur to U20.12 (41.3, −56.85) from the U5.5/R29/C30/TP15
  network — TP15 sits just south of the pocket.
- **NCB_LED**: U20.11 (41.3, −56.45) → R84.1 (41.974, −62.40).
- **NCB_LEDA**: R84.2 (41.974, −64.05) → DL3.2 (46.1, −52.08).
  DL3.1 (46.1, −50.33) ties to the GND pour.
- **NCB_UPDI**: U20.19 (39.4, −58.75) → TP86.1 (39.2, −49.4).
- **GND**: U19.8, U20.3, U20.21 (the exposed pad — give it the thermal via
  array, 0.3 mm at 1.0 mm pitch, straight into the pour), Y1.2/Y1.4,
  C81.2/C82.2/C84.2, DL3.1, TP87.1 (the programming ground pad at
  (42.8, −58.85)) — shortest ties into the surrounding pour. JP6.2
  (38.5, −65.325) already sits on the front pour; the back-side pair's
  ground pads are listed with the satellite lines below.

**The satellite lines** (Q11/R85 pads are on B.Cu):

- **NCB_LOCK**: U20.16 (40.6, −58.75) → JP6.1 (38.5, −63.675). ~5.6 mm off
  the pocket's south rim. A DC strap read with an internal pull-up — any
  route works.
- **NCB_BLINK**: U20.15 (41.3, −58.05, F.Cu) → via → R85.1 (93.525, −61.6)
  → Q11.3 (94.55, −61.76) + Q11.1 (96.45, −61.76), all on the back. The one
  long run (~55 mm): a gate line toggled at 0.4–5 Hz into 100k ∥ two FET
  gates, so it has no integrity demands — any layer, whatever corridor is
  free; it can ride B.Cu the whole way. Keep R85 electrically between the
  incoming run and the gates as placed, and tie the paralleled gate pads
  (1+3) together locally.
- **/DL1A tie**: the drain row Q11.4 (94.55, −64.04) + Q11.6 (96.45, −64.04)
  sits at the exact y of the net's own B.Cu run — (101.275, −64.1)→
  (104.35, −64.1), ~4.4 mm east — and R25.2's pad is at (100.8, −64.475) on
  the same side. One short B.Cu run ties the paralleled drains straight in;
  no via needed anywhere on this net.
- **GND**: Q11.2 (95.5, −61.76), Q11.5 (95.5, −64.04), R85.2
  (91.875, −61.6) — back-side pour territory; DRC on the re-poured copy
  counts them connected as-is.

Nine pads are **deliberately unconnected**: U19.6/U19.9 (CLK1/CLK2) and
U20 pins 1, 2, 9, 10, 17, 18, 20 (spare port pins). Leave them.

## What the generator did to the copper

- Deleted **all 256** module-serving additions of the CXC board by their
  deterministic UUIDs — the button runs to MOD1, the 74-segment CXC_CLK run
  to TP83, TP84's VDD3 feeder, TP85's GND landing, and the displaced C7's
  VDD35/GND ties. Kept: the JP4→CK1 chain (the clock entry) and the U1
  pin-39 pour fix.
- Deleted MouseBiteLabs' dead crystal copper (all of Net-(C4-Pad1), the X1
  spur, both west runs, the C3 stub and the diagonal it left dangling, one
  stub the base ships dangling, the two X1 pad vias) **plus the two released
  GND stitching vias** — then
  spliced 0.15 mm of track at (43.2, −60.3)→(43.35, −60.3), because the west
  runs were the only tie between CK1's halves. Proven after, from the file:
  `/CPU/CK1` is exactly one island of {U1.113, TP80.1, R1.1, JP4.1}, CK2
  untouched, and no island any pre-surgery board had was broken.

## The console LED speaks

The AGB's own power indicator becomes the speed indicator, the way
Division 6's GBAccelerator did it: **solid at stock, strobing slower the
deeper the underclock (0.4–1 Hz), faster the higher the overclock
(2–5 Hz)** — the rate itself says how far from stock you are.

How MouseBiteLabs' LED circuit actually works, decoded from the board: the
green DL1 runs VOUT5 (5 V) → R25 (3.3k) → DL1 → Q9-A → GND, with Q9-A's
gate held up by R18 unless U10 — a TPS3840DL20 battery supervisor — pulls it
low. When it does, the green path dies and DL1's floating anode-side node
**becomes the gate bias for Q9-B**, which grounds the red DL2's cathode:
a hardware green→red crossover with C68 (10 µF) softening the fade.

The tap respects all of it. Q11 — the same NDC7002N dual FET, in the same
TSOT-23-6, as the board's own Q5 and Q9, mounted on the **back side** beside
the circuit it serves, both halves paralleled — shunts **/DL1A, the green
anode node, to ground** when PC0 drives its gates high, diverting R25's
~1.5 mA so the LED blanks; released, the circuit is exactly stock. The MCU
pin drives the gates rather than the node because /DL1A floats to ~5 V
whenever the supervisor cuts the green path — above a 3.3 V pin's clamp.
Three properties fall out:

- **Fail-stock**: R85 holds the gate low, so an unpopulated NCB, an
  unprogrammed U20, a fault-holding U20, or an unrouted NCB_BLINK line all
  leave the console LED behaving exactly as MouseBiteLabs built it.
- **The battery warning always wins**: at low battery the hardware has
  already blanked the green and lit the red — on its own untouched branch —
  so the strobe modulates a dark LED and the red shows steady.
- **Nothing back-drives**: the tap can only sink the anode node through the
  FET; no NCB voltage ever reaches the LED circuit.

## The hard lock

JP6, at the pocket's south rim next to JP4, ships **DNP**. Fitted with a 0R
(or bridged with solder), it straps U20's PC1 to ground and the firmware
ignores every qualifier: the block boots at 1× and stays there — a plain
crystal replacement — until the strap is removed. Open, nothing changes.
The read is live but the intent is set-and-forget: solder it when the
console's owner should not be able to switch speeds, even accidentally.

## Firmware map (U20, ATtiny1626)

Port-level map unchanged from the study; only package pin numbers moved.

| VQFN pin | Port | Signal | Note |
|----|------|--------|------|
| 5 | PA4 | /CPU/LRST sense | **False-low ~20 ms at boot** — do not arm until the line has been high once. R82 makes "U15 absent" read unarmed. |
| 6/7/8 | PA5/PA6/PA7 | Right/Left/Down | Speed select while armed. |
| 11 | PB3 | Status LED | High = on through R84. |
| 12 | PB2 | /~{RESET} hold | Open-drain only — drive low or float, never high. τ = 18 ms. |
| 13/14 | PB1/PB0 | SDA/SCL | TWI0, 100 kHz, Si5351 at 0x60. |
| 15 | PC0 | Console-LED shunt (Q11 gate) | **High = LED blanked.** Driven only after the clock is proven; released in every fault path, where R85 restores the stock LED. |
| 16 | PC1 | Lock strap (JP6) | Internal pull-up; low = locked at 1×. |
| 19 | PA0 | UPDI | TP86. Program SYSCFG1.SUT from the factory 64 ms to 0. |

Si5351 cautions from the study: never write register 177 after init (~1.4 ms
CLK0 glitch); the power-on CLK0 state before I2C init is bench question #1.
Divider plan and full risk register:
`../clockxcontrol-integration/PROPOSAL-native-clock-block.md`.

## Firmware

`firmware/` is the complete U20 program: `firmware/main.c` implements the study's boot
sequence (reset held until the clock is proven, outputs-off-first against the
25 MHz power-on hazard, one PLL reset ever), the arming rule (LRST is never a
trigger; qualifiers edge-trigger only after LRST has read high 50 ms
post-release), the eight-speed table, hold-and-blink fault codes, the
console-LED strobe, and the lock strap.
`firmware/speed_table.h` is **generated** by `firmware/gen_speed_table.py`, which re-derives
every AN619 register triple from exact rationals and asserts each against the
study's table before emitting a byte — and now also emits `STROBE_HALF`, the
console-LED half-periods, asserting their shape (solid exactly at 1×,
monotone toward the extremes, every underclock slower than every overclock)
so an edit that breaks the convention fails the build. Builds with avr-gcc
plus Microchip's ATtiny DFP (`Makefile` takes `DFP=`); 1.6 KB of the 16 KB
flash. Flashing — first install and every reflash, U20 on the board — is
`firmware/FLASHING.md`.

## What KiCad's own DRC says

Run on a zone-refilled copy under MouseBiteLabs' own project rules and
diffed against his base board by violation position (`scripts/check_drc.py`
machinery), the NCB adds **exactly eight clearance flags -- the same eight
the base board itself carries at U6**: adjacent pads of a 0.5 mm-pitch
MSOP-10 land sit 0.15 mm apart under the 0.2 mm netclass. They are a
characteristic of the package his board already accepts, at U19's position
instead of U6's. The satellites — front and back — add **no violations of
any kind**. Nothing else: no new errors, no dangling copper, and the
**34 unconnected items are exactly the routing handoff above** — the 28 of
the block plus NCB_BLINK's three spans (the front-to-back hop and the two
gate ties), NCB_LOCK, and the /DL1A pair (drain-to-drain, and Q11.6 to
R25.2 — the tie KiCad itself proposes). The satellites' GND pads sit in
pour territory on their own sides and count connected. The base reports
zero, so no net MouseBiteLabs routed (pours included) was broken by the
surgery. The two real findings this DRC pass surfaced on the way -- a
through-pad the placement solver could not see (its layer filter missed
"*.Cu", and JP5 had been seated 0.06 mm from TP14's pad) and the dangling
diagonal -- are fixed in the generator, not waived.

## Regenerating and gating

```
python3 scripts/build_native.py            # rebuild board + manifest
python3 scripts/build_native.py --check    # is the committed board current?
python3 scripts/check_consistency.py       # the full suite, [22] included
```

Check [22]'s mutation coverage (a moved part, a stolen net, a cut splice, a
part parked on foreign copper, a satellite crossing the board outline) lives
in `scripts/test_checks.py`.
