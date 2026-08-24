#!/usr/bin/env python3
"""build_native.py -- the NCB variant: clock control ON the board, no module.

    python3 scripts/build_native.py            # build native-clock/board/...-NCB.kicad_pcb
    python3 scripts/build_native.py --check    # rebuild in memory, compare, write nothing

WHAT THIS BOARD IS

A second fork of MouseBiteLabs' AGBM-02, derived from THIS repository's ClockxControl
board (which is itself derived from his base zip, byte-reproducibly). It deletes the
ClockxControl module, its wire landings, and their board-crossing copper, and builds
the module's own architecture into the board in two zones: the CLOCK CORE -- an
Si5351A generator, its 25 MHz reference crystal, both decouplers, and the CLK0 series
resistor -- in the pocket the 4.194304 MHz crystal vacates, and the CONTROL MCU with
its service parts on the shelf where the module body sat. The split is forced, not
chosen: an exhaustive joint enumeration proved no legal (U19, Y1, U20) triple exists
inside the pocket, and only the crystal and CLK0 run care about distance. Speed
selection rides MouseBiteLabs' own L+R+Start decoder (U15) using the three D-pad
lines his U16 leaves unused; the study behind every choice here is
clockxcontrol-integration/PROPOSAL-native-clock-block.md, amended by this file where
the pocket's real obstacle field overruled it.

THE BOARD BOOTS ONLY AS A CLOCK BUILD. X1/C3/C4 are deleted outright, so U19 through
R83 and a BRIDGED JP4 is the CPU's only clock source, and JP5 must be fitted. That
resolves the proposal's section 4 / section 6 tension in favour of section 4: the
stock-crystal fallback lives on the OTHER board of this repository, not this one.

PARTS ARE PLACED AND NETS ARE ASSIGNED. NOTHING NEW IS ROUTED. That split is
deliberate: the ratsnest is the handoff, and the routing is done by a person in KiCad
(native-clock/README.md walks it). The generator's job is the part that must not be
done by hand -- every pad on the right net, every body clear of MouseBiteLabs' copper.

PLACEMENT IS SOLVED, NOT EYEBALLED. The X1 pocket carries twelve of MouseBiteLabs' own
vias (ten GND, two /CPU/TP4) and three routed nets, and a 0.5 mm-pitch pad column
cannot straddle a 0.7 mm via legally. So every part is placed by a grid search against
the real obstacle set with the netclass clearance as a hard constraint -- same-net
contact allowed (a GND via under a GND pad is a feature), foreign-net copper cleared
by >= 0.2 mm. A placement that cannot be solved is a build FAILURE, not a warning.

EVERY PART NUMBER HERE WAS VERIFIED AGAINST ITS DATASHEET AND LIVE DISTRIBUTOR DATA
on 2026-08-24 -- pinouts (Si5351 Rev 1.3 Table 20; ATtiny1624 DS40002234A Table 3-1),
packages (MO-137 MSOP-10 vs the board's own U6 land; Microchip ST TSSOP-14 vs U16's
land), and the crystal against AN551's requirements (CL 8 pF in the internal 6/8/10
set, ESR 40 max vs the 150 limit, 3225 body). The proposal's original crystal
(Kyocera CX3225SB) is DISCONTINUED at Digi-Key and its NDK alternate returns no match
anywhere; the ECS ECX-32 here is the live equivalent of the same qualified profile.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_board                                               # noqa: E402
import kisexp                                                    # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "native-clock", "board",
                   "AGBM-02_AA_1-1_GBE-plus-NCB.kicad_pcb")
MANIFEST = os.path.join(ROOT, "native-clock", "board", "ncb-manifest.json")

CLR = 0.2          # the project netclass clearance, and the solver's hard floor
BODY_GAP = 0.25    # body-to-body gap between NEW parts (routing room for the human)

# The X1 pocket, walls measured in the proposal (TP12 pad west, R1/R41 lands east,
# JP4 pad north, TP14 pad south). The walls themselves are pads, so the obstacle
# check enforces them; this box only keeps the search from wandering off entirely.
SEARCH = (36.8, 47.4, -64.6, -47.9)      # x0, x1, y0(top/north), y1(bottom/south)

# The MCU does not fit the pocket, and that is PROVEN, not assumed: an exhaustive
# joint enumeration of every legal (U19, Y1, U20) site triple at a 0.25 mm body gap
# returned the empty set -- the TSSOP body plus the clock core exceeds the via-free
# area between MouseBiteLabs' fences. So the MCU takes the zone the ClockxControl
# module itself occupied. The precedent is exact: the module received these same
# slow signals (buttons, power, a clock line) across the board in this very zone,
# and every U20 signal tolerates the distance -- I2C at 100 kHz, DC button senses,
# an open-drain reset hold. Only the crystal and the CLK0 run care about length,
# and those stay in the pocket with U19.
EAST = (84.0, 102.5, -52.5, -35.0)
WINDOW = {"U20": EAST, "R82": EAST, "R84": EAST, "DL3": EAST,
          "TP86": EAST, "JP5": EAST, "C84": EAST}

# ---------------------------------------------------------------------------- parts
# Deleted outright: the module, its three wire landings, and the crystal set whose
# job this block takes over. Their LANDS go too -- the pocket is the point.
DELETE = ("MOD1", "TP83", "TP84", "TP85", "X1", "C3", "C4")

# Marked DNP: R1 bridges the driven CK1 to U1's oscillator OUTPUT pin and R41 hangs a
# stub net off CK2; whether U1's on-chip inverter tolerates either with a driven clock
# is UNKNOWN (proposal section 4), so neither is fitted. C7 moves back to MouseBiteLabs'
# own coordinate by POPULATION, not by copper: the displaced C7 goes DNP and the stock-
# position C7A -- which exists precisely to preserve his landmark -- becomes the fitted
# one. No track moves.
MAKE_DNP = ("R1", "R41", "C7")
MAKE_FITTED = ("C7A",)

NEW_NETS = ("NCB_VDD", "NCB_SDA", "NCB_SCL", "NCB_CLK0",
            "NCB_XA", "NCB_XB", "NCB_LED", "NCB_LEDA", "NCB_UPDI")

# ------------------------------------------------------------------ copper surgery
# The pocket is not empty land: the crystal's own copper crosses it, and the module's
# wire runs cross the board. Both die here, and both are identified EXACTLY, never by
# guesswork. CXC-added copper carries build_board's deterministic UUIDs
# (sha1("cxc-eco6:seg{i}"/"via{i}")), so every added segment and via is found by name
# and classified by the net it serves; an added net this table does not know is
# build_board drift and a build FAILURE, not something to shrug past.
#
#   delete: the three button runs to MOD1's wire pads, the CXC_CLK run to TP83
#           (74 segments board-wide -- left in place it would hang a ~40 mm
#           unterminated stub on a driven clock), the VDD3 feeder that existed to
#           power TP84 (its P1-S1 end was the TAP: base VDD3 feeds P1.S1 by pour,
#           verified, so removing the feeder reverts to MouseBiteLabs' topology),
#           and the GND landing for TP85
#   keep:   the JP4 -> CK1 chain (it becomes the NCB's clock entry), C7's VDD35 and
#           GND ties (the displaced C7 stays on the board as DNP), and the U1
#           pin-39 pour fix, which has nothing to do with the module
CXC_COPPER = {"/CPU/TP2": "delete", "/CPU/TP9": "delete", "/CPU/TP8": "delete",
              "CXC_CLK": "delete", "VDD3": "delete",
              "/CPU/CK1": "keep", "VDD35": "keep", "GND": "by-coords"}
CXC_GND_DELETE = {(101.0, -37.95, 100.2, -37.15), (100.2, -37.15, 100.2, -35.3)}
CXC_GND_KEEP = {(92.325, -37.4, 93.3, -38.7),     # C7's ground tie ...
                (93.3, -38.7),                    # ... and its via
                (74.34, -47.12, 76.7, -46.925)}   # the U1 pin-39 pour fix

# MouseBiteLabs' own crystal copper that dies with X1/C3/C4, by exact endpoints
# (all 0.25 mm F.Cu; every entry must be found or the build fails). Net 4 goes
# entirely: its one surviving pad is DNP R41's, a single-pad net, no ratsnest.
# CK1 keeps everything that still serves a pad -- U1.113 to TP80 to the R1
# junction, and the whole JP4 chain -- and loses only the X1 spur, the two west
# runs that end ON the X1 pad, the C3 land stub, and one stub the base board
# ships dangling. The two west runs were the ONLY tie between the two halves of
# the net (they meet at the X1 pad corner, (41.8, -60.3)), so SPLICE replaces
# them with 0.15 mm of track across the junction they shared; the island
# assertion below is what proves the net whole again, not this comment.
BASE_CK1_DELETE = {(41.8, -60.92898, 41.694064, -61.034916),   # X1 pad-1 spur
                   (41.8, -60.3, 41.8, -60.92898),             # X1 pad-1 spur
                   (43.35, -60.3, 41.8, -60.3),                # west run, JP4 side
                   (43.2, -60.3, 41.8, -60.3),                 # west run, R1 side
                   (43.925, -59.725, 43.35, -60.3),            # dangling on the base too
                   (45.9, -59.725, 45.9, -59.6)}               # C3 land stub
BASE_VIA_DELETE = {("/CPU/CK1", (41.7, -59.226)),              # the X1 pad-1 via
                   ("Net-(C4-Pad1)", (41.7, -54.4))}           # the X1 pad-2 via
SPLICE = (43.2, -60.3, 43.35, -60.3)                           # net /CPU/CK1, F.Cu, 0.25

# (ref, kind, value, target x, target y, rot, {pad: net}, description)
# Net None = deliberately unconnected. Targets are wishes; the solver has the vote.
PARTS = [
    ("U19", "msop10", "SI5351A-B-GT", 41.00, -58.15, 90, {
        "1": "NCB_VDD", "2": "NCB_XA", "3": "NCB_XB", "4": "NCB_SCL",
        "5": "NCB_SDA", "6": None, "7": "NCB_VDD", "8": "GND",
        "9": None, "10": "NCB_CLK0"},
     "I2C clock generator; drives CK1 through R83 and JP4. Pinout per Si5351 Rev 1.3 "
     "Table 20. CLK1/CLK2 unbonded in firmware and unconnected here."),
    ("Y1", "xtal3225", "25.000MHz", 40.40, -53.50, 0, {
        "1": "NCB_XA", "2": "GND", "3": "NCB_XB", "4": "GND"},
     "ECS-250-8-33-JGN-TR, CL 8 pF, ESR <= 40 ohm -- inside AN551's crystal spec. "
     "Alternate: Kyocera CX3225GB25000D0HPQCC, same CL. Pads 1/3 are the crystal "
     "and interchangeable; 2/4 are the lid ground."),
    ("U20", "tssop14", "ATTINY1624-XU", 89.30, -45.20, 0, {
        "1": "NCB_VDD", "2": "/CPU/LRST", "3": "/CPU/TP4", "4": "/CPU/TP5",
        "5": "/CPU/TP7", "6": "NCB_LED", "7": "/~{RESET}", "8": "NCB_SDA",
        "9": "NCB_SCL", "10": "NCB_UPDI", "11": None, "12": None,
        "13": None, "14": "GND"},
     "Speed-control MCU. Pin map per ATtiny1624 DS40002234A Table 3-1: PB1/SDA=8, "
     "PB0/SCL=9, PA0/UPDI=10. PB2 (pin 7) is the open-drain reset hold onto "
     "MouseBiteLabs' own /~{RESET} net; PA4 (pin 2) listens to his U15 decoder."),
    ("JP5", "r0603", "0R", 38.30, -62.40, 90, {"1": "VDD3", "2": "NCB_VDD"},
     "Supply link into the block. On THIS board it must be FITTED and JP4 must be "
     "bridged before the console can boot: the crystal is deleted, so the CPU's "
     "only clock is U19's. It exists as the power-cut point for debug."),
    ("C84", "c0603", "1u", 38.30, -60.90, 90, {"1": "NCB_VDD", "2": "GND"},
     "Block bulk decoupling at the supply link."),
    ("C81", "c0603", "0.1u", 38.60, -59.40, 90, {"1": "NCB_VDD", "2": "GND"},
     "U19 VDD decoupling -- keep the routed loop to pin 1 short."),
    ("C82", "c0603", "0.1u", 44.10, -59.40, 90, {"1": "NCB_VDD", "2": "GND"},
     "U19 VDDO decoupling -- keep the routed loop to pin 7 short."),
    ("R83", "r0603", "33", 44.20, -62.80, 90, {"1": "NCB_CLK0", "2": "CXC_CLK"},
     "CK1 series termination, CLK0 to JP4. The jumper stays the isolation point: "
     "bridge JP4 for a native build, leave it open for a stock build."),
    ("R80", "r0603", "2.2k", 38.60, -55.60, 90, {"1": "NCB_SDA", "2": "NCB_VDD"},
     "I2C SDA pull-up. The Si5351 datasheet requires >= 1 k on both bus lines."),
    ("R81", "r0603", "2.2k", 44.10, -55.60, 90, {"1": "NCB_SCL", "2": "NCB_VDD"},
     "I2C SCL pull-up."),
    ("R82", "r0603", "100k", 38.60, -53.60, 90, {"1": "/CPU/LRST", "2": "NCB_VDD"},
     "Fail-safe pull-up on the LRST sense: with U15 absent or unpowered the MCU "
     "reads 'not armed' instead of floating."),
    ("R84", "r0603", "1k", 40.30, -50.20, 90, {"1": "NCB_LED", "2": "NCB_LEDA"},
     "LED series resistor: ~1.2 mA at the red part's 2.0 V forward drop from 3.3 V."),
    ("DL3", "led0603", "RED", 42.60, -50.20, 0, {"1": "GND", "2": "NCB_LEDA"},
     "Status/fault LED, 150060RS75000 -- red because its 2.0-2.4 V forward voltage "
     "leaves real drive margin at 3.3 V where the board's green part (3.2 V) would "
     "not. Pad 1 is the cathode, matching DL1/DL2's convention."),
    ("TP86", "tp", "UPDI", 39.20, -49.30, 0, {"1": "NCB_UPDI"},
     "UPDI programming pad for U20. Power the board normally and clip UPDI + any "
     "GND test point."),
]


def _blocks(txt, opener):
    """Top-level (segment ...) / (via ...) blocks: (start_incl_newline, end, body)."""
    i = txt.find(opener)
    while i >= 0:
        b = txt.find("\n\t)\n", i) + 4
        yield i, b, txt[i:b]
        i = txt.find(opener, b - 1)


def _seg_key(body):
    s = re.search(r"\(start ([-\d.]+) ([-\d.]+)\)", body)
    e = re.search(r"\(end ([-\d.]+) ([-\d.]+)\)", body)
    return (float(s.group(1)), float(s.group(2)), float(e.group(1)), float(e.group(2)))


def surgery(txt, NET):
    """Delete the copper that dies with the module and the crystal; splice CK1."""
    ntab = {v: k for k, v in NET.items()}
    cuts = []

    # ---- the CXC-added copper, found by build_board's own deterministic UUIDs ------
    kept = cut = 0
    for i in range(1000):
        for seed in (f"seg{i}", f"via{i}"):
            u = build_board.uid(seed)
            j = txt.find(u)
            if j < 0:
                continue
            a = txt.rfind("\n\t(", 0, j)
            b = txt.find("\n\t)\n", j) + 4
            body = txt[a:b]
            nm = ntab[int(re.search(r"\(net (\d+)\)", body).group(1))]
            rule = CXC_COPPER.get(nm)
            if rule == "by-coords":
                m = re.search(r"\(at ([-\d.]+) ([-\d.]+)\)", body)
                key = ((float(m.group(1)), float(m.group(2))) if m
                       else _seg_key(body))
                rule = ("delete" if key in CXC_GND_DELETE
                        else "keep" if key in CXC_GND_KEEP else None)
            if rule == "delete":
                cuts.append((a, b)); cut += 1
            elif rule == "keep":
                kept += 1
            else:
                raise AssertionError(
                    f"build_native: CXC-added copper on {nm!r} that the surgery "
                    "table does not classify -- build_board changed; re-derive.")
    if cut < 240 or kept < 20:
        raise AssertionError(
            f"build_native: found {cut} doomed / {kept} kept CXC additions; "
            "expected ~253 / ~20. build_board's routing moved; re-derive.")

    # ---- MouseBiteLabs' crystal copper, by exact endpoint -------------------------
    n_ck1, n_c4 = NET["/CPU/CK1"], NET["Net-(C4-Pad1)"]
    found = set()
    for a, b, body in _blocks(txt, "\n\t(segment"):
        net = int(re.search(r"\(net (\d+)\)", body).group(1))
        if net == n_c4:
            cuts.append((a, b))
        elif net == n_ck1:
            k = _seg_key(body)
            if k in BASE_CK1_DELETE:
                cuts.append((a, b)); found.add(k)
    if found != BASE_CK1_DELETE:
        raise AssertionError(f"build_native: CK1 stubs not found: "
                             f"{BASE_CK1_DELETE - found}")
    want_vias = {(NET[nm], at) for nm, at in BASE_VIA_DELETE}
    got = set()
    for a, b, body in _blocks(txt, "\n\t(via"):
        net = int(re.search(r"\(net (\d+)\)", body).group(1))
        m = re.search(r"\(at ([-\d.]+) ([-\d.]+)\)", body)
        key = (net, (float(m.group(1)), float(m.group(2))))
        if key in want_vias:
            cuts.append((a, b)); got.add(key)
    if got != want_vias:
        raise AssertionError(f"build_native: X1 pad vias not found: {want_vias - got}")

    # every cut spans [a, b): keep the final newline -- it opens the next block
    for a, b in sorted(cuts, reverse=True):
        txt = txt[:a] + txt[b - 1:]

    # ---- the splice ---------------------------------------------------------------
    x0, y0, x1, y1 = SPLICE
    k = txt.rstrip().rfind("\n)")
    txt = (txt[:k + 1]
           + f'\t(segment\n\t\t(start {x0:g} {y0:g})\n\t\t(end {x1:g} {y1:g})\n'
             f'\t\t(width 0.25)\n\t\t(layer "F.Cu")\n\t\t(net {n_ck1})\n'
             f'\t\t(uuid "{uid("splice:ck1-west")}")\n\t)\n'
           + txt[k + 1:])
    return txt


def assert_surgery(pre, txt, NET):
    """Prove the surgery broke nothing it did not mean to break.

    For every touched net: each island of the PRE-surgery CXC board (a set of pads
    its copper joins), minus the pads of footprints this build deletes, must survive
    INSIDE one island of the post-surgery board. That is exactly the intent: copper
    serving only deleted footprints may vanish, and nothing else may come apart.
    Pour-fed nets (GND, VDD3) show many single-pad 'islands' because net_islands
    cannot see zones; the invariant holds regardless, because those singletons must
    simply still exist. CK1 additionally must come back as EXACTLY one island of
    the four pads that still matter -- the splice's whole job."""
    dead = set(DELETE)
    for nm in ("/CPU/CK1", "Net-(C4-Pad1)", "/CPU/TP8", "/CPU/TP2", "/CPU/TP9",
               "VDD3", "GND", "VDD35"):
        now = [set(i) for i in kisexp.net_islands(txt, NET[nm])]
        for isl in kisexp.net_islands(pre, NET[nm]):
            live = {p for p in isl if p.split(".")[0] not in dead}
            if live and not any(live <= s for s in now):
                raise AssertionError(
                    f"build_native: surgery BROKE {nm}: island {sorted(live)} "
                    f"is no longer whole. Islands now: {[sorted(s) for s in now]}")
    ck1 = kisexp.net_islands(txt, NET["/CPU/CK1"])
    if [sorted(i) for i in ck1] != [["JP4.1", "R1.1", "TP80.1", "U1.113"]]:
        raise AssertionError(f"build_native: CK1 after surgery is {ck1}, not the "
                             "single four-pad island the splice promises")
    if kisexp.segments(txt, NET["CXC_CLK"]) or \
            [v for v in kisexp.vias(txt) if v[2] == NET["CXC_CLK"]]:
        raise AssertionError("build_native: CXC_CLK still has copper")


