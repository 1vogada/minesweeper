"""The screen is redrawn in place: no full clear, so it does not flash."""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import minesweeper as m  # noqa: E402


class RedrawTest(unittest.TestCase):
    def capture(self, text):
        buf = io.StringIO()
        with mock.patch.object(m, "IS_TTY", True), redirect_stdout(buf):
            m.show(text)
        return buf.getvalue()

    def test_no_full_clear(self):
        out = self.capture("one\ntwo")
        self.assertNotIn("\x1b[2J", out)  # the old full clear that caused the flash

    def test_homes_then_overwrites_each_line(self):
        out = self.capture("one\ntwo")
        self.assertTrue(out.startswith("\x1b[H"))
        self.assertIn("one\x1b[K\n", out)
        self.assertIn("two\x1b[K\n", out)
        self.assertTrue(out.endswith("\x1b[J"))  # clears anything left below

    def test_plain_output_when_not_a_terminal(self):
        buf = io.StringIO()
        with mock.patch.object(m, "IS_TTY", False), redirect_stdout(buf):
            m.show("one\ntwo")
        self.assertEqual(buf.getvalue(), "one\ntwo\n")


if __name__ == "__main__":
    unittest.main()
