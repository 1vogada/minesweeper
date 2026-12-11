"""Tests for the menus, settings, custom sizes and best times. Run from the repo root with:
    python -m unittest discover -s tests -v
Settings and save files go to a temporary folder, never the repo folder.
"""

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import minesweeper  # noqa: E402
import minesweeper_settings as store  # noqa: E402

ANSI = re.compile(r"\x1b\[[0-9;]*m")


class TempFolderTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="minesweeper-test-")
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        env = mock.patch.dict(os.environ, {store.DATA_DIR_ENV: self.folder})
        env.start()
        self.addCleanup(env.stop)

    def settings_path(self):
        return os.path.join(self.folder, store.SETTINGS_FILE)

    def save_path(self):
        return os.path.join(self.folder, store.SAVE_FILE)

    def restore_globals(self):
        """Patch the drawing globals so apply_settings() changes are undone after the test."""
        patch = mock.patch.multiple(minesweeper, NUMBER_STYLE=True, USE_COLOR=False,
                                    CURSOR_CODE="7", FRAME_STYLE="rounded", COLOR_ALLOWED=True,
                                    ACTIVE_THEME=minesweeper.THEMES["Classic"], SQUARE_CELLS=True,
                                    ZOOM_LARGE=False, BOARD_CHARS=("■", "▪"))
        patch.start()
        self.addCleanup(patch.stop)


class SettingsStoreTests(TempFolderTest):

    def test_defaults(self):
        expected = {
            "game": {"first_click_safety": True, "confirm_restart": True,
                     "cursor_style": "block", "hints": True},
            "look": {"theme": "Classic", "square_cells": True, "zoom": "normal",
                     "number_colours": True, "frame": "rounded", "colour": True},
            "data": {"save_best_times": True},
        }
        self.assertEqual(store.defaults(), expected)
        self.assertEqual(store.load_settings(self.folder), expected)

    def test_save_load_round_trip(self):
        settings = store.defaults()
        settings["game"]["hints"] = False
        settings["game"]["cursor_style"] = "underline"
        settings["look"]["frame"] = "square"
        settings["data"]["save_best_times"] = False
        store.save_settings(settings, self.folder)
        self.assertTrue(os.path.exists(self.settings_path()))
        self.assertFalse(os.path.exists(self.settings_path() + ".tmp"))
        self.assertEqual(store.load_settings(self.folder), settings)

    def test_corrupt_file_falls_back_to_defaults(self):
        for text in ("{not json", "[1, 2, 3]", '"just a string"', ""):
            with self.subTest(text=text):
                with open(self.settings_path(), "w", encoding="utf-8") as handle:
                    handle.write(text)
                self.assertEqual(store.load_settings(self.folder), store.defaults())

    def test_invalid_values_are_rejected_one_by_one(self):
        bad = {
            "game": {"cursor_style": "beam", "hints": "yes", "confirm_restart": False},
            "look": {"frame": "round", "colour": 1, "number_colours": False},
        }
        with open(self.settings_path(), "w", encoding="utf-8") as handle:
            json.dump(bad, handle)
        loaded = store.load_settings(self.folder)
        self.assertEqual(loaded["game"]["cursor_style"], "block")
        self.assertTrue(loaded["game"]["hints"])
        self.assertFalse(loaded["game"]["confirm_restart"])  # valid, so kept
        self.assertEqual(loaded["look"]["frame"], "rounded")
        self.assertTrue(loaded["look"]["colour"])
        self.assertFalse(loaded["look"]["number_colours"])

    def test_action_names_are_not_stored(self):
        store.save_settings(store.defaults(), self.folder)
        with open(self.settings_path(), encoding="utf-8") as handle:
            text = handle.read()
        self.assertNotIn("reset_", text)

    def test_data_dir_uses_environment_variable(self):
        target = os.path.join(self.folder, "nested", "dir")
        with mock.patch.dict(os.environ, {store.DATA_DIR_ENV: target}):
            self.assertEqual(store.data_dir(), target)
        self.assertTrue(os.path.isdir(target))


