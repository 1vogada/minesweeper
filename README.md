# Minesweeper (console)

A classic Minesweeper for the terminal, written in Python with only the standard library.

## Run it

Needs Python 3.8 or newer.

```
python minesweeper.py
```

Pick a difficulty (Easy 9x9, Medium 16x16, Hard 16x30), then play with the keyboard:

| Key | Action |
| --- | --- |
| Arrow keys or W A S D | Move the cursor |
| Space | Open the cell under the cursor |
| F | Flag or unflag the cell |
| R | Restart with a new board (asks first) |
| Q | Quit (asks first) |

Columns are lettered A, B, C ... across the top, and rows are numbered from 0 down the side.

The first cell you open is always safe.

## Options

Set `NO_COLOR=1` in the environment to turn colours off.

Colours only appear in a real terminal, so piped output stays plain text.
