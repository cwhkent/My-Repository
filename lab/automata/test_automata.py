#!/usr/bin/env python3
"""Tests for automata. Run: python3 -m unittest -v"""
import unittest

import automata as am


class TestStep(unittest.TestCase):
    def test_rule30_known_transition(self):
        # 000->0 001->1 010->1 011->1 100->1 101->0 110->0 111->0
        self.assertEqual(am.step([0, 0, 1, 0, 0], 30), [0, 1, 1, 1, 0])

    def test_rule90_is_xor_of_neighbors(self):
        self.assertEqual(am.step([0, 0, 1, 0, 0], 90), [0, 1, 0, 1, 0])

    def test_rule0_dies(self):
        self.assertEqual(am.step([1, 1, 1, 1], 0), [0, 0, 0, 0])

    def test_rule255_fills(self):
        self.assertEqual(am.step([0, 0, 0, 0], 255), [1, 1, 1, 1])

    def test_zero_boundary(self):
        # a single lit cell at the left edge: neighbors past the edge are 0
        self.assertEqual(am.step([1, 0, 0], 90), [0, 1, 0])

    def test_step_preserves_width(self):
        self.assertEqual(len(am.step([0] * 17, 110)), 17)


class TestEvolve(unittest.TestCase):
    def test_row_count(self):
        grid = am.evolve([0, 1, 0], 30, 5)
        self.assertEqual(len(grid), 5)

    def test_first_row_is_start(self):
        start = [0, 1, 0, 1]
        self.assertEqual(am.evolve(start, 30, 3)[0], start)

    def test_does_not_mutate_start(self):
        start = [0, 0, 1, 0, 0]
        am.evolve(start, 30, 4)
        self.assertEqual(start, [0, 0, 1, 0, 0])

    def test_deterministic(self):
        a = am.evolve([0, 0, 1, 0, 0], 110, 20)
        b = am.evolve([0, 0, 1, 0, 0], 110, 20)
        self.assertEqual(a, b)

    def test_rule90_makes_sierpinski_apex(self):
        # from a single cell, row 1 of rule 90 lights the two cells adjacent
        grid = am.evolve(am.start_single(7), 90, 2)
        self.assertEqual(grid[1], [0, 0, 1, 0, 1, 0, 0])


class TestStarts(unittest.TestCase):
    def test_single_lights_center(self):
        row = am.start_single(9)
        self.assertEqual(sum(row), 1)
        self.assertEqual(row[4], 1)

    def test_random_is_deterministic(self):
        self.assertEqual(am.start_random(20, 7), am.start_random(20, 7))

    def test_random_varies_with_seed(self):
        self.assertNotEqual(am.start_random(40, 1), am.start_random(40, 2))

    def test_random_is_binary(self):
        for c in am.start_random(50, 99):
            self.assertIn(c, (0, 1))

    def test_from_bits_centers(self):
        row = am.start_from_bits("111", 7)
        self.assertEqual(row, [0, 0, 1, 1, 1, 0, 0])

    def test_from_bits_empty_falls_back_to_single(self):
        self.assertEqual(am.start_from_bits("xyz", 5), am.start_single(5))

    def test_build_start_dispatch(self):
        self.assertEqual(am.build_start("single", 5, 0), am.start_single(5))
        self.assertEqual(am.build_start("random", 8, 3), am.start_random(8, 3))
        self.assertEqual(am.build_start("101", 5, 0), am.start_from_bits("101", 5))


class TestRender(unittest.TestCase):
    def _grid(self):
        return am.evolve(am.start_single(11), 30, 8)

    def test_truecolor_has_halfblock_and_escapes(self):
        out = am.render(self._grid(), INKS_GREEN, mode="truecolor")
        self.assertIn(am.UPPER_HALF, out)
        self.assertIn("\x1b[38;2;", out)

    def test_256_uses_indexed_escapes(self):
        out = am.render(self._grid(), INKS_GREEN, mode="256")
        self.assertIn("\x1b[38;5;", out)
        self.assertNotIn("\x1b[38;2;", out)

    def test_ascii_is_plain(self):
        out = am.render(self._grid(), INKS_GREEN, mode="ascii")
        self.assertNotIn("\x1b[", out)
        self.assertNotIn(am.UPPER_HALF, out)
        for ch in out.replace("\n", ""):
            self.assertIn(ch, "# ")

    def test_ascii_row_count_matches_generations(self):
        grid = self._grid()
        out = am.render(grid, INKS_GREEN, mode="ascii")
        self.assertEqual(len(out.split("\n")), len(grid))

    def test_color_packs_two_generations_per_line(self):
        grid = self._grid()  # 8 generations -> 4 printed lines
        out = am.render(grid, INKS_GREEN, mode="truecolor")
        self.assertEqual(len(out.split("\n")), 4)

    def test_odd_generation_count_renders(self):
        grid = am.evolve(am.start_single(7), 90, 7)  # odd
        out = am.render(grid, INKS_GREEN, mode="truecolor")
        self.assertEqual(len(out.split("\n")), 4)  # ceil(7/2)


class TestRuleType(unittest.TestCase):
    def test_accepts_valid(self):
        self.assertEqual(am.rule_type("110"), 110)

    def test_rejects_out_of_range(self):
        import argparse
        with self.assertRaises(argparse.ArgumentTypeError):
            am.rule_type("256")


class TestDetect(unittest.TestCase):
    def test_no_color_forces_ascii(self):
        self.assertEqual(am.detect_color_mode(env={"NO_COLOR": "1"}), "ascii")

    def test_truecolor(self):
        self.assertEqual(am.detect_color_mode(env={"COLORTERM": "truecolor"}),
                         "truecolor")

    def test_256(self):
        self.assertEqual(am.detect_color_mode(env={"TERM": "screen-256color"}),
                         "256")

    def test_override(self):
        self.assertEqual(am.detect_color_mode(env={"AUTOMATA_COLOR": "ascii"}),
                         "ascii")


INKS_GREEN = (60, 230, 130)


if __name__ == "__main__":
    unittest.main()