def uid(seed):
    """Deterministic UUIDs, namespaced apart from build_board's."""
    h = hashlib.sha1(("ncb-rev-a:" + seed).encode()).hexdigest()
    return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


# ------------------------------------------------------------------- pad geometries
# Local pad tables: (pad, lx, ly, w, h). Numbers are measured off this board's own
# proven lands (U16's TSSOP-14, U6's MSOP-10, R36/C15/DL2's 0603s) or, for the
# crystal, Kyocera's recommended land for the 3225-4pad body (1.05 x 1.3 pads on
# 0.8 / 1.0 gaps -- drawing K1101-13750-431 p.6), which lands the ECS part too.
GEOM = {
    "msop10": [(str(p + 1), -2.1125, -1.0 + 0.5 * p, 1.625, 0.35) for p in range(5)]
            + [(str(10 - p), 2.1125, -1.0 + 0.5 * p, 1.625, 0.35) for p in range(5)],
    "tssop14": [(str(p + 1), -2.8625, -1.95 + 0.65 * p, 1.475, 0.4) for p in range(7)]
             + [(str(14 - p), 2.8625, -1.95 + 0.65 * p, 1.475, 0.4) for p in range(7)],
    "xtal3225": [("1", -0.925, 1.15, 1.05, 1.3), ("2", 0.925, 1.15, 1.05, 1.3),
                 ("3", 0.925, -1.15, 1.05, 1.3), ("4", -0.925, -1.15, 1.05, 1.3)],
    "r0603": [("1", -0.825, 0, 0.8, 0.95), ("2", 0.825, 0, 0.8, 0.95)],
    "c0603": [("1", -0.775, 0, 0.9, 0.95), ("2", 0.775, 0, 0.9, 0.95)],
    "led0603": [("1", -0.875, 0, 1.05, 0.95), ("2", 0.875, 0, 1.05, 0.95)],
    "tp": [("1", 0, 0, 1.2, 1.2)],
}
# Body envelopes (w, h) at rot 0, for new-part-to-new-part spacing. Each must
# cover BOTH the physical body and the full pad span -- an envelope that
# understates its pads lets two parts' copper collide while their "bodies" clear.
# That is not hypothetical: the crystal's first envelope had its axes transposed
# (its pads span 2.9 x 3.6, not 3.6 x 2.9), the solver seated Y1 0.075 mm INTO
# U19's pad row, and check [22]'s independent re-measure caught it. The guard
# below derives the minimum from GEOM so a transposition can never ship again.
BODY = {"msop10": (5.85, 3.2), "tssop14": (7.2, 5.0), "xtal3225": (3.2, 3.6),
        "r0603": (2.5, 1.0), "c0603": (2.5, 1.0), "led0603": (2.8, 1.0),
        "tp": (1.4, 1.4)}