class CustomSizeTests(unittest.TestCase):

    def test_valid_sizes(self):
        self.assertEqual(minesweeper.parse_custom("5 5 16"), (5, 5, 16))
        self.assertEqual(minesweeper.parse_custom("16 16 40"), (16, 16, 40))
        self.assertEqual(minesweeper.parse_custom("30 16 99"), (16, 30, 99))  # width 30, height 16
        self.assertEqual(minesweeper.parse_custom("30 24 1"), (24, 30, 1))

    def test_invalid_sizes(self):
        cases = {
            "4 5 1": "Width",
            "31 5 1": "Width",
            "5 4 1": "Height",
            "5 25 1": "Height",
            "5 5 0": "Mines",
            "5 5 17": "Mines",
            "5 5": "three",
            "a b c": "three",
            "": "three",
        }
        for text, word in cases.items():
            with self.subTest(text=text):
                with self.assertRaises(ValueError) as caught:
                    minesweeper.parse_custom(text)
                self.assertIn(word, str(caught.exception))


class BestTimeTests(TempFolderTest):

    def test_nothing_recorded_when_setting_off(self):
        settings = store.defaults()
        settings["data"]["save_best_times"] = False
        self.assertIsNone(store.record_win(settings, self.folder, "e", 12.5))
        self.assertFalse(os.path.exists(self.save_path()))

    def test_custom_games_are_not_recorded(self):
        self.assertIsNone(store.record_win(store.defaults(), self.folder, None, 12.5))
        self.assertFalse(os.path.exists(self.save_path()))

    def test_first_win_then_faster_and_slower(self):
        settings = store.defaults()
        self.assertEqual(store.record_win(settings, self.folder, "e", 12.5), (True, 12.5))
        self.assertEqual(store.record_win(settings, self.folder, "e", 20.0), (False, 12.5))
        self.assertEqual(store.record_win(settings, self.folder, "e", 10.0), (True, 10.0))
        self.assertEqual(store.load_best_times(self.folder), {"e": 10.0})

    def test_run_game_records_only_a_win(self):
        self.restore_globals()
        game = minesweeper.Minesweeper(9, 9, 10)
        with contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(minesweeper, "getkey", return_value="enter"):
            with mock.patch.object(minesweeper, "play", return_value=("lost", None, game)):
                minesweeper.run_game(9, 9, 10, "e", store.defaults(), self.folder)
            self.assertFalse(os.path.exists(self.save_path()), "a loss must not be recorded")

            with mock.patch.object(minesweeper, "play", return_value=("won", 7.25, game)):
                minesweeper.run_game(9, 9, 10, "e", store.defaults(), self.folder)
            self.assertEqual(store.load_best_times(self.folder), {"e": 7.25})

            with mock.patch.object(minesweeper, "play", return_value=("won", 1.0, game)):
                minesweeper.run_game(5, 5, 3, None, store.defaults(), self.folder)
            self.assertEqual(store.load_best_times(self.folder), {"e": 7.25},
                             "a custom win must not be recorded")

    def test_run_game_setting_off_no_record(self):
        self.restore_globals()
        settings = store.defaults()
        settings["data"]["save_best_times"] = False
        game = minesweeper.Minesweeper(9, 9, 10)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(minesweeper, "getkey", return_value="enter"), \
                mock.patch.object(minesweeper, "play", return_value=("won", 3.0, game)):
            minesweeper.run_game(9, 9, 10, "e", settings, self.folder)
        self.assertFalse(os.path.exists(self.save_path()))
        self.assertIn("You cleared the board in 0:03.00", ANSI.sub("", out.getvalue()))

    def test_new_best_message(self):
        self.restore_globals()
        game = minesweeper.Minesweeper(9, 9, 10)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(minesweeper, "getkey", return_value="enter"), \
                mock.patch.object(minesweeper, "play", return_value=("won", 65.5, game)):
            minesweeper.run_game(9, 9, 10, "e", store.defaults(), self.folder)
        self.assertIn("New best time for Beginner!", out.getvalue())
        self.assertEqual(store.load_best_times(self.folder), {"e": 65.5})


