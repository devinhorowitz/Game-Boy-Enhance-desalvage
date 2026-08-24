# PROPOSAL — a native clock block, and the macro decoder it would ride on

> **This is a proposal for a different board. It is not what this repository ships.**
>
> The board in `clockxcontrol-integration/board/` hosts insideGadgets' ClockxControl
> module (`MOD1`) and is the design that goes to fabrication. This document studies a
> *second* fork that would delete the module and put an Si5351A clock generator on the
> main board instead — and asks whether MouseBiteLabs' existing `L+R+Start` hotkey
> decoder can carry the speed control rather than a second, competing scheme.
>
> **Nothing here has been built or bench-tested.** Fifteen questions in §8 cannot be
> answered without a donor console, a screen kit and an oscilloscope, and one of them
> should be answered before a single pad is placed.

## The short version

**It is buildable, and it integrates more cleanly than bolting an MCU on.** `U15`
already decodes `L+R+Start` into a buffered logic signal, and `U16` consumes only four
of the ten button lines — Right, Left and Down have no logic consumer at all. Clock
speed can join the grammar that is already there.

**Three findings change the shape of the job.**

1. A blank Si5351A's documented power-on state is **25.000 MHz straight onto `CK1`** —
   a 5.96x overclock before firmware runs — which makes a reset-hold pin non-optional,
   which is what pushes the MCU from an 8-pin part to a 14-pin part.
2. The divider arithmetic lands well: **six of eight speeds are exact even integers**,
   the lowest-jitter mode the part offers.
3. **`Select` must not be the clock modifier.** `Start+L+R+Select` is the canonical GBA
   in-game soft-reset chord, so a native block using it would change speed every time
   the player soft-resets.

**The risk most likely to kill it is not native-specific.** IPS screen kits lose lock
above ~1.25-1.5x, and of the three kits MouseBiteLabs confirms, one is reported to
glitch under overclock, one has contradictory reports, and one — the kit his own power
figures were measured on — has no overclock data at all. See §7.

## How this was produced

Seven parallel investigations against the board file, MouseBiteLabs' published schematic
and BOM, the Si5351A datasheet Rev 1.3 with AN551/AN619/AN1423, GBATEK, and vendor
documentation for the ClockxControl and GBAccelerator; then four adversarial critiques
whose brief was to refute the investigations; then one synthesis. **Nine disagreements
were material and the critique won eight of them**; each is recorded inline below rather
than quietly resolved, because the losing answers were all plausible.

Every figure carries its source or the command that produced it. Anything not
established says `UNKNOWN` — including the two places where the Si5351A datasheet
contradicts itself.

---


Board of record: `clockxcontrol-integration/board/AGBM-02_AA_1-1_GBE-plus-CXC.kicad_pcb` (KiCad 9, version 20241229, 4 copper layers F.Cu / In1.Cu / In2.Cu / B.Cu). Every pad/net fact below was read with `kisexp.load()` + `kisexp.footprints()` + `kisexp.pad_blocks()` unless another source is named.

**Where the investigations and the critiques disagreed, and how it was resolved, is stated inline in each section.** Nine disagreements were material; the critique won eight of them, and one (drive-strength selection) is resolved by a synthesis neither side proposed.

---

## 1. What MouseBiteLabs already built

### The keypad nets

Ten nets `/CPU/TP0` … `/CPU/TP9`, one per GBA button, in GBATEK `KEYINPUT` bit order. Confirmed three independent ways: `pinfunction` strings on the membrane switch footprints (SW6 `UP`/`RIGHT`/`DOWN`/`LEFT`, SW4 `B`/`A`, SW5 `START`/`SEL`), F.SilkS `gr_text` legends against the matching pad clusters, and the named tap row at y = −69.80 (`TP28` value `L`, `TP27` value `R`, `TP29` value `SEL`).

| Net | U1 pin | Button | Filter cap | Series R |
|---|---|---|---|---|
| `/CPU/TP0` | 4 | A | C79 | — |
| `/CPU/TP1` | 5 | B | C73 | — |
| `/CPU/TP2` | 126 | Select | C78 | — |
| `/CPU/TP3` | 127 | Start | C77 | — |
| `/CPU/TP4` | 123 | Right | C74 | — |
| `/CPU/TP5` | 121 | Left | C75 | — |
| `/CPU/TP6` | 120 | **Up** | **C62** | — |
| `/CPU/TP7` | 122 | **Down** | **C76** | — |
| `/CPU/TP8` | 3 | R | C63 | R43 15 Ω (switch side) |
| `/CPU/TP9` | 119 | L | C64 | R44 15 Ω (switch side) |

All caps are 0.01 µF. **Disagreement 1:** the `macro` investigation listed C62 on Down and C76 on Up; the `macro-truth` critique said they are transposed. Critique wins, verified by command — `C62` pad 2 = `/CPU/TP6`, `C76` pad 2 = `/CPU/TP7`.

There is **no external pull-up anywhere on TP0–TP9** (enumerated every pad on each net). R43/R44 sit between the shoulder switches and the net, not between the net and the rail. The lines are held high only by the AGB CPU's internal keypad pull-ups, whose value is **UNKNOWN**.

### U15 — SN74LVC1G332, 3-input OR, TSOT-23-6, B.Cu @ (27.0, −54.7)

TI SCES489E, DBV top view: 1 = A, 2 = GND, 3 = B, 4 = Y, 5 = VCC, 6 = C. Board matches: pin 1 = `/CPU/TP3` (Start), pin 3 = `/CPU/TP8` (R), pin 6 = `/CPU/TP9` (L), pin 4 = `/CPU/LRST`, pin 2 = GND, pin 5 = VDD3 (C39 0.1 µF, 3.60 mm away on B.Cu). MouseBiteLabs' own schematic (`AGBM-02 (AA Batteries)/schematic.pdf` p.2) labels the output net **`L+R+ST`**.

The correct boolean, with the button lines written as their physical levels (active-low, pressed = 0):

```
LRST = TP3 + TP8 + TP9            (U15, Y = A + B + C)
LRST = 0  ⟺  Start AND R AND L all held
```

**Disagreement 2:** the `macro` investigation wrote this as `LRST = Start̄ + R̄ + L̄`. That notation is wrong — U15 ORs the raw active-low lines. The `macro-truth` critique wins on notation; the circuit reading is identical.

`/CPU/LRST` has exactly **five pads**: `U15.4` (the only driver) plus `U16.3`, `U16.6`, `U16.8`, `U16.11` (all inputs). 26 segments, 20.09 mm, 2 vias, F.Cu + In1.Cu + B.Cu, one connected island, in no zone. No pull resistor. Verified by command.

### U16 — SN74HC02, quad 2-input NOR, TSSOP-14, F.Cu @ (33.5, −53.7)

TI SCLS076G §5 Pin Functions (PW package): outputs on 1, 4, 10, 13; GND 7; VCC 14 (C43 0.1 µF, 3.70 mm, same layer). Each gate is `Y = NOR(button, LRST)`, so `Y = 1` ⟺ LRST is low **and** that button is held. `Y = 1` turns on an NDC7002N channel and grounds its drain.

| Gate | Button in | Out pin | FET | Drain net | Terminates at | Nick's label |
|---|---|---|---|---|---|---|
| U16A | pin 2 = TP6 **Up** | 1 | Q2 G1(1)/D1(6) | `Net-(JP1-A)` | **JP1 (dnp) → `/~{RESET}`** | `L+R+ST+Up` |
| U16B | pin 5 = TP1 **B** | 4 | Q2 G2(3)/D2(4) | `/CPU/Display/ZB` | Z57 → TP10 "TOUCH1" | `L+R+ST+B` |
| U16C | pin 9 = TP0 **A** | 10 | Q7 G1(1)/D1(6) | `/CPU/Display/ZA` | Z58 → TP31/TP11 "TOUCH2" | `L+R+ST+A` |
| U16D | pin 12 = TP2 **Select** | 13 | Q7 G2(3)/D2(4) | `Net-(Q7B-D)` | R68 100 k → VDD3, **TP12 (dnp)** | `L+R+ST+SEL` |