for _k, (_bw, _bh) in BODY.items():
    _sx = max(abs(_lx) + _w / 2 for _p, _lx, _ly, _w, _h in GEOM[_k]) * 2
    _sy = max(abs(_ly) + _h / 2 for _p, _lx, _ly, _w, _h in GEOM[_k]) * 2
    if _bw < _sx - 1e-9 or _bh < _sy - 1e-9:
        raise AssertionError(
            f"BODY[{_k!r}] = ({_bw}, {_bh}) understates its own pad span "
            f"({_sx:.2f}, {_sy:.2f}) -- two parts could collide pad-to-pad")
# Stock 3D bodies for the raytraced views and KiCad's own 3D viewer. The KICAD9
# var + .step form is the one DL2 already proves on this board: it resolves on a
# modern install with no .wrl-to-.step rewriting. TP pads have no body.
MODEL = {"msop10": "Package_SO.3dshapes/MSOP-10_3x3mm_P0.5mm",
         "tssop14": "Package_SO.3dshapes/TSSOP-14_4.4x5mm_P0.65mm",
         "xtal3225": "Crystal.3dshapes/Crystal_SMD_3225-4Pin_3.2x2.5mm",
         "r0603": "Resistor_SMD.3dshapes/R_0603_1608Metric",
         "c0603": "Capacitor_SMD.3dshapes/C_0603_1608Metric",
         "led0603": "LED_SMD.3dshapes/LED_0603_1608Metric"}
