#!/usr/bin/env python3
"""
glowfield — a living bioluminescent flow-field for your terminal.

Particles drift along an evolving noise field and deposit light onto a
decaying buffer. The buffer is drawn with half-block characters, so every
character cell shows two stacked pixels. Everything is deterministic: the
same --seed and size always paint the same field.

It adapts to whatever terminal it finds — 24-bit truecolor, 256-color, or
plain ASCII — so it runs anywhere. Zero dependencies. Standard library only.
Python 3.8+.

    $ ./glowfield.py                  # animate until Ctrl-C
    $ ./glowfield.py --seed reef      # a named tide
    $ ./glowfield.py --still          # one developed frame, then exit
    $ ./glowfield.py --color ascii    # force plain-text rendering

Made for its own sake. MIT licensed.
"""
from __future__ import annotations

import argparse
import math
import os
import shutil
import sys
import time

# --------------------------------------------------------------------------
# Deterministic value noise (no dependencies, no global RNG state)
# --------------------------------------------------------------------------
# A small integer hash gives us a reproducible pseudo-random value in [0, 1)
# for any lattice point (ix, iy, iz). Trilinear interpolation between lattice
# points, stacked over a couple of octaves, yields smooth fractal noise.

_MASK = 0xFFFFFFFF


def _hash3(ix: int, iy: int, iz: int, seed: int) -> float:
    """A reproducible value in [0, 1) for an integer lattice point."""
    n = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 1013904223) & _MASK
    n = (n ^ (n >> 13)) & _MASK
    n = (n * 1274126177) & _MASK
    n = (n ^ (n >> 16)) & _MASK
    return n / 4294967296.0


def _smooth(t: float) -> float:
    """Quintic smoothstep — the Perlin fade curve, gentle at both ends."""
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def value_noise3(x: float, y: float, z: float, seed: int) -> float:
    """Smooth 3-D value noise in [0, 1)."""
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    ux, uy, uz = _smooth(fx), _smooth(fy), _smooth(fz)

    def corner(dx: int, dy: int, dz: int) -> float:
        return _hash3(ix + dx, iy + dy, iz + dz, seed)

    c000, c100 = corner(0, 0, 0), corner(1, 0, 0)
    c010, c110 = corner(0, 1, 0), corner(1, 1, 0)
    c001, c101 = corner(0, 0, 1), corner(1, 0, 1)
    c011, c111 = corner(0, 1, 1), corner(1, 1, 1)

    x00 = c000 + (c100 - c000) * ux
    x10 = c010 + (c110 - c010) * ux
    x01 = c001 + (c101 - c001) * ux
    x11 = c011 + (c111 - c011) * ux
    y0 = x00 + (x10 - x00) * uy
    y1 = x01 + (x11 - x01) * uy
    return y0 + (y1 - y0) * uz


def fbm3(x: float, y: float, z: float, seed: int, octaves: int = 3) -> float:
    """Fractal (summed-octave) noise, normalized to [0, 1)."""
    total = 0.0
    amp = 1.0
    freq = 1.0
    norm = 0.0
    for o in range(octaves):
        total += amp * value_noise3(x * freq, y * freq, z * freq, seed + o * 101)
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return total / norm


# --------------------------------------------------------------------------
# Palettes — intensity in [0, 1] maps to an RGB triple
# --------------------------------------------------------------------------
# Each palette is a list of (position, (r, g, b)) stops. Position 0 is the
# resting dark water; position 1 is the brightest bloom.

