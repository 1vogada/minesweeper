#!/usr/bin/env python3
"""Console Minesweeper. Standard library only.

Menus: up/down move, enter selects, a letter runs that item at once, esc goes back.

In a game:
    arrow keys (or W A S D)   move the cursor
    space                     open the cell under the cursor
    f                         flag / unflag the cell
    r                         restart with a new board (asks first)
    q                         quit the game (asks first)

Rows are numbered from 0 at the left; columns are lettered A, B, C ... along
the top (AA, AB, ... after Z). Settings and best times are kept next to the
game in settings.json and save.json (see minesweeper_settings.py).
"""

import os
import random
import re
import shutil
import sys
import time

import minesweeper_settings as store

# Colour is on only when writing to a real terminal; set NO_COLOR to turn it off.
IS_TTY = sys.stdout.isatty()
COLOR_ALLOWED = IS_TTY and "NO_COLOR" not in os.environ
USE_COLOR = COLOR_ALLOWED
if IS_TTY and os.name == "nt":
    # Running a shell with a constant empty command is a known trick that switches on
    # ANSI escape handling in the Windows console. No user input reaches it.
    os.system("")


def show(text):
    """Draw a whole screen in place. The cursor goes home, each line is written over
    the old one (clearing its leftover characters), and anything below is cleared.
    Nothing is blanked first, so the screen does not flash on each update."""
    if IS_TTY:
        out = "\033[H" + "".join(line + "\033[K\n" for line in text.split("\n")) + "\033[J"
        sys.stdout.write(out)
        sys.stdout.flush()
    else:
        print(text)


# Colour themes: one dict per theme, holding SGR codes (the digits between ESC[ and m).
#   text    bold number text, dark on the pastel tiles (or black on neon)
#   tiles   background of the number tile for 1 to 8: one character, no padding
#   label   row numbers and column letters; the cursor's label adds reverse video
#   accent  menu titles and hotkey letters
#   flag    the F on a flagged cell
#   hidden  the small solid square on a cell not yet opened
#   empty   the faint square on an opened cell with no mines around it
#   cursor  the cursor cell's style: reverse video in every theme
# Every number tile is checked for contrast against its text in the tests.
THEMES = {
    "Classic": {
        "text": "1;38;5;234",
        "tiles": {1: "48;5;117", 2: "48;5;157", 3: "48;5;217", 4: "48;5;229",
                  5: "48;5;183", 6: "48;5;159", 7: "48;5;223", 8: "48;5;250"},
        "label": "1;36",
        "accent": "1;36",
        "flag": "1;33",
        "hidden": "38;5;245",
        "empty": "38;5;239",
        "cursor": "7",
    },
    "Neon": {
        "text": "1;38;5;16",
        "tiles": {1: "48;5;51", 2: "48;5;46", 3: "48;5;197", 4: "48;5;226",
                  5: "48;5;201", 6: "48;5;39", 7: "48;5;208", 8: "48;5;195"},
        "label": "1;38;5;201",
        "accent": "1;38;5;51",
        "flag": "1;38;5;226",
        "hidden": "38;5;61",
        "empty": "38;5;236",
        "cursor": "7;1",
    },
    # The next themes are copied from minitype's palettes, with tile colours chosen
    # so every number reads on its tile (checked in tests/test_style.py).
    "Ocean": {
        "text": "1;38;5;234",
        "tiles": {1: "48;5;81", 2: "48;5;79", 3: "48;5;221", 4: "48;5;203",
                  5: "48;5;138", 6: "48;5;117", 7: "48;5;115", 8: "48;5;222"},
        "label": "1;38;5;81",
        "accent": "1;38;5;81",
        "flag": "1;38;5;221",
        "hidden": "38;5;67",
        "empty": "38;5;67",
        "cursor": "7",
    },
    "Bamboo": {
        "text": "1;38;5;234",
        "tiles": {1: "48;5;149", 2: "48;5;113", 3: "48;5;186", 4: "48;5;167",
                  5: "48;5;138", 6: "48;5;150", 7: "48;5;151", 8: "48;5;187"},
        "label": "1;38;5;149",
        "accent": "1;38;5;149",
        "flag": "1;38;5;186",
        "hidden": "38;5;64",
        "empty": "38;5;64",
        "cursor": "7",
    },
    "Summit": {
        "text": "1;38;5;234",
        "tiles": {1: "48;5;231", 2: "48;5;145", 3: "48;5;188", 4: "48;5;203",
                  5: "48;5;138", 6: "48;5;255", 7: "48;5;245", 8: "48;5;249"},
        "label": "1;38;5;231",
        "accent": "1;38;5;231",
        "flag": "1;38;5;188",
        "hidden": "38;5;240",
        "empty": "38;5;240",
        "cursor": "7",
    },
    "Candy": {
        "text": "1;38;5;234",
        "tiles": {1: "48;5;217", 2: "48;5;223", 3: "48;5;229", 4: "48;5;158",
                  5: "48;5;153", 6: "48;5;183", 7: "48;5;159", 8: "48;5;225"},
        "label": "1;38;5;217",
        "accent": "1;38;5;217",
        "flag": "1;38;5;229",
        "hidden": "38;5;245",
        "empty": "38;5;239",
        "cursor": "7",
    },
    "Bubbly": {
        "text": "1;38;5;234",
        "tiles": {1: "48;5;225", 2: "48;5;158", 3: "48;5;229", 4: "48;5;217",
                  5: "48;5;153", 6: "48;5;183", 7: "48;5;223", 8: "48;5;159"},
        "label": "1;38;5;183",
        "accent": "1;38;5;183",
        "flag": "1;38;5;229",
        "hidden": "38;5;245",
        "empty": "38;5;239",
        "cursor": "7",
    },
    "Forest": {
        "text": "1;38;5;234",
        "tiles": {1: "48;5;114", 2: "48;5;180", 3: "48;5;108", 4: "48;5;222",
                  5: "48;5;137", 6: "48;5;150", 7: "48;5;143", 8: "48;5;216"},
        "label": "1;38;5;108",
        "accent": "1;38;5;114",
        "flag": "1;38;5;214",
        "hidden": "38;5;101",
        "empty": "38;5;240",
        "cursor": "7",
    },
}
# Set from the saved settings by apply_settings().
ACTIVE_THEME = THEMES["Classic"]
# Turn number highlights off (plain digits) without touching other colours.
NUMBER_STYLE = True


