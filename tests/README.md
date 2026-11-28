# Tests

Checks that click through the Workshop the way a person would, and checks of its server, run against a
Workshop of their own.

```
python tests/run.py
```

What you need:
- Morrowind and OpenMW set up on this PC (the tests read your openmw.cfg once and work on a copy).
- Python 3.10 or later, and `pip install websocket-client`.
- Microsoft Edge, Chrome or Chromium (run headless; set `WORKSHOP_TEST_BROWSER` to pick one).

The tests never touch your own projects, settings or OpenMW setup. Everything they make goes in `tests/.home`:
a Workshop home, a copy of your openmw.cfg, a browser profile and the test mods. Delete it to start clean. The
first run learns from your game like a first start does, a few minutes; later runs reuse that.

The Workshop runs as the packaged one does (`python -X utf8`), with anything that would reach outside refused
and listed in `tests/.home/home/blocked.log`: file pickers, the game, other programs, the web browser.

| Folder | What's in it |
|---|---|
| `ui/` | Scripts run in the page: every tool on the bar clicked and checked, every menu control reachable, tips, the Objects list's eye and lock, the Health check, the mouse presets. Each file says at the top what it checks. |
| `api/` | Checks of the server alone: quests on the map, the person card. Each can also run by itself: `python tests/api/person_card.py <port> <mod name>`. |
| `harness.py` | Starts the test Workshop and the headless browser. |
| `guard.py` | Runs the Workshop with outside calls refused. |
| `run.py` | Runs them all and says what passed. |

Options: `--quick` (one width, no long server checks), `--only ui` or `--only api`, `--widths 1366x768,1280x720` (the default adds 2560x1080 and 3840x2160@1.5: `@` sets the Workshop's Size of everything).

Add a page test by putting a script in `ui/` that returns what it found, and a line for it in `page_tests()` in
`run.py` with a function that turns that into a list of problems.
