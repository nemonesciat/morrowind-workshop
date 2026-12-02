// What's this? (the ? beside Undo, or Shift+F1): while it is on, pointing at anything shows its entry, a longer card
// than the usual tip, and pointing at a thing on the map or in the 3D view shows what it is. Clicks, drags and keys
// work as ever, so nobody has to stop what they are doing to read (the user, 2026-11-29: "it draws a long tooltip
// over basically anything in the Workshop ... to newer workshop users without forcing them to leave the work").
// The entries are written as a dense game's encyclopedia tips: what it is, what it does, facts, no chatter. A control
// with no entry falls back to its own short tip, so nothing is blank.
//
// An entry: [selector, {t: title, c: kind, b: body, k: an action's id in the shortcut list (its keys are read, so
// your own show) or the keys themselves}], or a function of the control giving such a card. In the body, *word* is a term, a line starting "• " is a point.
const HM = {on: false, at: null, card: null, last: 0, pick: 0};

// the Group panel's buttons (several things selected), by their data-ga
const HM_GA = {
  copy: {t: 'Copy', b: 'Keeps the group to paste anywhere with Ctrl+V, in this place or another, as it stands.'},
  paste: {t: 'Paste', b: 'Puts what was copied here, its pieces as they were to each other.'},
  dup: {t: 'Duplicate', b: 'A copy of the whole group beside it, selected so it moves at once.'},
  turn: {t: 'Turn 90°', b: 'Turns the group a quarter clockwise about its *pivot point*.'},
  turnback: {t: 'Turn 90° back', b: 'Turns the group a quarter the other way about its *pivot point*.'},
  turneach: {t: 'Turn each its own way', b: 'Each turned by chance about its own middle, as rocks and clutter lie when no one set them.'},
  delete: {t: 'Delete all', b: 'Takes every selected thing out of the place. One Undo brings them back.'},
  clear: {t: 'Clear', b: 'Ends the selection; nothing changes.'},
  prefab: {t: 'Save as a prefab', b: 'Keeps the group as a prefab under the name beside it, to place again from the Library.'},
};
const HM_CARDS = [
  ['[data-ga]', el => HM_GA[el.dataset.ga] ? Object.assign({c: 'Button'}, HM_GA[el.dataset.ga]) : null],
  ['[data-gdrop]', {t: 'Leave this one out', c: 'Button', b: 'Takes this one out of the selection; it stays where it is.'}],
  ['[data-pivot]', el => { const p = (typeof PIVOTS !== 'undefined' ? PIVOTS : []).find(x => x[0] === el.dataset.pivot); return p ? {t: 'Pivot: ' + p[1], c: 'Choice', b: p[3] + '\nWhat ⟳ 90°, the 3D rings, tilt and scale turn about.'} : null; }],
  ['#g-prefabname', {t: 'Prefab name', c: 'Field', b: 'The name the group is kept under as a prefab (e.g. Market stall).'}],
  // My mod's history of changes
  ['#mm-group', {t: 'Group changes into one step', c: 'Tick', b: 'Every change from now until it is unticked becomes one step in the history, undone in one go.'}],
  ['#mm-groupname', {t: 'Step name', c: 'Field', b: 'What the grouped step is called in the history.'}],
  ['#mm-undone', {t: 'Show undone changes', c: 'Tick', b: 'Lists the changes taken back too, struck through, so one can be brought back.'}],
  ['[data-atog]', {t: 'Show inside', c: 'Button', b: 'Opens the steps inside this change, and the changes made on top of it.'}],
  ['[data-undoentry]', {t: 'Undo this change', c: 'Button', b: 'Takes back this one change, and anything built on top of it since, newest first, in one step. One Redo brings it back.'}],
  ['[data-undogroup]', {t: 'Undo it all', c: 'Button', b: 'Takes back the whole of it: every step inside, and what was built on them.'}],
  ['[data-mapcell]', {t: 'Open on map', c: 'Button', b: 'Opens this place on the World map.'}],
  // ---------------------------------------------------------------- the top
  ['#hmbtn', {t: 'What\'s this?', c: 'Toggle', k: 'Shift+F1', b: 'While on, pointing at a control shows its entry, and pointing at a thing on the map or in the 3D view shows what it is, where it comes from and what can be done with it.\nClicks, drags and keys work as usual. *Esc* or the button again ends it.'}],
  ['.brand', {t: 'Home', c: 'Button', b: 'Click: the *Home* page, with the guided tours, the keys and the way back to your mod and recent places.\nRight-click: *About*, with the version and the licences of what the Workshop is built with.'}],
  ['#filebtn', {t: 'File', c: 'Menu', b: 'Mods and plugin files: new, open, close, save, earlier versions, merging, packing to share.\nThe *active file* is the one Save writes into. Nothing reaches the game\'s own files.'}],
  ['#editbtn', {t: 'Edit', c: 'Menu', b: 'Undo, redo and groups of changes; the command palette; the keyboard shortcuts, which can be changed.'}],
  ['#viewbtn', {t: 'View', c: 'Menu', b: 'Home, full view, reloading, the *theme* (colours and fonts) and the *size* of everything in the window, from 80% to 200%.'}],
  ['#omwbtn', {t: 'OpenMW', c: 'Menu', b: 'Starts the game with your mod and the *live link*, opens OpenMW\'s own Launcher, or changes the load order.\nA game started here shows changes made in the Workshop while it runs; one started from the Launcher does not.'}],
  ['#helpbtn', {t: 'Help', c: 'Menu', b: 'Home and getting started, guides, guided tours, settings, recent messages and a problem report with the details needed to fix it.'}],
  ['#undobtn', {t: 'Undo', c: 'Button', k: 'undo', b: 'Takes back the last change to your mod. A whole town, dungeon or furnished room made in one go comes back as *one* step.\nUndone changes can be redone until something new is changed.'}],
  ['#redobtn', {t: 'Redo', c: 'Button', k: 'redo', b: 'Puts back what Undo took back. Lost as soon as anything new is changed.'}],
  ['#groupbtn', {t: 'Group', c: 'Toggle', b: 'Starts a *group*: every change made until it is closed is undone as a single step.\nUsed for a run of small edits — a room furnished by hand, a row of lamps — that belong together.'}],
  ['#q', {t: 'Search', c: 'Field', k: 'search', b: 'Searches every record in the load order by *ID*, *name*, dialogue text and model path. Results open in Browse.\nAn exact ID is listed first.'}],
  ['#projpill', {t: 'Active mod', c: 'Status', b: 'The mod your work goes into, and how many changes it holds.\n*Not saved* means changes are held in memory: Save (Ctrl+S) writes them into the plugin file.'}],
  ['#stat', {t: 'Records', c: 'Status', b: 'How many records were read from the load order: every object, person, cell, dialogue line, script and setting the game will load.'}],
  ['#reload', {t: 'Reload', c: 'Button', b: 'Reads *openmw.cfg* and every plugin again.\nNeeded after changing the load order or a plugin outside the Workshop. Unsaved changes are kept.'}],
  // pages
  ['[data-view="browse"]', {t: 'Browse', c: 'Page', b: 'The record index of the whole load order: objects, people, spells, dialogue, scripts and settings, grouped by kind.\n*✎ Edit* changes a record; *⧉ Use as template* starts a new one from it. Either way the change goes into your mod, never into the file it came from.'}],
  ['[data-view="world"]', {t: 'World map', c: 'Page', b: 'Every interior and outdoor cell, flat from above or in *3D*.\nPlacing, moving and turning objects, furnishing, doors, the ground, path grids and *Play here* all happen here. The tools sit in docked *panels* around the view.'}],
  ['[data-view="createv"]', {t: 'Create', c: 'Page', b: 'Quick starts for new content: a house, a dungeon, people, items, spells, books and levelled lists.\nEach asks only what it needs and writes finished records into your mod, open to change afterwards like any other.'}],
  ['[data-view="library"]', {t: 'Library', c: 'Page', b: 'Models and textures of your own, brought into the Workshop for your mod.\nPictures stay as imported; conversion to *DDS* happens when the mod is packed, if ticked there.'}],
  ['[data-view="chars"]', {t: 'Characters', c: 'Page', b: 'People and creatures: looks, stats, skills, inventory, wares and services, and where each one stands.\nChanging one of the game\'s characters saves an *override* in your mod; the original file is untouched.'}],
  ['[data-view="dialog"]', {t: 'Dialogue', c: 'Page', b: 'Greetings, topics, journal entries and quests.\nEach line has *conditions* — speaker, faction, disposition, journal stage, variables. The game says the first line, top to bottom, whose conditions all hold.'}],
  ['[data-view="scripts"]', {t: 'Scripts', c: 'Page', b: 'Morrowind scripts (*MWScript*) and OpenMW *Lua*, checked as typed against the game\'s own lists of functions, so mistakes show before the game loads them.'}],
  ['[data-view="rules"]', {t: 'Rules', c: 'Page', b: 'The game\'s systems as records: factions, classes, races, birthsigns, skills, regions, sounds, magic effects, global variables and *game settings* (GMSTs).\nA change here applies to the whole game, not to one person or place.'}],
  ['[data-view="mymod"]', {t: 'My mod', c: 'Page', b: 'Everything your mod adds or changes, by kind, each with its own Undo.\nAlso where the mod is checked, given a readme and packed into a zip to share.'}],
  ['[data-view="health"]', {t: 'Health check', c: 'Page', b: 'Problems in the load order — missing masters, plugins that change the same records, identical copies, broken references — and a check of your own mod.\nThe badge counts what was found. Conflicts can be settled in a *merged patch*.'}],
  ['[data-view="plugins"]', {t: 'Load order', c: 'Page', b: 'The plugins OpenMW loads, in order. Where two change the same record, the *later* one wins.\nTicks switch plugins on and off; *Sort by rules* orders them by known rules. Changes are written to openmw.cfg.'}],
  // the File menu
  ['[data-op="new"]', {t: 'New mod', c: 'File', b: 'Starts an empty mod of your own: a project here and the plugin file it saves into (.esp or .omwaddon).'}],
  ['[data-op="open"]', {t: 'Open', c: 'File', k: 'open', b: 'Opens one of your mods, or any .esp or .omwaddon as the *active file*: Save then writes into that file, with a dated copy made beside it first.'}],
  ['[data-op="recent"]', {t: 'Open recent', c: 'File', b: 'The mods last worked on, newest first.'}],
  ['[data-op="close"]', {t: 'Close', c: 'File', b: 'Closes the mod. The Workshop is as on a first start, with no mod open; nothing is deleted.\nUnsaved changes are asked about first. Open recent brings the mod back.'}],
  ['[data-op="save"]', {t: 'Save', c: 'File', k: 'save', b: 'Writes your changes into the mod and its plugin file.\nUntil then changes are held in memory, with a *recovery copy* beside the mod in case of a crash. The game and connected programs see the mod as last saved.'}],
  ['[data-op="saveas"]', {t: 'Save as', c: 'File', b: 'Copies everything into a new mod and plugin file. Work carries on in the copy; the original stays as last saved.'}],
  ['[data-op="saveversion"]', {t: 'Save a version', c: 'File', k: 'saveversion', b: 'Keeps the mod as saved, with an optional name, to come back to. Kept until removed, unlike the automatic backups, which rotate.'}],
  ['[data-op="versions"]', {t: 'Earlier versions', c: 'File', b: 'Saved versions and automatic backups. *Restore* puts the mod back to one; the mod as it stands is backed up first.'}],
  ['[data-op="merge"]', {t: 'Merge a mod', c: 'File', b: 'Adds everything another of your mods holds into this one.'}],
  ['[data-op="mergefile"]', {t: 'Merge a plugin file', c: 'File', b: 'Adds everything an .esp or .omwaddon holds into this mod. The file itself is only read, and never becomes a master.'}],
  ['[data-op="folder"]', {t: 'Show in folder', c: 'File', b: 'Opens the folder holding the mod\'s plugin file.'}],
  ['[data-op="mods"]', {t: 'Manage mods', c: 'File', b: 'Every mod made or opened here: switch to one, show its folder, or delete it (to the Recycle Bin).'}],
  ['[data-op="share"]', {t: 'Get ready to share', c: 'File', b: 'Checks the mod for problems, writes a readme and packs a zip for uploading.'}],
  // ---------------------------------------------------------------- the World map's bar
  ['[data-view3d="0"]', {t: 'Map', c: 'View', b: 'The place flat from above. Quickest for finding things, laying out and crossing outdoor regions; zooms out to the whole world.'}],
  ['[data-view3d="1"]', {t: '3D', c: 'View', b: 'The place as the game draws it: models, lights, sky and water. Building, furnishing and fine placing are done here.\nRight-drag looks around, *W A S D* fly (with the Workshop mouse; Blender and Classic editor mice differ).'}],
  ['#w-panels', {t: 'Panels', c: 'Menu', b: 'Opens, closes and arranges the docked tools.\nReady-made layouts: *Editor*, *Building*, *Furnishing*, *Two sides*, *Lists*, *Big view*. A tab can be dragged to another dock or out as a window of its own.'}],
  ['#w-show', {t: 'Show', c: 'Window', b: 'What is drawn: kinds of things, floors, your changes, hidden things.\nHiding here hides from view only; nothing is removed from the mod.'}],
  ['#w-lockb, [data-v3="lock"]', {t: 'Lock walls', c: 'Toggle', b: 'While on, *architecture* — walls, floors, stairs, building shells — ignores clicks and drags. Furniture, lights, people and loose things stay pickable.\nUsed when furnishing, where a stray drag would shift a wall and open a gap.'}],
  ['#w-full', {t: 'Full view', c: 'Toggle', k: 'fullview', b: 'Only the map or 3D view, its bar and its windows; the panels and the top are put away. Again: everything back.'}],
  ['#vbar-more', {t: 'More tools', c: 'Menu', b: 'The bar\'s tools that have no room in the window\'s width.'}],
  ['[data-v3="translate"]', {t: 'Move', c: 'Tool', k: 'move', b: 'Arrows on what\'s selected: drag one to move along it, a square between two to move in that plane.\n*Snap* sets the step; *Land on surfaces* rests it on what\'s below afterwards.'}],
  ['[data-v3="rotate"]', {t: 'Turn', c: 'Tool', k: 'rotate', b: 'Rings on what\'s selected: drag one to turn about that axis. The step is set under *Snap*.\nThe game keeps turns in all three axes, so a leaning thing stays leaning.'}],
  ['[data-v3="tilt"]', {t: 'Tilt', c: 'Tool', b: 'Leans what\'s selected forwards or sideways, keeping its heading. For crooked shelves, fallen barrels, things on a slope.'}],
  ['[data-v3="scale"]', {t: 'Scale', c: 'Tool', k: 'scalehandles', b: 'Handles on what\'s selected: drag any one and it grows or shrinks *evenly*.\nThe game sizes things the same in every direction, from *×0.5* to *×2*. Several selected: the Scale dialog.'}],
  ['[data-v3="pivotmenu"]', {t: 'Pivot point', c: 'Menu', b: 'What several selected things turn, tilt and size about.\n• *Median point*: the middle of the group; they keep their places to each other.\n• *Individual origins*: each about its own spot; nothing moves.\n• *Active element*: about the one clicked last.'}],
  ['[data-v3="space"]', {t: 'Axes', c: 'Toggle', b: 'Where the handles point. *World*: east, north and up, whatever the thing\'s turn. *Its own*: front, side and up as it is turned — for sliding a turned shelf along its wall.'}],
  ['[data-v3="snapmenu"]', {t: 'Snap', c: 'Menu', b: 'Steps for moving (in game units; a cell is *8192* across) and for turning (in degrees). Off: freely.\nAlso snapping to pieces and resting on surfaces.'}],
  ['[data-v3="pieces"]', {t: 'Snap to pieces', c: 'Toggle', b: 'While moving a wall, floor or other building piece, it lines up edge to edge with the pieces beside it, so rooms close without gaps.'}],
  ['[data-v3="rest"]', {t: 'Land on surfaces', c: 'Toggle', b: 'After a move, what was moved comes to rest on whatever is below it: floor, table, ground.'}],
  ['[data-v3="floor"]', {t: 'Drop down', c: 'Button', k: 'drop', b: 'Sets what\'s selected down on what\'s below it, once.'}],
  ['[data-v3="physics"]', {t: 'Physics', c: 'Toggle', b: 'Loose things fall and can be pushed, as in the game. The result can be kept or put back.\nFor a natural spill of books or a heap of crates. Walls and buildings never move.'}],
  ['[data-v3="makemenu"]', {t: 'Make', c: 'Menu', b: 'Create something new, the *style palette*, the *quest maker*, and the ground outdoors or *Extend* indoors.'}],
  ['[data-v3="create"]', {t: 'Create something new', c: 'Make', b: 'A place, a person, an item or a spell, made where you are working.'}],
  ['[data-v3="style"]', {t: 'Style palette', c: 'Make', b: 'The game\'s building pieces, furniture, decor and sets by *theme* — Hlaalu, Redoran, Telvanni, Velothi, Nord, Imperial and more — learnt from the game\'s own places, staples first.\nClick to place, or drag into the view; a set goes down whole, as one Undo.'}],
  ['[data-v3="quests"]', {t: 'Quests', c: 'Make', b: 'The quest maker, docked under the view: quests set where they happen. Right-click a person, a thing or the ground for quest steps.'}],
  ['[data-v3="land"]', {t: 'Ground', c: 'Make', b: 'The ground brush: *Raise*, *Lower*, *Smooth*, *Flatten*, *Ramp*, *Paint* (textures), *Tint* (the ground\'s own colour) and *Scatter* (grass, plants, rocks and trees of the region).'}],
  ['[data-v3="extend"]', {t: 'Extend', c: 'Make', b: 'Builds an interior outwards piece by piece: open edges are marked, and a click on one offers the pieces that fit there.'}],
  ['[data-v3="light"]', {t: 'Light', c: 'Toggle', b: '*Game light*: the place lit as in the game, by its own lights and ambient colour. Off: bright, even light, for seeing everything while building.'}],
  ['[data-v3="view"]', {t: 'View', c: 'Menu', b: 'Camera views (top, isometric, free), field of view, sky, fog, ground and water, wireframe, view distance and the grid.'}],
  ['[data-v3="camsnap"]', {t: 'Camera view', c: 'Button', b: '*Top*: from above, north up. The corner views: isometric, from that side; again rounds to the next side. *Free*: turn freely again.'}],
  ['[data-v3="home"]', {t: 'Start view', c: 'Button', b: 'Back to where the camera stood when the place was opened.'}],
  ['[data-v3="gridsel"]', {t: 'Grid at the selection', c: 'Button', b: 'Moves the grid to the base of what\'s selected, for laying things out at its height.'}],
  ['[data-v3="gridturn"]', {t: 'Grid turned to it', c: 'Button', b: 'Moves the grid to what\'s selected and turns it to match, for building along a turned wall.'}],
  ['[data-v3="help"]', {t: 'Controls', c: 'Button', b: 'How the mouse and keys work in the 3D view, for the mouse style chosen.'}],
  ['[data-v3="show"]', {t: 'Show', c: 'Window', b: 'What is drawn: kinds of things, floors, your changes, hidden things. Hiding hides from view only.'}],
  // ---------------------------------------------------------------- panels (their tabs)
  ['[data-ptab="olist"]', {t: 'Object list', c: 'Panel', b: 'Everything that can be placed, one *kind* at a time: statics, doors, lights, people, items.\nDrag a row onto the view, or double-click it, to place it. Several lists can be open, each on its own kind.'}],
  ['[data-ptab="objs"]', {t: 'Objects', c: 'Panel', b: 'What stands in the open place, by kind. Click to select; 👁 hides, 🔒 locks against picking and moving.\nLocked things are skipped by Select all.'}],
  ['[data-ptab="cells"]', {t: 'Cells', c: 'Panel', b: 'Every place in the load order: *interiors* by name, *outdoor cells* by grid with their region.\nDouble-click or Enter opens the place. *Mine*: only places your mod adds or changes.'}],
  ['[data-ptab="place"]', {t: 'Place', c: 'Panel', b: 'Finds something to put down — by name, or from the style and kind lists — and places it with a click on the map or in 3D.'}],
  ['[data-ptab="sel"]', {t: 'Selected', c: 'Panel', b: 'What\'s selected: its record, position, turn and scale, to type exactly. Changes apply to every selected thing at once.\n📌 pins it in a panel of its own, to compare several.'}],
  ['[data-ptab="view"]', {t: 'Show', c: 'Panel', b: 'What is drawn: kinds of things, floors, your changes, hidden things.'}],
  ['[data-ptab="paths"]', {t: 'Paths', c: 'Panel', b: 'The *path grid*: the points and links people and creatures walk along in this place. Without one, people stand still or walk into walls.'}],
  ['[data-ptab="sky"]', {t: 'Sky', c: 'Panel', b: 'The place\'s light, fog and water: ambient, sunlight and fog colours, fog density, water level.\nOutdoors these come from the region\'s weather instead.'}],
  ['[data-ptab="land"]', {t: 'Land', c: 'Panel', b: 'Making land, places and the people in them over a whole stretch of the map: draw the limits, choose what goes there, keep or try again.'}],
  ['[data-ptab="library"]', {t: 'Library', c: 'Panel', b: 'Your own models, to place by drag or click.'}],
  ['[data-ptab="prefabs"]', {t: 'Prefabs', c: 'Panel', b: 'Groups of things saved together — a set table, a market stall — placed as one.'}],
  ['[data-ptab="places"]', {t: 'Places', c: 'Panel', b: 'A search box for any place, and the places opened lately, to go back to.'}],
  ['[data-ptab="activity"]', {t: 'Recent changes', c: 'Panel', b: 'The last changes to your mod, newest first. ↶ takes one back on its own, leaving the others.'}],
  ['[data-ptab="fixit"]', {t: 'Find gaps', c: 'Panel', b: 'Finds the spots in a place built from room pieces where the void shows through — a missing corner, a floor that falls short — and closes them.'}],
  ['[data-ptab="check"]', {t: 'Check this place', c: 'Panel', b: 'Finds what\'s wrong in the open place: floating or sunken things, clipping, lights on nothing, gaps. Each finding is marked on the map.'}],
  ['[data-ptab="keys"]', {t: '3D controls', c: 'Panel', b: 'The mouse and keys of the 3D view, kept open as a panel.'}],
  ['[data-ptab="changes"]', {t: 'My changes', c: 'Panel', b: 'What your mod changed in the open place, by kind: *new*, *changed* and *removed*. Click one to select it.'}],
  ['[data-q="backall"]', {t: 'Bring back everything removed', c: 'Button', b: 'Every thing your mod removed from this place stands again, as the game and the other mods have it. One Undo takes it back.'}],
  ['[data-qr]', {t: 'Put back', c: 'Button', b: 'Undoes your mod\'s hand on this one thing:\n• *removed*: it stands again\n• *changed*: as the game had it\n• *new*: taken out'}],
  ['[data-ow="scriptable"]', {t: 'Make scriptable', c: 'Button', b: 'A *static* has no place for a script in the game. This makes it an *activator* with the same model: it looks and blocks the same, shows no name, and the script runs on each one.\n• your own record: changed in place, every placement follows\n• the game\'s or another mod\'s: an activator copy takes the place of this one, every one here, or every one in the game'}],
  ['[name="ms-where"]', {t: 'Which ones', c: 'Choice', b: 'The placements made activators. A group takes every static among the selected things, of any kind, with one script for all: a town a quest destroys, say, each piece running "disable once the stage is reached".'}],
  ['#ms-script', {t: 'Script', c: 'Field', b: 'The local script each one runs. One script serves a whole group, since each placement runs its own copy. Empty: give one later in the record.'}],
  ['#ms-how', {t: 'Script', c: 'Choice', b: 'What they run: none for now, an existing script, or one the Workshop writes, *gone* once a quest reaches a stage, or *there only* once it does. A whole town a quest destroys is one group with "gone"; what takes its place another with "there only".'}],
  ['#ms-quest', {t: 'Quest', c: 'Field', b: 'The quest whose journal stage they wait for (its ID, as the journal topic).'}],
  ['#ms-stage', {t: 'Stage', c: 'Field', b: 'The journal index, as in the quest: they change once the quest is at this stage or later. Checked each time the place is near the player.'}],
  ['#ms-ok', {t: 'Make scriptable', c: 'Button', b: 'Makes the change: one Undo takes all of it back.'}],
  // Create > When... then...: a quest's stage, and buildings set alight (records.js, burning.py)
  ['#rc-hq', {t: 'Quest', c: 'Field', b: 'The quest it waits for. Once the journal is at the stage beside it, or later, it happens, wherever the player is.'}],
  ['#rc-hst', {t: 'Stage', c: 'Field', b: 'The journal index it happens at (10, 20, 100), as in the quest.'}],
  ['[data-hpick]', {t: 'Those selected on the map', c: 'Button', b: 'Takes the buildings selected on the World map (Ctrl+click for several). The fire is laid on their roofs and walls when you Make.'}],
  ['[data-hfierce]', {t: 'How fierce', c: 'Choice', b: 'How many flames each roof takes, by its size.'}],
  ['[data-hmin]', {t: 'Engulfed in', c: 'Field', b: 'Game minutes from the first flame until the buildings are wholly alight: it spreads from where it starts, roof by roof, the walls last. At the usual pace of the game, 10 game minutes are about 20 seconds.'}],
  ['[data-hafter]', {t: 'Then', c: 'Choice', b: 'Once it has burnt a while: it burns down (the fire and the buildings gone), it goes out (the buildings stand), or it burns on.'}],
  ['[data-hwait]', {t: 'Minutes later', c: 'Field', b: 'Game minutes after it is engulfed before it burns down or goes out.'}],
  ['#rc-win', {t: 'As a window', c: 'Button', b: 'Opens this form over the World map as a window, beside where it happens.'}],
  ['[data-rcex]', {t: 'Example', c: 'Button', b: 'An example of this kind: it makes everything it needs, ready to play and to change, or fills in the form to start from.'}],
  ['.qol-only', {t: 'Show only what your mod changed', c: 'Tick', b: 'Hides everything your mod has not touched on the 2D map, so its own work stands alone.'}],
  ['.qol-filter', {t: 'Filter', c: 'Field', b: 'Narrows the list by a name, an ID, a kind, or *new*, *changed* or *removed*.'}],
  ['[data-ptab="pieces"]', {t: 'Pieces', c: 'Panel', b: 'Building pieces by *style*, by kind, most used first; or every static and door by ID. Click a piece to place it, again to stop; or drag it into the view.'}],
  ['[data-ptab="stylepal"]', {t: 'Style palette', c: 'Panel', b: 'Building pieces, furniture, decor and sets by theme, learnt from the game\'s own places. Click to place, or drag into the view; a set goes down whole.'}],
  ['[data-ptab="minimap"]', {t: 'Minimap', c: 'Panel', b: 'Where the view is, on a small map of the place. Click to go there.'}],
  ['[data-ptab="card"]', {t: 'Card', c: 'Panel', b: 'A person\'s or container\'s card: lines, gear, wares, travel and jobs, in a window of its own.'}],
  ['[data-ptab="pin"]', {t: 'Pinned', c: 'Panel', b: 'One object\'s Selected panel, kept for that object while others are picked. Several can be pinned to compare or tweak side by side.'}],
  // inside the lists
  ['[data-olstamp]', {t: 'Place', c: 'Toggle', b: 'On: a click on a row picks it up, and each click in the view puts one down. Off: drag a row, or double-click it.\n*Lean with the ground* and *Random turn* apply to each one put down.'}],
  ['[data-olmine], [data-clmine]', {t: 'Mine', c: 'Tick', b: 'Only what your mod adds or changes. The number beside it counts the rows shown.'}],
  ['[data-olq], [data-clq]', {t: 'Filter', c: 'Field', b: 'Keeps the rows whose ID or name holds every word typed, in any order.'}],
  ['[data-olt]', {t: 'Kind', c: 'Button', b: 'The kind of thing the list shows. *All* is every kind that can be placed.'}],
  ['[data-olw]', {t: 'Column edge', c: 'Handle', b: 'Drag to widen or narrow the column. Double-click: the usual widths.'}],
  ['[data-ols]', {t: 'Column', c: 'Heading', b: 'Click to sort by it; again for the other way round. *Used*: how many places, people and lists hold it.'}],
  ['[data-clk]', {t: 'Which places', c: 'Choice', b: '*Interiors*: places with a name and walls, entered by a door. *Outdoor cells*: the open world, one cell per grid square, named for their place or region. *All places*: both.'}],
  // ---------------------------------------------------------------- the landing card
  ['#me-goto, .wp-goto, #w-goto', {t: 'Open a place', c: 'Field', b: 'Type a place\'s name — Balmora, Seyda Neen — or a grid position like *-2, -9* and pick it from the list.\nEnter opens the first.'}],
  ['#q-reopen', {t: 'Back to', c: 'Button', b: 'Opens the place last worked in, with the camera where it was.'}],
  ['.me-rp', {t: 'Recent place', c: 'Button', b: 'A place opened lately. *outside* is an outdoor cell; *inside* an interior.'}],
  ['[data-mek="build"]', {t: 'A house', c: 'Make', b: 'A new interior of your own, built from the game\'s room pieces in a chosen style, then furnished and lit.'}],
  ['[data-mek="ruin"]', {t: 'A dungeon', c: 'Make', b: 'A new dungeon, laid out room by room: Dwemer ruin, four kinds of cave, tomb, Daedric shrine, stronghold, tower, fort or Ayleid ruin. Outdoors it gets an entrance of its kind.'}],
  ['[data-mek="town"]', {t: 'A town or castle', c: 'Make', b: 'Drawn on open land: open the outdoor place first, then draw its limits in the Land panel. Streets, plots, houses, walls and people follow the culture chosen.'}],
  ['[data-mea="verify"]', {t: 'Check it', c: 'Button', b: 'Checks your mod\'s records for problems before it is played or shared, on the Health check page.'}],
  ['[data-mea="play"]', {t: 'Play', c: 'Button', b: 'Starts OpenMW with your mod and the *live link*: changes made here show in the running game.'}],
  ['[data-mea="new"]', {t: 'Start a mod', c: 'Button', b: 'Work goes into a mod of your own, never into the game\'s files. This makes one.'}],
  ['[data-mea="home"]', {t: 'Home & tours', c: 'Link', b: 'The Home page: guided tours over the real buttons, ticked as they are done.'}],
  ['[data-mouse=""]', {t: 'Workshop mouse', c: 'Mouse', b: 'Right-drag looks around, middle-drag slides, *Alt*+drag circles what\'s selected; W A S D fly.'}],
  ['[data-mouse="blender"]', {t: 'Blender mouse', c: 'Mouse', b: 'As in Blender: middle-drag circles, *Shift*+middle-drag slides, *Ctrl*+middle-drag moves in and out; *G* and *R* move and turn with the mouse.'}],
  ['[data-mouse="classic"]', {t: 'Classic editor mouse', c: 'Mouse', b: 'As in the old editor: drag the selected thing to slide it, *Z*+drag raises it, right-drag turns it, *Shift* + mouse circles it, *T* looks at it.'}],
  // the status bar
  ['#wstatus .lk', {t: 'Live link', c: 'Status', b: 'Whether a running game is linked to the Workshop. Linked, changes show in the game as they are made.\nOnly a game started from the Workshop (Play, Play here) is linked.'}],
  ['#wstatus .hint', {t: 'Command palette', c: 'Status', k: 'palette', b: 'Every command, place and record in one search box.'}],
  ['#wstatus [data-copy]', {t: 'Position', c: 'Status', b: 'In game units: *x* east, *y* north, *z* up. A cell is *8192* units across; the player stands about *128* tall.\nClick to copy, for a script\'s PositionCell or a coc.'}],
  ['#wstatus > span:first-child', {t: 'Open place', c: 'Status', b: 'The place open on the map. Outdoors, the cell\'s grid position follows, counted east (*x*) and north (*y*) from cell *(0, 0)*.'}],
  ['#wstatus span[title^="Move and turn"]', {t: 'Snap', c: 'Status', b: 'The steps for moving and turning in the 3D view, as set under Snap on the bar.'}],
  ['#learnbtn', {t: 'Learning', c: 'Status', b: 'Once, after installing or after the load order changes, the Workshop measures the game\'s own places — how rooms are furnished, how towns are laid out — to build and decorate the way the game does.\nWork carries on meanwhile; makers that need a survey wait for it.'}],
];

