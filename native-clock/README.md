# The Native Clock Block board (NCB)

`board/AGBM-02_AA_1-1_GBE-plus-NCB.kicad_pcb` — a second fork of MouseBiteLabs'
AGBM-02, with the ClockxControl module's architecture built into the board
itself: an Si5351A clock generator and its 25 MHz reference where the 4.194304
MHz crystal used to be, and an ATtiny1624 speed-control MCU on the shelf where
the module body used to sit. No module, no flying wires, no crystal.

The board file is **generated, not drawn**: `python3 scripts/build_native.py`
rebuilds it byte-for-byte (current digest `2311b5773ec571f0`), and consistency
check [22] regenerates it on every run *and* re-reads the committed file with
independent readers — nets, islands, deletions, clearances — that share no code
with the solver that placed the parts. Edit the generator, never the board.

## What is placed and what is not

**Placement is done and proven: every new pad is on its correct net and every
new part clears all foreign copper by ≥ 0.2 mm (tightest: U19 at 0.202 mm).
Nothing new is routed.** That split is deliberate — the ratsnest is the
handoff, and the routing is yours. Open the board in KiCad 9, refill zones,
and the unrouted airwires are exactly the worklist in the routing table below.

The parts live in two zones, and the split is forced, not stylistic: an
exhaustive enumeration of every legal site triple showed the MSOP-10 + crystal
+ TSSOP-14 cannot coexist in the crystal pocket at a 0.25 mm body gap — the
twelve untouchable vias and the kept clock-entry copper leave too little room.
Only the crystal and the CLK0 run care about distance, so they stay; the MCU's
signals (100 kHz I2C, DC button senses, an open-drain reset hold) all tolerate
the ~51 mm to the module's old shelf, which received this same class of signal
when the module lived there.

## The three build conditions

This board **boots only as a clock build**. X1, C3 and C4 are deleted outright
— there is no crystal to fall back on. Before first power:

1. **Bridge JP4** (solder-blob the jumper at (45.0, −64.2)). It is the only
   path from the clock block to the CPU's CK1 input. Open = dead console;
   that is also what makes it the debug isolation point.
2. **Fit JP5** (0R). It is the block's only supply link. Unfitted, U19 and
   U20 are unpowered and the CPU has no clock.
3. **Leave R1, R41 and C7 off** (they are marked DNP in the board file) and
   **fit C7A** (0.1u). R1 would couple the driven CK1 into U1's oscillator
   output pin and R41 hangs a stub off CK2 — whether U1's on-chip inverter
   tolerates either with a driven clock is unknown, so neither is fitted.
   C7A is the stock-position replacement for the displaced C7.

This resolves the proposal's §4/§6 tension in favour of §4. The stock-crystal
fallback lives on the other board of this repository, not here.

## Bill of materials (new parts)

Every MPN verified against its datasheet *and* live distributor stock on
2026-08-24. The proposal's crystal (Kyocera CX3225SB25000D0PESZZ) is
**discontinued** at Digi-Key and its NDK alternate returns no match under any
MPN format — both were replaced with live parts qualified against AN551's
requirements (CL in the internal {6, 8, 10} pF set, ESR ≤ 150 Ω, ≤ 5×7 mm).

| Ref | Value | Part | Notes |
|-----|-------|------|-------|
| U19 | SI5351A-B-GT | Skyworks Si5351A, MSOP-10 | I2C 0x60, 3 outputs (CLK0 used). Pinout per Si5351 Rev 1.3 Table 20; land = the board's own U6 MSOP-10 pattern. ~$2.19, 10k+ in stock. |
| U20 | ATTINY1624-XU | Microchip tinyAVR 2-series, TSSOP-14 | TWI0 on PB1/PB0, UPDI on PA0. Land = the board's own U16 TSSOP-14 pattern. ~$0.90. |
| Y1 | 25.000 MHz | **ECS-250-8-33-JGN-TR** (ECX-32, 3225 4-pad, CL 8 pF, ESR ≤ 40 Ω) | Alternate: Kyocera CX3225GB25000D0HPQCC (same CL). Pads 1/3 are the crystal and interchangeable; 2/4 are the lid ground. |
| DL3 | RED | Würth 150060RS75000, 0603 | Red because its 2.0–2.4 V forward drop leaves real margin at 3.3 V where the board's green part (3.2 V) would not. Pad 1 = cathode, matching DL1/DL2. |
| R80, R81 | 2.2k 0603 | I2C pull-ups | Si5351 requires ≥ 1 k on both lines. |
| R82 | 100k 0603 | LRST fail-safe pull-up | With U15 absent/unpowered the MCU reads "not armed" instead of floating. |
| R83 | 33 0603 | CLK0 series termination | At the source, before the run to JP4. |
| R84 | 1k 0603 | LED series resistor | ~1.2 mA at 2.0 V drop from 3.3 V. |
| JP5 | 0R 0603 | Supply link | See build conditions. |
| C81, C82 | 0.1u 0603 | U19 VDD (pin 1) / VDDO (pin 7) decoupling | Keep the routed loops short. |
| C84 | 1u 0603 | Block bulk capacitance at the supply link | |
| TP86 | — | UPDI pad, 1.0 mm | Program U20 in-system: power the board, clip TP86 + any GND test point. |

