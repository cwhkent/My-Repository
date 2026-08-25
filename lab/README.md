# lab

[![lab tests](https://github.com/cwhkent/my-repository/actions/workflows/ci.yml/badge.svg)](https://github.com/cwhkent/my-repository/actions/workflows/ci.yml)

A workbench for small things built for their own sake — no product, no
roadmap, no relation to anyone's day job. Each experiment stands alone, runs
with as few dependencies as possible, and is here because it was worth making.

## Experiments

| | what it is | run it |
|---|---|---|
| [**glowfield**](./glowfield) | a living bioluminescent flow-field — particles drifting on noise, deterministic from any seed | `python3 glowfield/glowfield.py --seed reef` |
| [**automata**](./automata) | elementary cellular automata — Rule 30, the Sierpinski triangle, Rule 110 | `python3 automata/automata.py --rule 90` |

Two takes on the same delight from opposite directions: glowfield is
continuous and organic, automata discrete and crystalline. More may wash up
here over time.

## Ground rules for this lab

- **Zero (or near-zero) dependencies.** If the standard library can do it, it does.
- **Deterministic where it can be.** A seed should always paint the same thing.
- **Tested.** Even a toy has a core worth trusting — and CI runs every suite on
  Python 3.8–3.12.
- **Legible.** Someone should be able to read the whole thing in one sitting.

## License

[MIT](./LICENSE). Do anything you like with it.