class MenuKeyTests(TempFolderTest):

    def run_settings(self, keys):
        self.restore_globals()
        settings = store.load_settings(self.folder)
        with contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(minesweeper, "getkey", side_effect=list(keys)):
            minesweeper.settings_screen(settings, self.folder)
        return settings

    def test_flag_toggles_and_saves(self):
        settings = self.run_settings(["enter", "esc"])
        self.assertFalse(settings["game"]["first_click_safety"])
        self.assertFalse(store.load_settings(self.folder)["game"]["first_click_safety"])

    def test_choice_cycles_forward_and_back_with_wrap(self):
        # game tab, row 2 is cursor style: block -> right -> underline -> left -> block -> left -> underline
        settings = self.run_settings(["down", "down", "right", "left", "left", "esc"])
        self.assertEqual(settings["game"]["cursor_style"], "underline")
        self.assertEqual(store.load_settings(self.folder)["game"]["cursor_style"], "underline")

    def test_reset_settings_needs_yes(self):
        settings = store.defaults()
        settings["game"]["hints"] = False
        store.save_settings(settings, self.folder)
        # data tab (3), down twice to reset settings, enter, answer n
        kept = self.run_settings(["3", "down", "down", "enter", "n", "esc"])
        self.assertFalse(kept["game"]["hints"])
        reset = self.run_settings(["3", "down", "down", "enter", "y", "esc"])
        self.assertEqual(reset, store.defaults())
        self.assertEqual(store.load_settings(self.folder), store.defaults())

    def test_reset_best_times_needs_yes(self):
        store.save_best_times({"e": 9.0}, self.folder)
        self.run_settings(["3", "down", "enter", "n", "esc"])
        self.assertEqual(store.load_best_times(self.folder), {"e": 9.0})
        self.run_settings(["3", "down", "enter", "y", "esc"])
        self.assertEqual(store.load_best_times(self.folder), {})

    def test_hotkey_runs_item_at_once(self):
        with contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(minesweeper, "getkey", return_value="t"):
            self.assertEqual(minesweeper.choose("MINESWEEPER", minesweeper.MAIN_ITEMS, "x"), "settings")

    def test_esc_returns_none_from_menu(self):
        with contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(minesweeper, "getkey", return_value="esc"):
            self.assertIsNone(minesweeper.choose("Play", minesweeper.difficulty_items(), "x"))

    def test_line_mode_words(self):
        keys = ["esc", "escape", "enter", "up", "down", "tab", "space", "Enter", "y"]
        with mock.patch.object(minesweeper, "IS_TTY", False), \
                mock.patch("sys.stdin", io.StringIO("\n".join(keys) + "\n")):
            got = [minesweeper.getkey() for _ in keys]
        self.assertEqual(got, ["esc", "esc", "enter", "up", "down", "tab", "space", "enter", "y"])

    def test_custom_size_rejected_then_empty_line_goes_back(self):
        self.restore_globals()
        with contextlib.redirect_stdout(io.StringIO()), \
                mock.patch("builtins.input", side_effect=["5 5 99", ""]):
            self.assertIsNone(minesweeper.custom_size())