// ---------------------------------------------------------------- the kinds of record, as an encyclopedia (Browse's
// list, the Rules page's tabs, the card of a thing in the view)
const HM_REC = {
  NPC_: ['Person', 'A race, class, faction and rank; stats set by hand or *autocalculated* from level and class; inventory, spells, AI (wander, travel, follow, escort) and services (barter, training, spells, travel, repair).\nWhat they say is not stored on them: dialogue lines pick their speakers by conditions.'],
  CREA: ['Creature', 'Animals, daedra, undead and constructs. Fixed stats, three attacks, a *soul* for soul gems. Some use weapons, some trade.'],
  LEVC: ['Levelled creature', 'A list placed like a creature. When it spawns, one entry at or below the player\'s level is picked; *chance none* can leave the spot empty.'],
  CLAS: ['Class', 'Two favoured attributes, five *major* and five *minor* skills, a specialisation (combat, magic or stealth). Class skills rise faster, and set the stats and services of an autocalculated person of the class.'],
  RACE: ['Race', 'Attribute bases for men and women, height and weight, skill bonuses, spells and abilities. *Beast* races take no shoes or closed helmets.'],
  FACT: ['Faction', 'Up to ten *ranks*, each with attribute and skill requirements; two favoured attributes and six favoured skills; a *reaction* to each other faction, which moves its members\' disposition.'],
  BSGN: ['Birthsign', 'Spells, abilities and powers given at character creation.'],
  BODY: ['Body part', 'The models of heads, hair, hands and the parts clothing and armour show, by race and sex.'],
  WEAP: ['Weapon', 'Type, damage for *chop*, *slash* and *thrust*, speed, reach, condition, weight, value and enchantment capacity.'],
  ARMO: ['Armour', 'Slot, *armour rating*, condition, weight — which sets light, medium or heavy — value, enchantment capacity and the body parts it covers.'],
  CLOT: ['Clothing', 'Slot, weight, value and enchantment capacity; no armour rating. Rings and amulets are clothing.'],
  MISC: ['Misc item', 'Value and weight only: keys, gold, soul gems, clutter. A key is a misc item marked as one.'],
  BOOK: ['Book', 'Text in the game\'s own simple markup. A book can teach a *skill* on first reading; a *scroll* carries an enchantment cast once.'],
  ALCH: ['Potion', 'Up to eight effects with magnitude and duration; weight and value.'],
  INGR: ['Ingredient', 'Four effects, shown to the player as their Alchemy skill allows. Eaten, the first effect applies.'],
  APPA: ['Apparatus', 'Mortar and pestle, alembic, calcinator or retort. *Quality* scales the potions brewed with it.'],
  LOCK: ['Lockpick', 'Quality and uses. Security skill and quality set the chance per try.'],
  PROB: ['Probe', 'Quality and uses: disarms traps.'],
  REPA: ['Repair tool', 'Quality and uses: mends armour and weapons by the Armorer skill.'],
  LIGH: ['Light', 'Colour, *radius*, flicker or pulse; a carried light (torch, lantern) also burns for a set time.'],
  LEVI: ['Levelled item', 'A list in a container or on a person: one entry at or below the player\'s level, or every one, is picked.'],
  CELL: ['Cell', 'A place. Interiors by name; the outdoors as a grid of squares *8192* units across. Holds everything placed in it, with its water, light and region.'],
  STAT: ['Static', 'A model with collision and nothing else: buildings, rocks, trees, furniture that does nothing. Never moves in the game.'],
  ACTI: ['Activator', 'A model that can be used, mostly to run a script: levers, signs, banners, shrines.'],
  DOOR: ['Door', 'Opens in place, or takes the player to another cell at a set spot. Lock, trap and destination belong to each placed door.'],
  CONT: ['Container', 'Chests, barrels, sacks; *organic* ones (plants) respawn. Contents are on the record; lock, trap and owner belong to each placed one.'],
  REGN: ['Region', 'Name, map colour, the chance of each *weather*, the creature that may wake a sleeper, and ambient sounds.'],
  LAND: ['Landscape', 'The ground of one outdoor cell: *65×65* heights, colours, and *16×16* texture slots.'],
  LTEX: ['Land texture', 'A picture the ground is painted with, by number.'],
  PGRD: ['Path grid', 'The points and links people and creatures walk along in one cell.'],
  SPEL: ['Spell', 'A spell, *ability* (always on), *power* (once a day), disease, blight or curse: up to eight effects and a cost.'],
  ENCH: ['Enchantment', '*Cast when used*, *cast on strike*, *constant effect* or *cast once*; charge and cost. Items point to one.'],
  MGEF: ['Magic effect', 'The game\'s effects: school, base cost, looks and sounds. New ones are made in Create.'],
  DIAL: ['Topic', 'A topic, greeting, persuasion reply, voice or journal. Its *lines* belong to it, tried top to bottom.'],
  INFO: ['Dialogue line', 'The words, who may say them (speaker, race, class, faction, rank, cell), up to six checks of functions and variables, and a *result script*.'],
  SCPT: ['Script', 'MWScript, compiled by the game as it loads: *local* to a thing that names it, or *global*, running on its own.'],
  SSCR: ['Start script', 'A global script started with every new game and every load.'],
  GLOB: ['Global', 'A number every script and dialogue check can read and set: short, long or float.'],
  GMST: ['Game setting', 'One of the engine\'s numbers or texts: costs, rates, prices, messages. Some 1,500 of them.'],
  SKIL: ['Skill', 'One of the 27: its governing attribute, specialisation and how much each use counts towards a rise.'],
  SOUN: ['Sound', 'A sound file with its volume and range.'],
  SNDG: ['Sound generator', 'Which sound a creature makes for footsteps, moans, roars and the like.'],
};
const HM_RUT = {faction: 'FACT', class: 'CLAS', race: 'RACE', birthsign: 'BSGN', skill: 'SKIL', region: 'REGN', sound: 'SOUN', effect: 'MGEF', global: 'GLOB', gmst: 'GMST'};
const hmRec = (t, c, more) => { const x = HM_REC[t]; return x ? {t: (S.typeLabels && S.typeLabels[t]) || x[0], c, b: x[1] + (more ? '\n' + more : '')} : null; };

