"""Settings and saved data for the console Minesweeper. Standard library only.

Two JSON files live in the data folder:
    settings.json   the options chosen on the Settings screen
    save.json       the best winning time for each difficulty

The data folder is MINESWEEPER_DATA_DIR when that variable is set. Otherwise it is
the folder that holds minesweeper.py, if that folder is writable, or else
%LOCALAPPDATA%\\minesweeper (~/.local/share/minesweeper where LOCALAPPDATA is unset).
"""

import json
import os
import tempfile

SETTINGS_FILE = "settings.json"
SAVE_FILE = "save.json"
DATA_DIR_ENV = "MINESWEEPER_DATA_DIR"
BEST_KEYS = ("e", "m", "h")  # the standard difficulties; custom games are not recorded

# Each setting has a kind: "flag" (on/off), "choice" (one of choices) or "action"
# (a row that runs something; actions are never stored).
SPECS = {
    "game": (
        {"key": "first_click_safety", "label": "first-click safety", "kind": "flag", "default": True,
         "help": "On: the first cell you open and its neighbours are never mines. "
                 "Off: the first click can hit a mine."},
        {"key": "confirm_restart", "label": "confirm before restart", "kind": "flag", "default": True,
         "help": "On: R asks y/n first. Off: R starts a new board at once."},
        {"key": "cursor_style", "label": "cursor style", "kind": "choice",
         "choices": ("block", "underline"), "default": "block",
         "help": "block: reverse video on the cursor cell. underline: underlined cursor cell."},
        {"key": "hints", "label": "hints", "kind": "flag", "default": True,
         "help": "Show the key help line under the board."},
    ),
    "look": (
        {"key": "theme", "label": "theme", "kind": "choice",
         "choices": ("Classic", "Neon", "Ocean", "Forest", "Bamboo", "Summit",
                     "Candy", "Bubbly"), "default": "Classic",
         "help": "Colours for numbers, labels, flag, squares and menus."},
        {"key": "square_cells", "label": "square cells", "kind": "flag", "default": True,
         "help": "On: two columns per cell, which looks square. Off: one, compact."},
        {"key": "zoom", "label": "zoom", "kind": "choice",
         "choices": ("normal", "large"), "default": "normal",
         "help": "large adds one column per cell, for small screens."},
        {"key": "number_colours", "label": "number colours", "kind": "flag", "default": True,
         "help": "Colour the numbers 1 to 8 on the board."},
        {"key": "frame", "label": "frame", "kind": "choice",
         "choices": ("rounded", "line", "double", "heavy", "block", "thick", "ascii",
                     "square", "plain", "off"), "default": "rounded",
         "help": "Border style for the menus and the board. Off hides it."},
        {"key": "colour", "label": "colour", "kind": "flag", "default": True,
         "help": "Off removes every colour code from the program."},
    ),
    "data": (
        {"key": "save_best_times", "label": "save best times", "kind": "flag", "default": True,
         "help": "On: keep the fastest win for each difficulty. Custom games are never kept."},
        {"key": "reset_best_times", "label": "reset best times", "kind": "action",
         "help": "Clear all saved best times. Asks first."},
        {"key": "reset_settings", "label": "reset settings", "kind": "action",
         "help": "Restore every setting to its default. Asks first."},
    ),
}
TABS = tuple(SPECS)


def defaults():
    """A fresh settings dict holding the default value of every stored setting."""
    return {section: {spec["key"]: spec["default"] for spec in specs if spec["kind"] != "action"}
            for section, specs in SPECS.items()}


def _folder_is_writable(folder):
    try:
        os.makedirs(folder, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            pass
        return True
    except OSError:
        return False


def data_dir():
    """The folder for settings.json and save.json. It is created if missing."""
    override = os.environ.get(DATA_DIR_ENV)
    if override:
        folder = override
    else:
        here = os.path.dirname(os.path.abspath(__file__))
        if _folder_is_writable(here):
            return here
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
        folder = os.path.join(base, "minesweeper")
    os.makedirs(folder, exist_ok=True)
    return folder


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def _write_json(path, data):
    """Write to a .tmp file, then swap it in, so a crash never leaves half a file."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(tmp, path)


def _valid(spec, value):
    if spec["kind"] == "flag":
        return isinstance(value, bool)
    return isinstance(value, str) and value in spec["choices"]


def load_settings(folder):
    """Read settings.json from folder. A missing or corrupt file gives the defaults,
    and any value that is not allowed is replaced by its default."""
    settings = defaults()
    raw = _read_json(os.path.join(folder, SETTINGS_FILE))
    if not isinstance(raw, dict):
        return settings
    for section, specs in SPECS.items():
        block = raw.get(section)
        if not isinstance(block, dict):
            continue
        for spec in specs:
            if spec["kind"] != "action" and _valid(spec, block.get(spec["key"])):
                settings[section][spec["key"]] = block[spec["key"]]
    return settings


def save_settings(settings, folder):
    _write_json(os.path.join(folder, SETTINGS_FILE), settings)


def load_best_times(folder):
    """Best times in seconds, keyed by difficulty letter. Bad entries are dropped."""
    raw = _read_json(os.path.join(folder, SAVE_FILE))
    best = raw.get("best") if isinstance(raw, dict) else None
    if not isinstance(best, dict):
        return {}
    result = {}
    for key, value in best.items():
        if (key in BEST_KEYS and isinstance(value, (int, float))
                and not isinstance(value, bool) and value >= 0):
            result[key] = round(float(value), 2)
    return result


def save_best_times(best, folder):
    _write_json(os.path.join(folder, SAVE_FILE), {"best": best})


def record_win(settings, folder, key, seconds):
    """Keep a winning time if save best times is on and the game is a standard one.

    Returns None when nothing is kept. Otherwise returns (new_best, best_seconds)."""
    if not settings["data"]["save_best_times"] or key not in BEST_KEYS:
        return None
    seconds = round(seconds, 2)
    best = load_best_times(folder)
    previous = best.get(key)
    if previous is None or seconds < previous:
        best[key] = seconds
        save_best_times(best, folder)
        return True, seconds
    return False, previous