class RenderingTests(unittest.TestCase):

    def setUp(self):
        patch = mock.patch.multiple(minesweeper, NUMBER_STYLE=True, USE_COLOR=True,
                                    CURSOR_CODE="7", FRAME_STYLE="rounded",
                                    ACTIVE_THEME=minesweeper.THEMES["Classic"], SQUARE_CELLS=True,
                                    ZOOM_LARGE=False, BOARD_CHARS=("■", "▪"))
        patch.start()
        self.addCleanup(patch.stop)

    def test_cursor_block_and_underline(self):
        game = minesweeper.Minesweeper(9, 9, 10)
        with mock.patch.multiple(minesweeper, ACTIVE_THEME=minesweeper.THEMES["Classic"],
                                 BOARD_CHARS=("■", "▪")):
            with mock.patch.object(minesweeper, "CURSOR_CODE", "7"):
                self.assertIn("\x1b[7;38;5;245m■", game.render(cursor=(0, 0)))
            with mock.patch.object(minesweeper, "CURSOR_CODE", "4"):
                self.assertIn("\x1b[4;38;5;245m■", game.render(cursor=(0, 0)))

    def test_frame_falls_back_to_plain(self):
        self.assertEqual(minesweeper.frame_chars("rounded", "utf-8")[0], "╭")
        self.assertEqual(minesweeper.frame_chars("rounded", "cp1252"), minesweeper.FRAME_CHARS["plain"])
        self.assertEqual(minesweeper.frame_chars("square", "cp437")[0], "┌")
        self.assertEqual(minesweeper.frame_chars("rounded", "cp437"), minesweeper.FRAME_CHARS["plain"])
        self.assertEqual(minesweeper.frame_chars("plain", "utf-8"), minesweeper.FRAME_CHARS["plain"])

    def test_box_lines_have_equal_width(self):
        with mock.patch.object(minesweeper, "USE_COLOR", False), \
                mock.patch.object(minesweeper, "FRAME_STYLE", "plain"):
            lines = minesweeper.box(["short", "a longer line here"], "Title")
        self.assertEqual(len({len(line) for line in lines}), 1)
        self.assertTrue(lines[0].startswith("+- Title -"))

    def test_apply_settings_colour_off_means_no_codes(self):
        patch = mock.patch.multiple(minesweeper, COLOR_ALLOWED=True)
        patch.start()
        self.addCleanup(patch.stop)
        settings = store.defaults()
        settings["look"]["colour"] = False
        settings["look"]["number_colours"] = False
        settings["game"]["cursor_style"] = "underline"
        settings["look"]["frame"] = "square"
        minesweeper.apply_settings(settings)
        self.assertFalse(minesweeper.USE_COLOR)
        self.assertFalse(minesweeper.NUMBER_STYLE)
        self.assertEqual(minesweeper.CURSOR_CODE, "4")
        self.assertEqual(minesweeper.FRAME_STYLE, "square")

    def test_first_click_safety_off_allows_mine_on_first_open(self):
        game = minesweeper.Minesweeper(5, 5, 24, safe_first_click=False)
        game.place_mines(2, 2)
        self.assertIn((2, 2), game.mines)
        safe = minesweeper.Minesweeper(9, 9, 10)
        safe.place_mines(4, 4)
        self.assertNotIn((4, 4), safe.mines)
        for n in safe.neighbours(4, 4):
            self.assertNotIn(n, safe.mines)


class PipedSmokeTests(TempFolderTest):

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

    def test_play_and_quit_without_escape_codes(self):
        result = self.run_piped("p\ne\nspace\nq\ny\nesc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Mines left", result.stdout)
        self.assertIn("Quit this game", result.stdout)
        self.assertIn("Thanks for playing.", result.stdout)
        self.assertNotIn("\x1b", result.stdout)

    def test_enter_word_selects_in_line_mode(self):
        result = self.run_piped("enter\nenter\nq\ny\nesc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Mines left", result.stdout)
        self.assertIn("Thanks for playing.", result.stdout)

    def test_settings_change_is_saved_in_piped_mode(self):
        result = self.run_piped("t\nenter\nesc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("\x1b", result.stdout)
        with open(self.settings_path(), encoding="utf-8") as handle:
            saved = json.load(handle)
        self.assertFalse(saved["game"]["first_click_safety"])

    def test_custom_size_error_then_back(self):
        result = self.run_piped("p\nc\n5 5 99\n\nesc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Mines must be from 1 to 16", result.stdout)
        self.assertIn("Thanks for playing.", result.stdout)

    def test_best_times_screen_piped(self):
        store.save_best_times({"e": 12.5}, self.folder)
        result = self.run_piped("b\nesc\nq\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0:12.50", result.stdout)
        self.assertNotIn("\x1b", result.stdout)


if __name__ == "__main__":
    unittest.main()
