#!/usr/bin/env python3
"""
automata — elementary cellular automata in your terminal.

Wolfram's one-dimensional automata: each cell's next state is decided by
itself and its two neighbors, looked up in an 8-bit rule (0–255). From a
single lit cell, Rule 30 boils into chaos, Rule 90 draws a Sierpinski
triangle, Rule 110 does open-ended computation. Tiny laws, enormous behavior.

Deterministic: the same rule, width, and start always draw the same picture.
It renders with half-block characters in color (two generations per row) and
degrades to plain ASCII where there's no color. Zero dependencies. Python 3.8+.

    $ ./automata.py                     # Rule 30 from a single cell
    $ ./automata.py --rule 90           # Sierpinski triangle
    $ ./automata.py --rule 110 --start random --seed 7
    $ ./automata.py --rule 30 --color ascii > rule30.txt

Made for its own sake. MIT licensed.
"""
from __future__ import annotations

import argparse
import shutil
import sys

# --------------------------------------------------------------------------
# The automaton — pure functions over rows of 0/1
# --------------------------------------------------------------------------
# A cell's next value is bit number (left<<2 | center<<1 | right) of the rule.
# Cells beyond the edges are treated as 0, which gives the classic triangles.


def step(row, rule: int):
    """Advance one generation under an 8-bit rule (zero boundary)."""
    w = len(row)
    out = [0] * w
    for i in range(w):
        left = row[i - 1] if i > 0 else 0
        center = row[i]
        right = row[i + 1] if i + 1 < w else 0
        idx = (left << 2) | (center << 1) | right
        out[i] = (rule >> idx) & 1
    return out


def evolve(start, rule: int, rows: int):
    """Return `rows` generations, starting from `start` (a list of 0/1)."""
    grid = [list(start)]
    for _ in range(max(0, rows - 1)):
        grid.append(step(grid[-1], rule))
    return grid