def number_code(n):
    """ANSI code for the number n on the board: bold dark text on its tile in the
    active theme, or '' when number style is off."""
    if not NUMBER_STYLE:
        return ""
    return ACTIVE_THEME["text"] + ";" + ACTIVE_THEME["tiles"][n]


def paint(text, code):
    """Wrap text in an ANSI colour code when colour is enabled."""
    if not USE_COLOR or not code:
        return text
    return f"\033[{code}m{text}\033[0m"


ANSI_CODE = re.compile(r"\x1b\[[0-9;]*m")
DIM = "2"         # footers and labels that are not selected
UNDERLINE_CURSOR = "4"
# The cursor on a number tile: a white tile, bold black text, underlined.
CURSOR_TILE = "1;4;38;5;16;48;5;231"

# Set from the saved settings by apply_settings().
CURSOR_CODE = "7"       # the block cursor's style; the theme's cursor code is used when block is chosen
FRAME_STYLE = "rounded"
SQUARE_CELLS = True     # two characters per cell, which looks square in a terminal
ZOOM_LARGE = False      # one more character per cell, for small screens

DIFFICULTIES = {
    "e": ("Beginner", 9, 9, 10),
    "m": ("Intermediate", 16, 16, 40),
    "h": ("Expert", 16, 30, 99),
}

HELP_LINE = "Arrows/WASD move   Space open   F flag   R restart   Q quit"
MAIN_FOOTER = "up/down move   enter select   q quit"
MENU_FOOTER = "up/down move   enter select   esc back"
SETTINGS_FOOTER = "up/down move   left/right change   enter select   tab switch tab   esc back"
MOVES = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
WASD = {"w": "up", "s": "down", "a": "left", "d": "right"}
WINDOWS_ARROWS = {"H": "up", "P": "down", "K": "left", "M": "right"}
ANSI_ARROWS = {"[A": "up", "[B": "down", "[C": "right", "[D": "left"}
# Words accepted in piped (line) mode, besides single letters.
LINE_WORDS = {"up": "up", "down": "down", "left": "left", "right": "right",
              "enter": "enter", "space": "space", "esc": "esc", "escape": "esc", "tab": "tab"}


def col_label(index):
    """0 -> 'A', 25 -> 'Z', 26 -> 'AA', ..."""
    label = ""
    index += 1
    while index > 0:
        index, rem = divmod(index - 1, 26)
        label = chr(ord("A") + rem) + label
    return label