HM_CARDS.push(
  // the kinds of record in Browse, the Rules page's tabs and rows
  ['[data-t="FX"]', {t: 'Particle effects', c: 'Record kind', b: 'Lights, statics and the rest whose model holds *particles*: flames, smoke, sparks, mist. Found by reading the models themselves, so the list fills in over the first minutes.'}],
  ['[data-t]', el => el.dataset.t ? hmRec(el.dataset.t, 'Record kind', 'Click: every record of this kind, in the list beside.')
    : {t: 'Everything', c: 'Record kind', b: 'Every record in the load order, of every kind. The search box narrows it.'}],
  ['[data-rut]', el => hmRec(HM_RUT[el.dataset.rut], 'Rules', 'A change here applies wherever the game uses it.')],
  ['[data-ruo]', el => { const t = HM_RUT[(document.querySelector('[data-rut].on') || {dataset: {}}).dataset.rut]; const x = HM_REC[t];
    return {t: el.textContent.trim().split('\n')[0].slice(0, 50) || 'Record', c: x ? x[0] : 'Record', b: 'Click to open it. A change to one of the game\'s is saved as an override in your mod; the original file is untouched.'}; }],
  // Browse
  ['[data-ptab="cats"]', {t: 'Categories', c: 'Panel', b: 'Every kind of record, grouped: characters, items, world, magic, quests and dialogue, other. The number is how many of each the load order holds.'}],
  ['[data-ptab="detail"]', {t: 'Record', c: 'Panel', b: 'The record picked in the list: every field, the plugins that change it (the last one wins), where it is used. *✎ Edit* and *⧉ Use as template* start here.'}],
  ['#plugsel', {t: 'Plugin', c: 'Choice', b: '*All plugins*: each record as the game sees it, after every plugin has had its say. Or one plugin: only what that file adds or changes.'}],
  ['#q2', {t: 'Search', c: 'Field', b: 'Narrows the list to records whose ID, name, dialogue text or model path hold every word typed.'}],
  ['#lh-table', {t: 'Table', c: 'Toggle', b: 'The list as a table with columns of your choice — damage, value, level, weight — to sort and compare.'}],
  // Create
  ['[data-ck="build"]', {t: 'Build from pieces', c: 'Create', b: 'Rooms laid out on a grid; walls, doorways, ceilings, stairs and the way out are built from one *style*\'s pieces, then furnished as the game furnishes that kind of room.\nOr a copy of one of the game\'s places, with a door from outside.'}],
  ['[data-ck="ruin"]', {t: 'Dungeon', c: 'Create', b: 'A Dwemer ruin, cave, Velothi tomb, Daedric ruin and more, laid out, lit, stocked and guarded as the game\'s own are, with whoever has moved in. Made again until it suits.'}],
  ['[data-ck="npc"]', {t: 'New NPC', c: 'Create', b: 'A townsperson, quest character, merchant or guard, dressed as the game dresses people of that race and class. Stats are autocalculated from level and class unless set.'}],
  ['[data-ck="container"]', {t: 'Container with contents', c: 'Create', b: 'A chest, crate, barrel or sack with chosen contents. Optionally locked (lock level 1–100) and owned, so taking from it is theft.'}],
  ['[data-ck="item"]', {t: 'New item', c: 'Create', b: 'Clothing, a potion, a tool or another item, started from an existing one. Optionally enchanted. Weapons and armour are made in the Forge.'}],
  ['[data-ck="forge"]', {t: 'Forge', c: 'Create', b: 'A weapon, a piece of armour or a whole set, with the numbers the game gives its type and *material*; then into loot lists, onto people and into merchants\' stock.'}],
  ['[data-ck="book"]', {t: 'Note, letter or book', c: 'Create', b: 'Text to read in the game, placed somewhere or given to someone. A book can also teach a skill.'}],
  ['[data-ck="spell"]', {t: 'New spell', c: 'Create', b: 'A spell, ability, power, disease or curse with chosen effects, given to someone or to the player.'}],
  ['[data-ck="effect"]', {t: 'New magic effect', c: 'Create', b: 'An effect of your own for spells, enchantments and potions: looks like one of the game\'s, does what is picked. Needs OpenMW 0.50 or newer.'}],
  ['[data-ck="lists"]', {t: 'Levelled list', c: 'Create', b: 'Random items or creatures matched to the player\'s level: each entry has the level it starts at; *chance none* leaves it empty that often.'}],
  ['[data-ck="skill"]', {t: 'New skill', c: 'OpenMW 0.52', b: 'A skill of your own, governed by any attribute, rising as the player uses what you name. Can be a school of magic. Needs the mod as an .omwaddon.'}],
  ['[data-ck="attribute"]', {t: 'New attribute', c: 'OpenMW 0.52', b: 'An attribute beside Strength and the rest, to govern skills of your own.'}],
  ['[data-ck="weather"]', {t: 'New weather', c: 'OpenMW 0.52', b: 'A weather made from one of the game\'s: sky, fog and light by the hour, particles and sounds, with its share of the regions picked.'}],
  ['[data-ck="happen"]', {t: 'When… then…', c: 'OpenMW 0.52', b: 'When the player uses, activates or reads something, then a skill rises, items are given, a blessing grows. The building block of new skills.'}],
  ['[data-ck="addlist"]', {t: 'Add to the game\'s lists', c: 'OpenMW 0.52', b: 'Your items or creatures into the game\'s loot and creature lists, alongside what other mods add — no list is overwritten.'}],
  ['[data-ck="lootrule"]', {t: 'Loot rules', c: 'OpenMW 0.52', b: 'Loot picked in play from everything installed, other mods\' too, by kind, words, worth and the player\'s level.'}],
  ['[data-ck="trap"]', {t: 'Trap', c: 'OpenMW 0.52', b: 'A spell that strikes whoever opens, takes or uses a thing: a cursed chest, a burning door, a draining book.'}],
  ['[data-ck="ingred"]', {t: 'Ingredient effects', c: 'OpenMW 0.52', b: 'Any four effects on an ingredient, your own included, so alchemy brews them.'}],
  ['[data-ck="lookat"]', {t: 'Look-at lines', c: 'OpenMW 0.52', b: 'A line shown while the player looks at a thing: a name scratched on a skull, a note on a door.'}],
  ['[data-ck="itemed"]', {t: 'Edit an item or spell', c: 'Create', b: 'Changes an item, spell or enchantment already in the game: stats, effects, looks. Saved as an override in your mod.'}],
  ['[data-ck="givespell"]', {t: 'Give spells to people', c: 'Create', b: 'Teaches spells to everyone who fits — by race, class, faction, a spell known or a skill — in the regions or towns picked. In their records, or by a script that leaves them untouched.'}],
  // Library
  ['#lib-pick, #lib-pickdir', {t: 'Bring in', c: 'Library', b: 'Models (.nif, .obj, .gltf, .glb) and pictures (.png, .jpg, .tga, .dds, .bmp). Models from other programs become Morrowind models; all of it goes where your mods live, so the game uses it at once and a shared mod takes it along.'}],
  ['#lib-browse', {t: 'Browse packs', c: 'Library', b: 'Packs other people share, from folders and links of your choice.'}],
  ['#lib-mkpack', {t: 'Make a pack', c: 'Library', b: 'Prefabs, brushes and Library models in one file, to share or carry to another PC.'}],
  ['#lib-oppack', {t: 'Open a pack', c: 'Library', b: 'Brings in what a pack file holds.'}],
  ['#lib-bench', {t: 'Prefab workbench', c: 'Library', b: 'Builds a prefab from the game\'s own pieces, to place later as one.'}],
  ['[data-lf]', {t: 'Show', c: 'Filter', b: 'Which of your own things the Library lists: models, pictures, sounds, or everything.'}],
  ['#lib-q', {t: 'Search', c: 'Field', b: 'Narrows the Library to names holding the words typed.'}],
  // Characters, Dialogue, Scripts, Rules
  ['[data-ptab="side"]', {t: 'Characters', c: 'Panel', b: 'Everyone in the load order, people and creatures. Pick one to see and change them.'}],
  ['#c-new', {t: 'New character', c: 'Button', b: 'A person of your own: race, class, level, looks, then where they stand.'}],
  ['#c-find, #d-npc', {t: 'Find someone', c: 'Field', b: 'Type a name or ID — Fargoth, caius cosades — and pick them from the list.'}],
  ['#d-newquest', {t: 'New quest', c: 'Button', b: 'A *journal* topic: stages numbered 10, 20, 30…, each a journal entry; one marked *finished* ends it. Stages are set by dialogue results and scripts (Journal, SetJournalIndex).'}],
  ['#d-newtopic', {t: 'New topic', c: 'Button', b: 'A word the player can ask about. It appears in a conversation once a line mentions it, and only people with a line for it answer.'}],
  ['#d-q', {t: 'Find', c: 'Field', b: 'Narrows the topics to those whose name or lines hold the words typed.'}],
  ['[data-dk]', {t: 'Show', c: 'Filter', b: '*Quests*: journals. *Topics*: words to ask about. *Greetings*: what is said on opening a conversation, tried top to bottom. *My mod*: only yours.'}],
  ['#s-new', {t: 'New script', c: 'Button', b: 'An MWScript. Attached to a thing it runs every frame while the thing\'s cell is loaded; started as global, it runs until stopped.'}],
  ['#lu-new', {t: 'New Lua script', c: 'Button', b: 'OpenMW Lua: global, per-player or per-object, reacting to events instead of running every frame. Needs the mod as an .omwaddon.'}],
  ['#scn-newside', {t: 'New scene', c: 'Button', b: 'A scene played in the game: people moving and speaking, camera and effects, in order — a cutscene.'}],
  ['#s-find', {t: 'Find a script', c: 'Field', b: 'Type a script\'s name and pick it from the list.'}],
  ['#ru-new', {t: 'New', c: 'Button', b: 'A new record of the kind shown in the tab above.'}],
  ['#ru-find', {t: 'Find', c: 'Field', b: 'Narrows the records of this kind to those holding the words typed.'}],
  // My mod, Health check, Load order
  ['#mm-release', {t: 'Get ready to share', c: 'Button', b: 'Checks the mod, writes a readme and packs a zip with the plugin and everything it brings along.'}],
  ['#mm-enable', {t: 'Add to the load order', c: 'Button', b: 'Puts your mod\'s plugin into openmw.cfg, so OpenMW loads it when started from its own Launcher too.'}],
  ['[data-hf]', {t: 'Show', c: 'Filter', b: '*Needs fixing*: will break something in the game. *Worth a look*: may. *Good to know*: harmless.'}],
  ['#h-copy, [data-hcopy]', {t: 'Copy', c: 'Button', b: 'As plain text, to paste into a message or a bug report.'}],
  ['#h-save', {t: 'Save as text', c: 'Button', b: 'The whole report as a .txt file, to keep or compare later.'}],
  ['[data-hclean]', {t: 'Clean', c: 'Button', b: 'Takes *identical copies* — records a plugin repeats unchanged from its masters — and empty copies of places out of the plugin. They do nothing but can undo other mods\' changes. A backup is kept first.'}],
  ['#verify-go', {t: 'Check my mod', c: 'Button', b: 'Checks every record of your mod: missing things it points to, broken references, scripts that won\'t compile, and more.'}],
  ['#cf-go', {t: 'Find conflicts', c: 'Button', b: 'Lists records changed by more than one plugin, and which one wins. Conflicts can be settled in a *merged patch* that loads last.'}],
  ['[data-lotoggle]', {t: 'On or off', c: 'Switch', b: 'Whether OpenMW loads this plugin. A plugin others need as a *master* can\'t be left off without them.'}],
  ['[data-lomove]', {t: 'Earlier or later', c: 'Button', b: 'Moves the plugin in the order. Where two change the same record, the later one wins.'}],
  ['[data-lomenu]', {t: 'More', c: 'Menu', b: '*Set as active file*: open this plugin as your mod, saving every change back into it. *Browse what it adds or changes*.'}],
  ['#lo-save', {t: 'Save load order', c: 'Button', b: 'Writes the order and the ticks to openmw.cfg. Until then nothing changes for the game.'}],
  ['#lo-revert', {t: 'Undo my changes', c: 'Button', b: 'Back to the order last saved.'}],
  ['#lo-sort', {t: 'Sort', c: 'Button', b: 'Masters first, then your own rules, the mlox rule files added, and the merged patch last. Moves as little as it can; Save keeps it.'}],
  ['#lo-rules', {t: 'Rules', c: 'Button', b: 'Your own rules (this loads before that) and mlox rule files, used by Sort.'}],
  ['#lr-export', {t: 'Save mine as a file', c: 'Button', b: 'Your rules as an mlox rules file, to give someone. They add it with *Add a rules file*, and their Sort follows it.'}],
  ['[data-lotab]', {t: 'Plugins, data folders, missing files', c: 'Choice', b: '*Plugins*: the content= lines, which records win. *Data folders*: the data= lines, which meshes and textures win; ⚠ when a patch folder is above the mod it patches. *Missing files*: what the plugins and their meshes name that is not found; ⚠ when something is missing.'}],
  ['#mf-again', {t: 'Look again', c: 'Button', b: 'Looks through the folders, archives and meshes again, after installing or removing a mod. Only changed meshes are read twice.'}],
  ['#mf-recs', {t: 'Files records name', c: 'List', b: 'Meshes, icons, sounds, land textures and pictures the records of a plugin name that no data folder or archive has. A missing mesh is invisible or a red "!" in the game; a missing icon a blank square. Green: where the file turned up, in a folder that is not in your data folders (an option left out, or a mod unpacked one level too deep).'}],
  ['#mf-tex', {t: 'Textures inside meshes', c: 'List', b: 'Textures named inside meshes that are there, but not found themselves: the purple (or black) surfaces. *From* is the folder or archive the mesh comes from, *Plugins* the ones that use it. Hover a count for the meshes.'}],
  ['#v3compass', {t: 'Compass', c: '3D view', b: 'North, east, south and west as you look. The mark at the top is the way you face. Click it to face north.'}],
  ['.mm-mode', {t: 'Click and drag', c: 'Button', b: 'What the minimap does. 🎯 *Go*: a click takes you there, a drag looks round. 🔒 *Look*: the view stays put. ✋ *Carry*: drag the map and the view goes with it, facing the same way, the same height over the ground. Click to change.'}],
  ['.mm-follow', {t: 'Follow', c: 'Button', b: 'Centres the minimap on where you are again, and keeps it there as you move.'}],
  ['#lo-paste', {t: 'Check a pasted list', c: 'Button', b: 'Someone else\'s openmw.cfg lines, pasted: masters out of order, names twice, patch folders above their mod, and a corrected list to send back. Nothing of yours changes.'}],
  ['#lp-text', {t: 'Their list', c: 'Field', b: 'Paste content= and data= lines, or plugin names one a line. Bullets and numbers from a chat are fine.'}],
  ['#lp-go', {t: 'Check', c: 'Button', b: 'Reads the pasted list. Masters are known for plugins installed here; your own rules and rules files are followed too.'}],
  ['#lp-copy', {t: 'Copy', c: 'Button', b: 'Copies the corrected lines, ready to send back.'}],
  ['[data-df]', {t: 'Data folder', c: 'Row', b: 'Drag to move. Where two folders have the same file, the lower one\'s is used. The game\'s own folders (🔒) stay first.'}],
  ['#df-save', {t: 'Save folder order', c: 'Button', b: 'Writes the data= lines of your openmw.cfg in this order, after a backup. Only their order changes.'}],
  ['#df-revert', {t: 'Undo my changes', c: 'Button', b: 'Back to the folder order last saved.'}],
  ['#df-sort', {t: 'Sort', c: 'Button', b: 'Moves each patch folder to just under the mod it patches. Nothing else moves; Save keeps it.'}],
  ['#df-again', {t: 'Look again', c: 'Button', b: 'Reads the folders\' files again, after installing or removing a mod.'}],
  // the panels' own buttons, guides
  ['[data-pact="fold"]', {t: 'Fold', c: 'Panel', b: 'Folds the panel away; only its title stays. Again: open.'}],
  ['[data-pact="menu"]', {t: 'Panel menu', c: 'Panel', b: 'Dock it on a side, float it as a window, or open another of its kind.'}],
  ['[data-pedge]', {t: 'Hide the side', c: 'Panel', b: 'Puts a side\'s panels away for more room. Again: back.'}],
  ['[data-vwclose]', {t: 'Close', c: 'Window', b: 'Closes the window. Nothing is lost: what\'s half done stays as it is.'}],
  ['[data-guide]', {t: 'How this works', c: 'Guide', b: 'Opens the guide at the part about this, without leaving the page.'}],
  // the World map's Place panel and Objects filter
  ['#w-filter', {t: 'Filter', c: 'Field', b: 'Narrows the Objects list to things whose ID, name or mod hold every word typed.'}],
  ['#w-play', {t: 'Play here', c: 'Button', b: 'Starts OpenMW in this place with a quick test character, your whole load order and your mod, with the *live link*. Your own saves are untouched.'}],
  ['#w-playspot', {t: 'Pick a spot', c: 'Button', b: 'Click a spot on the map or in 3D: the game starts there, or a running game teleports the player there.'}],
  ['#q-playas', {t: 'Play as', c: 'Choice', b: 'A new test character, or one of yours from their latest save, so a quest can be tried at the right stage.'}],
  ['#q-setup', {t: 'Test setup', c: 'Button', b: 'What the test character starts with: items, spells, quest stages, variables, god mode.'}],
  ['#w-create', {t: 'Create new', c: 'Button', b: 'A place, person, container, item, note, spell or list, in a window over the map. Right-click a spot in the view: *Create here*.'}],
  ['#w-stylepal', {t: 'Style palette', c: 'Button', b: 'Building pieces, furniture, decor and whole sets by style, as the game\'s own places use them.'}],
  ['#w-2win', {t: 'Second window', c: 'Button', b: 'This place in another window, both live: the map in one and 3D in the other, or two angles at once.'}],
  ['#w-place', {t: 'Search to place', c: 'Field', b: 'Anything placeable by name or ID; pick one, then click where it goes. The most used come first.'}],
  ['[data-palchip]', el => ({t: el.dataset.palchip, c: 'Palette', b: 'What the game\'s own places of this culture use of this kind, most used first. Click a picture to place it.'})],
  // the Ground brush
  ['[data-lt="raise"], [data-lt="lower"]', {t: 'Raise and lower', c: 'Ground', b: 'Drag to raise the ground; *Ctrl* lowers (and the other way round on Lower). *Size* and *Strength* below. One stroke, one Undo.'}],
  ['[data-lt="smooth"]', {t: 'Smooth', c: 'Ground', b: 'Evens out bumps under the brush.'}],
  ['[data-lt="flatten"]', {t: 'Flatten', c: 'Ground', b: 'Levels the ground to the height where the stroke starts. *Slope*: onto a slope instead, for a road up a hill.'}],
  ['[data-lt="ramp"]', {t: 'Ramp', c: 'Ground', b: 'Click its foot, then its top: one even slope between, level side to side. *Shift*+click first for bends. Size is how far it reaches either side.'}],
  ['[data-lt="paint"]', {t: 'Paint', c: 'Ground', b: 'Paints a ground texture. *Shift*+click picks the one under the mouse. Each cell holds *16×16* texture spots.'}],
  ['[data-lt="tint"]', {t: 'Tint', c: 'Ground', b: 'The ground\'s own colour, which the game multiplies into its textures: shading under trees, scorched earth. *Ctrl*: back to plain.'}],
  ['[data-lt="scatter"]', {t: 'Scatter', c: 'Ground', b: 'Grass, plants, rocks or trees of this region, spaced as they grow there. *Ctrl* clears what it scattered.'}],
  ['[data-lt="close"]', {t: 'Close', c: 'Ground', b: 'Puts the ground brush away.'}],
  // the old editor's gaps filled (2026-11-30): dialogue
  ['[data-la="copy"]', {t: 'Copy line', c: 'Dialogue', b: 'A new line like this one, put just above it: the same speaker, conditions and result, to change.'}],
  ['[data-la="who"]', {t: 'Shared by', c: 'Dialogue', b: 'Everyone this line\'s speaker tests fit: the ID, race, class, faction and rank, place and sex, less any *not* condition. Its other conditions (quests, items, the player) still have to be true.'}],
  ['#d-tbulk', {t: 'The whole topic', c: 'Dialogue', b: '*Remove my lines*: your mod\'s lines out of this topic, the game\'s own back. *Delete every line in my mod*: the game then says none of them. Either is one Undo.'}],
  ['#le-rank', {t: 'Their rank', c: 'Line', b: 'With a faction: only members of at least this rank say it. *-1*: any rank.'}],
  ['#le-pcfaction', {t: "Player's faction", c: 'Line', b: 'Only said while the player belongs to this faction.'}],
  ['#le-pcrank', {t: "Player's rank", c: 'Line', b: 'With the player\'s faction: only once the player has at least this rank. *-1*: any rank.'}],
  ['#le-sound', {t: 'Voice file', c: 'Line', b: 'A sound file under Sound, spoken with the line. Voice lines (hello, idle, attack) need one; for other lines it\'s optional.'}],
  ['#q-preview', {t: 'Journal preview', c: 'Quest', b: 'The stages as the player reads them in the journal, a day heading over each, with %PCName and the like filled in.'}],
  ['[data-qf="restart"]', {t: 'Restart', c: 'Quest', b: 'Reaching this stage starts the quest again: it leaves the finished quests, as the game\'s repeatable ones do.'}],
  ['#ask-kind', {t: 'Kind of topic', c: 'Dialogue', b: '*Topic*: a word the player clicks. *Voice*: said aloud (hello, idle, attack, flee). *Greeting*: first words. *Persuasion*: admire, intimidate, taunt and bribe answers.'}],
  ['#sb-x', {t: 'Close', c: 'Window', b: 'Closes the list.'}],
  ['#jp-x', {t: 'Close', c: 'Window', b: 'Closes the preview.'}],
  // placed things and records
  ['[data-owflag="persistent"]', {t: 'References persist', c: 'Record', b: 'Its placed copies stay loaded even far away, so a script can name one by its ID (*Disable*, *PositionCell*). For people and creatures: their bodies stay.'}],
  ['[data-owflag="blocked"]', {t: 'Blocked', c: 'Record', b: 'Marks the record to be kept as it is by tools that merge or clean plugins.'}],
  ['#rp-many', {t: 'Apply to all selected', c: 'Button', b: 'Gives this owner (and lock, key and trap) to every selected object that can take them; the rest of each stays as it was. One Undo.'}],
  // find text
  ['#ft-q', {t: 'Find text', c: 'Field', b: 'Words to look for in every dialogue line and journal entry, their results, every script and every book. Enter looks.'}],
  ['#ft-case', {t: 'Match case', c: 'Choice', b: 'Only where the capital letters match too.'}],
  ['#ft-go', {t: 'Find', c: 'Button', b: 'Looks. Click a hit to open it: the topic, the script at that line, or the book.'}],
  ['#ft-x', {t: 'Close', c: 'Window', b: 'Closes Find text; the words stay for next time.'}],
  // pickers
  ['#ic-gq', {t: "The game's icons", c: 'Field', b: 'Search the game\'s own icons by their file names; click one to use it as it is.'}],
  ['#mp-q', {t: 'A model', c: 'Field', b: 'Search the game\'s meshes and your Library\'s models by name or folder (*x ex_hlaalu*). Click one to use it.'}],
  ['#mp-x', {t: 'Cancel', c: 'Window', b: 'Closes the picker, nothing chosen.'}],
  // world tests
  ['#wt-mine', {t: 'Test my mod', c: 'Button', b: 'The world tests over your mod\'s places, ground and records: at once.'}],
  ['#wt-all', {t: 'Test the whole load order', c: 'Button', b: 'Every place and plugin: doors to nowhere, interiors with no way out, land seams, meshes that won\'t load, topics of two kinds, people walking with no path grid, masters changed since a plugin was made. A minute or two, in the background.'}],
  ['[data-wtgo]', {t: 'Go to', c: 'Link', b: 'Opens the place on the World map.'}],
  // paths, cells, people
  ['#w-pathspace', {t: 'Spacing', c: 'Choice', b: 'How far apart the points are when they are made: *Close* for cramped places, *Wide* for open ground.'}],
  ['#xc-sleep', {t: 'No sleeping here', c: 'Cell', b: 'Resting in this outdoor cell says it\'s illegal, as in towns.'}],
  ['#xc-colon', {t: 'Own map colour', c: 'Cell', b: 'This cell gets a colour of its own on the game\'s map; off, its region\'s.'}],
  ['#xc-col', {t: 'Map colour', c: 'Cell', b: 'The colour it shows on the game\'s map.'}],
  ['#xc-save', {t: 'Save', c: 'Button', b: 'Keeps the cell\'s settings. One Undo.'}],
  ['[data-cf="persistent"]', {t: 'Corpses persist', c: 'Person', b: 'The body stays where they fall and isn\'t cleared away, and a script can name them by ID.'}],
  ['[data-aispot]', {t: 'From the map', c: 'Button', b: 'Takes the spot from the World map: what\'s selected there, or else the middle of the view.'}],
  ['[data-aiview]', {t: 'View location', c: 'Button', b: 'Opens the World map at the package\'s spot.'}],
  // the 3D view
  ['#v3lfall', {t: 'Falloff', c: 'Ground', b: 'How much of the brush fades towards its edge. *100%*: soft all the way in. *0%*: a hard edge, the whole brush at full strength.'}],
  ['[data-v3v="boxes"]', {t: 'Boxes', c: 'View', b: 'A box round each thing: the space it takes.'}],
  ['[data-v3v="lightr"]', {t: 'Light reach', c: 'View', b: 'Rings round each light at the distance it reaches, in its colour.'}],
  ['[data-v3speed="move"]', {t: 'Camera moves', c: 'Setting', b: 'How fast the movement keys fly the camera.'}],
  ['[data-v3speed="look"]', {t: 'Camera turns', c: 'Setting', b: 'How far the camera turns for a move of the mouse.'}],
  ['[data-v3speed="turn"]', {t: 'Things turn', c: 'Setting', b: 'How far a wheel step turns something being placed.'}],
  // items
  ['[data-iepf="part"]', {t: 'Place on the body', c: 'Item', b: 'Where this piece covers: chest, a hand, a foot…'}],
  ['[data-iepf="male"]', {t: "Men's body part", c: 'Item', b: 'The body part (a mesh) that shows there on men.'}],
  ['[data-iepf="female"]', {t: "Women's body part", c: 'Item', b: 'The one that shows on women; empty, the men\'s shows on them too.'}],
  ['#iep-add', {t: 'A place on the body', c: 'Button', b: 'Adds another place it covers.'}],
  ['[data-iepdel]', {t: 'Remove', c: 'Button', b: 'Takes this place off the piece.'}],
  ['#ie-toench', {t: 'Copy to an enchantment', c: 'Button', b: 'A new enchantment with this spell\'s effects and its cost worked out, of the kind beside, to put on an item.'}],
  ['#ie-toench-kind', {t: 'Kind of enchantment', c: 'Choice', b: '*When used*, *On strike* (weapons), *Cast once* (scrolls) or *Constant* (worn, on the wearer).'}],
  // File menu: text, several plugins
  ['[data-op="mergemany"]', {t: 'Merge several plugins', c: 'File', b: 'Tick plugins of your load order and each is merged into this mod, in load order. The files are only read.'}],
  ['[data-op="textio"]', {t: 'Records as text', c: 'File', b: 'One kind of record as a table of text for a spreadsheet or a translator, and read back: only what changed is changed, as one Undo.'}],
  ['#tio-kind', {t: 'Kind', c: 'Choice', b: 'Which records the table holds.'}],
  ['#tio-mine', {t: "Only my mod's", c: 'Choice', b: 'Only the ones your mod makes or changes.'}],
  ['#tio-export', {t: 'Export', c: 'Button', b: 'Saves the table as a .txt file: an ID, then each name, model and number, a tab between.'}],
  ['#tio-text', {t: 'The table', c: 'Field', b: 'Paste the table back here, changed (or open its file below).'}],
  ['#tio-file', {t: 'Open a file', c: 'Field', b: 'Reads a table saved before into the box.'}],
  ['#tio-dry', {t: 'Check what would change', c: 'Button', b: 'Lists the changes without making them.'}],
  ['#tio-go', {t: 'Read it into my mod', c: 'Button', b: 'Changes each record whose values differ, in your mod, as one Undo.'}],
  ['#tio-x', {t: 'Close', c: 'Window', b: 'Closes the window.'}],
  ['[data-mmn]', {t: 'Merge this one', c: 'Choice', b: 'Tick to merge this plugin into your mod.'}],
  ['#mm-go', {t: 'Merge the ticked', c: 'Button', b: 'Merges each ticked plugin into this mod, one after another, a backup kept first.'}],
  ['#mm-x', {t: 'Cancel', c: 'Window', b: 'Closes it; nothing is merged.'}],
  // landing, leaning, the arrows, Not on each other (2026-12-02)
  ['#v3rest', {t: 'Land on surfaces', c: 'Snap', b: 'After a move, it comes to rest on what\'s below. Several things, a group, a paste or a prefab: each piece onto what\'s under itself, and one resting on another rides down with it.'}],
  ['#v3tools [data-v3="lean"]', {t: 'Lean with the ground', c: 'Snap', b: 'Landing on the ground, each tilts with the slope, up to 35°; on steeper ground it stays upright. On a table or a floor, upright as before. Turning it on turns Land on too.'}],
  ['#v3lean', {t: 'Lean with the ground', c: 'Snap', b: 'Landing on the ground, each tilts with the slope, up to 35°; on steeper ground it stays upright. On a table or a floor, upright as before. Ticking it turns Land on surfaces on.'}],
  ['[data-sfstep]', {t: 'Step', c: 'Field', b: 'One step up or down: a unit, a degree, 0.01 of size. *Shift*: ten. *Ctrl*: a tenth. Hold to repeat; ↑ and ↓ in the box do the same. It moves as you click; a run of clicks is one Undo.'}],
  ['#v3lapart', {t: 'Not on each other', c: 'Scatter', b: 'Each new thing kept clear of what stands there and of the rest of the stroke, by their real sizes: no fern inside a rock, no tree on a tree.'}],
  // the shelf (shelf.js)
  ['[data-shelfopen]', {t: 'Shelf', c: 'Button', b: 'Opens these as a wide strip along the bottom of the view: bigger pictures, and every other kind of thing too.'}],
  ['[data-shmode="place"]', {t: 'For this place', c: 'Shelf', b: 'What places like this one hold, by purpose: the Place panel\'s palette, bigger.'}],
  ['[data-shmode="pieces"]', {t: 'Pieces', c: 'Shelf', b: 'A style\'s building pieces, by kind (walls, floors, doorways…), the ones the game\'s buildings use most first.'}],
  ['[data-shmode="prefabs"]', {t: 'Prefabs', c: 'Shelf', b: 'Groups of things you saved; click one, then click where it goes, placed whole.'}],
  ['[data-shmode="library"]', {t: 'Library', c: 'Shelf', b: 'Your own models and sounds from the Library page.'}],
  ['#sh-style', {t: 'Style', c: 'Shelf', b: 'Which style\'s pieces the shelf shows: Hlaalu, Redoran, Imperial…'}],
  ['[data-shpk]', {t: 'Kind of piece', c: 'Shelf', b: 'Walls, floors, doorways, stairs…'}],
  ['[data-shpf]', {t: 'A prefab', c: 'Shelf', b: 'Click, then click where it goes: placed whole, as one Undo.'}],
  ['[data-shlib]', {t: 'From your Library', c: 'Shelf', b: 'Click, then click where it goes.'}],
  ['[data-gorecent]', {t: 'Been there lately', c: 'Place', b: 'A place you opened before: click to go back.'}],
  ['[data-shmode="all"]', {t: 'Everything', c: 'Shelf', b: 'Every kind of thing in the game, a tab each, the most used first. Search for the rest.'}],
  ['[data-shkind]', {t: 'Kind', c: 'Shelf', b: 'Which kind the shelf shows.'}],
  ['[data-shpal]', {t: 'Purpose', c: 'Shelf', b: 'Which of this place\'s groups the shelf shows: furniture, hangings, lights…'}],
  ['#sh-q', {t: 'Search', c: 'Shelf', b: 'Words in the names or IDs of this kind (*de_candle*).'}],
  ['[data-shbig]', {t: 'Picture size', c: 'Shelf', b: 'Bigger or smaller pictures.'}],
  ['[data-shclose]', {t: 'Put it away', c: 'Shelf', b: 'Closes the shelf. View › Shelf brings it back.'}],
  ['#wshelf .shgrip', {t: 'Height', c: 'Shelf', b: 'Drag to make the shelf taller or shorter.'}],
  ['#wshelf .tile', {t: 'A thing to place', c: 'Shelf', b: 'Press it and it\'s the brush: click in the view to place it. Or drag it into the view.'}],
  // Scripts › Events (events.js)
  ['.evs-h', {t: 'Events', c: 'Scripts', b: 'Scripts made from rows, no code: *when* something happens, *only if* its tests are true, *do* its steps.'}],
  ['[data-evopen]', {t: 'The event sheet', c: 'Scripts', b: 'Opens the sheet of rows. The count is of rows kept.'}],
  ['[data-sw="events"]', {t: 'Events, no code', c: 'Scripts', b: 'Rows of when → only if → do, written as an OpenMW Lua script for you.'}],
  ['[data-evf="on"]', {t: 'On', c: 'Row', b: 'Off: the row is kept on the sheet but left out of the game.'}],
  ['[data-evf="name"]', {t: 'Name', c: 'Row', b: 'What the row is for, in your words. It heads the row in the script too.'}],
  ['[data-evf="once"]', {t: 'Once', c: 'Row', b: 'Only the first time it comes up. Off: every time.'}],
  ['[data-evact="up"]', {t: 'Move up', c: 'Row', b: 'Rows are written in this order; one that starts at the same moment as another runs before it.'}],
  ['[data-evact="down"]', {t: 'Move down', c: 'Row', b: 'Later in the order.'}],
  ['[data-evact="dup"]', {t: 'Copy the row', c: 'Row', b: 'A copy just below, to change.'}],
  ['[data-evact="del"]', {t: 'Remove the row', c: 'Row', b: 'Takes it off the sheet. Undo my edits (or Undo after Save) brings it back.'}],
  ['[data-evpick]', {t: 'Block', c: 'Row', b: 'What this part is: a *when*, a test, or a step. Picking another clears its blanks.'}],
  ['[data-evb]', {t: 'Blank', c: 'Row', b: 'Fill it in: a name searches as you type; the row says ⚠ if it names nothing that exists.'}],
  ['[data-evnot]', {t: 'Not', c: 'Row', b: 'The test the other way round: only if it is *not* true.'}],
  ['[data-evf="join"]', {t: 'All or any', c: 'Row', b: '*All of these*: every test must be true. *Any of these*: one is enough.'}],
  ['[data-evadd]', {t: 'Add', c: 'Row', b: '*+ Only if*: another test. *+ Step*: another thing it does, after the last.'}],
  ['[data-evdel]', {t: 'Remove', c: 'Row', b: 'Takes this test or step out.'}],
  ['[data-evmv]', {t: 'Earlier or later', c: 'Row', b: 'Steps run top to bottom; a Wait holds the ones after it.'}],
  ['[data-evspot]', {t: 'From the map', c: 'Row', b: 'Takes the spot from the World map: what\'s selected there, or the middle of the view.'}],
  ['#ev-add', {t: 'New row', c: 'Button', b: 'A row to fill in: when, only if, do.'}],
  ['#ev-example', {t: 'Start from an example', c: 'Choice', b: 'A row already laid out (a lever and a hidden door, a note that starts a quest…), its blanks left for you.'}],
  ['#ev-save', {t: 'Save', c: 'Button', b: 'Keeps the sheet in your mod and writes its script, as one Undo. Rows with a problem are kept but left out of the game.'}],
  ['#ev-revert', {t: 'Undo my edits', c: 'Button', b: 'Puts the sheet back as last saved.'}],
  ['#ev-script', {t: 'See the script', c: 'Button', b: 'The OpenMW Lua the sheet writes: each row a small function under its own heading. Written again on each Save.'}],
  ['#ev-sx', {t: 'Close', c: 'Window', b: 'Closes the script.'}],
  ['[data-evhappen]', {t: 'Open in When… then…', c: 'Button', b: 'Rules made with Create › When… then… run as they are: change them there.'}],
);

