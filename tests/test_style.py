"""Tests for the board look: square glyphs, cell sizes, colour themes and the look settings.
Run from the repo root with:
    python -m unittest discover -s tests -v
Settings files go to a temporary folder, never the repo folder.
"""

import itertools
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import minesweeper as m  # noqa: E402
import minesweeper_settings as store  # noqa: E402

ANSI = re.compile(r"\x1b\[[0-9;]*m")
THEME_KEYS = {"text", "tiles", "label", "accent", "flag", "hidden", "empty", "cursor"}
# Globals the look settings change. Every test starts from this, and patch.multiple
# puts the real values back afterwards.
LOOK_GLOBALS = dict(IS_TTY=False, USE_COLOR=False, COLOR_ALLOWED=True, NUMBER_STYLE=True,
                    CURSOR_CODE="7", FRAME_STYLE="plain", ACTIVE_THEME=m.THEMES["Classic"],
                    SQUARE_CELLS=True, ZOOM_LARGE=False, BOARD_CHARS=("■", "▪"))


def make_board(rows, cols, mines, opened=(), flags=()):
    """A board with fixed mines and the given cells already open, without random placement."""
    game = m.Minesweeper(rows, cols, len(mines))
    game.mines = set(mines)
    game.started = True
    for r in range(rows):
        for c in range(cols):
            game.counts[(r, c)] = sum(1 for n in game.neighbours(r, c) if n in game.mines)
    game.opened = set(opened)
    game.flags = set(flags)
    return game


def mixed_games():
    """Two 9x9 boards with a fixed seed: one fully open, one partly open with a flag and an exploded mine."""
    games = []
    for all_open in (True, False):
        random.seed(1234)
        game = m.Minesweeper(9, 9, 10)
        game.open(0, 0)
        if all_open:
            game.opened = {(r, c) for r in range(9) for c in range(9) if (r, c) not in game.mines}
        else:
            game.opened = {(r, c) for r in range(3) for c in range(9) if (r, c) not in game.mines}
            game.flags = {(8, 8)}
            game.exploded = next(iter(game.mines - game.opened))
        games.append(game)
    return games


