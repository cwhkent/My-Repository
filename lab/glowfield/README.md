# glowfield

A living bioluminescent flow-field for your terminal.

Particles drift along an evolving noise field and deposit light onto a
decaying buffer. That buffer is drawn with half-block characters, so **every
character cell shows two stacked pixels** — the field has twice the vertical
resolution it looks like it should. The whole thing is deterministic: the same
`--seed` and terminal size always paint the same water.

It **adapts to whatever terminal it finds** — 24-bit truecolor, 256-color, or
plain ASCII — so it runs anywhere, no dependencies. Standard library only.
Python 3.8+.

```
python3 glowfield.py
```

Press **Ctrl-C** to come up for air.

## Install (optional)

Run it straight from the file (above), or install it as a `glowfield` command:

```
pip install .        # from this directory
glowfield --seed reef
```

## A taste

Intensity sketched in ASCII (the real thing is truecolor):

```
=*#%@*@+****#=-:::+==*+*=#%@@@@%@@%#%@%##%@@@%@@@%@#@@@%%#%#-
 =%@#@@%%#+++#+.-:.-:*+*#%@%@%@#@@@%#@@%%%@@@@@@@@@@@@@@@@@@##-
.=+#%%%#%%##+:::.:::+=:-++%#@%@@@#@+#%%@@#@@@@@@@@@@@@@@@@##+*-
..-*+=#@@@@@%%#*+## :*+*=%@%%@%-**%%@%@*@%%*%#=####*#%*%##*=----
  .. -==*:+#*===:+==**+#+%%@#*#%=##=*#+**=*##=++**=*##===+###**
     .-=+++++. #-=%##%%#=*-*=+==*#+-=--#*%*#* *+###+*=%:-%+#::
        ==:::#= + =-=-+#-  =#*+:..++.:--.=*-=##+=+*%#+*=.--#=++
-++          =        .:.-...-.+..     -- =#+-*-*:=*+-+-:.+**::-
  .. ..-               ..                :    =       ..::--...
```

## Seeds and moods

A seed can be **any word or number** — it's hashed to a stable integer, so
`reef` always grows the same reef.

```
python3 glowfield.py --seed reef
python3 glowfield.py --seed 42
python3 glowfield.py --seed "a quiet harbor at 3am"
```

Four color temperaments (`--palette`):

| palette | feeling |
|---|---|
| `reef` | bright mint-and-cyan bioluminescence *(default)* |
| `twilight` | wistful indigo drifting into pale lilac |
| `abyss` | deep, cold, slow — the light that lives in the dark |
| `ember` | rare warm vents against the cold |

## Options

```
--seed SEED           any word or number; identical seeds paint identically
--palette NAME        reef | twilight | abyss | ember   (default: reef)
--color MODE          auto | truecolor | 256 | ascii    (default: auto)
--width N              columns          (0 = detect from terminal)
--height N             rows             (0 = detect from terminal)
--particles N          drifting motes   (0 = scale to canvas size)
--fps F                frames per second                (default: 24)
--frames N             stop after N frames              (0 = until Ctrl-C)
--still                develop the field, print one frame, and exit
--warmup N             hidden frames used to develop a --still image
--list-palettes        print palette names and exit
```

### Save a frame

`--still` writes one fully-developed frame of ANSI to stdout — pipe it anywhere
that understands truecolor escapes:

```
python3 glowfield.py --still --seed reef --palette abyss > frame.ansi
cat frame.ansi          # re-print it any time
```

## How it works

1. **Noise.** A small integer hash gives a reproducible value for any lattice
   point; quintic-smoothed trilinear interpolation over a few octaves makes
   smooth 3-D fractal noise. The third axis is *time*, so the field evolves.
2. **Flow.** At each particle, the noise value becomes an angle. The particle
   steps that way. Thousands of tiny decisions add up to visible currents.
3. **Light.** Each particle deposits a little brightness into a float buffer
   that decays every frame — motion leaves glowing wakes that fade.
4. **Ink.** The buffer is tone-mapped, sampled through a palette, and drawn
   with `▀`: the glyph's foreground paints the top pixel of a cell, its
   background the bottom. Two pixels per character.

Particles that wander off an edge respawn somewhere fresh rather than wrapping,
so the light falls away naturally instead of banding along the border.

## Rendering modes

glowfield detects your terminal and picks the richest mode it can. Override it
with `--color`, or force plain text anywhere by setting `NO_COLOR=1`.

| mode | how it draws | when it's chosen |
|---|---|---|
| `truecolor` | half-block `▀`, two 24-bit pixels per cell | `COLORTERM` says `truecolor` |
| `256` | half-block `▀`, nearest xterm-256 colors | a color `TERM` without truecolor |
| `ascii` | one character per cell from an intensity ramp | a `dumb` terminal, or `NO_COLOR` |

## Requirements

- Python 3.8+ — nothing else.
- Any terminal. It looks best in one with **24-bit ("truecolor")** ANSI
  (iTerm2, most Linux terminals, Windows Terminal), and degrades gracefully to
  256-color or plain ASCII when that's all that's available.

## Tests

The deterministic core — noise, palettes, seeding, field evolution, rendering —
is covered:

```
python3 -m unittest -v
```

## License

[MIT](../LICENSE).