// ---------------------------------------------------------------- the card
function hmCss(){
  if ($('#hm-css')) return;
  const c = document.createElement('style'); c.id = 'hm-css';
  c.textContent = `
  .hmcard{position:fixed;z-index:10001;width:330px;max-width:calc(100vw - 16px);pointer-events:none;background:var(--panel2);border:1px solid var(--goldline);
    border-radius:6px;box-shadow:0 10px 32px #000c;color:var(--text);font:12.5px/1.45 var(--font-body,Inter,"Segoe UI",sans-serif);display:none}
  .hmcard.on{display:block}
  .hmcard .hm-hd{display:flex;align-items:baseline;gap:8px;padding:7px 11px 6px;border-bottom:1px solid var(--line);background:#ffffff06}
  .hmcard .hm-t{color:var(--gold2);font-weight:600;font-size:13.5px;flex:1}
  .hmcard .hm-c{color:var(--faint);font-size:10.5px;letter-spacing:.08em;text-transform:uppercase}
  .hmcard .hm-b{padding:7px 11px 8px}
  .hmcard .hm-b p{margin:0 0 5px}.hmcard .hm-b p:last-child{margin:0}
  .hmcard .hm-b ul{margin:0 0 5px;padding-left:16px}
  .hmcard em{font-style:normal;color:var(--gold2)}
  .hmcard .hm-f{display:flex;flex-wrap:wrap;gap:4px 10px;padding:5px 11px 7px;border-top:1px solid var(--line);color:var(--muted);font-size:11.5px}
  .hmcard kbd{font:11px var(--mono);color:var(--text);background:var(--deep);border:1px solid var(--line2);border-radius:4px;padding:0 5px}
  .hmcard .hm-row{display:flex;gap:8px}.hmcard .hm-row span:first-child{color:var(--faint);min-width:72px}
  .hmcard .hm-own{color:var(--muted)}
  #hmbtn.on{color:var(--gold2);background:color-mix(in srgb,var(--gold) 24%,transparent);border-color:var(--gold)}`;
  // (no "help" pointer while it's on: the big question mark beside the arrow covered the cards' own text, the user,
  // 2026-12-02)
  document.head.appendChild(c);
}