Verified by command: `Net-(Q7B-D)` = `Q7.4`, `R68.2`, `TP12.1` and nothing else. `TP12` itself carries `dnp=True`.

**So the shipped grammar is: hold L + R + Start, then add one of {Up, B, A, Select}.** Only two of four channels touch the display. Up is a soft reset gated behind `JP1`, which is `dnp` on this fork *and* on MouseBiteLabs' base board (`geom.base()`), so soft reset ships disabled. Select drives a decoded, buffered, 100 k-pulled-up net that reaches only a DNP test pad — a provided spare with no consumer.

Z57/Z58 (`100p or 0 ohm`, populated) sit **downstream** of ZA/ZB, followed by C70/C71 (27p, fitted) to GND and R70/R71 (100 k, DNP) to VDD3. Schematic p.3: *"Choose only ONE component! Capacitors – touch control; Resistors – button trigger."* This fork buys `C0603C101J5GACTU` 100 pF C0G for Z57/Z58 (`pcbway-assembly/generated/agbm-02-cxc-pcbway-assembly.csv:71`) — the capacitive-touch configuration.

**Disagreement 3:** the `macro` investigation claimed "ZA and ZB are crossed relative to Z57/Z58 naming." They are not. Z57.1 = ZB, Z58.1 = ZA — exactly the pairing the premise stated. The `macro-truth` critique wins; that bullet manufactured an error.

**Disagreement 4:** the `macro` investigation cited `scripts/mpn_overrides.json` as recording marginal NDC7002N gate overdrive at 3.23 V. The file actually says *"VGS(th) max 2.5 V with no RDS(on) spec below VGS = 4.5 V. **Fine for Q2/Q5/Q7**, whose gates are driven to 3.23-5.0 V"* — verified by reading the file. The marginal-overdrive narrative belongs to Q9/Q10, which were moved to FDC6301N. Critique wins; the repo's own verdict is the opposite of what was quoted.

**Two upstream defects carried forward, neither ours:** the schematic draws C70/C71 as 47 p while both MouseBiteLabs' board and this fork place **27 p**; and `AGBM-02 (AA Batteries)/README.md:250-251` lists Z70/Z71 as "47p // 100k". The generated BOM follows the PCB and buys 27 pF.

---

## 2. The native block

### Topology

```
VDD3 ──[power gate / DNP 0R]──┬── 1uF ── GND
                              ├── 0.1uF ── U_CLK pin 1  (VDD)
VDD2 or VDD3 (link option) ───┴── 0.1uF ── U_CLK pin 7  (VDDO)

Y_REF 25.000 MHz, no external load caps ── U_CLK pins 2/3 (XA/XB)
U_CLK pin 8  GND
U_CLK pin 4  SCL ──┬── 2k2 ── VDD3 ──┬── MCU SCL
U_CLK pin 5  SDA ──┴── 2k2 ──────────┴── MCU SDA
U_CLK pin 10 CLK0 ── R_SER ~33R ── JP4.2 ── [JP4 closed] ── JP4.1 = /CPU/CK1 ── U1.113
U_CLK pins 9, 6 (CLK1, CLK2) ── float, CLKx_PDN = 1 in firmware

MCU inputs (high-Z):  /CPU/LRST (+100k fail-safe pull-up to VDD3)
                      /CPU/TP4 (Right), /CPU/TP5 (Left), /CPU/TP7 (Down)
MCU open-drain out:   /~{RESET}   (existing net: R29 18k to VDD3, C30 1uF, U5.5 PG, EM7, U1.125, TP15, JP1.2)
MCU out:              status LED
MCU UPDI pad
```

`JP4` (`CXC:SolderJumper_2_Open`, default open, at (45.0, −64.2), pad 1 = `/CPU/CK1`, pad 2 = `CXC_CLK`) is retained and repurposed as the CK1 disconnect. A native build **closes** it; a stock build leaves it open and fits X1/C3/C4.

The 10-MSOP Si5351A has **no OEB pin, no SSEN pin, no A0 pin, and one shared VDDO** (Rev 1.3 Table 20). Address is fixed at 7-bit **0x60** and can be changed only by ordering a factory-NVM custom part number (AN1423 Q4). There is no hardware way to gate the output — this drives everything in §5.

**Rail choice.** VDD2 (2.5 V, the CPU core rail) is produced by **U8**, not U4 — verified by command: `U8` pads = VI `VOUT3`, ~SHDN `/PG_{3V3}`, PGOOD `/PG_{2V5}`, VO `VDD2`; `U4` (same NCV8164ASN250T1G) outputs `VAUD`. **Disagreement 5:** the `si5351` investigation attributed the 2.5 V CPU rail to U4. The `clock-math` critique wins.

That correction produces a useful structural result. `U18` (TPS22917DBV) has ~SHDN = `/PG_{2V5}` = U8's PGOOD, and its output is `VDD3`. So **VDD2 is in regulation before VDD3 exists**, and tying VDDO to VDD2 satisfies the datasheet's hard sequencing rule ("all VDDOx powered up either before or at the same time as VDD", Table 3 note) by construction. Recommendation: VDD = VDD3; VDDO selected by a two-position 0 Ω link between VDD2 and VDD3, defaulting to VDD2 so CK1 becomes a native 2.5 V CMOS signal — the compromise `DESIGN-DECISIONS.md §4` records as unresolvable with the module. **Caveat:** whether U1 pin 113 actually sits in a 2.5 V domain is **UNKNOWN from the netlist** (U1 carries VDD3 on pads 1/103/124, VDD35 on 38, VDD2 on 44/65/115/117; pin 113 maps to none of them). The link exists so the field-proven 3.3 V option survives.

**Drive strength — disagreement 6, resolved by synthesis.** The `si5351` investigation recommended `CLK0_IDRV = 00` (2 mA) for slow edges. The `clock-math` critique showed Table 7 note 2 says *"Jitter is only specified at the default high drive strength (50 Ω output impedance)"*, so 2 mA voids every published JPER/JCC number, and Skyworks publishes no ZO for 2/4/6 mA. Neither side's answer is right on its own. **Resolution: keep IDRV at 8 mA to stay inside the only characterised operating point, and control the edge with the series resistor `R_SER` instead** — which is precisely the freedom a native block has and a taped-on module does not. Note separately that "8 mA is the default" is itself contested: AN619 prints reset value `0000 0000` for register 16 (= 2 mA), while datasheet Tables 4 and 7 call 8 mA "default high drive strength". **The default is UNKNOWN; register 16 must be written explicitly, never relied on.**

**Series termination.** Today's `CXC_CLK` run is 73.46 mm (67.36 mm B.Cu + 6.10 mm F.Cu, 2 vias) with no termination. The native run is JP4 → U1.113 ≈ 11.8 mm plus ~5 mm from the block, against a lumped/distributed threshold of roughly t_r·v/6 ≈ 25 mm for 1 ns edges. So the native run is *below* the threshold the module's run is above; `R_SER` is cheap insurance rather than a necessity.

### BOM