LIBNAME = {"msop10": "Bucketmouse:MSOP-10_3x3mm_P0.5mm",
           "tssop14": "Bucketmouse:TSSOP-14_4.4x5mm_P0.65mm",
           "xtal3225": "NCB:Crystal_3225-4Pin_3.2x2.5mm",
           "r0603": "Bucketmouse:R_0603_1608Metric_Boxed",
           "c0603": "Bucketmouse:C_0603_1608Metric_Boxed_2",
           "led0603": "Bucketmouse:LED_0603_1608Metric_Pad1.05x0.95mm_HandSolder",
           "tp": "Bucketmouse:TestPoint_Pad_D1.0mm"}


def rot_xy(lx, ly, rot):
    a = math.radians(rot)
    return (lx * math.cos(a) + ly * math.sin(a),
            -lx * math.sin(a) + ly * math.cos(a))


def pad_rects(kind, x, y, rot, netmap):
    """Global axis-aligned pad rectangles: (pad, net, x0, x1, y0, y1)."""
    out = []
    for pad, lx, ly, w, h in GEOM[kind]:
        gx, gy = rot_xy(lx, ly, rot)
        if rot % 180 == 90:
            w, h = h, w
        out.append((pad, netmap.get(pad), x + gx - w / 2, x + gx + w / 2,
                    y + gy - h / 2, y + gy + h / 2))
    return out


