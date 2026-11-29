# Contributing

Fixes, tests on other systems and new ideas are welcome. This page says how to send them so they can go out in a
release.

## Before you start

- **A bug fix or a small change:** send a pull request.
- **A new feature, or a change to how something works:** open an issue first and say what you have in mind. The
  Workshop has a way of doing things (below), and it's a shame to spend a week on something that would be done
  differently.
- Especially welcome: Linux (the Linux build is a beta), Windows in other languages, mods and resources the Workshop
  reads oddly, and anything a test can catch.

## Running it from the source

Python 3.10 or later and OpenMW set up with Morrowind. Then run `Start Morrowind Workshop.bat` (or
`python app/workshop.py`). The Workshop needs nothing beyond Python's own library; `zstandard` (for compressed
Blender files) is optional. [README.md](README.md) has a map of the code under "What it is made of".

## The tests

```
python tests/run.py
```

They run a Workshop of their own on a copy of your setup, never your projects or settings, and take about twenty
minutes. [tests/README.md](tests/README.md) says what you need. Please run them before you send a change, and add a
check for what you fixed or made: `tests/api/` for the server, `tests/ui/` for the page.

## How the Workshop does things

- **Plain words.** Buttons and menus say what they do in everyday words, short; detail goes in the tooltip and in the
  What's this? cards (`app/web/helpmode.js`). No modding jargon where a plain word will do.
- **No names of other projects to sell a feature.** A resource keeps its own name where it is that
  resource, but nothing is presented as made with or for another project.
- **Nothing reaches outside without asking.** The Workshop runs on players' own computers: no downloads, no calls
  to the internet, no programs started behind their back. A change that needs any of that will be looked at closely.
- **The user's work is never changed without their Save.** Anything that writes the mod goes through
  `editing.commit` and `Project.save`, so it is held until Save and covered by Undo.
- **Line endings stay as they are.** Some files are CRLF (`app/workshop.py`, `app/web/world3d.js`, `app/web/objwin.js`
  and others), most are LF. Check before you send: an editor that changes every line makes a change impossible to
  review.
- **Neat over clever.** Code is read by people: short functions, a comment where the reason isn't obvious, no
  sweeping reorganising in a fix.

## How a change gets in

The released Workshop is built from a working copy that this repository is updated from at each release. A pull
request is read, tested and taken into that copy by hand, and goes out in the next release with credit in its notes;
the pull request is then closed as "in 3.x.y". It is not merged with GitHub's button, which the next release would
undo.

## Licence

The Workshop's own code is licensed under
[Creative Commons Attribution-NonCommercial 4.0](LICENSE.cc-by-nc-4.0.txt). **By sending a contribution you agree
that it is licensed the same way**, and that you have the right to give it. Third-party files keep their own licences
(see [LICENSE](LICENSE)).
