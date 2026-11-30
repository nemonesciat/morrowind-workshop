# Getting around

*Your mod, the pages along the top, finding any record, and working faster.*

## Your mod

The Workshop reads OpenMW's own settings, so it sees your Morrowind files and the mods you have switched on,
in the same order as the game. **It never changes them.** Everything you make or change goes into a mod of
your own.

- **＋ Start a mod** (on Home) gives it a name. Its name then shows at the top, with how many changes it has:
  click it for **My mod**. **Open another…** on Home switches to another mod or starts a new one.
- Your changes are kept in the Workshop until you **Save** (**File → Save**, Ctrl+S): only then do they go into
  your mod and its plugin file. The title shows the mod's name with a **\*** while anything is unsaved.
- Opening another mod, joining someone's, or closing the Workshop with changes unsaved asks first: **Save**,
  **Don't save** or **Cancel**.
- If the Workshop stops with changes unsaved anyway (a crash, or an update), they aren't lost: a recovery copy is
  kept beside the mod, never in it. Next time **Home** lists it, for whichever mod it belongs to: **Get it back** opens
  that mod and puts the work in; **Throw it away** lets it go. Until you answer, nothing you do writes over it, a Save
  included. If the copy itself was lost, the big changes (land, towns, groups) are found in the mod's history and
  offered the same way; small ones can't be.
- **Undo** (Ctrl+Z) takes back the last change, **Redo** (Ctrl+Y) puts it back. Most tools make one change at a
  time, so one Undo takes back a whole furnished room or a shaped valley.
- The Workshop also keeps **backups** of your mod while you work (Settings → Backups) and can restore any of
  them. It backs up the mod as it is first, so you can come back.

## The pages

| Page | What it's for |
|---|---|
| Home (the logo, or View → Home) | Where to begin, guided tours, your mod and the game. The Workshop opens on the World map, with a card for opening a place, your recent places, making a new one and your mod; Settings → Starting up → **Open on** picks Home or Browse instead. |
| Browse | Every record in your game: search, read, change. |
| World map | Places in 2D or 3D: build, place, furnish, shape the land, Play here. |
| Create | Quick starts: a house, a dungeon, people, items, spells, books, loot lists, and the Forge. |
| Library | Your own models and textures. |
| Characters | People and creatures: looks, stats, what they sell, where they stand. |
| Dialogue | Greetings, topics and quests with their journal. |
| Scripts | Morrowind scripts and OpenMW Lua scripts, checked as you type. |
| Rules | Factions, classes, races, birthsigns, skills, regions, sounds, magic effects, globals, game settings. |
| My mod | What your mod contains; checking and packing it to share. |
| Health check | Problems in your load order, and a check of every record of your mod. |
| Load order | Switch plugins on or off and change their order. |

The buttons at the top right: **? Help** (this guide and the others), **▶ OpenMW** (start the game, its Launcher,
the load order), **Undo/Redo**, **↻ Reload** (re-read your openmw.cfg and all plugins), and while the game runs
from the Workshop, **Me** (show where your character is).

## Browse: finding any record

Type in the search box at the top: names, IDs, dialogue lines, model paths. Narrow it with the categories on
the left. Click a result to read it.

- **▦ Table** shows the list as columns you choose (**Columns ▾**) and sort (click a heading).
- A record shows **which files define it**, in load order, and the one the game uses. Click an older one to
  compare.
- Underlined values are links: click to open that record. **← →** go back and forward.
- **Where it's used** lists the places it stands in, who carries it, and the scripts and dialogue that name it.
  **F1** on anything shows the same.
- **✎ Edit** changes it in your mod. Only the fields you change are saved; the original files stay untouched.
  **⧉ Use as template** makes a copy under a new ID.
- **📍 Place on the map** (on anything that can stand in the world) starts placing it on the World map; **🔨 Add
  to the workbench** puts it on the prefab workbench.
- Records with an editor of their own (people, items, spells, lists, scripts, factions, classes…) have a button
  that opens it.
- **Undo my changes** (or **Delete from my mod**) takes a record back to how the game has it.

**Edit › Find text…** (Ctrl+Shift+F) finds words in every dialogue line and journal entry, their results, every
script and every book; click a hit to open it. The model and icon pickers search the game's own meshes and icons as
well as your Library. Settings › Mouse in the 3D view has **Speeds** for the camera and for turning things. The 3D
view's View menu has **Boxes** (round each thing) and **Light reach** (rings at each light's radius).

## Panels and layouts

Every page's tools are **panels**.

- **Drag a tab** to move it: dock it on a side, tab it with others, or float it.
- **Drag the edges** to resize. **⋮** floats or closes a panel.
- **▤ Panels** opens any panel and has ready-made layouts. You can save your own.
- **🧭 Minimap** (in ▤ Panels on the World map) shows where you are. In 3D it follows the camera, with an arrow
  for the way you face; indoors it shows your storey only. **Click** it to go there, **drag** to look around,
  **scroll** to zoom, and **📍** follows you again. The line under it names what the pointer is over. The
  button beside 📍 sets what a click and a drag do: **🎯 Go** (a click takes you there), **🔒 Look** (the view
  stays put) or **✋ Carry** (drag the map and the view slides with it, facing the same way at the same height
  over the ground).
- The **compass** in the 3D view's corner turns as you look; the mark at its top is the way you face. Click it
  to face north.
- The map's and 3D view's buttons are one bar across the window, over the side panels, each with its name
  under it: point at one for its key and what it does. **＋ Make ▾** holds Create, Style palette, Quests and
  Ground or Extend; **View ▾** the camera, sky, fog, field of view, view distance and grid, all in one panel.
  In a very narrow window what doesn't fit goes under **⋯**. **View → Tool bar** (or Settings → Working, or a
  right-click on the bar) chooses **icons and words**, with each name under its icon, or **groups to drag
  about** by their grip **⋮⋮**, as before 3.0.

## Working faster

- **Ctrl+K** finds any command, page, panel, place or record.
- **Ctrl+/** changes the keyboard shortcuts.
- **Right-click** anything on the World map, in 3D or in a list for what you can do with it.
- **F1** on something shows where it's used.
- The bar under the map shows the place, the mouse or camera position (click to copy it), and what's selected.

## Settings

| Section | What's there |
|---|---|
| Appearance | Themes, and colours of your own. |
| OpenMW | Where OpenMW is installed, and its settings folder. **Choose OpenMW's folder…** if it wasn't found. |
| AI | All optional. **Lua and dialogue writer**: a model on this PC (Ollama, LM Studio…) for ✦ Write with AI, ✦ Fix and the ✦ suggestions. **Coding agents**: let Claude Code, Codex, Cursor and others use the Workshop's tools (MCP); the line to paste into each. See *Coding with AI*. |
| Backups of your mod | How often, how many to keep, how much space, compressed or not, **Clear old ones** and **Restore**. |
| Starting up | Open on Home or on Browse. |
| Folders | Your projects and the Workshop's own folder. |

## The Workshop learning

The first time, the Workshop studies the interiors of your installed game (a few minutes, on your PC, no AI,
no internet). That's where its building and furnishing know-how comes from. The **📚 Learning** button at the top
shows how far it is; tools that need it wait and say so. **? Help → How the Workshop learns** explains it all.

## If something goes wrong

- **Undo** takes back changes one by one; **Settings → Backups** restores an older copy of your mod.
- **? Help → Report a problem** makes a report with the details needed to fix it, ready to copy and send.
- **? Help → Recent messages** shows the messages that appeared at the bottom, to read again.