def xterm_rgb(n):
    """RGB of a 256-colour index from the colour cube (16 to 231) or the grey ramp (232 to 255)."""
    if n >= 232:
        level = 8 + 10 * (n - 232)
        return (level, level, level)
    n -= 16
    levels = (0, 95, 135, 175, 215, 255)
    return (levels[n // 36], levels[(n // 6) % 6], levels[n % 6])


def contrast(a, b):
    """WCAG contrast ratio between two RGB colours."""
    def luminance(rgb):
        out = []
        for value in rgb:
            v = value / 255
            out.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class LookCase(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.multiple(m, **LOOK_GLOBALS)
        patch.start()
        self.addCleanup(patch.stop)
        self.folder = tempfile.mkdtemp(prefix="minesweeper-style-")
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def write_settings(self, data):
        with open(os.path.join(self.folder, store.SETTINGS_FILE), "w", encoding="utf-8") as handle:
            json.dump(data, handle)


class GlyphTests(LookCase):

    def test_hidden_cells_are_squares_and_empty_revealed_cells_are_small_squares(self):
        game = make_board(5, 5, mines=[(4, 4)], opened=[(0, 0), (3, 3)])
        lines = game.render().split("\n")
        width, cw = m.label_width(5), m.cell_width(5)

        def glyph(r, c):
            return lines[r + 1][width + 2 + c * cw + cw - 1]

        self.assertEqual(glyph(0, 0), "▪")      # opened, no mines around
        self.assertEqual(glyph(3, 3), "1")      # opened, one mine around
        self.assertEqual(glyph(1, 1), "■")      # not opened yet
        self.assertEqual(glyph(4, 4), "■")      # a mine stays hidden until the game ends
        plain = game.render()
        self.assertEqual(plain.count("■"), 23)
        self.assertEqual(plain.count("▪"), 1)
        self.assertNotIn("#", plain)
        self.assertNotIn(".", plain)

    def test_fallback_glyphs_for_consoles_that_cannot_show_them(self):
        self.assertEqual(m.board_chars("utf-8"), ("■", "▪"))
        self.assertEqual(m.board_chars("cp1252"), ("#", "."))
        self.assertEqual(m.board_chars(None), ("#", "."))


class LayoutTests(LookCase):

    def test_cell_width_for_each_combination(self):
        expected = {(True, False): 2, (True, True): 3, (False, False): 1, (False, True): 2}
        for (square, zoom), width in expected.items():
            with self.subTest(square=square, zoom=zoom):
                with mock.patch.multiple(m, SQUARE_CELLS=square, ZOOM_LARGE=zoom):
                    self.assertEqual(m.cell_width(9), width)

    def test_wide_column_letters_keep_a_gap(self):
        with mock.patch.object(m, "SQUARE_CELLS", False):
            self.assertEqual(m.cell_width(30), 3)   # columns AA to AD need three characters

    def test_header_rows_and_glyphs_line_up_in_every_combination(self):
        for square, zoom, (rows, cols) in itertools.product(
                (True, False), (False, True), ((5, 5), (9, 9), (16, 30))):
            with self.subTest(square=square, zoom=zoom, rows=rows, cols=cols):
                with mock.patch.multiple(m, SQUARE_CELLS=square, ZOOM_LARGE=zoom):
                    game = make_board(rows, cols, mines=[(0, 0)], opened=[(rows - 1, cols - 1)])
                    lines = game.render().split("\n")
                    self.assertEqual(len({len(line) for line in lines}), 1)
                    width, cw = m.label_width(rows), m.cell_width(cols)
                    for c in range(cols):
                        idx = width + 2 + c * cw + cw - 1
                        self.assertEqual(lines[0][idx], m.col_label(c)[-1])
                        self.assertIn(lines[1][idx], "■▪")


class ThemeTests(LookCase):

    def test_every_theme_has_every_key(self):
        for name, theme in m.THEMES.items():
            with self.subTest(theme=name):
                self.assertEqual(set(theme), THEME_KEYS)
                self.assertEqual(set(theme["tiles"]), set(range(1, 9)))

    def test_numbers_1_to_8_have_a_code_in_every_theme(self):
        for name, theme in m.THEMES.items():
            with self.subTest(theme=name), mock.patch.object(m, "ACTIVE_THEME", theme):
                codes = [m.number_code(n) for n in range(1, 9)]
                self.assertTrue(all(codes))
                self.assertEqual(len(set(codes)), 8, "each number needs its own colour")

    def test_number_text_is_readable_on_every_tile(self):
        for name, theme in m.THEMES.items():
            text = int(re.search(r"38;5;(\d+)", theme["text"]).group(1))
            for n, tile_code in theme["tiles"].items():
                tile = int(re.search(r"48;5;(\d+)", tile_code).group(1))
                with self.subTest(theme=name, number=n):
                    self.assertGreaterEqual(contrast(xterm_rgb(text), xterm_rgb(tile)), 4.5)

    def test_theme_choices_match_the_themes_and_default_to_classic(self):
        spec = next(s for s in store.SPECS["look"] if s["key"] == "theme")
        self.assertEqual(set(spec["choices"]), set(m.THEMES))
        self.assertEqual(spec["default"], "Classic")
        self.assertEqual(store.defaults()["look"]["theme"], "Classic")

    def test_unknown_theme_names_fall_back_to_classic(self):
        for bad in ("Retro", "classic", "", 3, None, ["Neon"]):
            with self.subTest(value=bad):
                self.write_settings({"look": {"theme": bad}})
                self.assertEqual(store.load_settings(self.folder)["look"]["theme"], "Classic")

    def test_known_theme_name_is_kept(self):
        self.write_settings({"look": {"theme": "Ocean"}})
        self.assertEqual(store.load_settings(self.folder)["look"]["theme"], "Ocean")

    def test_bad_square_cells_and_zoom_values_are_replaced(self):
        self.write_settings({"look": {"square_cells": "yes", "zoom": "huge"}})
        loaded = store.load_settings(self.folder)["look"]
        self.assertTrue(loaded["square_cells"])
        self.assertEqual(loaded["zoom"], "normal")

    def test_theme_change_applies_at_once_and_is_saved(self):
        settings = store.defaults()
        screen = m.SettingsScreen(settings, self.folder)
        screen.handle_key("2")       # the look tab; its first row is the theme
        screen.handle_key("right")   # Classic -> Neon
        self.assertIs(m.ACTIVE_THEME, m.THEMES["Neon"])
        self.assertEqual(settings["look"]["theme"], "Neon")
        self.assertEqual(store.load_settings(self.folder)["look"]["theme"], "Neon")


class BoardFitTests(LookCase):

    def test_board_is_boxed_when_it_fits(self):
        game = make_board(9, 9, mines=[(0, 0)])
        with mock.patch("shutil.get_terminal_size", return_value=os.terminal_size((200, 50))):
            body = m.BoardScreen(game, 1, None).body("")
        self.assertTrue(body[0].startswith("+"), body[0])

    def test_board_is_unboxed_when_too_wide_for_the_terminal(self):
        game = make_board(16, 30, mines=[(0, 0)])
        with mock.patch.multiple(m, SQUARE_CELLS=True, ZOOM_LARGE=True), \
                mock.patch("shutil.get_terminal_size", return_value=os.terminal_size((80, 24))):
            body = m.BoardScreen(game, 1, None).body("")
        self.assertFalse(body[0].startswith("+"), body[0])
        self.assertTrue(body[0].lstrip().startswith("A"), body[0])


class ColourRenderTests(LookCase):

    def test_stripped_colour_render_equals_plain_in_every_combination(self):
        for name, square, zoom, reveal in itertools.product(
                m.THEMES, (True, False), (False, True), (False, True)):
            theme = m.THEMES[name]
            for game, cursor in itertools.product(mixed_games(), (None, (0, 0), (3, 4), (8, 8))):
                with self.subTest(theme=name, square=square, zoom=zoom, reveal=reveal, cursor=cursor):
                    with mock.patch.multiple(m, ACTIVE_THEME=theme, CURSOR_CODE=theme["cursor"],
                                             SQUARE_CELLS=square, ZOOM_LARGE=zoom):
                        with mock.patch.object(m, "USE_COLOR", True):
                            coloured = game.render(reveal=reveal, cursor=cursor)
                        with mock.patch.object(m, "USE_COLOR", False):
                            plain = game.render(reveal=reveal, cursor=cursor)
                    self.assertIn("\x1b[", coloured)
                    self.assertEqual(ANSI.sub("", coloured), plain)

    def test_each_theme_paints_its_squares_and_labels(self):
        game = mixed_games()[1]
        for name, theme in m.THEMES.items():
            with self.subTest(theme=name), mock.patch.multiple(
                    m, ACTIVE_THEME=theme, USE_COLOR=True, CURSOR_CODE="7"):
                coloured = game.render()
            self.assertIn(f"\x1b[{theme['hidden']}m■", coloured)
            self.assertIn(f"\x1b[{theme['empty']}m▪", coloured)
            self.assertIn(f"\x1b[{theme['label']}mA", coloured)


class PipedSmokeTests(LookCase):

    def run_piped(self, text):
        env = dict(os.environ)
        env[store.DATA_DIR_ENV] = self.folder
        return subprocess.run(
            [sys.executable, os.path.join(ROOT, "minesweeper.py")],
            input=text,
            capture_output=True,
            text=True,
            timeout=60,
            env=env,
        )

    def test_piped_game_exits_zero_without_escape_codes(self):
        result = self.run_piped("p\ne\nspace\nq\ny\nesc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Thanks for playing.", result.stdout)
        self.assertNotIn("\x1b", result.stdout)

    def test_piped_game_with_look_settings_exits_zero(self):
        self.write_settings({"look": {"theme": "Neon", "square_cells": False, "zoom": "large"}})
        result = self.run_piped("p\ne\nspace\nq\ny\nesc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Mines left", result.stdout)
        self.assertNotIn("\x1b", result.stdout)


if __name__ == "__main__":
    unittest.main()