| Ref | MPN | Mfr | Package | Note / price |
|---|---|---|---|---|
| U_CLK | **SI5351A-B-GT** | Skyworks | 10-MSOP (`MSOP-10_3x3mm_P0.5mm`) | $2.19 qty-1, DK 336-2399-5-ND, 10,634 stk, 8 wk; Mouser $2.19, 2,131 stk (`scripts/check_stock.py`, 2026-08-24) |
| Y_REF | **CX3225SB25000D0FLJZ1** | Kyocera | 3.2 × 2.5 mm | 25.000 MHz, CL 8 pF, ±10 ppm init / ±15 ppm temp, ESR 50 Ω; AN551 Table 1 qualified |
| Y_REF alt | **NX3225GA-25.000M-STD-CRG-2** | NDK | 3.2 × 2.5 mm | CL 8 pF, ±20/±30 ppm; AN551 qualified; DK 644-1259-1-ND |
| U_MCU | **ATtiny1624-SSF** | Microchip | SOIC-14, 11 I/O, 16 KB | $0.99 DK (2026-08-24). See pin-count argument in §3 |
| U_MCU alt | ATtiny412-SSN | Microchip | SOIC-8, 6 I/O, 4 KB | $0.56 DK / $0.45 Mouser — **insufficient I/O for this design**, see §3 |
| C_VDD, C_VDDO | **C0603C104K5RACTU** | KEMET | 0603 | 0.1 µF 50 V X7R — the repo's existing bypass part (`scripts/mpn_overrides.json`) |
| C_BULK | 1 µF 0603 | — | 0603 | MPN follows the repo's existing 1 µF selection |
| R_SCL, R_SDA | **RC0603FR-072K2L** | YAGEO | 0603 | 2.2 kΩ 1 %; datasheet requires ≥1 kΩ; matches the photographed module |
| R_LRST | 100 kΩ 0603 | — | 0603 | Fail-safe pull-up to VDD3 on the LRST sense input. MPN **UNKNOWN** — pick from the repo's RC0603 series at BOM time |
| R_SER | ~33 Ω 0603 | — | 0603 | CK0 series termination. MPN **UNKNOWN** — same |

Silicon subtotal ≈ **$3.20–3.70** plus passives.

### Divider arithmetic

The Si5351A's reference is restricted to 25 or 27 MHz (Table 8). **Both the feedback and the output MultiSynth cannot be integers for a 2²²-derived output from either reference**, and this is provable, not empirical: for fVCO = 25e6·N and MS = fVCO/4194304, MS = 2⁶·5⁸·N / 2²² = 5⁸·N / 2¹⁶, so integer MS requires 2¹⁶ | N, i.e. N ≥ 65536 — while the 600–900 MHz VCO band caps N at 36. AN619 §2.1.1 criterion 2 resolves the choice: *"For the frequencies where jitter is a concern make the output Multisynth divide ratio an integer."* Output first.

**Chosen plan: fVCO = 704,643,072 Hz = 2²⁵ · 21 = 4.194304 MHz × 168.** PLLA feedback a + b/c = 28 + 72548/390625 (c = 5⁸ = 390625 ≤ 2²⁰−1), giving MSNA_P1 = 3095, P2 = 301769, P3 = 390625, FBA_INT = 0. VCO sits mid-band. R divider = 1 throughout (lowest output 1.398 MHz, well above the 500 kHz R-less floor, AN619). Every speed is reached by rewriting **MS0 only, registers 42–49**, so register 177 is never touched after init.

Computed with `fractions.Fraction` against AN619 §4.1.2 (`P1 = 128a + ⌊128b/c⌋ − 512`, `P2 = 128b − c⌊128b/c⌋`, `P3 = c`) and each triple decoded back through `(P1 + 512 + P2/P3)/128` to confirm bit-exactness:

| Speed | CK1 (Hz) | MS0 | P1 | P2 | P3 | MS0_INT | Synthesis error |
|---|---|---|---|---|---|---|---|
| 1/3× | 1,398,101.333… | **504** | 64000 | 0 | 1 | **1** | 0 ppm (exact) |
| 1/2× | 2,097,152 | **336** | 42496 | 0 | 1 | **1** | 0 ppm |
| 2/3× | 2,796,202.666… | **252** | 31744 | 0 | 1 | **1** | 0 ppm |
| 0.85× | 3,565,158.4 | 197 + 11/17 | 24786 | 14 | 17 | 0 | 0 ppm |
| **1×** | **4,194,304** | **168** | **20992** | **0** | **1** | **1** | 0 ppm |
| 1.25× | 5,242,880 | 134 + 2/5 | 16691 | 1 | 5 | 0 | 0 ppm |
| 1.5× | 6,291,456 | **112** | 13824 | 0 | 1 | **1** | 0 ppm |
| 1.75× | 7,340,032 | **96** | 11776 | 0 | 1 | **1** | 0 ppm |

Six of the eight are **even integers**, eligible for `MSx_INT = 1` (AN619 §4.1.2.1) — the lowest-jitter, lowest-spur configuration the part offers. Only 0.85× and 1.25× run the output MultiSynth fractional, and those two settings should be flagged as the ones with degraded spur performance.

**Disagreement 7.** The `si5351` investigation proposed fVCO = 800 MHz with all four Division-6 speeds fractional (MS0 = 224+3429/8704, 190+1505/2048, 127+481/3072, 108+3553/3584). Arithmetically correct — I reproduced every triple — but it inverts AN619's own criterion. The `clock-math` critique proposed 704,643,072 Hz and found three integer MS across the four-speed set; extending the same VCO to the full insideGadgets seven-speed set plus 0.85× yields **six of eight**. Critique wins and is extended. The critique also correctly demolished the investigation's justification for exactness ("both 390625 and 2048 are under 2²⁰") — the 2²⁰ limit binds on `b` and `c`, not on the improper numerator, and the investigation's own 0.85× row violates its stated rule.

**Disagreement 8 — what "0 ppm" means.** The column above is *synthesis* error and is genuinely zero. It is not the clock's accuracy. AN551 §3.2 states 0 ppm synthesis is generic to the part, and AN551 Table 3 / Figure 5 quantify a term the investigation never mentioned: crystal load-capacitance mismatch, plotted to **−250 ppm**. Internal `XTAL_CL` offers only 6/8/10 pF against a 6–12 pF crystal range. Stack ±10–20 ppm initial, ±15–30 ppm temp, aging, and CL mismatch and a real build is tens of ppm off — the same order as the crystal it replaces. Critique wins. Consequence check: 250 ppm is 0.43 cents of pitch (below the 5–10 cent JND) and 200× inside an async serial frame's ~5.26 % tolerance, so nothing audible or link-breaking. The number that *does* matter and the ppm column hides is per-cycle jitter: Table 7 gives JPER 70 ps typ / **155 ps max pk-pk**, which on the 238.419 ns CK1 period is 650 ppm of a period, and 1138 ppm at 1.75×.

**Power.** IDD 22 mA typ / 35 mA max with 3 outputs enabled; IDDO 2.2 mA typ / 5.6 mA max per output (Table 4). No IDD is published for a 10-MSOP with one output running — **UNKNOWN**. This matters: `DESIGN-DECISIONS.md §7` builds its whole energy ledger on the ClockxControl drawing ~12 mA, which is **below the datasheet typ for the Si5351A alone**, before the MCU and two 2.2 k pull-ups. Both cannot be true. Budget the native block at **20–22 mA**, and treat "native is a power win over MOD1" as unproven.

Firmware: burst-write regs 42–49 in one auto-incrementing transaction; the change latches on the last byte (AN1423 Q9), transition time 5 × MultiSynth_Period + 200 ns ≈ 1.4 µs at 1×, against TFREQ ≤ 10 µs (Table 5). Never write reg 177 after init — the Linux si5351 driver's unconditional PLL reset is documented to produce a **~1.4 ms LOW glitch** (Šipraga, lkml Sept 2023), which on a live ARM7 is a hang. Note also that AN1423 Q8 says output skew is not assured after a dynamic change until a soft reset, i.e. phase is indeterminate across the step and the only cure is the operation that glitches. "Glitchless frequency changes" appears as a front-page feature bullet with no supporting specification in the body.

