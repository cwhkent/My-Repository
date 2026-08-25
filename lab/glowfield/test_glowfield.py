#!/usr/bin/env python3
"""Tests for glowfield's deterministic core. Run: python3 -m unittest -v"""
import unittest

import glowfield as gf


class TestNoise(unittest.TestCase):
    def test_value_noise_in_range(self):
        for i in range(500):
            v = gf.value_noise3(i * 0.37, i * 0.11, i * 0.05, seed=99)
            self.assertGreaterEqual(v, 0.0)
            self.assertLess(v, 1.0)

    def test_noise_is_deterministic(self):
        a = gf.value_noise3(3.14, 2.71, 1.41, seed=7)
        b = gf.value_noise3(3.14, 2.71, 1.41, seed=7)
        self.assertEqual(a, b)

    def test_seed_changes_noise(self):
        a = gf.value_noise3(3.14, 2.71, 1.41, seed=7)
        b = gf.value_noise3(3.14, 2.71, 1.41, seed=8)
        self.assertNotEqual(a, b)

    def test_noise_is_smooth(self):
        # tiny steps should produce tiny changes (continuity)
        base = gf.value_noise3(10.0, 10.0, 0.0, seed=1)
        near = gf.value_noise3(10.001, 10.0, 0.0, seed=1)
        self.assertLess(abs(base - near), 0.02)

    def test_fbm_in_range(self):
        for i in range(200):
            v = gf.fbm3(i * 0.3, i * 0.2, i * 0.1, seed=3, octaves=4)
            self.assertGreaterEqual(v, 0.0)
            self.assertLessEqual(v, 1.0)


class TestPalette(unittest.TestCase):
    def test_endpoints(self):
        stops = gf.PALETTES["reef"]
        self.assertEqual(gf.sample_palette(stops, 0.0), stops[0][1])
        self.assertEqual(gf.sample_palette(stops, 1.0), stops[-1][1])

    def test_clamps_out_of_range(self):
        stops = gf.PALETTES["abyss"]
        self.assertEqual(gf.sample_palette(stops, -5.0), stops[0][1])
        self.assertEqual(gf.sample_palette(stops, 9.0), stops[-1][1])

    def test_channels_are_bytes(self):
        stops = gf.PALETTES["twilight"]
        for t in (0.0, 0.25, 0.5, 0.73, 1.0):
            for c in gf.sample_palette(stops, t):
                self.assertIsInstance(c, int)
                self.assertGreaterEqual(c, 0)
                self.assertLessEqual(c, 255)

    def test_midpoint_is_between(self):
        stops = [(0.0, (0, 0, 0)), (1.0, (100, 200, 40))]
        self.assertEqual(gf.sample_palette(stops, 0.5), (50, 100, 20))


class TestSeedFrom(unittest.TestCase):
    def test_numbers_pass_through(self):
        self.assertEqual(gf.seed_from("42"), 42)

    def test_words_are_stable(self):
        self.assertEqual(gf.seed_from("reef"), gf.seed_from("reef"))

    def test_distinct_words_differ(self):
        self.assertNotEqual(gf.seed_from("reef"), gf.seed_from("abyss"))


class TestField(unittest.TestCase):
    def test_buffer_dimensions(self):
        f = gf.GlowField(20, 10, seed=1, particles=50)
        self.assertEqual(len(f.buf), 200)

    def test_deterministic_evolution(self):
        a = gf.GlowField(24, 12, seed=5, particles=80)
        b = gf.GlowField(24, 12, seed=5, particles=80)
        for _ in range(30):
            a.step()
            b.step()
        self.assertEqual(a.buf, b.buf)

    def test_different_seed_diverges(self):
        a = gf.GlowField(24, 12, seed=5, particles=80)
        b = gf.GlowField(24, 12, seed=6, particles=80)
        for _ in range(30):
            a.step()
            b.step()
        self.assertNotEqual(a.buf, b.buf)

    def test_intensities_bounded(self):
        f = gf.GlowField(24, 12, seed=5, particles=200)
        for _ in range(60):
            f.step()
        for v in f.intensities():
            self.assertGreaterEqual(v, 0.0)
            self.assertLessEqual(v, 1.0)

    def test_field_lights_up(self):
        f = gf.GlowField(24, 12, seed=5, particles=200)
        for _ in range(40):
            f.step()
        self.assertGreater(sum(f.buf), 0.0)

    def test_decay_toward_dark(self):
        f = gf.GlowField(24, 12, seed=5, particles=200)
        for _ in range(40):
            f.step()
        lit = sum(f.buf)
        # with no new deposits, energy must fall
        f.px, f.py = [], []
        f.age = []
        f.step()
        self.assertLess(sum(f.buf), lit)


class TestRender(unittest.TestCase):
    def test_render_row_count(self):
        f = gf.GlowField(10, 8, seed=1, particles=20)
        f.step()
        out = gf.render(f, gf.PALETTES["reef"])
        # 8 pixel rows -> 4 text rows
        self.assertEqual(len(out.split("\n")), 4)

    def test_render_contains_halfblock_and_reset(self):
        f = gf.GlowField(10, 8, seed=1, particles=20)
        f.step()
        out = gf.render(f, gf.PALETTES["reef"])
        self.assertIn(gf.UPPER_HALF, out)
        self.assertIn("\x1b[0m", out)


if __name__ == "__main__":
    unittest.main()