# --------------------------------------------------------------------------
# Starting rows
# --------------------------------------------------------------------------
def start_single(width: int):
    """One lit cell in the middle — the seed of every classic picture."""
    row = [0] * width
    row[width // 2] = 1
    return row


def start_random(width: int, seed: int):
    """A reproducible random row (a small LCG, so no global RNG state)."""
    s = seed & 0xFFFFFFFF
    row = []
    for _ in range(width):
        s = (1103515245 * s + 12345) & 0x7FFFFFFF
        row.append((s >> 16) & 1)
    return row


def start_from_bits(text: str, width: int):
    """Center a literal 0/1 string on the row (padded/truncated to width)."""
    bits = [1 if c == "1" else 0 for c in text if c in "01"]
    if not bits:
        return start_single(width)
    if len(bits) >= width:
        off = (len(bits) - width) // 2
        return bits[off:off + width]
    row = [0] * width
    off = (width - len(bits)) // 2
    row[off:off + len(bits)] = bits
    return row


def build_start(kind: str, width: int, seed: int):
    if kind == "single":
        return start_single(width)
    if kind == "random":
        return start_random(width, seed)
    return start_from_bits(kind, width)  # treat anything else as a bit string


# --------------------------------------------------------------------------
# Rendering — meet the terminal where it is
# --------------------------------------------------------------------------
UPPER_HALF = "▀"
BG = (6, 8, 12)  # near-black ground with a faint cool bias

# named "inks": the color a live cell glows
INKS = {
    "green": (60, 230, 130),
    "amber": (255, 176, 64),
    "cyan": (86, 225, 232),
    "magenta": (232, 92, 200),
    "white": (232, 240, 245),
}
COLOR_MODES = ("auto", "truecolor", "256", "ascii")
RESET = "\x1b[0m"


def rgb_to_256(r: int, g: int, b: int) -> int:
    """Map an RGB triple onto the xterm 256-color palette."""
    if abs(r - g) < 12 and abs(g - b) < 12 and abs(r - b) < 12:
        if r < 8:
            return 16
        if r > 248:
            return 231
        return 232 + round((r - 8) / 247 * 23)
    ri = round(r / 255 * 5)
    gi = round(g / 255 * 5)
    bi = round(b / 255 * 5)
    return 16 + 36 * ri + 6 * gi + bi


def render(grid, ink=(60, 230, 130), mode: str = "truecolor") -> str:
    """Render the whole grid as a string of terminal output."""
    if mode == "ascii":
        return "\n".join("".join("#" if c else " " for c in row) for row in grid)

    if mode == "256":
        live = f"\x1b[38;5;{rgb_to_256(*ink)}m"
        dead = f"\x1b[38;5;{rgb_to_256(*BG)}m"
        live_bg = f"\x1b[48;5;{rgb_to_256(*ink)}m"
        dead_bg = f"\x1b[48;5;{rgb_to_256(*BG)}m"
    else:
        live = f"\x1b[38;2;{ink[0]};{ink[1]};{ink[2]}m"
        dead = f"\x1b[38;2;{BG[0]};{BG[1]};{BG[2]}m"
        live_bg = f"\x1b[48;2;{ink[0]};{ink[1]};{ink[2]}m"
        dead_bg = f"\x1b[48;2;{BG[0]};{BG[1]};{BG[2]}m"

    width = len(grid[0]) if grid else 0
    empty = [0] * width
    lines = []
    # two generations per text row: fg paints the top, bg paints the bottom
    for r in range(0, len(grid), 2):
        top = grid[r]
        bot = grid[r + 1] if r + 1 < len(grid) else empty
        parts = []
        prev = None
        for x in range(width):
            cell = (top[x], bot[x])
            if cell != prev:
                parts.append((live if top[x] else dead) +
                             (live_bg if bot[x] else dead_bg))
                prev = cell
            parts.append(UPPER_HALF)
        parts.append(RESET)
        lines.append("".join(parts))
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Terminal capability detection
# --------------------------------------------------------------------------
def detect_color_mode(stream=None, env=None) -> str:
    """Choose 'truecolor', '256', or 'ascii'. Honors NO_COLOR."""
    import os
    env = os.environ if env is None else env
    if env.get("NO_COLOR"):
        return "ascii"
    forced = (env.get("AUTOMATA_COLOR") or "").strip().lower()
    if forced in ("truecolor", "256", "ascii"):
        return forced
    colorterm = (env.get("COLORTERM") or "").lower()
    if "truecolor" in colorterm or "24bit" in colorterm:
        return "truecolor"
    term = (env.get("TERM") or "").lower()
    if not term or term == "dumb":
        if stream is not None and hasattr(stream, "isatty") and stream.isatty():
            return "ascii"
        return "truecolor"
    if "256color" in term:
        return "256"
    if "truecolor" in term:
        return "truecolor"
    return "256"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def rule_type(value: str) -> int:
    n = int(value)
    if not 0 <= n <= 255:
        raise argparse.ArgumentTypeError("rule must be between 0 and 255")
    return n


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="automata",
        description="Elementary cellular automata in your terminal.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="notable rules:\n"
        "  30   chaos from a single cell (used for randomness)\n"
        "  90   the Sierpinski triangle\n"
        "  110  Turing-complete; fields of gliders\n"
        "  184  the traffic-flow rule\n\n"
        "examples:\n"
        "  automata --rule 90\n"
        "  automata --rule 110 --start random --seed 7 --ink amber\n"
        "  automata --rule 30 --color ascii > rule30.txt\n",
    )
    p.add_argument("--rule", type=rule_type, default=30,
                   help="the automaton's 8-bit rule, 0-255 (default: 30)")
    p.add_argument("--start", default="single",
                   help="'single', 'random', or a literal 0/1 string")
    p.add_argument("--seed", type=int, default=1,
                   help="seed for --start random")
    p.add_argument("--ink", default="green", choices=sorted(INKS),
                   help="color of a live cell")
    p.add_argument("--color", default="auto", choices=COLOR_MODES,
                   help="rendering mode (auto detects your terminal)")
    p.add_argument("--width", type=int, default=0, help="columns (0 = detect)")
    p.add_argument("--rows", type=int, default=0,
                   help="generations to grow (0 = fill the terminal)")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    out = sys.stdout
    mode = detect_color_mode(out) if args.color == "auto" else args.color

    cols, lines = shutil.get_terminal_size(fallback=(80, 24))
    width = max(4, args.width or cols)
    if args.rows:
        rows = args.rows
    else:
        # color packs two generations per printed line; ascii is one-to-one
        usable = max(1, lines - 1)
        rows = usable * 2 if mode != "ascii" else usable

    start = build_start(args.start, width, args.seed)
    grid = evolve(start, args.rule, rows)
    out.write(render(grid, INKS[args.ink], mode))
    out.write((RESET if mode != "ascii" else "") + "\n")
    out.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