# ----- keyboard input ---------------------------------------------------------
def _key_windows():
    import msvcrt
    ch = msvcrt.getwch()
    if ch in ("\x00", "\xe0"):  # arrow keys send a prefix, then a code
        return WINDOWS_ARROWS.get(msvcrt.getwch(), "")
    return _normalise_key(ch)


def _key_unix():
    import select
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = os.read(fd, 1).decode(errors="ignore")
        seq = ""
        if ch == "\x1b" and select.select([fd], [], [], 0.05)[0]:
            seq = os.read(fd, 2).decode(errors="ignore")
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    if not ch:
        raise EOFError
    if ch == "\x1b":
        if not seq:  # a lone Escape key
            return "esc"
        return ANSI_ARROWS.get(seq, "")
    return _normalise_key(ch)


def _key_from_line():
    """Fallback when input is not a terminal (e.g. piped): one key per line."""
    line = sys.stdin.readline()
    if not line:
        raise EOFError
    raw = line.rstrip("\r\n")
    token = raw.strip().lower()
    if raw == " " or token == "space":
        return "space"
    if token == "":
        return "enter"
    if token in LINE_WORDS:
        return LINE_WORDS[token]
    if token in WASD:
        return WASD[token]
    return token[0]


def _normalise_key(ch):
    if ch == "\x03":
        raise KeyboardInterrupt
    if ch in ("\r", "\n"):
        return "enter"
    if ch == " ":
        return "space"
    if ch == "\x1b":
        return "esc"
    if ch == "\t":
        return "tab"
    ch = ch.lower()
    return WASD.get(ch, ch)


def getkey():
    """Wait for one key. Returns 'up', 'down', 'left', 'right', 'space', 'enter',
    'esc', 'tab', or a lowercase letter. Returns '' for keys we don't use."""
    if not IS_TTY:
        return _key_from_line()
    if os.name == "nt":
        return _key_windows()
    return _key_unix()


# ----- game -------------------------------------------------------------------
HIDDEN_CHAR = "■"   # a cell not yet opened
EMPTY_CHAR = "▪"    # an opened cell with no mines around it
PLAIN_CHARS = ("#", ".")


def board_chars(encoding):
    """(hidden, empty) glyphs for the board, or the plain # and . when the output cannot show them."""
    try:
        f"{HIDDEN_CHAR}{EMPTY_CHAR}".encode(encoding or "ascii")
    except (UnicodeEncodeError, LookupError):
        return PLAIN_CHARS
    return (HIDDEN_CHAR, EMPTY_CHAR)


BOARD_CHARS = board_chars(getattr(sys.stdout, "encoding", None))


def label_width(rows):
    """Characters in the row-number column (the gap after it is added by the caller)."""
    return len(str(rows - 1))


def cell_width(cols):
    """Characters per board cell: 2 with square cells, 1 without, one more when zoomed.
    Never narrower than the column letters need, so AA and the like still line up."""
    base = (2 if SQUARE_CELLS else 1) + (1 if ZOOM_LARGE else 0)
    widest = len(col_label(cols - 1))
    return max(base, widest + 1 if widest > 1 else 1)


