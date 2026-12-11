"""Tests for the Screen base class and the concrete screens. Run from the repo root with:
    python -m unittest discover -s tests -v
"""

import contextlib
import io
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import minesweeper as m  # noqa: E402
import minesweeper_settings as store  # noqa: E402

ANSI = re.compile(r"\x1b\[[0-9;]*m")


class ScreenCase(unittest.TestCase):
    """Plain output, no colour, not a terminal. Tests that need a terminal patch IS_TTY."""

    def setUp(self):
        patch = mock.patch.multiple(m, IS_TTY=False, USE_COLOR=False, NUMBER_STYLE=True,
                                    CURSOR_CODE="7", FRAME_STYLE="rounded",
                                    ACTIVE_THEME=m.THEMES["Classic"], SQUARE_CELLS=True,
                                    ZOOM_LARGE=False, BOARD_CHARS=("■", "▪"))
        patch.start()
        self.addCleanup(patch.stop)
        self.folder = tempfile.mkdtemp(prefix="minesweeper-screens-")
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def drawn(self, screen, message=""):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            screen.draw(message)
        return buf.getvalue()

    def keys(self, *values):
        return mock.patch.object(m, "getkey", side_effect=list(values))

    def run_quietly(self, fn):
        with contextlib.redirect_stdout(io.StringIO()):
            return fn()


class RecordingScreen(m.Screen):
    title = "Log"
    footer = "keys"

    def __init__(self, log):
        super().__init__()
        self.log = log

    def body(self, message):
        self.log.append(("body", message))
        return ["line"]

    def frame(self, body):
        self.log.append(("frame", list(body)))
        return super().frame(body)

    def handle_key(self, key):
        self.log.append(("key", key))
        return "done" if key == "x" else m.CONTINUE


class BaseScreenTests(ScreenCase):

    def test_draw_runs_body_then_frame_then_show(self):
        log = []
        with mock.patch.object(m, "show") as show:
            RecordingScreen(log).draw("hi")
        self.assertEqual(log, [("body", "hi"), ("frame", ["line"])])
        text = show.call_args[0][0]
        self.assertIn("Log", text)
        self.assertTrue(text.endswith("\nkeys"), text)

    def test_run_redraws_after_each_key_until_a_result(self):
        log = []
        with self.keys("a", "x"):
            result = self.run_quietly(RecordingScreen(log).run)
        self.assertEqual(result, "done")
        self.assertEqual([entry for entry in log if entry[0] == "key"],
                         [("key", "a"), ("key", "x")])
        self.assertEqual(log[0], ("body", ""))
        self.assertEqual(log[3], ("body", ""))  # drawn again after the first key

    def test_message_is_shown_once_then_cleared(self):
        log = []
        screen = RecordingScreen(log)
        screen.message = "saved"
        with self.keys("a", "x"):
            self.run_quietly(screen.run)
        self.assertEqual([msg for kind, msg in log if kind == "body"], ["saved", ""])

    def test_plain_output_when_not_a_terminal(self):
        class Plain(m.Screen):
            footer = "keys"

            def body(self, message):
                return ["one", "two"]

        self.assertEqual(self.drawn(Plain()), "one\ntwo\n\nkeys\n")
        self.assertNotIn("\x1b", self.drawn(Plain()))


class InPlaceTests(ScreenCase):

    def setUp(self):
        super().setUp()
        patch = mock.patch.object(m, "IS_TTY", True)
        patch.start()
        self.addCleanup(patch.stop)

    def test_show_writes_the_in_place_sequence(self):
        class Two(m.Screen):
            def body(self, message):
                return ["one", "two"]

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            Two().draw()
        text = buf.getvalue()
        self.assertTrue(text.startswith("\x1b[H"))
        self.assertIn("one\x1b[K\n", text)
        self.assertIn("two\x1b[K\n", text)
        self.assertTrue(text.endswith("\x1b[J"))
        self.assertNotIn("\x1b[2J", text)

    def test_footer_is_pinned_to_the_bottom_of_the_terminal(self):
        class Footed(m.Screen):
            footer = "bottom"

            def body(self, message):
                return ["one"]

        with mock.patch("shutil.get_terminal_size", return_value=os.terminal_size((40, 10))):
            lines = Footed().render()
        self.assertEqual(len(lines), 8)  # fills the 10 rows, leaving two free
        self.assertEqual(lines[-1], "bottom")


class MenuTests(ScreenCase):

    def test_hotkey_picks_an_item_at_once(self):
        with self.keys("b"):
            self.assertEqual(self.run_quietly(lambda: m.choose("T", m.MAIN_ITEMS, "f")), "best")

    def test_arrows_then_enter_pick_an_item(self):
        with self.keys("down", "down", "enter"):
            self.assertEqual(self.run_quietly(lambda: m.choose("T", m.MAIN_ITEMS, "f")), "settings")

    def test_esc_leaves_with_none(self):
        with self.keys("esc"):
            self.assertIsNone(self.run_quietly(lambda: m.choose("T", m.MAIN_ITEMS, "f")))

    def test_body_marks_the_selected_row_and_shows_its_help(self):
        menu = m.Menu("T", m.MAIN_ITEMS, "f")
        menu.index = 1
        body = menu.body("")
        self.assertEqual(body[1], "> b  Best times")
        self.assertEqual(body[0], "  p  Play")
        self.assertEqual(body[-1], "The fastest win for each difficulty.")

    def test_play_menu_returns_to_main_on_esc(self):
        with self.keys("esc"):
            self.assertIsNone(self.run_quietly(
                m.PlayMenu(store.defaults(), self.folder).run))

    def test_main_menu_returns_on_quit(self):
        with self.keys("q"):
            self.assertIsNone(self.run_quietly(
                m.MainMenu(store.defaults(), self.folder).run))


