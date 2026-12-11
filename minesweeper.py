#!/usr/bin/env python3
"""Console Minesweeper. Standard library only.

Pick a difficulty, then play with single keys:
    arrow keys (or W A S D)   move the cursor
    space                     open the cell under the cursor
    f                         flag / unflag the cell
    r                         restart with a new board (asks first)
    q                         quit (asks first)

Rows are numbered from 0 at the left; columns are lettered A, B, C ... along
the top (AA, AB, ... after Z).
"""

import os
import random
import sys

# Colour is on only when writing to a real terminal; set NO_COLOR to turn it off.
IS_TTY = sys.stdout.isatty()
USE_COLOR = IS_TTY and "NO_COLOR" not in os.environ
if IS_TTY and os.name == "nt":
    # Running a shell with a constant empty command is a known trick that switches on
    # ANSI escape handling in the Windows console. No user input reaches it.
    os.system("")


def clear_screen():
    """Clear the console so each turn's board replaces the last one."""
    if IS_TTY:
        print("\033[2J\033[H", end="", flush=True)


# Highlighted numbers on the board: bold black text on a bright background (a
# rainbow highlighter), and bold white on dark grey for 8. Black or white text on
# these backgrounds reads on both dark and light terminal themes.
NUMBER_COLORS = {
    1: "1;30;104",   # blue
    2: "1;30;102",   # green
    3: "1;30;101",   # red
    4: "1;30;103",   # yellow
    5: "1;30;105",   # magenta
    6: "1;30;106",   # cyan
    7: "1;30;107",   # white
    8: "1;97;100",   # grey background, bright white text
}
# Turn number highlights off (plain digits) without touching other colours.
NUMBER_STYLE = True


def number_code(n):
    """ANSI code for the number n on the board, or '' when number style is off."""
    return NUMBER_COLORS[n] if NUMBER_STYLE else ""


def paint(text, code):
    """Wrap text in an ANSI colour code when colour is enabled."""
    if not USE_COLOR or not code:
        return text
    return f"\033[{code}m{text}\033[0m"


DIFFICULTIES = {
    "e": ("Easy", 9, 9, 10),
    "m": ("Medium", 16, 16, 40),
    "h": ("Hard", 16, 30, 99),
}

HELP_LINE = "Arrows/WASD move   Space open   F flag   R restart   Q quit"
MOVES = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
WASD = {"w": "up", "s": "down", "a": "left", "d": "right"}
WINDOWS_ARROWS = {"H": "up", "P": "down", "K": "left", "M": "right"}
ANSI_ARROWS = {"[A": "up", "[B": "down", "[C": "right", "[D": "left"}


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
    if token in MOVES:
        return token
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
    ch = ch.lower()
    return WASD.get(ch, ch)


def getkey():
    """Wait for one key. Returns 'up', 'down', 'left', 'right', 'space',
    'enter', or a lowercase letter. Returns '' for keys we don't use."""
    if not IS_TTY:
        return _key_from_line()
    if os.name == "nt":
        return _key_windows()
    return _key_unix()


# ----- game -------------------------------------------------------------------
class Minesweeper:
    def __init__(self, rows, cols, mines):
        self.rows = rows
        self.cols = cols
        self.mine_count = mines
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

    def place_mines(self, safe_r, safe_c):
        """Place mines at random, keeping the first clicked cell and its
        neighbours free so the first move can never lose."""
        safe = {(safe_r, safe_c)} | set(self.neighbours(safe_r, safe_c))
        cells = [(r, c) for r in range(self.rows) for c in range(self.cols)
                 if (r, c) not in safe]
        if len(cells) < self.mine_count:  # tiny board: keep only the clicked cell
            safe = {(safe_r, safe_c)}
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
        width = len(str(self.rows - 1))
        labels = [col_label(c) for c in range(self.cols)]
        cw = max(2, max(len(label) for label in labels) + 1)
        cur_r, cur_c = cursor if cursor else (None, None)
        header = " " * (width + 2) + "".join(
            " " * (cw - len(label)) + paint(label, "7;1;36" if c == cur_c else "1;36")
            for c, label in enumerate(labels))
        lines = [header]
        for r in range(self.rows):
            row = paint(str(r).rjust(width), "90") + "  "
            for c in range(self.cols):
                cell = (r, c)
                if reveal and cell in self.mines:
                    ch, code = "*", "31"
                elif cell in self.opened:
                    n = self.counts[cell]
                    if n == 0:
                        ch, code = ".", "90"
                    else:
                        ch, code = str(n), number_code(n)
                elif cell in self.flags:
                    ch, code = "F", "1;33"
                else:
                    ch, code = "#", "37"
                if cell == self.exploded:
                    ch, code = "X", "1;97;41"
                if cell == cursor:  # reverse video marks the cursor
                    code = "7" + (";" + code if code else "")
                row += " " * (cw - 1) + paint(ch, code)
            lines.append(row)
        return "\n".join(lines)


def draw(game, cursor, mines, message="", reveal=False):
    clear_screen()
    print(game.render(reveal=reveal, cursor=cursor))
    print(f"Mines left: {mines - len(game.flags)}")
    if cursor is not None:
        print(f"Cursor: row {cursor[0]}, column {col_label(cursor[1])}")
    if message:
        print(message)
    print()
    print(HELP_LINE)


def confirm(game, cursor, mines, question):
    """Ask a yes/no question on the board. Returns True only for 'y'."""
    while True:
        draw(game, cursor, mines, question)
        key = getkey()
        if key == "y":
            return True
        if key in ("n", "enter", "q", "r"):
            return False


def ask_difficulty():
    print("Choose difficulty:")
    for key, (name, rows, cols, mines) in DIFFICULTIES.items():
        print(f"  [{key}] {name:<7} {rows}x{cols}, {mines} mines")
    while True:
        choice = input("> ").strip().lower()
        if choice in DIFFICULTIES:
            return DIFFICULTIES[choice][1:]
        print("Please type e, m or h.")


def play(rows, cols, mines):
    """Play one game. Returns 'quit' if the player quit, otherwise 'done'."""
    game = Minesweeper(rows, cols, mines)
    cur = [0, 0]  # cursor row and column
    message = ""
    while True:
        draw(game, tuple(cur), mines, message)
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
            elif not game.open(*cell):
                draw(game, None, mines, "BOOM! You hit a mine. Game over.", reveal=True)
                return "done"
            elif game.won():
                draw(game, None, mines, "You cleared the board. You win!", reveal=True)
                return "done"
        elif key == "q":
            if confirm(game, tuple(cur), mines, "Quit this game? (y/n)"):
                return "quit"
        elif key == "r":
            if confirm(game, tuple(cur), mines, "Restart with a new board? (y/n)"):
                game = Minesweeper(rows, cols, mines)
                cur = [0, 0]
                message = "New board started."


def main():
    print("=== MINESWEEPER ===\n")
    while True:
        rows, cols, mines = ask_difficulty()
        if play(rows, cols, mines) == "quit":
            break
        again = input("\nPlay again? [y/N] ").strip().lower()
        if again != "y":
            break
    print("Thanks for playing.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nBye!")