function hmText(s){
  // (*word* a term, "• " a point; everything else escaped)
  const lines = String(s || '').split('\n');
  let out = '', list = [];
  const flush = () => { if (list.length){ out += '<ul>' + list.map(x => '<li>' + x + '</li>').join('') + '</ul>'; list = []; } };
  for (const l of lines){
    const h = esc(l.replace(/^•\s*/, '')).replace(/\*([^*]+)\*/g, '<em>$1</em>');
    if (/^•/.test(l)) list.push(h); else { flush(); if (l.trim()) out += '<p>' + h + '</p>'; }
  }
  flush();
  return out;
}
function hmKeys(k){
  if (!k) return '';
  if (typeof CF_ACT !== 'undefined' && typeof cfKeysOf === 'function'){
    const a = CF_ACT.find(x => x.id === k);
    if (a){ const ks = cfKeysOf(a); return ks.length ? ks.map(x => `<kbd>${esc(x)}</kbd>`).join(' ') : ''; }
  }
  return `<kbd>${esc(k)}</kbd>`;
}
function hmShow(html, x, y){
  const c = HM.card; c.innerHTML = html; c.classList.add('on');
  const w = c.offsetWidth, h = c.offsetHeight;
  let l = x + 18, t = y + 20;
  if (l + w > innerWidth - 8) l = Math.max(8, x - w - 14);
  if (t + h > innerHeight - 8) t = Math.max(8, y - h - 14);
  c.style.left = l + 'px'; c.style.top = t + 'px';
}
function hmHide(){ if (HM.card) HM.card.classList.remove('on'); HM.at = null; }