PALETTES = {
    # bright, mint-and-cyan bioluminescence
    "reef": [
        (0.00, (4, 8, 14)),
        (0.30, (11, 44, 58)),
        (0.60, (28, 150, 148)),
        (0.82, (92, 230, 214)),
        (1.00, (214, 255, 246)),
    ],
    # wistful indigo drifting into pale lilac
    "twilight": [
        (0.00, (7, 8, 20)),
        (0.32, (38, 30, 78)),
        (0.62, (98, 74, 176)),
        (0.84, (169, 139, 255)),
        (1.00, (232, 224, 255)),
    ],
    # deep, cold, slow — the light that lives in the dark
    "abyss": [
        (0.00, (3, 5, 11)),
        (0.34, (10, 30, 44)),
        (0.64, (24, 96, 120)),
        (0.86, (70, 176, 200)),
        (1.00, (198, 240, 250)),
    ],
    # rare warm vents against the cold
    "ember": [
        (0.00, (10, 6, 8)),
        (0.30, (56, 20, 30)),
        (0.60, (160, 56, 44)),
        (0.83, (255, 158, 125)),
        (1.00, (255, 236, 210)),
    ],
}


def sample_palette(stops, t: float):
    """Linearly interpolate an RGB color from palette stops at position t."""
    if t <= stops[0][0]:
        return stops[0][1]
    if t >= stops[-1][0]:
        return stops[-1][1]
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if p0 <= t <= p1:
            f = (t - p0) / (p1 - p0) if p1 > p0 else 0.0
            return (
                round(c0[0] + (c1[0] - c0[0]) * f),
                round(c0[1] + (c1[1] - c0[1]) * f),
                round(c0[2] + (c1[2] - c0[2]) * f),
            )
    return stops[-1][1]


# --------------------------------------------------------------------------
# The field: particles advected by the flow, depositing onto a decaying buffer
# --------------------------------------------------------------------------
class GlowField:
    def __init__(
        self,
        width: int,
        height: int,
        seed: int,
        particles: int = 900,
        decay: float = 0.90,
        flow_scale: float = 0.018,
        time_scale: float = 0.10,
        turns: float = 1.6,
        speed: float = 1.15,
    ) -> None:
        # `height` is measured in PIXELS (two per character row).
        self.w = width
        self.h = height
        self.seed = seed & _MASK
        self.decay = decay
        self.flow_scale = flow_scale
        self.time_scale = time_scale
        self.turns = turns
        self.speed = speed
        self.t = 0.0
        self.t_int = 0
        self.buf = [0.0] * (width * height)

        # Deterministic particle starts, spread across the field.
        self.px = []
        self.py = []
        self.age = []
        for i in range(particles):
            self.px.append(_hash3(i, 0, 7, self.seed) * width)
            self.py.append(_hash3(0, i, 13, self.seed) * height)
            # stagger lifespans so respawns never pulse all at once
            self.age.append(int(_hash3(i, i, 29, self.seed) * 120))

    def _respawn(self, i: int) -> None:
        s = self.seed + i * 2654435761
        self.px[i] = _hash3(i, self.t_int, 3, s) * self.w
        self.py[i] = _hash3(self.t_int, i, 5, s) * self.h
        self.age[i] = 0

    def step(self) -> None:
        w, h = self.w, self.h
        buf = self.buf

        # 1. decay the whole buffer toward darkness
        d = self.decay
        for k in range(len(buf)):
            buf[k] *= d

        # 2. advect each particle and deposit light
        self.t_int = int(self.t * 1000)
        fs = self.flow_scale
        z = self.t * self.time_scale
        two_pi_turns = 2.0 * math.pi * self.turns
        for i in range(len(self.px)):
            x, y = self.px[i], self.py[i]
            angle = fbm3(x * fs, y * fs, z, self.seed) * two_pi_turns
            x += math.cos(angle) * self.speed
            y += math.sin(angle) * self.speed * 0.6  # flatten drift a touch

            # Leave any edge -> respawn somewhere fresh. (Wrapping instead
            # would pile every crossing particle onto the seam rows and draw
            # a bright frame; respawning lets the light fall away naturally.)
            if x < 0 or x >= w or y < 0 or y >= h:
                self._respawn(i)
                continue

            self.px[i], self.py[i] = x, y
            buf[int(y) * w + int(x)] += 0.42

            self.age[i] += 1
            if self.age[i] > 220:
                self._respawn(i)

        self.t += 1.0

    def intensities(self):
        """Return a tone-mapped copy of the buffer in [0, 1]."""
        out = [0.0] * len(self.buf)
        for k, v in enumerate(self.buf):
            # soft saturation + gamma keeps highlights from clipping harshly
            m = 1.0 - math.exp(-v * 1.3)
            out[k] = m ** 0.85
        return out