class SettingsScreenTests(ScreenCase):

    def test_body_shows_the_tab_and_the_selected_row(self):
        body = m.SettingsScreen(store.defaults(), self.folder).body("")
        self.assertTrue(body[0].startswith("[1 game]"))
        self.assertTrue(body[2].startswith("> first-click safety"))
        self.assertTrue(body[2].endswith(" on"))

    def test_tab_key_switches_section(self):
        screen = m.SettingsScreen(store.defaults(), self.folder)
        screen.handle_key("tab")
        self.assertEqual(screen.section, "look")
        self.assertEqual((screen.tab, screen.row), (1, 0))

    def test_enter_toggles_a_flag_and_saves_it(self):
        settings = store.defaults()
        with self.keys("enter", "esc"):
            self.run_quietly(m.SettingsScreen(settings, self.folder).run)
        self.assertFalse(settings["game"]["first_click_safety"])
        self.assertFalse(store.load_settings(self.folder)["game"]["first_click_safety"])


class InfoScreenTests(ScreenCase):

    def test_best_times_list_each_difficulty(self):
        store.save_best_times({"e": 12.5}, self.folder)
        body = m.BestTimesScreen(store.defaults(), self.folder).body("")
        self.assertTrue(body[0].startswith("Beginner") and body[0].endswith("0:12.50"))
        self.assertTrue(body[1].startswith("Intermediate") and body[1].endswith("--"))
        self.assertEqual(body[-1], "Custom games are not recorded.")

    def test_saving_off_says_so(self):
        settings = store.defaults()
        settings["data"]["save_best_times"] = False
        body = m.BestTimesScreen(settings, self.folder).body("")
        self.assertIn("not being saved", body[0])

    def test_esc_enter_and_q_leave_other_keys_stay(self):
        screen = m.BestTimesScreen(store.defaults(), self.folder)
        self.assertIsNone(screen.handle_key("esc"))
        self.assertIsNone(screen.handle_key("q"))
        self.assertEqual(screen.handle_key("x"), m.CONTINUE)


class BoardScreenTests(ScreenCase):

    def test_status_lines_and_help_line(self):
        game = m.Minesweeper(9, 9, 10)
        game.flags.add((0, 0))
        lines = m.BoardScreen(game, 10, (0, 0)).render("hello")
        self.assertIn("Mines left: 9", lines)
        self.assertIn("Cursor: row 0, column A", lines)
        self.assertIn("hello", lines)
        self.assertEqual(lines[-1], m.HELP_LINE)

    def test_no_cursor_and_no_help_line(self):
        lines = m.BoardScreen(m.Minesweeper(9, 9, 10), 10, None, help_line=None).render("")
        self.assertFalse(any(line.startswith("Cursor:") for line in lines))
        self.assertEqual(lines[-1], "")

    def test_result_screen_enter_goes_back_to_menu(self):
        screen = m.ResultScreen(m.Minesweeper(9, 9, 10), 10, "BOOM! You hit a mine. Game over.")
        self.assertIn("Enter back to the menu", screen.render(screen.message))
        self.assertIsNone(screen.handle_key("enter"))
        self.assertEqual(screen.handle_key("q"), m.CONTINUE)


class ConfirmScreenTests(ScreenCase):

    def board(self):
        return m.BoardScreen(m.Minesweeper(9, 9, 10), 10, (0, 0))

    def test_y_is_yes_and_no_keys_are_no(self):
        with self.keys("y"):
            self.assertTrue(self.run_quietly(m.Confirm(self.board(), "Quit? (y/n)").run))
        with self.keys("n"):
            self.assertFalse(self.run_quietly(m.Confirm(self.board(), "Quit? (y/n)").run))

    def test_other_keys_ask_again_and_the_question_is_drawn(self):
        buf = io.StringIO()
        with self.keys("z", "y"), contextlib.redirect_stdout(buf):
            self.assertTrue(m.Confirm(self.board(), "Quit? (y/n)").run())
        self.assertEqual(buf.getvalue().count("Quit? (y/n)"), 2)


class CustomSizeScreenTests(ScreenCase):

    def test_error_is_shown_on_the_next_draw(self):
        screen = m.CustomSizeScreen()
        self.assertEqual(screen.handle_key("5 5 99"), m.CONTINUE)
        self.assertTrue(any("Mines must be from 1 to 16" in line
                            for line in screen.body(screen.message)))

    def test_valid_size_is_returned(self):
        self.assertEqual(m.CustomSizeScreen().handle_key("16 16 40"), (16, 16, 40))

    def test_empty_line_goes_back(self):
        self.assertIsNone(m.CustomSizeScreen().handle_key(""))

    def test_reads_a_typed_line(self):
        with mock.patch("builtins.input", return_value="  5 5 3 "):
            self.assertEqual(m.CustomSizeScreen().read(), "5 5 3")


if __name__ == "__main__":
    unittest.main()