# --------------------------------------------------------------------- the solver
def _rect_gap(ax0, ax1, ay0, ay1, bx0, bx1, by0, by1):
    dx = max(bx0 - ax1, ax0 - bx1, 0.0)
    dy = max(by0 - ay1, ay0 - by1, 0.0)
    return math.hypot(dx, dy)


def _rect_circle_gap(x0, x1, y0, y1, cx, cy, r):
    dx = max(x0 - cx, cx - x1, 0.0)
    dy = max(y0 - cy, cy - y1, 0.0)
    return max(math.hypot(dx, dy) - r, 0.0 if (dx or dy) else -1.0)


def _rect_seg_gap(x0, x1, y0, y1, sx0, sy0, sx1, sy1, hw):
    # sample the segment; fine at these lengths, and honest about arcs' absence
    n = max(2, int(math.hypot(sx1 - sx0, sy1 - sy0) / 0.15))
    best = 1e9
    for i in range(n + 1):
        t = i / n
        px, py = sx0 + (sx1 - sx0) * t, sy0 + (sy1 - sy0) * t
        g = _rect_circle_gap(x0, x1, y0, y1, px, py, hw)
        best = min(best, g)
        if best < 0:
            return best
    return best


def obstacles(board, win=SEARCH):
    """Existing F.Cu copper near one search window, with nets: pads, vias, segments."""
    import geom
    segs, vias, pads = geom.collect(board)
    x0, x1, y0, y1 = win[0] - 4, win[1] + 4, win[2] - 4, win[3] + 4
    P = [(ref, net, px - hw, px + hw, py - hh, py + hh)
         for ref, px, py, hw, hh, _cr, lay, net, _a in pads
         if "F.Cu" in lay and x0 < px < x1 and y0 < py < y1]
    V = [(vx, vy, 0.35, net) for vx, vy, net in vias
         if x0 < vx < x1 and y0 < vy < y1]        # 0.7 dia, every one measured
    S = [(a, b, c, d, w / 2, net) for a, b, c, d, w, lay, net in segs
         if lay == "F.Cu" and (x0 < a < x1 and y0 < b < y1
                               or x0 < c < x1 and y0 < d < y1)]
    return P, V, S