---

## 3. Control integration

### The principle

Do not add a second hotkey scheme. U15 has already decoded L+R+Start into a buffered 3.3 V push-pull CMOS signal, and U16 consumes only four of the ten button lines. **Three qualifier lines are completely unused.** Verified by command:

```
/CPU/TP4 (Right) -> C74.2, SW6.2, TP4.1, U1.123          — no logic consumer
/CPU/TP5 (Left)  -> C75.2, SW6.4, TP5.1, U1.121          — no logic consumer
/CPU/TP7 (Down)  -> C76.2, SW6.3, TP7.1, U1.122          — no logic consumer
/CPU/TP6 (Up)    -> C62.2, SW6.1, TP6.1, U1.120, U16.2   — taken
```

### Proposed hotkey language

| Combo | Decoded by | Effect | New or existing |
|---|---|---|---|
| L + R + Start | U15 (`/CPU/LRST` low) | arms everything below | existing |
| … + **Up** | U16A → Q2A → JP1 (dnp) | console soft reset | existing |
| … + **B** | U16B → Q2B → ZB → Z57 → TP10 | IPS touch channel 1 | existing |
| … + **A** | U16C → Q7A → ZA → Z58 → TP31/TP11 | IPS touch channel 2 | existing |
| … + **Select** | U16D → Q7B → R68 / TP12 (dnp) | spare open-drain | existing |
| … + **Right** | MCU reads `/CPU/TP4` | next speed **up** | **new** |
| … + **Left** | MCU reads `/CPU/TP5` | next speed **down** | **new** |
| … + **Down** | MCU reads `/CPU/TP7` | return to **1×** | **new** |

One language for the whole board: *hold L+R+Start, tap a face button.* Up = reset, A/B = screen, D-pad L/R/Down = clock, Select = still spare.

### Why this cannot collide with the display macros

The three new qualifiers are orthogonal to all four U16 inputs (TP6, TP1, TP0, TP2). No new gate is added to LRST's fanout; the MCU is a listener only. And critically, **Select is abandoned as a clock modifier**, which deletes the collision both the `reuse` investigation and the `risks` investigation flagged: `Start + L + R + Select` is the canonical GBA in-game soft-reset chord (Pokémon and most first-party titles) *and* is simultaneously a valid Select+L+R clock gesture under the Division 6 / insideGadgets grammar. A native block using Select+L/R would change clock speed every time the player soft-resets. Under this grammar it cannot.

### The trigger rule — disagreement 9, and it is the sharpest one

The `reuse` investigation proposed reading LRST. The `reuse-critique` objected that (a) LRST is the shared enable of all four macro channels, (b) a human cannot press four buttons at once so LRST asserts tens to hundreds of milliseconds *before* any qualifier, and (c) **LRST is LOW for roughly 20 ms at every power-on** — because TP0–TP9 have no external pull-up, their 10 nF caps sit at 0 V, and the CPU's internal pull-ups are not biased while it is in reset. An LRST-triggered block therefore reads a valid speed command at every single boot, while the CPU is in reset and its clock is the thing being changed.

**The critique wins and the design absorbs it.** LRST is never a trigger. The rule is:

```
edge-trigger on the QUALIFIER (TP4/TP5/TP7 falling), gated by LRST already low,
and only after: /~{RESET} has been released by this MCU
                AND LRST has read HIGH continuously for >= 50 ms since that release.
```

Sample and debounce; never interrupt-on-edge. The release edge on these nets is (internal pull-up, UNKNOWN) × 0.01 µF — plausibly 0.3–1 ms — which is 10⁴–10⁵× outside the SN74LVC1G332's 10 ns/V transition-rate spec and the SN74HC02's 500 ns t_t. Neither part has hysteresis. MouseBiteLabs' decoder already runs this way and works; an MCU GPIO with a real Schmitt input is strictly better than what U15 sees.

The `reuse-critique` also argues LRST "bought nothing but a pre-ORed L+R+Start you could compute yourself from three GPIOs." Partly true, and worth stating as a deliberate trade: reading LRST costs **1 pin instead of 3** and guarantees by construction that the clock's modifier is bit-identical to Nick's, so any future change he makes to U15 propagates automatically. Cost: a new dependency on U15 (mitigated by R_LRST, the 100 k fail-safe pull-up — a missing or unpowered U15 reads "not armed", degrading to no clock control rather than to a dead clock).

### Pin budget — why the ATtiny412 does not fit

| Signal | Pins |
|---|---|
| SDA, SCL | 2 |
| `/CPU/LRST` sense | 1 |
| `/CPU/TP4`, `/CPU/TP5`, `/CPU/TP7` sense | 3 |
| `/~{RESET}` open-drain hold (§5) | 1 |
| status LED | 1 |
| **total (UPDI excluded)** | **8** |

The ATtiny412 (SOIC-8) has 6 I/O with UPDI preserved. The `mcu` investigation reached 5 pins only by collapsing the three button lines into one ADC resistor ladder — which injects current into unpulled-up 10 nF nodes the CPU itself reads, and weakly cross-couples them. That is a real risk on nets with no pull-up, and the investigation itself said "validate this on a bench before committing." **Do not.** Use the 14-pin part: **ATtiny1624-SSF, 11 I/O, 16 KB, $0.99**, which leaves 3 spare pins and enough flash to port a library rather than hand-rolling. All four sense pins are high-Z inputs with internal pull-ups **disabled** on TP4/TP5/TP7 (do not add a second pull-up to a line the CPU pulls up itself).

---

## 4. Placement

Board outline bbox x −0.220 … 131.100, y −72.790 … −0.361.

### Chosen site: the vacated X1 pocket, F.Cu

**x 37.396 … 45.170, y −63.425 … −48.550 = 7.774 × 14.875 mm = 115.64 mm².**

Walls, exact: W = `TP12` pad at 37.396 (U16 courtyard 0.046 mm behind at 37.350), E = `R1`/`R41` courtyards at 45.170, N = `JP4` pad at −63.425, S = `TP14` pad at −48.550.

Why here:

- **It is on the net.** `X1` sits at (41.694064, −56.784916) and `X1.1` is a `/CPU/CK1` pad. `JP4.1` is 0.775 mm north; `TP80` (CK1) 2.830 mm east; `U1` pin 113 at (51.840, −54.620), **6.670 mm** from the east wall. Total native CK1 route ≈ 15–17 mm against the module's 73.46 mm.
- **Ten GND stitching vias already sit inside the rectangle** — (43.250,−61.250) (44.000,−62.250) (39.750,−62.475) (41.750,−57.400) (40.389,−51.223) (44.000,−57.400) (38.000,−62.475) (38.169,−59.000) (42.999,−51.223) (39.300,−57.300).
- **VDD3 is adjacent**: U16.14 at 1.034 mm (F.Cu), R7.1 2.80 mm (B.Cu), C43.1 3.121 mm.
- **The control nets are all within 5.4 mm**: `/CPU/LRST` 5.18 mm, `Net-(Q7B-D)` 5.39 mm, `/CPU/TP4` 3.23 mm, `/CPU/TP5` 2.98 mm, `/CPU/TP7` 3.43 mm, `/CPU/CK1` 4.03 mm. TP4 and TP0 route *through* the pocket (TP4 vias at (38.159,−54.471) and (44.5,−50.700)).
- **Audio is far**: nearest AGND pad `C59.2` 13.65 mm; nearest audio active 58–60 mm.
- **Existing copper is the oscillator you are deleting**: 16 vias, 24.1 mm of F.Cu track on 5 nets, of which 11.82 mm is `/CPU/CK1` and 4.26 mm is `Net-(C4-Pad1)`. Foreign copper is 2.60 mm `Net-(Q7A-G)`, 2.34 mm GND, 2.15 mm `/CPU/TP0`.
- **The height envelope is retired, not assumed.** The pocket currently carries an HC-49 can (`X1` is a custom `Bucketmouse:AGB-Crystal` two-pad land, 5.960 × 13.010 mm envelope, carrying KiCad's stock HC-49/SD crystal model). Every proposed part — MSOP-10 ≤ 1.1 mm, 3225 crystal ≤ 0.9 mm, SOIC-14 ≤ 1.75 mm, 0603 ≤ 0.6 mm — is shorter than what already ships there.

Cost: 7.774 mm of width forces a single-file column layout. 34 % of the rectangle (x ≥ 38.2, y ≥ −54.2) is over the B.Cu game-pak keepout, so the mirror position is only partly available.

### Overflow site: B.Cu directly beneath

**x 34.800 … 44.620, y −62.550 … −54.200 = 81.997 mm²**, 0 % over the game pak (the pak polygon's south edge at y = −54.2 is this rectangle's south wall). Walls: N = `P2` FFC courtyard at −62.550, W = `R68` at 34.730, E = `C13`/`C11` at 44.620. Put the MCU, the two 2.2 k pull-ups and its decoupling here; keep the Si5351A + 25 MHz crystal on the front where CK1 is. Tie through the existing via field. **Unknown:** the LCD flex leaves `P2` (x 39.85…68.15, y −68.100…−62.550) and wraps the top edge; its path over the back is not in the board file.

### What moves

- Delete the already-DNP lands `X1`, `C3` (45.9, −60.5), `C4` (45.9, −51.2).
- `R1` (1.5 M, CK1↔CK2) and `R41` (2.2 k, CK2↔`Net-(C4-Pad1)`) are **not DNP** in this fork — verified. With X1 and C4 removed, R41 dangles a 6.50 mm stub off CK2 and R1 bridges the driven CK1 to U1's oscillator output pin. Whether U1's on-chip inverter tolerates that bias is **UNKNOWN**. Marking both DNP moves the east wall from 45.170 to 47.000 (`TP80`) and grows the pocket to 9.604 × 14.875 = 142.86 mm².
- `JP4` stays and is closed on a native build.
- **Nothing else moves.** `TP12` (0.046 mm) and `U16` (0.046 mm) are the binding neighbours and stay put.

### The MOD1 window: freed, and deliberately left empty

Deleting `MOD1` (at (91.95, −44.95, 180), body 18.650 × 12.000 = 223.80 mm², courtyard 19.150 × 12.500 = 239.38 mm²), `TP83`/`TP84`/`TP85` and `C7A` opens **x 81.950 … 103.250, y −51.500 … −38.600 = 274.77 mm²** with zero slack on all four walls (W = `TP18`, E = `TP114`/`TP115`, N = `U2` courtyard, S = `P1` pad row). That is 2.4× the area and wrong on every other axis: `U1.113` is 30.27 mm away; the east wall *is* `TP114`/`TP115` = `/CPU/Audio/R-OUT` and `/CPU/Audio/L-OUT` at 0.000 mm; 84 % of it is over the game-pak rule area; and 36 vias, 76.1 mm of F.Cu on 19 nets and 276.9 mm of B.Cu on 21 nets run through it — the U2 escape fan, including `/CPU/MD_0/1/2/8/9/10` and `/CPU/~OE_RAM`. Real pads there mean re-routing the EWRAM bus.

*(Two findings appeared to disagree about audio proximity. They do not: the `risks` measurement — MOD1 to `U6` 21.8 mm, to `U7` 27.7 mm, to `P3` 41.3 mm — is about the audio *actives*; the `placement` measurement of 0.000 mm is to the audio *output test pads* TP114/TP115. Both are true and both matter.)*

Recommended use of the freed window: **restore `C7` to its stock land at (91.9, −41.1)** (i.e. populate C7A, delete the displaced C7 at (93.1, −37.4)), which un-does the §2 compromise, and leave the rest empty.

**Correction to `DESIGN-DECISIONS.md §1`:** the pair it quotes (82.3…100.9, −50.8…−38.8) is the placement-search grid cell, not the shipped footprint. The as-built body is 0.325 mm east and 0.150 mm north. §1's centre (91.95, −44.95) is correct.

---

## 5. Boot order

### The hazard, stated correctly

**Disagreement 10, and it is the most consequential in this document.** The `mcu` investigation framed the risk as "assume CK1 is dead or garbage until the MCU finishes writing," reasoning from the `xxxx xxxx` NVM-sourced reset values. The `startup-race` critique refuted this from the reset values that actually govern the output path:

| Reg | Reset value | Meaning |
|---|---|---|
| 3 | `0000 0000` | `CLKx_OEB` = 0 → **all outputs enabled** |
| 16 | `0000 0000` | `CLK0_PDN` = 0 (driver up); **`CLK0_SRC[1:0]` = 00 = "select the XTAL as the clock source for CLK0… by-passes both synthesis stages"** |
| 24 | `0000 0000` | a *disabled* output is driven **LOW**, not Hi-Z |

So the documented power-on state is not silence. It is **25.000 MHz on CK1 — a 5.9605× overclock** — routed straight from the crystal, with both PLL and MultiSynth bypassed, so the indeterminate NVM registers are irrelevant. The GBA CPU's internal ×4 would be asked for 100 MHz against a 16.777216 MHz design point.

Corroboration that this is real: Skyworks' own Figure 10 programming procedure makes *"Disable Outputs — Set CLKx_DIS high; Reg. 3 = 0xFF"* step **1**; Adafruit's `begin()` makes reg 3 = 0xFF its first register write; Etherkit's `reset()` opens with regs 16–23 = 0x80. Nobody writes that code for a part that boots silent.

**The counter-evidence, and it is unresolved.** Datasheet Rev 1.3 §11 markets the blank `Si5351A-B-GT` as having *"no boot-up frequency"*, and the ordering table lists it as Programmed = Blank. That statement and the reg 3/16 reset values point opposite ways. **Which wins on silicon is UNKNOWN and is the single highest-value bench measurement in this whole design (see §8).** The design must assume 25 MHz.

Also confirmed and carried forward: the `si5351` investigation's citation of AN619 §4.2.5 was inverted. The section says the outputs to power down on the 3-output 10-MSOP are **CLK3–CLK7** (regs 19–23 bit 7), which exist on the die but are not bonded out — not CLK1/CLK2 at regs 17/18. Powering down CLK1/CLK2 is still correct for this design, but for a different reason, and following the investigation as written leaves five drivers running. Critique wins.

### The timing budget

**Disagreement 11.** The `mcu` investigation computed the reset budget from an instantaneous 3.3 V rail, giving 12.5 ms to the 0.5·VDD3 crossing. The `startup-race` critique showed VDD3 is not a rail that steps: it is gated by **U18 (TPS22917DBV)** whose CT pin carries **C80 = 3300 pF** — verified by command (`U18` pad 4 = `Net-(U18-CT)`, `C80` = 3300p between that net and GND). At VIN = 3.6 V, TI's constants give tON = 3.8 µs/pF × 3300 = **12.54 ms** and tR = 1.6 µs/pF × 3300 = **5.28 ms**, i.e. VDD3 ramps at ~0.50 V/ms starting ~6.6 ms after U18's enable edge. The critique wins; the budget is *larger* than the investigation said. **Caveat the critique itself raises: TI specifies the CT capacitor to VIN, and C80 goes CT→GND, so 12.54 ms is indicative, not guaranteed.**

Reset chain (verified: `/~{RESET}` pads = `C30.2`, `EM7.1`, `JP1.2`, `R29.1`, `TP15.1`, `U5.5`):

```
U5 (TPS63802) pin 5 = PG, open-drain, sinks <= 1 mA, releases when VOUT5 > 95%
   /~{RESET} -- R29 18k to VDD3 | C30 1uF to GND | TP15 | JP1.2 (dnp) | EM7 -- U1.125
```

τ = 18 k × 1 µF = 18.0 ms. Measured from U18's enable edge (`/PG_{2V5}` rising — the same instant the clock block first gets power):

| C30 effective | τ | 0.5·VDD3 crossing | 0.7·VDD3 |
|---|---|---|---|
| 1.0 µF nominal | 18.0 ms | **22.5 ms** | 31.7 ms |
| −15 % DC bias | 15.3 ms | 20.6 ms | 28.4 ms |
| −25 % bias, −10 % tol | 12.2 ms | **18.5 ms** | 24.8 ms |

On the same ramp: ATtiny-class POR (1.4–1.8 V) at **9.4–10.2 ms**; Si5351 VDDmin (2.25 V) at **11.1 ms**. The MCU is alive before the Si5351 powers up — a favourable ordering worth designing around.

| Item | typ | max | Source |
|---|---|---|---|
| Si5351 T_RDY (VDDmin → valid output) | 2 ms | 10 ms | Rev 1.3 Table 5 |
| Si5351 SYS_INIT clear (reg 0 bit 7) | not specified | not specified | datasheet — **poll it** |
| PLL lock after reg 177 soft reset | not specified | not specified | datasheet publishes none |
| MCU POR → first instruction, SUT = 0 | ~0.1 ms | — | tinyAVR §12.3.2.1.1 |
| MCU POR → first instruction, **factory SUT = 0x07** | **64 ms** | — | `SYSCFG1` offset 0x06 default |
| reg 3 = 0xFF alone | 0.072 ms @400 kHz | 0.29 ms @100 kHz | 9 bit-times/byte + 2/txn |
| minimal init ~40 B / 8 txns | 0.94 ms @400 kHz | 3.8 ms @100 kHz | same |
| library-style init ~210 B | 5.0 ms @400 kHz | **20.1 ms @100 kHz** | same |

Against a 18.5–22.5 ms release: T_RDY typ leaves ~9.4 ms of margin; **T_RDY max leaves 1.4 ms against nominal C30 and is lost against a bias-derated C30** — before the MCU has written a byte. At 100 kHz with a generic library it is lost by tens of milliseconds. At factory fuses the MCU's first instruction executes ~40 ms *after* the CPU is already running.

Note also that T_RDY is being misused if treated as decomposable: it is specified VDD-to-valid-output for a part that self-starts from NVM. For an I²C-configured part it is the only number bounding the chain, and it does not break into parts.

### The fourth failure mode, which no timing fix touches

VDD3 carries ~3.7 µF of bypass (C49/C50/C69 1 µF + C43/C34/C5/C39 0.1 µF) against ~22 mA, and U18's QOD is tied to its own output (pins 5 and 6 both `VDD3`), so VDD3 is *actively* discharged and collapses in ~1 ms. `/~{RESET}` discharges through R29 with τ = 12–18 ms. **Any VDD3 dropout shorter than ~10 ms reboots the Si5351 to its 25 MHz default without resetting the CPU.** This recurs on every brownout recovery through U3 (TPS3840DL20, 2.0 V threshold on `/VFILT`, driving U13's enable) — precisely when the battery is weak.