# --------------------------------------------------------------------------
# Rendering — it meets the terminal where it is
# --------------------------------------------------------------------------
# Two rendering families:
#   * "truecolor" / "256": half-block ▀, two stacked pixels per cell, in color
#   * "ascii":             one glyph per cell chosen from an intensity ramp
UPPER_HALF = "▀"  # ▀  fg paints the top pixel, bg paints the bottom
ASCII_RAMP = " .:-=+*#%@"
HOME = "\x1b[H"
RESET = "\x1b[0m"

COLOR_MODES = ("auto", "truecolor", "256", "ascii")


def rgb_to_256(r: int, g: int, b: int) -> int:
    """Map an RGB triple onto the xterm 256-color palette."""
    # near-grey -> use the 24-step grayscale ramp for smoother darks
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


def _fg_bg_truecolor(top, bot) -> str:
    return (f"\x1b[38;2;{top[0]};{top[1]};{top[2]}m"
            f"\x1b[48;2;{bot[0]};{bot[1]};{bot[2]}m")


def _fg_bg_256(top, bot) -> str:
    return f"\x1b[38;5;{rgb_to_256(*top)}m\x1b[48;5;{rgb_to_256(*bot)}m"


def render(field: GlowField, stops, mode: str = "truecolor", home: bool = True) -> str:
    """Render one frame as a string of terminal output for the given mode."""
    if mode == "ascii":
        return _render_ascii(field, home)
    encode = _fg_bg_256 if mode == "256" else _fg_bg_truecolor
    w, h = field.w, field.h
    inten = field.intensities()
    lines = []
    for row in range(0, h - 1, 2):
        top = row * w
        bot = (row + 1) * w
        parts = [HOME if (home and row == 0) else ""]
        prev = None
        for x in range(w):
            tc = sample_palette(stops, inten[top + x])
            bc = sample_palette(stops, inten[bot + x])
            cell = (tc, bc)
            if cell != prev:
                parts.append(encode(tc, bc))
                prev = cell
            parts.append(UPPER_HALF)
        parts.append(RESET)
        lines.append("".join(parts))
    return "\n".join(lines)