def worst_gap(kind, x, y, rot, netmap, obst):
    """Smallest clearance from any new pad to any FOREIGN existing copper."""
    P, V, S = obst
    worst = 1e9
    for pad, net, px0, px1, py0, py1 in pad_rects(kind, x, y, rot, netmap):
        for ref, onet, ox0, ox1, oy0, oy1 in P:
            if net is not None and onet == net:
                continue
            worst = min(worst, _rect_gap(px0, px1, py0, py1, ox0, ox1, oy0, oy1))
        for vx, vy, r, onet in V:
            if net is not None and onet == net:
                continue
            worst = min(worst, _rect_circle_gap(px0, px1, py0, py1, vx, vy, r))
        for a, b, c, d, hw, onet in S:
            if net is not None and onet == net:
                continue
            worst = min(worst, _rect_seg_gap(px0, px1, py0, py1, a, b, c, d, hw))
        if worst < CLR:
            return worst
    return worst


def body_box(kind, x, y, rot):
    w, h = BODY[kind]
    if rot % 180 == 90:
        w, h = h, w
    return (x - w / 2, x + w / 2, y - h / 2, y + h / 2)


MAJORS = ("U19", "Y1", "U20")


def _pin(placed, ref, pad):
    """Global position of a placed part's pad centre."""
    kind = next(p[1] for p in PARTS if p[0] == ref)
    x, y, rot, _g = placed[ref]
    lx, ly = next((l, m) for q, l, m, _w, _h in GEOM[kind] if q == pad)
    gx, gy = rot_xy(lx, ly, rot)
    return (x + gx, y + gy)


def _out(placed, ref, pad, reach=1.9):
    """A target `reach` mm outward from the part's centre, through the pad."""
    kind = next(p[1] for p in PARTS if p[0] == ref)
    x, y, _rot, _g = placed[ref]
    px, py = _pin(placed, ref, pad)
    d = math.hypot(px - x, py - y) or 1.0
    return (round(px + (px - x) / d * reach, 2), round(py + (py - y) / d * reach, 2))


# Placement order is a design statement, not bookkeeping: the CLK0 series resistor
# owns the contested corridor between U19 and JP4, so it places before the
# decouplers that would otherwise squat there; everything else radiates outward
# from the part it serves.
PLACE_ORDER = ("U19", "Y1", "U20", "R83", "C81", "C82", "R80", "R81",
               "R82", "R84", "DL3", "TP86", "JP5", "C84")


def retarget(ref, placed):
    """Target for one passive, derived from where earlier parts actually landed.

    The PARTS tuples carry fallback targets, but a decoupler's true home is 'at the
    pin it decouples', and that is only known once the solver has seated the parts
    it serves. Targets are wishes -- the solver still has the vote on legality."""
    jp4 = (44.35, -64.2)                       # JP4 pad 1, the clock entry
    mid = lambda a, b: (round((a[0] + b[0]) / 2, 2), round((a[1] + b[1]) / 2, 2))  # noqa: E731
    if ref == "R83":
        return mid(_pin(placed, "U19", "10"), jp4)   # series termination, CLK0 run
    if ref == "C81":
        return _out(placed, "U19", "1")        # VDD decoupling at pin 1
    if ref == "C82":
        return _out(placed, "U19", "7")        # VDDO decoupling at pin 7
    if ref == "R80":
        return _out(placed, "U19", "5", 2.3)   # I2C pull-ups at the pocket end of
    if ref == "R81":
        return _out(placed, "U19", "4", 2.3)   # the bus; anywhere on it is valid
    # The strip between U20's west flank and the shelf edge holds exactly two
    # vertical 0603s; they are assigned, not discovered, because a greedy solver
    # given three wishes for two slots strands the third. R82 takes the south
    # slot by its sense pin (2), R84 the north slot by its drive pin (6), and
    # DL3 completes the LED chain in the clear lane between MouseBiteLabs' GND
    # and VDD5 stitching-via rows north of the MCU.
    x20, y20 = placed["U20"][:2] if "U20" in placed else (0, 0)
    if ref == "R82":
        return (round(x20 - 4.4, 2), round(y20 - 2.1, 2))
    if ref == "R84":
        return (round(x20 - 4.35, 2), round(y20 + 1.6, 2))
    if ref == "DL3":
        return (round(x20 - 3.7, 2), round(y20 + 4.9, 2))
    if ref == "TP86":
        return _out(placed, "U20", "10", 3.0)
    # Supply link and bulk cap: south-east of the MCU, on the way to the proven
    # VDD3 tap at P1 pad S1 -- U20's pin 1 points off the shelf's west edge, so
    # an _out target there would leave the window.
    if ref == "JP5":
        return (round(placed["U20"][0] + 2.5, 2), round(placed["U20"][1] + 3.6, 2))
    if ref == "C84":
        return (round(placed["U20"][0] + 4.6, 2), round(placed["U20"][1] + 3.6, 2))
    return None