Resistors and capacitors are the board's existing 0603 families — order them
with the same house parts as the main BOM.

## Where everything is

Coordinates are KiCad board coordinates (mm), same frame as every document in
this repository. "rot" is the footprint rotation stored in the file.

| Ref | At | Rot | Zone |
|-----|----|----|------|
| U19 | (41.000, −58.150) | 90 | pocket |
| Y1 | (40.230, −53.138) | 0 | pocket |
| C81 | (38.596, −56.438) | 90 | pocket |
| C82 | (44.290, −61.418) | 90 | pocket |
| R83 | (41.743, −62.577) | 90 | pocket |
| R80 | (43.018, −53.713) | 90 | pocket |
| R81 | (44.280, −53.800) | 90 | pocket |
| U20 | (89.300, −45.200) | 0 | shelf |
| R82 | (84.942, −47.079) | 90 | shelf |
| R84 | (84.942, −43.379) | 90 | shelf |
| DL3 | (85.600, −40.300) | 0 | shelf |
| TP86 | (94.763, −43.765) | 0 | shelf |
| JP5 | (93.849, −41.550) | 90 | shelf |
| C84 | (91.544, −40.624) | 90 | shelf |

## The routing list

Every airwire on the board, net by net, with pad-centre endpoints. Widths:
0.25 mm signal / ≥ 0.3 mm for NCB_VDD is consistent with the board's own
practice. Nothing here is length-critical except where noted.

**Pocket, clock-critical first:**

- **NCB_XA**: U19.2 (40.5, −56.04) → Y1.1 (39.305, −51.99). ~4.3 mm.
- **NCB_XB**: U19.3 (41.0, −56.04) → Y1.3 (41.155, −54.29). ~1.8 mm.
  Keep both crystal legs on F.Cu, no vias, and let the ground pour surround
  them; the legs are short enough for a 25 MHz fundamental by a wide margin
  (AN551 asks only that they be kept short). Y1 pads 2/4 tie to the GND pour.
- **NCB_CLK0**: U19.10 (40.0, −60.26) → R83.1 (41.743, −61.75). ~2.3 mm.
- **CXC_CLK**: R83.2 (41.743, −63.40) → JP4.2 (45.65, −64.2). ~4 mm. This net
  already existed on the CXC board; here it is stripped to exactly these two
  pads. Bridging JP4 then hands the clock to CK1, whose copper to U1.113 is
  MouseBiteLabs' own and untouched east of the splice.
- **GND**: U19.8 (41.0, −60.26), C81.2, C82.2, Y1.2, Y1.4 — shortest tie into
  the surrounding pour, via-stitch where the pour is on the far side.
- **NCB_VDD (pocket end)**: U19.1 (40.0, −56.04), U19.7 (41.5, −60.26),
  C81.1 (38.596, −55.66), C82.1 (44.29, −60.64), R80.2 (43.018, −54.54),
  R81.2 (44.28, −54.63). Put C81 directly in pin 1's loop and C82 in pin 7's;
  note C82 sits east of the kept CK1 diagonal — cross it on B.Cu.
- **NCB_SDA**: U19.5 (42.0, −56.04) + R80.1 (43.018, −52.89) → shelf.
- **NCB_SCL**: U19.4 (41.5, −56.04) + R81.1 (44.28, −52.98) → shelf.

**The crossing** (~51 mm, pocket → shelf): bundle NCB_SDA, NCB_SCL and
NCB_VDD together; the CXC board ran its module bus through the same corridor
on B.Cu (that copper is deleted here, so the lane is free). 100 kHz I2C with
2.2 k pull-ups does not care about 51 mm; the supply run at ~25 mA drops
single-digit millivolts at 0.3 mm width, with C84 at the shelf end and
C81/C82 at the pocket end holding each side up.

**Shelf:**

- **NCB_VDD (shelf end)**: JP5.2 (93.849, −42.38) → C84.1 (91.544, −39.85) →
  U20.1 (86.438, −47.15) → R82.2 (84.942, −47.90), and onward to the crossing.
