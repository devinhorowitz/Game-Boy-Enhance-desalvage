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

Passives are the board's existing 0603 families. The VQFN is the one part
that wants hot air or an assembly line rather than an iron; PCBWay's line
places QFNs routinely.

## Where everything is

All fifteen footprints inside x 37.7–46.6, y −64.0..−48.3 — the crystal pocket.

| Ref | At | Rot | | Ref | At | Rot |
|-----|----|----|-|-----|----|----|
| U19 | (43.700, −54.850) | 90 | | R81 | (40.698, −62.349) | 90 |
| Y1 | (40.250, −53.200) | 0 | | R82 | (39.200, −60.700) | 90 |
| U20 | (39.800, −57.250) | 0 | | R84 | (41.974, −63.220) | 90 |
| R83 | (44.721, −60.430) | 90 | | DL3 | (46.100, −51.200) | 90 |
| C81 | (42.625, −50.418) | 90 | | TP86 | (39.200, −49.400) | 0 |
| C82 | (45.989, −60.548) | 90 | | JP5 | (37.658, −49.718) | 90 |
| R80 | (40.700, −49.400) | 90 | | C84 | (45.162, −48.771) | 0 |
| TP87 | (42.800, −58.850) | 0 | | | | |

## The routing list

Every airwire, net by net, with pad-centre endpoints. 0.25 mm signal /
≥ 0.3 mm for NCB_VDD matches the board's practice. Everything is local now —
the longest run on the list is under 9 mm.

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
  (42.8, −58.85)) — shortest ties into the surrounding pour.

Eleven pads are **deliberately unconnected**: U19.6/U19.9 (CLK1/CLK2) and
U20 pins 1, 2, 9, 10, 15–18, 20 (spare port pins). Leave them.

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

## Firmware map (U20, ATtiny1626)

Port-level map unchanged from the study; only package pin numbers moved.

| VQFN pin | Port | Signal | Note |
|----|------|--------|------|
| 5 | PA4 | /CPU/LRST sense | **False-low ~20 ms at boot** — do not arm until the line has been high once. R82 makes "U15 absent" read unarmed. |
| 6/7/8 | PA5/PA6/PA7 | Right/Left/Down | Speed select while armed. |
| 11 | PB3 | Status LED | High = on through R84. |
| 12 | PB2 | /~{RESET} hold | Open-drain only — drive low or float, never high. τ = 18 ms. |
| 13/14 | PB1/PB0 | SDA/SCL | TWI0, 100 kHz, Si5351 at 0x60. |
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
post-release), the eight-speed table, and hold-and-blink fault codes.
`firmware/speed_table.h` is **generated** by `firmware/gen_speed_table.py`, which re-derives
every AN619 register triple from exact rationals and asserts each against the
study's table before emitting a byte. Builds with avr-gcc plus Microchip's
ATtiny DFP (`Makefile` takes `DFP=`); 1.4 KB of the 16 KB flash. Flashing —
first install and every reflash, U20 on the board — is `firmware/FLASHING.md`.

## What KiCad's own DRC says

Run on a zone-refilled copy under MouseBiteLabs' own project rules and
diffed against his base board by violation position (`scripts/check_drc.py`
machinery), the NCB adds **exactly eight clearance flags -- the same eight
the base board itself carries at U6**: adjacent pads of a 0.5 mm-pitch
MSOP-10 land sit 0.15 mm apart under the 0.2 mm netclass. They are a
characteristic of the package his board already accepts, at U19's position
instead of U6's. Nothing else: no new errors, no dangling copper, and the
**28 unconnected items are exactly the routing handoff above** -- the base
reports zero, so no net MouseBiteLabs routed (pours included) was broken by
the surgery. The two real findings this DRC pass surfaced on the way -- a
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
part parked on foreign copper) lives in `scripts/test_checks.py`.