class Minesweeper:
    def __init__(self, rows, cols, mines, safe_first_click=True):
        self.rows = rows
        self.cols = cols
        self.mine_count = mines
        self.safe_first_click = safe_first_click
        self.mines = set()      # cells holding a mine (placed on first open)
        self.counts = {}        # (r, c) -> number of adjacent mines
        self.opened = set()
        self.flags = set()
        self.started = False
        self.exploded = None    # the mine that was hit, if any

    # ----- helpers -------------------------------------------------------
    def in_bounds(self, r, c):
        return 0 <= r < self.rows and 0 <= c < self.cols

    def neighbours(self, r, c):
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if (dr or dc) and self.in_bounds(r + dr, c + dc):
                    yield (r + dr, c + dc)

    def _safe_zone(self, r, c):
        """Cells kept free of mines on the first open: none when first-click safety is off."""
        if not self.safe_first_click:
            return set()
        zone = {(r, c)} | set(self.neighbours(r, c))
        if self.rows * self.cols - len(zone) < self.mine_count:  # tiny board: keep only the clicked cell
            zone = {(r, c)}
        return zone

    def place_mines(self, safe_r, safe_c):
        """Place mines at random, keeping the first clicked cell and its
        neighbours free so the first move can never lose (if that setting is on)."""
        safe = self._safe_zone(safe_r, safe_c)
        cells = [(r, c) for r in range(self.rows) for c in range(self.cols)
                 if (r, c) not in safe]
        self.mines = set(random.sample(cells, self.mine_count))
        for r in range(self.rows):
            for c in range(self.cols):
                self.counts[(r, c)] = sum(1 for n in self.neighbours(r, c)
                                          if n in self.mines)

    # ----- actions -------------------------------------------------------
    def open(self, r, c):
        """Open a cell. Returns False if it was a mine."""
        if (r, c) in self.flags or (r, c) in self.opened:
            return True
        if not self.started:
            self.place_mines(r, c)
            self.started = True
        if (r, c) in self.mines:
            self.exploded = (r, c)
            return False
        self._flood(r, c)
        return True

    def _flood(self, r, c):
        """Iterative flood fill: opening a zero cell opens its neighbours."""
        stack = [(r, c)]
        while stack:
            cell = stack.pop()
            if cell in self.opened or cell in self.flags:
                continue
            self.opened.add(cell)
            if self.counts[cell] == 0:
                stack.extend(n for n in self.neighbours(*cell)
                             if n not in self.opened)

    def toggle_flag(self, r, c):
        if (r, c) in self.opened:
            return
        if (r, c) in self.flags:
            self.flags.remove((r, c))
        else:
            self.flags.add((r, c))

    # ----- state ---------------------------------------------------------
    def won(self):
        return self.started and len(self.opened) == self.rows * self.cols - self.mine_count

    # ----- display -------------------------------------------------------
    def render(self, reveal=False, cursor=None):
        width = label_width(self.rows)
        cw = cell_width(self.cols)
        hidden_ch, empty_ch = BOARD_CHARS
        labels = [col_label(c) for c in range(self.cols)]
        label_code = ACTIVE_THEME["label"]
        cur_label_code = "7;" + label_code   # the cursor's column and row are reversed
        cur_r, cur_c = cursor if cursor else (None, None)
        header = " " * (width + 2) + "".join(
            " " * (cw - len(label)) + paint(label, cur_label_code if c == cur_c else label_code)
            for c, label in enumerate(labels))
        lines = [header]
        for r in range(self.rows):
            # Row numbers match the column letters; the cursor's row is reversed.
            row = paint(str(r).rjust(width), cur_label_code if r == cur_r else label_code) + "  "
            for c in range(self.cols):
                cell = (r, c)
                if reveal and cell in self.mines:
                    ch, code = "*", "31"
                elif cell in self.opened:
                    n = self.counts[cell]
                    if n == 0:
                        ch, code = empty_ch, ACTIVE_THEME["empty"]
                    else:
                        ch, code = str(n), number_code(n)
                elif cell in self.flags:
                    ch, code = "F", ACTIVE_THEME["flag"]
                else:
                    ch, code = hidden_ch, ACTIVE_THEME["hidden"]
                if cell == self.exploded:
                    ch, code = "X", "1;97;41"
                if cell == cursor:
                    if "48;" in code:
                        # A number tile: reverse video would swap its colours and make it
                        # vanish, so show it as a white tile with bold black text, underlined.
                        code = CURSOR_TILE
                    else:  # the cursor style (reverse video or underline)
                        code = CURSOR_CODE + (";" + code if code else "")
                row += " " * (cw - 1) + paint(ch, code)
            lines.append(row)
        return "\n".join(lines)


# ----- frames and screens -----------------------------------------------------
FRAME_CHARS = {
    "rounded": ("╭", "╮", "╰", "╯", "─", "│"),
    "square": ("┌", "┐", "└", "┘", "─", "│"),       # same as "line"
    "plain": ("+", "+", "+", "+", "-", "|"),         # same as "ascii"
    "line": ("┌", "┐", "└", "┘", "─", "│"),
    "double": ("╔", "╗", "╚", "╝", "═", "║"),
    "heavy": ("┏", "┓", "┗", "┛", "━", "┃"),
    "block": ("█", "█", "█", "█", "█", "█"),
    "thick": ("▛", "▜", "▙", "▟", "▀", "▌"),
    "ascii": ("+", "+", "+", "+", "-", "|"),
    "off": (" ", " ", " ", " ", " ", " "),           # invisible, keeps the layout
}


def frame_chars(style, encoding):
    """Border characters for style, or the plain ones when the output cannot show them."""
    chars = FRAME_CHARS.get(style, FRAME_CHARS["plain"])
    try:
        "".join(chars).encode(encoding or "ascii")
    except (UnicodeEncodeError, LookupError):
        return FRAME_CHARS["plain"]
    return chars