def _render_ascii(field: GlowField, home: bool) -> str:
    w, h = field.w, field.h
    inten = field.intensities()
    last = len(ASCII_RAMP) - 1
    lines = []
    for row in range(0, h - 1, 2):
        top = row * w
        bot = (row + 1) * w
        chars = [HOME] if (home and row == 0) else []
        for x in range(w):
            v = inten[top + x]
            vb = inten[bot + x]
            if vb > v:
                v = vb
            chars.append(ASCII_RAMP[min(last, int(v * len(ASCII_RAMP)))])
        lines.append("".join(chars))
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Terminal capability detection
# --------------------------------------------------------------------------
def detect_color_mode(stream=None, env=None) -> str:
    """Choose 'truecolor', '256', or 'ascii' from the environment.

    Honors NO_COLOR (https://no-color.org). Detection can always be
    overridden with the --color flag or the GLOWFIELD_COLOR env var.
    """
    env = os.environ if env is None else env
    if env.get("NO_COLOR"):
        return "ascii"

    forced = (env.get("GLOWFIELD_COLOR") or "").strip().lower()
    if forced in ("truecolor", "256", "ascii"):
        return forced

    colorterm = (env.get("COLORTERM") or "").lower()
    if "truecolor" in colorterm or "24bit" in colorterm:
        return "truecolor"

    term = (env.get("TERM") or "").lower()
    if not term or term == "dumb":
        # A real dumb terminal can't do color; a pipe (no TERM) still might be
        # redirected to a file the user wants in full color, so only downgrade
        # when we're attached to an actual dumb tty.
        if stream is not None and hasattr(stream, "isatty") and stream.isatty():
            return "ascii"
        return "truecolor"
    if "256color" in term:
        return "256"
    if "truecolor" in term:
        return "truecolor"
    # Unknown but present terminal: assume it can do at least 256 color.
    return "256"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def seed_from(value: str) -> int:
    """Turn a seed string into a stable integer (numbers pass through)."""
    try:
        return int(value)
    except ValueError:
        h = 2166136261
        for ch in value.encode("utf-8"):  # FNV-1a, deterministic across runs
            h = ((h ^ ch) * 16777619) & _MASK
        return h


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="glowfield",
        description="A living bioluminescent flow-field for your terminal.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="examples:\n"
        "  glowfield --seed reef\n"
        "  glowfield --palette twilight --fps 30\n"
        "  glowfield --color ascii\n"
        "  glowfield --still --seed 42 > frame.ansi\n",
    )
    p.add_argument("--seed", default="tidepool",
                   help="any word or number; identical seeds paint identically")
    p.add_argument("--palette", default="reef", choices=sorted(PALETTES),
                   help="color temperament of the water")
    p.add_argument("--color", default="auto", choices=COLOR_MODES,
                   help="rendering mode (auto detects your terminal)")
    p.add_argument("--width", type=int, default=0, help="columns (0 = detect)")
    p.add_argument("--height", type=int, default=0, help="rows (0 = detect)")
    p.add_argument("--particles", type=int, default=0,
                   help="drifting motes (0 = scale to canvas size)")
    p.add_argument("--fps", type=float, default=24.0, help="frames per second")
    p.add_argument("--frames", type=int, default=0,
                   help="stop after N frames (0 = run until Ctrl-C)")
    p.add_argument("--still", action="store_true",
                   help="develop the field, print one frame, and exit")
    p.add_argument("--warmup", type=int, default=80,
                   help="hidden frames to develop a --still image")
    p.add_argument("--list-palettes", action="store_true",
                   help="print palette names and exit")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_palettes:
        for name in sorted(PALETTES):
            print(name)
        return 0

    out = sys.stdout
    is_tty = out.isatty()
    mode = detect_color_mode(out) if args.color == "auto" else args.color

    cols, rows = shutil.get_terminal_size(fallback=(80, 24))
    width = args.width or cols
    # two pixels per text row; leave the last row for the prompt.
    text_rows = (args.height or rows) - 1
    height = max(4, text_rows * 2)
    width = max(4, width)

    stops = PALETTES[args.palette]
    seed = seed_from(args.seed)
    particles = args.particles or max(200, (width * height) // 9)
    field = GlowField(width, height, seed, particles=particles)

    if args.still:
        for _ in range(max(0, args.warmup)):
            field.step()
        field.step()
        out.write(render(field, stops, mode, home=False))
        out.write((RESET if mode != "ascii" else "") + "\n")
        out.flush()
        return 0

    if is_tty:
        out.write("\x1b[?25l\x1b[2J")  # hide cursor, clear
    frame_time = 1.0 / args.fps if args.fps > 0 else 0.0
    n = 0
    try:
        while True:
            start = time.perf_counter()
            field.step()
            out.write(render(field, stops, mode, home=True))
            out.flush()
            n += 1
            if args.frames and n >= args.frames:
                break
            if frame_time:
                elapsed = time.perf_counter() - start
                if elapsed < frame_time:
                    time.sleep(frame_time - elapsed)
    except KeyboardInterrupt:
        pass
    finally:
        if is_tty:
            out.write(RESET + "\x1b[?25h\n")  # reset color, show cursor
            out.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