def solve(board):
    """Greedy sequential placement. Raises if any part has no legal site."""
    fields = {id(SEARCH): obstacles(board), id(EAST): obstacles(board, EAST)}
    placed = {}
    bodies = []
    byref = {q[0]: q for q in PARTS}
    if sorted(byref) != sorted(PLACE_ORDER):
        raise AssertionError("build_native: PLACE_ORDER and PARTS disagree")
    for ref in PLACE_ORDER:
        _r, kind, _val, tx, ty, rot, netmap, _d = byref[ref]
        win = WINDOW.get(ref, SEARCH)
        obst = fields[id(win)]
        if ref not in MAJORS:
            tx, ty = retarget(ref, placed) or (tx, ty)
            # a derived target can point off the shelf; the wish is clamped back
            # inside so the spiral searches board, not void
            tx = min(max(tx, win[0] + 1.5), win[1] - 1.5)
            ty = min(max(ty, win[2] + 1.5), win[3] - 1.5)
        best = None
        for rr in (rot, (rot + 180) % 360):
            # spiral outwards from the target on a 0.05 mm grid
            for radius in [0.0] + [0.05 * k for k in range(1, 61)]:
                steps = max(1, int(2 * math.pi * radius / 0.05)) if radius else 1
                for s in range(steps):
                    a = 2 * math.pi * s / steps
                    x = round(tx + radius * math.cos(a), 3)
                    y = round(ty + radius * math.sin(a), 3)
                    bx = body_box(kind, x, y, rr)
                    if not (win[0] < bx[0] and bx[1] < win[1]
                            and win[2] < bx[2] and bx[3] < win[3]):
                        continue
                    if any(_rect_gap(*bx, *ob) < BODY_GAP for ob in bodies):
                        continue
                    g = worst_gap(kind, x, y, rr, netmap, obst)
                    if g >= CLR:
                        best = (x, y, rr, g)
                        break
                if best:
                    break
            if best:
                break
        if not best:
            raise SystemExit(
                f"build_native: NO LEGAL SITE for {ref} ({kind}) within 3 mm of "
                f"({tx}, {ty}) at either rotation -- the pocket geometry moved, or a "
                "part grew. Re-run the proposal's placement study before forcing it.")
        x, y, rr, g = best
        placed[ref] = (x, y, rr, round(g, 3))
        bodies.append(body_box(kind, x, y, rr))
    return placed


# ---------------------------------------------------------------- footprint text
def _pad(kind, pad, lx, ly, w, h, rot, net_no, net_name, ref):
    ang = f" {rot}" if rot else ""
    shape = "circle" if kind == "tp" else "roundrect"
    size = f"(size {w} {h})" if kind != "tp" else f"(size {w} {w})"
    rr = "" if kind == "tp" else "\n\t\t\t(roundrect_rratio 0.25)"
    net = f'\n\t\t\t(net {net_no} "{net_name}")' if net_name else ""
    layers = '"F.Cu" "F.Mask"' if kind == "tp" else '"F.Cu" "F.Mask" "F.Paste"'
    return f'''\t\t(pad "{pad}" smd {shape}
\t\t\t(at {lx} {ly}{ang})
\t\t\t{size}{rr}
\t\t\t(layers {layers}){net}
\t\t\t(pintype "passive")
\t\t\t(uuid "{uid(f'pad:{ref}:{pad}')}")
\t\t)
'''


def _silk(kind, ref):
    """A minimal courtyard-ish silk box so the part reads on the board."""
    w, h = BODY[kind]
    hw, hh = w / 2 - 0.2, h / 2 - 0.1
    if kind == "tp":
        return ""
    lines = []
    for (a, b, c, d) in ((-hw, -hh, hw, -hh), (-hw, hh, hw, hh)):
        lines.append(f'''\t\t(fp_line
\t\t\t(start {round(a,3)} {round(b,3)})
\t\t\t(end {round(c,3)} {round(d,3)})
\t\t\t(stroke
\t\t\t\t(width 0.12)
\t\t\t\t(type solid)
\t\t\t)
\t\t\t(layer "F.SilkS")
\t\t\t(uuid "{uid(f'silk:{ref}:{a}:{b}')}")
\t\t)
''')
    if kind in ("msop10", "tssop14", "xtal3225", "led0603"):
        # pin-1 tick at the local top-left, which survives any of our rotations
        lines.append(f'''\t\t(fp_circle
\t\t\t(center {round(-hw - 0.45,3)} {round(-hh,3)})
\t\t\t(end {round(-hw - 0.25,3)} {round(-hh,3)})
\t\t\t(stroke
\t\t\t\t(width 0.12)
\t\t\t\t(type solid)
\t\t\t)
\t\t\t(fill no)
\t\t\t(layer "F.SilkS")
\t\t\t(uuid "{uid(f'pin1:{ref}')}")
\t\t)
''')
    return "".join(lines)


def _model(kind, ref):
    if kind not in MODEL:
        return ""
    return f'''\t\t(model "${{KICAD9_3DMODEL_DIR}}/{MODEL[kind]}.step"
\t\t\t(offset
\t\t\t\t(xyz 0 0 0)
\t\t\t)
\t\t\t(scale
\t\t\t\t(xyz 1 1 1)
\t\t\t)
\t\t\t(rotate
\t\t\t\t(xyz 0 0 0)
\t\t\t)
\t\t)
'''


def footprint(ref, kind, val, x, y, rot, netmap, descr, netno):
    pads = "".join(
        _pad(kind, pad, lx, ly, w, h, rot,
             netno.get(netmap.get(pad)), netmap.get(pad), ref)
        for pad, lx, ly, w, h in GEOM[kind])
    return f'''\t(footprint "{LIBNAME[kind]}"
\t\t(layer "F.Cu")
\t\t(uuid "{uid(f'fp:{ref}')}")
\t\t(at {x} {y}{f" {rot}" if rot else ""})
\t\t(descr "{descr}")
\t\t(tags "ncb native clock block")
\t\t(attr smd{"" if kind != "tp" else " exclude_from_bom exclude_from_pos_files"})
\t\t(property "Reference" "{ref}"
\t\t\t(at 0 -1.9 {rot if rot else 0})
\t\t\t(layer "F.SilkS")
\t\t\t(uuid "{uid(f'ref:{ref}')}")
\t\t\t(effects (font (size 0.9 1) (thickness 0.16)))
\t\t)
\t\t(property "Value" "{val}"
\t\t\t(at 0 1.9 {rot if rot else 0})
\t\t\t(layer "F.Fab")
\t\t\t(uuid "{uid(f'val:{ref}')}")
\t\t\t(effects (font (size 0.9 1) (thickness 0.16)))
\t\t)
{_silk(kind, ref)}{pads}\t\t(embedded_fonts no)
{_model(kind, ref)}\t)
'''