def visible_len(text):
    return len(ANSI_CODE.sub("", text))


def box(lines, title=""):
    """Wrap lines in a frame. The title, if any, sits in the top border."""
    tl, tr, bl, br, horiz, vert = frame_chars(FRAME_STYLE, getattr(sys.stdout, "encoding", None))
    width = max([visible_len(line) for line in lines] + [len(title) + 1])
    inner = width + 2
    if title:
        top = tl + horiz + " " + paint(title, ACTIVE_THEME["accent"]) + " " + horiz * (inner - len(title) - 3) + tr
    else:
        top = tl + horiz * inner + tr
    framed = [top]
    for line in lines:
        framed.append(vert + " " + line + " " * (width - visible_len(line)) + " " + vert)
    framed.append(bl + horiz * inner + br)
    return framed


def format_time(seconds):
    """Seconds as m:ss.ss, for example 0:42.10."""
    minutes, rest = divmod(round(seconds, 2), 60)
    return f"{int(minutes)}:{rest:05.2f}"


def parse_custom(text):
    """Turn 'width height mines' into (rows, cols, mines). Raises ValueError with a message."""
    parts = text.split()
    if len(parts) != 3:
        raise ValueError("Type three whole numbers: width height mines.")
    try:
        width, height, mines = (int(part) for part in parts)
    except ValueError:
        raise ValueError("Type three whole numbers: width height mines.") from None
    if not 5 <= width <= 30:
        raise ValueError("Width must be from 5 to 30.")
    if not 5 <= height <= 24:
        raise ValueError("Height must be from 5 to 24.")
    most = width * height - 9
    if not 1 <= mines <= most:
        raise ValueError(f"Mines must be from 1 to {most} on a {width} by {height} board.")
    return height, width, mines


def apply_settings(settings):
    """Copy the saved settings into the module globals the drawing code reads."""
    global NUMBER_STYLE, USE_COLOR, CURSOR_CODE, FRAME_STYLE, ACTIVE_THEME, SQUARE_CELLS, ZOOM_LARGE
    look = settings["look"]
    NUMBER_STYLE = look["number_colours"]
    USE_COLOR = COLOR_ALLOWED and look["colour"]
    ACTIVE_THEME = THEMES[look["theme"]]
    CURSOR_CODE = (ACTIVE_THEME["cursor"] if settings["game"]["cursor_style"] == "block"
                   else UNDERLINE_CURSOR)
    FRAME_STYLE = look["frame"]
    SQUARE_CELLS = look["square_cells"]
    ZOOM_LARGE = look["zoom"] == "large"


def _save_or_report(save, ok_message):
    try:
        save()
    except OSError as err:
        return f"Could not save: {err}"
    return ok_message


def win_message(key, seconds, settings, folder):
    took = format_time(seconds)
    try:
        result = store.record_win(settings, folder, key, seconds)
    except OSError as err:
        return f"You win in {took}. The time could not be saved: {err}"
    if result is None:
        return f"You cleared the board in {took}. You win!"
    new_best, best = result
    name = DIFFICULTIES[key][0]
    if new_best:
        return f"You win in {took}. New best time for {name}!"
    return f"You win in {took}. Best for {name} is {format_time(best)}."


# ----- screens ----------------------------------------------------------------
# Every full screen is a Screen. The base class does the layout and the drawing.
# A subclass supplies a title, a footer and body(), and overrides handle_key() when it
# takes keys. run() is the shared key loop, so each screen only says what it shows and
# what each key does.

CONTINUE = object()                         # handle_key() returns this to stay on the screen
NO_KEYS = ("n", "enter", "esc", "q", "r")   # keys that answer no to a yes/no question