function hmCardFor(sel){ const x = HM_CARDS.find(([k]) => k === sel); return x ? x[1] : null; }
// the entry for a control: its own, or its short tip as it stands
function hmEntry(el){
  for (let e = el, depth = 0; e && e !== document.body && depth < 6; e = e.parentElement, depth++){
    for (const [sel, card] of HM_CARDS){ try { if (e.matches(sel)){ const c = typeof card === 'function' ? card(e) : card; if (c) return {el: e, card: c}; } } catch (x){} }
    // (a second panel of a kind is named "cells~1": its kind's entry)
    const pt = e.dataset && e.dataset.ptab;
    if (pt && pt.includes('~')){ const c = hmCardFor(`[data-ptab="${pt.split('~')[0]}"]`); if (c) return {el: e, card: c}; }
  }
  const ctl = el.closest('button, input, select, textarea, label, [title], [data-wtip], .ptab');
  if (!ctl || ctl === document.body) return null;
  const own = ctl.getAttribute('title') || ctl.dataset.wtip || '';
  let name = '';
  if (ctl.matches('input, select, textarea')){
    const lab = ctl.closest('label') || (ctl.id && document.querySelector(`label[for="${CSS.escape(ctl.id)}"]`));
    name = lab ? lab.textContent.trim() : (ctl.getAttribute('placeholder') || ctl.getAttribute('aria-label') || '');
  } else name = (ctl.querySelector('.tl, b, span') || ctl).textContent.trim();
  name = name.replace(/\s+/g, ' ').slice(0, 60);
  if (!own && !name) return null;
  return {el: ctl, own: true, card: {t: name || 'This', c: ctl.matches('input, textarea') ? 'Field' : ctl.matches('select') ? 'Choice' : '', b: own}};
}
function hmCardHtml(card, own){
  const keys = hmKeys(card.k);
  return `<div class="hm-hd"><span class="hm-t">${esc(card.t)}</span>${card.c ? `<span class="hm-c">${esc(card.c)}</span>` : ''}</div>
    ${card.b ? `<div class="hm-b${own ? ' hm-own' : ''}">${hmText(card.b)}</div>` : ''}
    ${keys ? `<div class="hm-f"><span>Keys ${keys}</span></div>` : ''}`;
}