### Chosen mitigation, and why

**Primary: the MCU holds `/~{RESET}` from its own POR and releases it only after the clock is proven.** One open-drain pin onto the existing net.

Sequence: assert `/~{RESET}` low at MCU POR (before the Si5351 has even reached VDDmin) → poll SYS_INIT (reg 0 bit 7) with a timeout → **reg 3 = 0xFF as the first bus transaction** (72 µs at 400 kHz), which converts the 25 MHz failure into a driven-LOW failure since reg 24 defaults to drive-low → write reg 183 (XTAL_CL = 8 pF), reg 15 = 0x00, PLLA regs 26–33, MS0 regs 42–49 for 1×, reg 16 (`CLK0_PDN=0, MS0_INT=1, MS0_SRC=PLLA, CLK0_SRC=MultiSynth, IDRV=11`), regs 17–23 = 0x80 → reg 177 = 0xAC → reg 3 = 0xFE → poll `LOL_A` (reg 0 bit 5) → **release `/~{RESET}`**.

Argued:

1. It is the only option that covers all four failure modes, including the VDD3-dropout case above, which no RC change can fix.
2. The board already provisions the landing twice: `TP15` (populated, D 1.0 mm through-pad) and `JP1`'s land, whose far side `Net-(JP1-A)` is Q2A's drain — MouseBiteLabs designed an open-drain FET pull-down onto this exact node and shipped it as a DNP build option. Sink required: 3.3 V / 18 k = **183 µA**, against U5's PG which sinks ≤ 1 mA. Electrically free.
3. It is vendor-precedented. insideGadgets' own **DMG** install list ends *"Device RST pad to GB connector reset pin 30"*; the GBA and GBC lists have no such line. They met this problem on a different console and answered it this way. Whether the GBA-variant module exposes an RST pad is **UNKNOWN — measure one.**
4. It costs one MCU pin and zero parts.

**Fail-safe trade, stated plainly.** A reset hold makes the console's boot depend on the MCU. If the MCU dies, the console never boots. The firmware must therefore either release on timeout (accepting a boot with a possibly-bad clock) or hold and blink a fault code (accepting a dead-looking console that at least explains itself). Recommendation: **hold and blink**, because releasing into a 25 MHz CK1 is not a graceful degradation, and add a DNP jumper across the hold FET so a builder can defeat it. This is a deliberate choice, not a free lunch.

**Secondary, if it is orderable: a factory-NVM-programmed Si5351A custom part number** that wakes at 4.194304 MHz within T_RDY with zero I²C, removing the MCU from the boot path entirely. Skyworks names this exact application (§6: *"useful for applications that need a clock present at power-up (e.g., for providing a clock to a processor)"*). AN1423 FAQ 5: *"Skyworks does not currently support customer NVM burning for this product family"* — it must come through ClockBuilder Pro and a distributor. **MOQ and lead time UNKNOWN**, and for a hobby-volume board this is the item most likely to make the option unavailable.

**Rejected: R29 18k → 47k.** τ = 47 ms moves the crossing to ~55 ms, buying ~32 ms. But it buys nothing against the 25 MHz default and makes the dropout mode strictly worse by slowing the fall as much as the rise. Take it only alongside the reset hold, and only with a diode from `/~{RESET}` to VDD3 (cathode at VDD3).

**Rejected: keep X1 as a boot clock and mux.** `/CPU/CK1` has exactly six pads and no mux. Paralleling a driven CMOS output onto a live Pierce loop is not a switch, and a real glitch-free mux is a new part plus a control line in a 7.774 mm-wide pocket.

**Mandatory regardless: program `SYSCFG1.SUT` to 0.** The factory default 0x07 = 64 ms is, on its own, the difference between a working board and one that boots one time in ten.

---

## 6. What this loses