- **VDD3 tap**: JP5.1 (93.849, −40.73) into the VDD3 pour/copper nearby — the
  proven tap for the deleted TP84 feeder was P1 pad S1 at (96.9, −35.2), one
  fully-in-copper region north-east of JP5.
- **/CPU/LRST**: spur to U20.2 (86.438, −46.5) + R82.1 (84.942, −46.25). The
  net's existing copper is U15's output network; tap it at the nearest point.
- **/CPU/TP4 → U20.3** (86.438, −45.85); **/CPU/TP5 → U20.4** (86.438, −45.2);
  **/CPU/TP7 → U20.5** (86.438, −44.55). Button senses, DC, any path works.
  TP4 has vias inside the old pocket at (44.5, −50.7) and (38.159, −54.471)
  if a west-side tap routes cleaner than an east-side one.
- **/~{RESET}**: spur to U20.7 (86.438, −43.25). Existing copper: the
  U5.5 / R29 / C30 / TP15 / EM7 network.
- **NCB_LED**: U20.6 (86.438, −43.9) → R84.1 (84.942, −42.55).
- **NCB_LEDA**: R84.2 (84.942, −44.20) → DL3.2 (86.475, −40.3).
  DL3.1 (84.725, −40.3) ties to the GND pour (the via row at y = −41.5 is
  the same net, one via south).
- **NCB_UPDI**: U20.10 (92.162, −44.55) → TP86.1 (94.763, −43.765).
- **GND**: U20.14 (92.162, −47.15) into the pour.

Four pads are **deliberately unconnected** and carry no net: U19.6 and U19.9
(CLK1/CLK2, unbonded in firmware) and U20.12/U20.13 (spare port pins; pin 11
is also spare). Leave them.

## What the generator did to the copper (so DRC surprises have answers)

- Deleted **all 253** module-serving additions of the CXC board, identified by
  their deterministic UUIDs: the three button runs to MOD1 (169 segments,
  4 vias), the 74-segment CXC_CLK run to TP83 with its 2 vias (left in place
  it would have hung a ~40 mm stub on a driven clock), the 11-segment VDD3
  feeder built for TP84, and TP85's GND landing. Kept: the JP4→CK1 chain (the
  clock entry), C7's VDD35/GND ties, and the U1 pin-39 pour fix.
- Deleted MouseBiteLabs' own dead crystal copper: all of Net-(C4-Pad1), the
  X1 spur, both west runs that ended on the X1 pad, the C3 stub, one
  stub the base board ships dangling, and the two vias in X1's pads — then
  **spliced 0.15 mm of track at (43.2, −60.3)→(43.35, −60.3)**, because the
  two west runs were the only tie between the two halves of CK1.
- Proven afterwards, from the file: `/CPU/CK1` is exactly one island of
  {U1.113, TP80.1, R1.1, JP4.1}; `/CPU/CK2` is untouched (TP81 still
  connected to U1.114); no island any pre-surgery board had was broken.

## Firmware map (U20)

| Pin | Port | Signal | Note |
|----|------|--------|------|
| 2 | PA4 | /CPU/LRST sense | **False-low ~20 ms at boot** (no external pull-ups on the test-point column until U15 drives) — do not arm on it until the line has been high once. R82 makes "U15 absent" read unarmed. |
| 3/4/5 | PA5/PA6/PA7 | Right/Left/Down | Speed select while armed. |
| 6 | PB3 | Status LED | High = on through R84. |
| 7 | PB2 | /~{RESET} hold | Open-drain only — drive low or float, never high. τ = 18 ms (R29 18k · C30 1u). |
| 8/9 | PB1/PB0 | SDA/SCL | TWI0, 100 kHz, Si5351 at 0x60. |
| 10 | PA0 | UPDI | TP86. Program SYSCFG1.SUT from the factory 64 ms to 0. |

Si5351 cautions from the study: never write register 177 (PLL reset) after
init — it glitches CLK0 low for ~1.4 ms; the power-on CLK0 state before I2C
init is the study's **bench question #1** — do not ship firmware that assumes
it. Divider plan and the full risk register: 
`../clockxcontrol-integration/PROPOSAL-native-clock-block.md`.

## Regenerating and gating

```
python3 scripts/build_native.py            # rebuild board + manifest
python3 scripts/build_native.py --check    # is the committed board current?
python3 scripts/check_consistency.py       # the full suite, [22] included
```

Check [22]'s mutation coverage (a moved part, a stolen net, a cut splice, a
part parked on foreign copper) lives in `scripts/test_checks.py` with the
rest of the suite.
