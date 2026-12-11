"""Tests for number colours on the board. Run from the repo root with:
    python -m unittest discover -s tests -v
"""

import os
import random
import re
import subprocess
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import minesweeper  # noqa: E402

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def sample_game():
    """A 9x9 board with a fixed layout, every safe cell opened and one flag."""
    random.seed(1234)
    game = minesweeper.Minesweeper(9, 9, 10)
    game.open(0, 0)  # places mines with the fixed seed, keeping (0, 0) safe
    game.opened = {(r, c) for r in range(9) for c in range(9)
                   if (r, c) not in game.mines}
    game.flags = {next(iter(game.mines))}
    return game


class ColourTests(unittest.TestCase):

    def test_stripped_colour_render_equals_plain_render(self):
        game = sample_game()
        for cursor in (None, (0, 0), (2, 3), (8, 8)):
            with self.subTest(cursor=cursor):
                with mock.patch.object(minesweeper, "USE_COLOR", True):
                    coloured = game.render(cursor=cursor)
                with mock.patch.object(minesweeper, "USE_COLOR", False):
                    plain = game.render(cursor=cursor)
                self.assertIn("\x1b[", coloured, "coloured render has no escape codes")
                self.assertEqual(ANSI.sub("", coloured), plain)

    def test_no_escape_codes_when_colour_off(self):
        game = sample_game()
        with mock.patch.object(minesweeper, "USE_COLOR", False):
            for cursor in (None, (0, 0), (4, 4)):
                self.assertNotIn("\x1b", game.render(cursor=cursor))
            self.assertEqual(minesweeper.paint("3", "1;30;101"), "3")

    def test_number_style_off_gives_no_number_codes(self):
        with mock.patch.object(minesweeper, "NUMBER_STYLE", False):
            for n in range(1, 9):
                self.assertEqual(minesweeper.number_code(n), "")

    def test_each_number_1_to_8_has_a_colour(self):
        with mock.patch.object(minesweeper, "NUMBER_STYLE", True), \
                mock.patch.object(minesweeper, "ACTIVE_THEME", minesweeper.THEMES["Classic"]):
            codes = []
            for n in range(1, 9):
                code = minesweeper.number_code(n)
                self.assertTrue(code, f"number {n} has no colour code")
                codes.append(code)
        self.assertEqual(len(set(codes)), 8, "each number should get its own colour")


class PipedSmokeTest(unittest.TestCase):

    def test_piped_game_exits_zero_without_escape_codes(self):
        result = subprocess.run(
            [sys.executable, os.path.join(ROOT, "minesweeper.py")],
            input="e\nspace\nq\ny\n",
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Thanks for playing.", result.stdout)
        self.assertNotIn("\x1b", result.stdout)


if __name__ == "__main__":
    unittest.main()