class Screen:
    """Base for every full screen.

    draw() is the single entry point: body() gives the lines, frame() boxes them when the
    screen has a title, render() pins the footer to the bottom of the terminal, and show()
    writes the result in place. run() draws, reads one key, and passes it to handle_key();
    it returns whatever handle_key() returns when that is not CONTINUE."""

    title = None    # frame title; None draws the body without a frame
    footer = ""     # pinned footer text; "" for no footer

    def __init__(self):
        self.message = ""   # status line for the next draw; run() clears it after each draw

    # hooks for subclasses
    def body(self, message):
        """The lines inside the frame. message is the status line for this draw."""
        return []

    def handle_key(self, key):
        """React to one key. Return CONTINUE to stay on this screen, or the result to leave."""
        return CONTINUE

    def read(self):
        """The next input for run(). Screens that type text override this."""
        return getkey()

    # template steps
    def frame(self, body):
        return list(body) if self.title is None else box(body, self.title)

    def render(self, message=""):
        lines = self.frame(self.body(message))
        if not self.footer:
            return lines
        lines.append("")
        lines.append(paint(self.footer, DIM))
        if IS_TTY:
            spare = shutil.get_terminal_size((80, 24)).lines - 2 - len(lines)
            lines[-2:-2] = [""] * max(0, spare)
        return lines

    def draw(self, message=""):
        show("\n".join(self.render(message)))

    def run(self):
        while True:
            self.draw(self.message)
            self.message = ""
            result = self.handle_key(self.read())
            if result is not CONTINUE:
                return result


class Confirm(Screen):
    """A yes/no question shown over another screen. run() returns True only for 'y'."""

    def __init__(self, parent, question):
        super().__init__()
        self.parent = parent
        self.question = question

    def draw(self, message=""):
        self.parent.draw(self.question)

    def handle_key(self, key):
        if key == "y":
            return True
        if key in NO_KEYS:
            return False
        return CONTINUE


class BoardScreen(Screen):
    """The board with its status lines and key help. Not framed, no pinned footer."""

    def __init__(self, game, mines, cursor, help_line=HELP_LINE, reveal=False):
        super().__init__()
        self.game = game
        self.mines = mines
        self.cursor = cursor
        self.help_line = help_line
        self.reveal = reveal

    def body(self, message):
        board = self.game.render(reveal=self.reveal, cursor=self.cursor).split("\n")
        if max(visible_len(line) for line in board) + 4 <= shutil.get_terminal_size((80, 24)).columns:
            board = box(board)
        lines = list(board)
        lines.append(f"Mines left: {self.mines - len(self.game.flags)}")
        if self.cursor is not None:
            lines.append(f"Cursor: row {self.cursor[0]}, column {col_label(self.cursor[1])}")
        if message:
            lines.append(message)
        lines.append("")
        if self.help_line:
            lines.append(paint(self.help_line, DIM))
        return lines


class ResultScreen(BoardScreen):
    """The board after a game ends, with every mine shown. Enter goes back to the menu."""

    def __init__(self, game, mines, message):
        super().__init__(game, mines, None, "Enter back to the menu", reveal=True)
        self.message = message

    def handle_key(self, key):
        if key in ("enter", "space", "esc"):
            return None
        return CONTINUE


class CustomSizeScreen(Screen):
    """Ask for width, height and mines. run() returns (rows, cols, mines), or None for an empty line."""

    title = "Custom game"
    footer = "type the numbers, then enter"

    def body(self, message):
        lines = ["Type: width height mines",
                 "Width 5 to 30, height 5 to 24, mines 1 to width x height minus 9.",
                 "Example: 16 16 40", ""]
        if message:
            lines += [message, ""]
        lines.append("An empty line goes back.")
        return lines

    def read(self):
        return input("> ").strip()

    def handle_key(self, text):
        if not text:
            return None
        try:
            return parse_custom(text)
        except ValueError as err:
            self.message = str(err)
            return CONTINUE


class InfoScreen(Screen):
    """Text that stays up until esc, enter or q."""

    def handle_key(self, key):
        if key in ("esc", "enter", "q"):
            return None
        return CONTINUE


class BestTimesScreen(InfoScreen):
    title = "Best times"
    footer = "esc back"

    def __init__(self, settings, folder):
        super().__init__()
        if not settings["data"]["save_best_times"]:
            self.rows = ["Best times are not being saved.",
                         "Turn on save best times in Settings, data tab."]
        else:
            best = store.load_best_times(folder)
            self.rows = []
            for key, (name, _rows, _cols, _mines) in DIFFICULTIES.items():
                value = format_time(best[key]) if key in best else "--"
                self.rows.append(f"{name:<14}{value:>8}")
            self.rows += ["", "Custom games are not recorded."]

    def body(self, message):
        return list(self.rows)