// a thing on the map or in the 3D view (its kind as one of it: Static, not Statics)
const HM_KIND = {STAT: 'Static', ACTI: 'Activator', DOOR: 'Door', CONT: 'Container', LIGH: 'Light', NPC_: 'Person', CREA: 'Creature',
  LEVC: 'Levelled creature', LEVI: 'Levelled item', WEAP: 'Weapon', ARMO: 'Armour', CLOT: 'Clothing', BOOK: 'Book', INGR: 'Ingredient',
  ALCH: 'Potion', APPA: 'Apparatus', LOCK: 'Lockpick', PROB: 'Probe', REPA: 'Repair item', MISC: 'Misc item'};
function hmRefHtml(ck, r){
  const kind = HM_KIND[r.type] || (S.typeLabels && S.typeLabels[r.type]) || r.type || 'Thing';
  const rows = [['ID', r.id]];
  rows.push(['From', r.new ? 'added by your mod' : r.mine ? `${r.src}, changed by your mod` : r.src]);
  if (r.to) rows.push(['Leads to', r.to.label || r.to.cell || r.to.key || '']);
  if (r.light && r.light[3]) rows.push(['Light', `radius ${Math.round(r.light[3])}`]);
  if (r.s && r.s !== 1) rows.push(['Scale', '×' + r.s]);
  if (r.p) rows.push(['Position', r.p.slice(0, 3).map(v => Math.round(v)).join(', ')]);
  const state = [];
  if (r.arch) state.push(W.lockArch ? 'Architecture: held by Lock walls' : 'Architecture');
  if (W.locks && W.locks.has(ck + '|' + r.k)) state.push('Locked in the Objects list');
  const person = r.type === 'NPC_' || r.type === 'CREA';
  const what = {NPC_: 'A person. Their class, faction, wares and lines are on their card.', CREA: 'A creature.',
    DOOR: r.to ? 'A door to another place.' : 'A door that opens in place; it leads nowhere.', CONT: 'A container: what it holds is on its card.',
    LIGH: 'A light: lights what\'s around it in the game.', STAT: 'A static: scenery that never moves in the game.',
    ACTI: 'An activator: something the player can use, often with a script.'}[r.type] || '';
  const lore = HM_REC[r.type] ? HM_REC[r.type][1] : '';
  return `<div class="hm-hd"><span class="hm-t">${esc(r.name || r.id)}</span><span class="hm-c">${esc(kind)}</span></div>
    <div class="hm-b">${what ? `<p>${esc(what)}</p>` : ''}${lore ? `<div class="hm-own" style="margin-bottom:5px">${hmText(lore)}</div>` : ''}${rows.map(([a, b]) => `<div class="hm-row"><span>${esc(a)}</span><span>${esc(b)}</span></div>`).join('')}
      ${state.length ? `<p style="margin-top:5px;color:var(--amber)">${state.map(esc).join(' · ')}</p>` : ''}</div>
    <div class="hm-f"><span>Click: select</span><span>Double-click: its window</span><span>Right-click: ${person ? 'their card, more' : 'more'}</span></div>`;
}
function hmMapRef(e){
  const cv = $('#map');
  if (e.target !== cv || typeof hitTest !== 'function' || W.drag) return false;
  const hit = hitTest(e.offsetX, e.offsetY);
  if (!hit) return false;
  const t = $('#maptip'); if (t) t.style.display = 'none';
  hmShow(hmRefHtml(hit[0], hit[1]), e.clientX, e.clientY);
  return true;
}
function hmV3Ref(e){
  if (typeof V3 === 'undefined' || !V3.on || !V3.renderer || e.target !== V3.renderer.domElement || typeof v3Pick !== 'function') return false;
  const h = v3Pick(e, true);
  if (!h || !h.obj || !h.obj.r) return false;
  const k = h.key, cut = k.lastIndexOf('|');
  hmShow(hmRefHtml(cut > 0 ? k.slice(0, cut) : W.key, h.obj.r), e.clientX, e.clientY);
  return true;
}

