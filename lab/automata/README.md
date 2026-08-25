# automata

Elementary cellular automata in your terminal.

Wolfram's one-dimensional automata are the simplest interesting programs there
are: a row of cells, each either on or off, marching forward in time. A cell's
next state depends only on **itself and its two neighbors** — three bits, eight
possible neighborhoods — and a *rule* is just the 8-bit number saying what each
neighborhood becomes. All 256 of them, from one lit cell:

- **Rule 90** draws the Sierpinski triangle.
- **Rule 30** dissolves into chaos so good it's been used as a randomness source.
- **Rule 110** is Turing-complete — fields of gliders that can, in principle, compute anything.
- **Rule 184** models traffic flow.

Tiny laws, enormous behavior. Deterministic: the same rule, width, and start
always draw the same picture. No dependencies. Python 3.8+.

```
python3 automata.py --rule 90
```

## A taste — Rule 90, the Sierpinski triangle

```
                       #
                      # #
                     #   #
                    # # # #
                   #       #
                  # #     # #
                 #   #   #   #
                # # # # # # # #
               #               #
              # #             # #
             #   #           #   #
            # # # #         # # # #
```

## Usage

```
python3 automata.py --rule 30                     # chaos from a single cell
python3 automata.py --rule 90 --ink cyan          # Sierpinski, in cyan
python3 automata.py --rule 110 --start random --seed 7
python3 automata.py --rule 30 --color ascii > rule30.txt
```

### Options

```
--rule N              the automaton's 8-bit rule, 0-255      (default: 30)
--start WHAT          'single', 'random', or a literal 0/1 string (e.g. 1011)
--seed N              seed for --start random                (default: 1)
--ink NAME            green | amber | cyan | magenta | white (default: green)
--color MODE          auto | truecolor | 256 | ascii         (default: auto)
--width N             columns          (0 = detect from terminal)
--rows N              generations      (0 = fill the terminal)
```

## How it renders

In color, each printed line stacks **two generations** using the `▀` half-block
(foreground = the upper generation, background = the lower), so the triangle has
twice the vertical resolution it looks like it should. With no color available
it falls back to one generation per line in plain `#` and space — pipe that to a
file and it's a clean text drawing.

It detects your terminal automatically; override with `--color`, or force plain
text anywhere with `NO_COLOR=1`.

## Tests

```
python3 -m unittest -v
```

Covers the rule table (including known Rule 30 / Rule 90 transitions and the
zero boundary), evolution determinism, the start builders, all three render
modes, and rule validation.

## License

[MIT](../LICENSE).