# --------------------------------------------------------------------------- build
def build():
    txt, _stats = build_board.build()

    fps = {f.ref: f for f in kisexp.footprints(txt)}
    for ref in DELETE + MAKE_DNP + MAKE_FITTED:
        if ref not in fps:
            raise AssertionError(f"build_native: the CXC board has no {ref!r}")

    # nets, resolved by name exactly as build_board does
    NET = {name: int(num) for num, name in
           re.findall(r'\n\t\(net (\d+) "([^"]*)"\)', txt)}
    for want in ("GND", "VDD3", "CXC_CLK", "/CPU/LRST", "/CPU/TP4", "/CPU/TP5",
                 "/CPU/TP7", "/~{RESET}", "/CPU/CK1", "Net-(C4-Pad1)"):
        if want not in NET:
            raise AssertionError(f"build_native: no net named {want!r} on the CXC board")
    for name in NEW_NETS:
        if name in NET:
            raise AssertionError(f"build_native: {name!r} already exists")

    # ---- 1. copper surgery, then the footprints whose copper that was --------------
    # Order matters twice over: surgery invalidates every span kisexp handed out (so
    # footprints are re-parsed before deletion), and the solver must see the board
    # AFTER both cuts -- the whole reason the pocket is placeable at all is that the
    # dead crystal copper is gone by the time obstacles() reads the field.
    pre = txt
    txt = surgery(txt, NET)
    for f in sorted((f for f in kisexp.footprints(txt) if f.ref in set(DELETE)),
                    key=lambda f: -f.span[0]):
        a, b = f.span
        # The span runs from the footprint's leading tab through its OWN trailing
        # newline, so [a, b) is the exact block; reaching back one more character
        # (an earlier draft did) eats the PREVIOUS footprint's terminator and welds
        # the two blocks into one parse window -- caught by the pad-attribution
        # audit, kept honest here by assert_surgery below.
        txt = txt[:a] + txt[b:]
    assert_surgery(pre, txt, NET)

    placed = solve(txt)

    # ---- 2. population flips, as attr edits only -----------------------------------
    def set_attr(ref, new_attr, new_val=None):
        nonlocal txt
        f = next(f for f in kisexp.footprints(txt) if f.ref == ref)
        body = f.body
        nb = re.sub(r"\n\t\t\(attr [^)]*\)", f"\n\t\t(attr {new_attr})", body, count=1)
        if new_val is not None:
            nb = re.sub(r'(\(property "Value"\s+")[^"]*',
                        lambda m: m.group(1) + new_val, nb, count=1)
        if nb == body:
            raise AssertionError(f"build_native: could not restamp {ref}")
        txt = txt.replace(body, nb, 1)

    set_attr("R1", "smd dnp")
    set_attr("R41", "smd dnp")
    set_attr("C7", "smd dnp", "0.1u DNP-alt")
    set_attr("C7A", "smd", "0.1u")

    # ---- 3. the new nets -----------------------------------------------------------
    mnet = max(int(n) for n in re.findall(r'\n\t\(net (\d+) "', txt))
    lastnet = list(re.finditer(r'\n\t\(net \d+ "[^"]*"\)', txt))[-1]
    decls = "".join(f'\n\t(net {mnet + 1 + i} "{n}")' for i, n in enumerate(NEW_NETS))
    txt = txt[:lastnet.end()] + decls + txt[lastnet.end():]
    for i, n in enumerate(NEW_NETS):
        NET[n] = mnet + 1 + i

    # ---- 4. the block --------------------------------------------------------------
    blocks = []
    for ref, kind, val, _tx, _ty, _rot, netmap, descr in PARTS:
        x, y, rot, _g = placed[ref]
        blocks.append(footprint(ref, kind, val, x, y, rot, netmap, descr, NET))
    last_fp = max(f.span[1] for f in kisexp.footprints(txt))
    txt = txt[:last_fp] + "\n" + "".join(blocks).rstrip("\n") + txt[last_fp:]

    return txt, placed


def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    txt, placed = build()
    d = digest(txt)
    if a.check:
        if not os.path.exists(OUT):
            print(f"build_native: {os.path.relpath(OUT, ROOT)} has never been built")
            return 1
        have = open(OUT, encoding="utf-8", newline="").read()
        if digest(have) != d:
            print(f"build_native: the committed NCB board is NOT what this generator "
                  f"produces (committed {digest(have)}, generated {d})")
            return 1
        print(f"ok: the committed NCB board is what build_native.py produces ({d})")
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8", newline="").write(txt)
    json.dump({"output": d,
               "source_cxc": digest(build_board.build()[0]),
               "placements": {r: {"x": p[0], "y": p[1], "rot": p[2],
                                  "min_clearance_mm": p[3]}
                              for r, p in placed.items()}},
              open(MANIFEST, "w", encoding="utf-8"), indent=1, sort_keys=True)
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({len(txt):,} chars, {d})")
    for r, (x, y, rot, g) in placed.items():
        print(f"  {r:5s} at ({x:7.3f}, {y:8.3f}) rot {rot:3d}  min clearance {g} mm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