function hmMove(e){
  if (!HM.on || e.buttons) { if (e.buttons) hmHide(); return; }
  const now = performance.now();
  // (the 3D view and the map: what's under the mouse, a few times a second; a ray into the scene is not free)
  if (e.target && e.target.tagName === 'CANVAS'){
    if (now - HM.pick < 90) return;
    HM.pick = now;
    if (hmV3Ref(e) || hmMapRef(e)){ HM.at = e.target; return; }
    hmHide(); return;
  }
  const hit = hmEntry(e.target);
  if (!hit){ hmHide(); return; }
  if (hit.el !== HM.at) HM.at = hit.el;
  hmShow(hmCardHtml(hit.card, hit.own), e.clientX, e.clientY);
}

function hmSet(on){
  hmCss();
  HM.on = !!on;
  if (!HM.card){ HM.card = document.createElement('div'); HM.card.className = 'hmcard'; document.body.appendChild(HM.card); }
  document.body.classList.toggle('hm-on', HM.on);
  const b = $('#hmbtn'); if (b) b.classList.toggle('on', HM.on);
  if (!HM.on) hmHide();
  else toast('What\'s this? is on: point at anything. Esc or Shift+F1 ends it.');
}

(function(){
  document.addEventListener('pointermove', hmMove, true);
  document.addEventListener('pointerdown', () => { if (HM.on) hmHide(); }, true);
  document.addEventListener('wheel', () => { if (HM.on) hmHide(); }, {passive: true, capture: true});
  // (on the window, ahead of the page's own Esc handlers, which stop the key once they've used it)
  window.addEventListener('keydown', e => { if (HM.on && e.key === 'Escape') hmSet(false); }, true);
  const b = $('#hmbtn'); if (b) b.onclick = () => hmSet(!HM.on);
  if (typeof CF_ACT !== 'undefined') CF_ACT.push({id: 'whatsthis', label: 'What\'s this? (long tips on everything)', keys: ['Shift+F1'], typing: true, any: true, run: () => hmSet(!HM.on)});
})();
