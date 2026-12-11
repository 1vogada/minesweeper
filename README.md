# Minesweeper (console)

A classic Minesweeper for the terminal, written in Python with only the standard library.

## Run it

Needs Python 3.8 or newer.

```
python minesweeper.py
```

The main menu has Play, Best times, Settings and Quit. Menus use up/down to move, enter to select, a letter to run an item at once, and esc to go back. Play offers Beginner (9x9, 10 mines), Intermediate (16x16, 40 mines), Expert (16x30, 99 mines) and Custom (you type width, height and mines).

In a game, play with the keyboard:

| Key | Action |
| --- | --- |
| Arrow keys or W A S D | Move the cursor |
| Space | Open the cell under the cursor |
| F | Flag or unflag the cell |
| R | Restart with a new board (asks first) |
| Q | Quit (asks first) |

Columns are lettered A, B, C ... across the top, and rows are numbered from 0 down the side.

The first cell you open is always safe, unless first-click safety is turned off in Settings.

## Settings and best times

The Settings screen has three tabs: game (first-click safety, confirm before restart, cursor style, hints), look (theme, square cells, zoom, number colours, frame, colour) and data (save best times, reset best times, reset settings).

Settings are saved to `settings.json` and best times to `save.json`. Both go next to `minesweeper.py`, or to `%LOCALAPPDATA%\minesweeper` if that folder is read-only. Set `MINESWEEPER_DATA_DIR` to choose another folder. Both files are ignored by git.

Set `NO_COLOR=1` in the environment to turn colours off, or switch off colour in Settings.

Colours only appear in a real terminal, so piped output stays plain text.

## Tests

```
python -m unittest discover -s tests -v
```