**Firmware, forever, and this is the decisive one.** insideGadgets publishes no source for the ClockxControl and does not name its MCU. A native fork owns an I²C master, a register plan for every multiplier, a debounce state machine, the reset-hold sequencing, a fault-code path, and a programming interface (UPDI pad) the module never needed. It also loses the ability to *choose* firmware at order time — insideGadgets sells `Standard (old)` (0.85/1/1.5/1.75×) and `Standard (new)` (0.333/0.5/0.666/1/1.25/1.5/1.75×) GBA builds, and swapping a module swaps the table. Licensing is constrained: etherkit/Si5351Arduino (GPL-3.0-or-later, ~10 KB compiled), pavelmc/Si5351mcu (GPL-3.0-or-later, ~3.3 KB), Linux `clk-si5351.c` (GPL-2.0-or-later) are all copyleft; **Adafruit_Si5351_Library (BSD) is the only permissive option**. The board is CC BY-SA 4.0, and CC's one-way compatibility declaration permits BY-SA 4.0 → GPLv3, so GPL-3.0-or-later is the clean choice — but it is a choice the module made for you.

**Two fabrication packages instead of one board with a jumper.** `DESIGN-DECISIONS.md §5` records that the generator strips paste apertures for DNP parts — 254 already. A stock variant and a clock variant differ in BOM, CPL **and stencil**. "DNP the clock block" is free in the design file and not free at the assembly house.

**Rework risk moves from trivial to real.** `MOD1` comes off three ø1.27 mm pads and three wires. An MSOP-10, a SOIC-14 and a 3225 crystal in a 7.774 mm-wide pocket with a 0.046 mm binding clearance to `TP12` and `U16` is hot-air work next to the U16 macro decoder.

**Failure cost.** A dead module is $23 and a desolder. A dead native Si5351 is a board that boots only after fitting X1 + C3 + C4 and opening JP4 — recoverable, but most owners will not have those parts.

**The module's field-proven boot behaviour.** Whatever insideGadgets does at power-on demonstrably works in a GBA with the crystal removed. A native design re-litigates that from scratch, against a datasheet whose two statements about power-on output contradict each other.

**Reversibility — mostly preserved, with one addition required.** `/CPU/CK1` has exactly six pads (`U1.113`, `X1.1`, `C3.2`, `R1.1`, `TP80.1`, `JP4.1`), and `X1`/`C3`/`C4` are DNP rather than deleted. With `JP4` open, a soldered-down Si5351 is electrically absent from the oscillator node and fitting X1/C3/C4 restores a bit-exact stock GBA. **That property survives only if the native design keeps JP4 and does not hard-wire CLK0 to CK1** — and it needs one thing the module does not: a power gate or DNP 0 Ω in the block's supply, otherwise a "stock" build still burns ~22 mA forever.

**Stock-build variant, concretely:** fit X1 + C3 + C4, leave JP4 open, DNP the entire clock block, DNP the supply link, DNP R_LRST. The board is then MouseBiteLabs' AGBM-02 with three extra empty lands in the crystal pocket and one extra MCU footprint — and a different stencil.

---

## 7. Risk register

| # | Risk | Severity | Inherent to OC / native-specific | Evidence | Mitigation |
|---|---|---|---|---|---|
| 1 | **Flash carts fail above 1×** | HIGH | Inherent | GBATEK `WAITCNT`: 3,1 sequential = 119.2 ns at 1× but **68.1 ns at 1.75×**; EverDrive GBA X5 Mini "does not boot stably under even a 1.75× overclock"; EZ-Flash Omega DE stock kernel "would corrupt save games"; Division 6: overclocking with a flash cart "will cause the game to freeze" | None in copper. ROM `WAITCNT` patch (`14 40`/`B4 45` → low byte `00`) restores 4,2 ⇒ 102.2 ns at 1.75×. Document per-cart, per-ROM |
| 2 | **IPS screen kit loses lock above ~1.25–1.5×** | HIGH | Inherent | At 1.75×: 7.34 MHz dot / 23.83 kHz hsync / **104.5 Hz vsync** vs 59.737 Hz stock (GBATEK LCD timings). insideGadgets: FP laminated IPS "at 1.5×, the screen fades to black"; GBAtemp: "the Hispeedido ribbon cable will glitch out"; FP ITA — **no overclock data at all**. MouseBiteLabs confirms exactly those three kits and lists CXC only as "potentially compatible" | None in copper. Documentation and a tested-kit list |
| 3 | **25 MHz on CK1 at power-on** | HIGH | **Native-specific** (the module already solved it somehow) | Reg 3 reset 0x00 = outputs enabled; reg 16 reset 0x00 = `CLK0_SRC` XTAL bypass; contradicted by §11 "no boot-up frequency" for a blank part | §5: MCU holds `/~{RESET}`; reg 3 = 0xFF as first transaction; optionally factory-NVM part |
| 4 | **VDD3 dropout re-defaults the Si5351 without resetting the CPU** | MEDIUM | **Native-specific** | VDD3 ~3.7 µF actively discharged by U18's QOD (pins 5,6 both VDD3) ⇒ ~1 ms fall; `/~{RESET}` τ = 12–18 ms | MCU monitors its own POR/BOD and re-asserts the reset hold |
| 5 | **MCU fuse `SUT` factory default 64 ms** | HIGH if missed | **Native-specific** | `SYSCFG1` offset 0x06 default 0x07 | Program SUT = 0; verify in the production fuse script |
| 6 | **Firmware ownership** | HIGH | **Native-specific** | insideGadgets publishes no CXC source; no MCU named | Table-driven design (~1.0–1.5 KB); GPL-3.0-or-later to reuse etherkit/Si5351mcu |
| 7 | **1.75× ceiling** | MEDIUM | Inherent | Set by carts (risk 1) and screens (risk 2), not silicon. EWRAM: this fork buys `CY62157EV30LL-45ZXIT` **45 ns** (`scripts/mpn_overrides.json:321`), exhausting the 2-WS budget only at 3.97×, vs a salvaged Hynix HY62LF16206A-LT12C 120 ns part at **1.49×** | Do not fit a salvaged OEM U2 on an overclock build. AGB-CPU F_max is **UNKNOWN**; VDD2 is fixed 2.5 V from U8 so there is no core-voltage knob |
| 8 | **Audio pitch/tempo shift** | LOW (OC) / MEDIUM–HIGH (underclock) | Inherent | 1.75× = **+9.68 semitones**. PWM carrier = sysclk/512; U7 is a 4th-order Butterworth at f₀ = 15.76 kHz (Q 0.540) + 15.92 kHz (Q 1.312). Carrier attenuation: **−25.2 dB at 1×, −44.7 dB at 1.75×, −0.3 dB at 0.333×** | Overclocking *improves* rejection. **Do not expose speeds below 0.666×** — at 0.333× the carrier lands unfiltered at 10.9 kHz |
| 9 | **PTC1 trips under worst-case overclock** | MEDIUM | Inherent | Worst case (Hispeedido, max brightness/volume, 1.75×) ≈ 1.44 W ⇒ 600 mA at 2.4 V, 720 mA at the 2.0 V cutoff. `0805L110SLYR` derates to **0.81 A at 40 °C, 0.59 A at 60 °C** | Do not revert the PTC swap. Document the brownout signature |
| 10 | **U8 (300 mA LDO) saturates on VDD2** | UNKNOWN | Inherent | All extra core current lands on a 300 mA LDO dropping 0.8 V. **No AGB core-current measurement exists** at any clock | Measure at `TP18` (§8) |
| 11 | **Fractional MultiSynth spurs at 0.85× and 1.25×** | LOW | **Native-specific** (a choice) | AN619 §2.1.1: make the output MultiSynth an integer where jitter matters. 6 of 8 speeds are even integers under the chosen plan; these two are not | Accept, or drop 1.25× |
| 12 | **2 mA drive voids the jitter spec** | LOW | **Native-specific** | Table 7 note 2: jitter specified only at default high drive | Keep IDRV = 8 mA; shape edges with R_SER |
| 13 | **Boot-time false LRST assert** | MEDIUM if missed | **Native-specific** | TP0–TP9 have no external pull-up (verified); CPU pull-ups unbiased in reset ⇒ LRST reads LOW for ~20 ms every boot | Qualifier-edge trigger only, gated on post-release LRST HIGH ≥ 50 ms (§3) |
| 14 | **New dependency chain for clock control** | LOW | **Native-specific** | Clock control now needs U15, R43/R44, filter caps, and the CPU's pull-ups | R_LRST 100 k fail-safe pull-up ⇒ missing U15 reads "not armed" |
| 15 | **Native block does not save power vs MOD1** | LOW–MEDIUM | **Native-specific** | Si5351A IDD 22 mA typ (3 outputs) vs `DESIGN-DECISIONS.md §7`'s 12 mA for the entire module. No 1-output IDD published | Budget 20–22 mA. Measure a real module (§8) |
| 16 | **Live speed change hangs the CPU** | UNKNOWN | Inherent | The AGB internal ×4 must follow a 3.565 → 7.340 MHz step (106 %) vs the 3–4 % abrupt-change tracking AN1423 Q14 quotes for the Si5351's own PLL. No AGB documentation exists | Field-proven on the module for the *running* case. Optional firmware mode: assert `/~{RESET}` across the change |
| 17 | **Two stencils / two BOMs** | MEDIUM | **Native-specific** | 254 paste apertures already stripped for DNP (`DESIGN-DECISIONS.md §5`) | Accept, or ship one variant |