class SettingsScreen(Screen):
    """The settings in three tabs. Every change is saved at once."""

    title = "Settings"
    footer = SETTINGS_FOOTER

    def __init__(self, settings, folder):
        super().__init__()
        self.settings = settings
        self.folder = folder
        self.tab = 0
        self.row = 0

    @property
    def section(self):
        return store.TABS[self.tab]

    def specs(self):
        return store.SPECS[self.section]

    def body(self, message):
        tabs = []
        for i, name in enumerate(store.TABS):
            if i == self.tab:
                tabs.append(paint(f"[{i + 1} {name}]", "7"))
            else:
                tabs.append(f" {i + 1} {name} ")
        specs = self.specs()
        lines = ["  ".join(tabs), ""]
        for i, spec in enumerate(specs):
            selected = i == self.row
            pointer = ">" if selected else " "
            label = f"{spec['label']:<24}"
            label = paint(label, "7") if selected else paint(label, DIM)
            lines.append(f"{pointer} {label} {self._value_text(spec)}")
        lines += ["", specs[self.row]["help"]]
        if message:
            lines += ["", message]
        return lines

    def _value_text(self, spec):
        if spec["kind"] == "action":
            return paint("enter runs it", DIM)
        value = self.settings[self.section][spec["key"]]
        if spec["kind"] == "flag":
            return "on" if value else "off"
        return value

    def handle_key(self, key):
        specs = self.specs()
        if key == "esc":
            return None
        if key == "up":
            self.row = (self.row - 1) % len(specs)
        elif key == "down":
            self.row = (self.row + 1) % len(specs)
        elif key in ("tab", "]"):
            self.tab, self.row = (self.tab + 1) % len(store.TABS), 0
        elif key == "[":
            self.tab, self.row = (self.tab - 1) % len(store.TABS), 0
        elif key in ("1", "2", "3") and int(key) <= len(store.TABS):
            self.tab, self.row = int(key) - 1, 0
        elif key in ("left", "right", "enter"):
            self.message = self.change(specs[self.row], key)
        return CONTINUE

    def change(self, spec, key):
        """Act on a left, right or enter key for one row. Returns a status message."""
        section = self.section
        if spec["kind"] == "action":
            if key != "enter":
                return ""
            if spec["key"] == "reset_best_times":
                if not Confirm(self, "Reset all best times (y/n)").run():
                    return ""
                return _save_or_report(lambda: store.save_best_times({}, self.folder),
                                       "Best times cleared.")
            if not Confirm(self, "Restore all settings to their defaults (y/n)").run():
                return ""
            self.settings.clear()
            self.settings.update(store.defaults())
            apply_settings(self.settings)
            return _save_or_report(lambda: store.save_settings(self.settings, self.folder),
                                   "Settings restored to their defaults.")
        current = self.settings[section][spec["key"]]
        if spec["kind"] == "flag":
            new = not current
        else:
            choices = spec["choices"]
            step = -1 if key == "left" else 1
            new = choices[(choices.index(current) + step) % len(choices)]
        self.settings[section][spec["key"]] = new
        apply_settings(self.settings)
        return _save_or_report(lambda: store.save_settings(self.settings, self.folder), "")


def settings_screen(settings, folder):
    """Browse the settings in tabs. Every change is saved at once."""
    SettingsScreen(settings, folder).run()


# ----- menus ------------------------------------------------------------------
class MenuItem:
    """One row of a menu: a hotkey, a label, a help line, and the value it returns."""

    def __init__(self, key, label, help_text, value):
        self.key = key
        self.label = label
        self.help_text = help_text
        self.value = value

    def row(self, selected):
        pointer = ">" if selected else " "
        label = paint(self.label, "7") if selected else paint(self.label, DIM)
        return f"{pointer} {paint(self.key, ACTIVE_THEME['accent'])}  {label}"


class Menu(Screen):
    """A list of MenuItems. Up and down move, enter picks, a hotkey picks at once.
    run() returns the chosen item's value, or None when esc is pressed."""

    def __init__(self, title, items, footer=MENU_FOOTER):
        super().__init__()
        self.title = title
        self.footer = footer
        self.items = items
        self.index = 0

    def body(self, message):
        lines = [item.row(i == self.index) for i, item in enumerate(self.items)]
        return lines + ["", self.items[self.index].help_text]

    def run(self):
        self.index = 0      # every visit starts at the top of the list
        return super().run()

    def handle_key(self, key):
        if key == "esc":
            return None
        if key == "up":
            self.index = (self.index - 1) % len(self.items)
        elif key == "down":
            self.index = (self.index + 1) % len(self.items)
        elif key == "enter":
            return self.items[self.index].value
        else:
            for item in self.items:
                if item.key == key:
                    return item.value
        return CONTINUE