**The single risk most likely to kill this project is #2 — IPS screen kit incompatibility.** Not because it is native-specific (it is not), but because it is the only risk with published *contrary* evidence against this board's own confirmed kit list: of MouseBiteLabs' three wiki-confirmed kits, Hispeedido is reported to glitch under overclock, FunnyPlaying laminated IPS has two contradictory reports that appear to hinge on ribbon revision, and FunnyPlaying laminated ITA — the kit his 792 mW headline was measured on — has no overclock report at all. A native fork ships a board whose two headline features have never been demonstrated to work together on any supported screen. Every other risk on this list is either mitigable in copper or firmware, or is a cost. This one makes the entire block pointless for the actual buyer, and it cannot be fixed by any amount of design work.

---

## 8. Open questions

| # | Question | Instrument / what it takes |
|---|---|---|
| 1 | **What does a blank `SI5351A-B-GT` actually emit on CLK0 before any I²C write?** Reg 3/16 reset values say 25.000 MHz; datasheet §11 says "no boot-up frequency" | Oscilloscope on CLK0, one blank part on a breakout with a 25 MHz crystal, VDD applied, no I²C master present. Highest-value single measurement in this document |
| 2 | Can the AGB CPU's internal ×4 follow a live 3.565 → 7.340 MHz step on CK1? | Donor console + scope on `TP80` (CK1) and a test ROM that reports uptime. Nothing in the literature answers this |
| 3 | The AGB CPU's `~RESET` threshold | Scope + slow-ramp supply on `TP15` / `U1.125` on a donor. Sets whether the 18.5 or 22.5 ms figure in §5 is the real budget |
| 4 | The AGB keypad internal pull-up value, and whether it is biased while `~RESET` is asserted | DMM / source-measure at `TP0` with the CPU powered, in and out of reset. Sets the exact length of the boot-time false-LRST window |
| 5 | AGB core current on `VDD2` at 1× and 1.75× | Current probe or series shunt at `TP18`. Retires the U8 300 mA question and calibrates the whole power model |
| 6 | Total input current at `PTC1` at 1.75×, worst-case screen and volume, shell **closed** and board warm | Clamp or shunt at the battery path. Settles whether the PTC trips at 60 °C internal |
| 7 | Real ClockxControl module current: 12 mA (`DESIGN-DECISIONS §7`) or ~22 mA (datasheet typ)? | Current probe on a physical module between `TP84` and `TP85`. Both figures cannot be right |
| 8 | Si5351A IDD on the 10-MSOP with **one** output enabled | Bench measurement. Not published by Skyworks |
| 9 | Is `U1` pin 113 a 2.5 V-domain input? | Not derivable from the netlist. Needs a donor CPU and a VIH/VIL sweep, or acceptance of the field-proven 3.3 V drive |
| 10 | U18's actual tON with C80 wired CT→GND rather than CT→VIN | Scope VDD3 against `/PG_{2V5}`. Confirms or breaks the 12.54 ms figure the whole §5 budget rests on |
| 11 | Does the physical CXC module have an RST pad (as the DMG variant's install list implies)? | Visual inspection + continuity on a physical module. Also settles the repo's own open item 1: continuity on the three lattice sites |
| 12 | Is a factory-NVM `SI5351A-Bxxxxx-GT` orderable at hobby volume? | A distributor quote. Not an instrument — a phone call, and the answer may be "no" |
| 13 | FunnyPlaying laminated ITA behaviour at 1.25×, 1.5×, 1.75× | The kit, a donor console, and a module. The only AGBM-confirmed screen with zero published overclock data |
| 14 | Whether the CXC firmware ignores the 2 s Select-hold when L and R are both down | One test on a physical module. Decides whether the *existing* fork's Select hotkey is usable at all |
| 15 | Can `R1` (1.5 M) and `R41` (2.2 k) be DNP'd without upsetting U1's on-chip oscillator inverter bias? | Donor console, scope on CK1/CK2 with and without them fitted |

---

## 9. Effort estimate

These are my own estimates against the evidence above; no source states them.

**Board work — 20 to 40 hours.** Schematic capture of the block (11 nets), placement in a 7.774 × 14.875 mm single-file column with a B.Cu overflow, deleting three DNP lands, adding the LRST / TP4 / TP5 / TP7 / `~RESET` stubs (all within 5.4 mm of the pocket per the measured distances), the CK1 series resistor, the VDDO rail link, the supply power-gate, restoring C7 to (91.9, −41.1), and regenerating BOM / CPL / stencil through `scripts/build_board.py`. Bounded and low-risk: the pocket's height envelope is already retired by the HC-49 can it replaces, the ground stitching is already there, and nothing has to move.

**Firmware — 40 to 80 hours.** Bare-metal TWI host (~250–350 B), the eight 8-byte register blocks plus init generated host-side by the `Fraction` script in §2 and checked in (~95 B of table), debounce and state machine (~400–600 B), the reset-hold boot sequencer with SYS_INIT / LOL_A polling and timeouts, the fault-blink path, UPDI bring-up, and the fuse script for `SUT = 0`. Total ~1.0–1.5 KB, comfortable in the ATtiny1624's 16 KB. The hours are not in the code volume; they are in the boot sequencer, which has to be right against a part whose own datasheet contradicts itself about what it does at power-on. Add the licence decision (GPL-3.0-or-later if any of etherkit / Si5351mcu is reused).

**Validation — 80 to 200 hours, and it needs hardware.** Fifteen open questions, of which #1 needs a blank Si5351A on a breakout, #2/#3/#4/#9/#15 need a donor console with a salvaged CPU, #5/#6 need a fully built board, #7/#11/#14 need a physical ClockxControl module, and #13 needs a FunnyPlaying ITA kit. Then 50 cold boots to exercise the reset window, and a compatibility matrix across carts (genuine / EverDrive X5 Mini / EZ-Flash Omega DE / repro) × speeds × screens.

**The long pole is validation, and it is not shortenable by working harder.** Board work and firmware are both bounded engineering with known inputs. Validation is gated on acquiring a donor console, at least one screen kit, several cartridges and a physical module — and it produces answers (#1, #2, #13) that can invalidate the design after the board and firmware are already done. Any schedule that assumes validation runs *after* layout is wrong; question #1 in particular should be answered on a breadboard before a single pad is placed, because a 25 MHz power-on default is what makes the reset-hold pin non-optional, and the reset-hold pin is what pushes the MCU from an 8-pin part to a 14-pin part.