def choose(title, items, footer):
    """Show a menu. Returns the chosen item's value, or None when esc is pressed."""
    return Menu(title, items, footer).run()


MAIN_ITEMS = [
    MenuItem("p", "Play", "Pick a difficulty and start a new board.", "play"),
    MenuItem("b", "Best times", "The fastest win for each difficulty.", "best"),
    MenuItem("t", "Settings", "Board, look and data options.", "settings"),
    MenuItem("q", "Quit", "Leave Minesweeper.", "quit"),
]


def difficulty_items():
    items = [MenuItem(key, name, f"{rows} rows, {cols} columns, {mines} mines.", key)
             for key, (name, rows, cols, mines) in DIFFICULTIES.items()]
    items.append(MenuItem("c", "Custom", "Choose the width, height and mines.", "c"))
    return items


class PlayMenu(Menu):
    """Pick a difficulty or Custom and play. Esc goes back to the main menu."""

    def __init__(self, settings, folder):
        super().__init__("Play", difficulty_items(), MENU_FOOTER)
        self.settings = settings
        self.folder = folder

    def run(self):
        while True:
            choice = super().run()
            if choice is None:
                return
            if choice == "c":
                size = custom_size()
                if size is not None:
                    run_game(*size, None, self.settings, self.folder)
            else:
                _name, rows, cols, mines = DIFFICULTIES[choice]
                run_game(rows, cols, mines, choice, self.settings, self.folder)


class MainMenu(Menu):
    """The main menu. It opens the other screens and returns when Quit is chosen."""

    def __init__(self, settings, folder):
        super().__init__("MINESWEEPER", MAIN_ITEMS, MAIN_FOOTER)
        self.settings = settings
        self.folder = folder

    def run(self):
        while True:
            choice = super().run()
            if choice == "quit":
                return
            if choice == "play":
                PlayMenu(self.settings, self.folder).run()
            elif choice == "best":
                BestTimesScreen(self.settings, self.folder).run()
            elif choice == "settings":
                SettingsScreen(self.settings, self.folder).run()


def custom_size():
    """Ask for width, height and mines. Returns (rows, cols, mines), or None for an empty line."""
    return CustomSizeScreen().run()


# ----- game -------------------------------------------------------------------
def play(rows, cols, mines, settings):
    """Play one game. Returns (outcome, seconds, game). outcome is 'won', 'lost' or 'quit'.
    seconds runs from the first open to the win, and is None unless the game was won."""
    options = settings["game"]
    help_line = HELP_LINE if options["hints"] else None
    game = Minesweeper(rows, cols, mines, safe_first_click=options["first_click_safety"])
    cur = [0, 0]  # cursor row and column
    message = ""
    started = None
    while True:
        board = BoardScreen(game, mines, tuple(cur), help_line)
        board.draw(message)
        message = ""
        key = getkey()
        if key in MOVES:
            dr, dc = MOVES[key]
            cur[0] = min(max(cur[0] + dr, 0), rows - 1)
            cur[1] = min(max(cur[1] + dc, 0), cols - 1)
        elif key == "f":
            if tuple(cur) in game.opened:
                message = "That cell is already open."
            else:
                game.toggle_flag(*cur)
        elif key == "space":
            cell = tuple(cur)
            if cell in game.flags:
                message = "That cell is flagged. Press F to remove the flag."
            else:
                if started is None:
                    started = time.monotonic()
                if not game.open(*cell):
                    return "lost", None, game
                if game.won():
                    return "won", time.monotonic() - started, game
        elif key == "q":
            if Confirm(board, "Quit this game? (y/n)").run():
                return "quit", None, game
        elif key == "r":
            if not options["confirm_restart"] or Confirm(board, "Restart with a new board? (y/n)").run():
                game = Minesweeper(rows, cols, mines, safe_first_click=options["first_click_safety"])
                cur = [0, 0]
                started = None
                message = "New board started."


def run_game(rows, cols, mines, key, settings, folder):
    """Play one game and show the result. key is the difficulty letter, or None for a custom game."""
    apply_settings(settings)
    outcome, seconds, game = play(rows, cols, mines, settings)
    if outcome == "quit":
        return
    if outcome == "lost":
        message = "BOOM! You hit a mine. Game over."
    else:
        message = win_message(key, seconds, settings, folder)
    ResultScreen(game, mines, message).run()


def main():
    folder = store.data_dir()
    settings = store.load_settings(folder)
    apply_settings(settings)
    MainMenu(settings, folder).run()
    print("Thanks for playing.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nBye!")
