# Scripts and game rules

*Morrowind scripts and OpenMW Lua scripts, and the game's own rules: factions, classes, races, birthsigns, skills,
regions, sounds, magic effects, global variables and game settings.*

## Morrowind scripts (MWScript)

The **Scripts** page: **+ New script**, **Open a script** (search any, e.g. LocalState), and **In my mod** for yours.

- The editor colours the script and numbers its lines.
- **A checker explains mistakes in plain words as you type**: a missing `endif`, a command spelt wrong, an ID that
  isn't in your load order.
- **A searchable list of every command**, with examples, sits beside it.
- OpenMW compiles scripts itself when the game starts, so what you save takes effect directly.

Attach a script to an object, a person or a creature from its editor (the **Script** box), or run it from dialogue
(a line's result script).

The checker also follows the game's own editor on these: a variable named on someone (`"caius cosades".x`) must be
in their script; sounds, races and spells are checked by kind; at most 9 ifs and whiles inside each other; at most 9
texts in quotes after MessageBox or Choice; Journal can't be tested in an if (use GetJournalIndex); ModRegion's
weather chances must add up to 100.

## OpenMW Lua scripts

**Lua scripts (OpenMW)** on the Scripts page, with **+ New Lua script**. Lua can do what MWScript can't: new menus,
keys, timers, changing the world as you play. Pick what the script is for (attached to objects, the player, or the
whole game); the editor checks it as you type.

**✦ Write with AI** in the editor: say what the script should do, and the AI writes it (or changes the one you have),
for you to read over and Save. It uses **a model on this PC**: in Settings → AI, give the address of the app that
runs it and press **Find models**. Ollama,
LM Studio (its server on), llama.cpp's llama-server, KoboldCpp and most others work; their addresses are in the
box's tip.

- The AI is given OpenMW's own list of its Lua, read from your OpenMW install, so it picks functions that exist.
- Put names of places and things in quotes ("Balmora, Guild of Mages", "Caius Cosades"): the Workshop looks them up in
  your game and gives the AI their real IDs, and for a place a spot to arrive at. An ID your game doesn't have is
  pointed out.
- What it writes is checked: its shape, OpenMW's rules for that kind of script, and every function and field against
  that same list (a name OpenMW doesn't have, or one only a whole-game script may use). Anything found goes back to
  the AI to put right, twice at most; what is left shows under the editor.
- A script on objects that needs the whole game to do something (moving the player, giving items) asks for it; the
  AI writes that part too, and offers to add it as its own script.
- Each script it writes starts with a line saying which model wrote it. Try it in the game before sharing the mod:
  the checks catch scripts that can't work, not ones that run but do the wrong thing, and a small model on a PC
  writes weaker scripts than a big one.

The editor itself also marks names that aren't in OpenMW's list, as warnings (the list now and then trails the game),
and shows the Lua errors the game wrote about the script in its log (openmw.log) the last time it ran. **✦ Fix** sends
both to the AI to put right, the script unsaved after, as with Write.

Lua only works in an **OpenMW .omwaddon**. If your mod is a plain .esp, Lua scripts you write are kept in the
project but not saved into the mod.

Some Workshop tools write small Lua scripts for you: your own magic effects, sliding panels, Tamriel Data's effects.

## Global variables and game settings

- **🌐 Global variables**: numbers every script and dialogue line can read and change: quest flags, counters, choices
  the player made.
- **⚙ Game settings**: the game's own rules: prices, jump height, bounties, how fast skills rise… Change them
  carefully, since they affect the whole game.

Both are on the Scripts page (Shared numbers and rules) and the Rules page.

## The Rules page

| Tab | What's in it |
|---|---|
| 🏛 Factions | Guilds, Great Houses and other groups: ranks with what it takes to be promoted, the skills they care about, how they feel about other factions. |
| 🎓 Classes | What characters are good at. Classes ending in "Service" sell things when their characters use automatic stats. |
| 🧝 Races | Starting attributes, skill bonuses, size and built-in powers. |
| ✨ Birthsigns | The sign chosen at the start and the spells or abilities it gives. |
| 📚 Skills | The 27 skills: which attribute governs each, combat, magic or stealth, and how much each use raises it. None can be added. |
| 🌦 Regions & weather | See *Sky, regions and weather*. |
| 🔊 Sounds | Every sound the game can play: its file, how loud it is and how far it carries. Make a new one from any sound file in your game or your Library. |
| 🪄 Magic effects | Their school, base cost, colour, pictures and sounds. Your own (made with Lua) are listed first; see *Items, spells and the Forge*. |
| 🌐 Global variables, ⚙ Game settings | As above. |

**＋ New** makes a new one where the game allows it (not for skills, magic effects or game settings, which are
fixed sets, as in the Construction Set).

## Events

**Scripts › 📋 Events** makes scripts from rows, with no code. Each row has three parts:

- **When**: what starts it. The player activates something, uses an item, opens a book, enters a place or comes near
  something; a quest reaches a stage; someone dies; a time of day comes; a global reaches a value; or the mod first
  runs in a game.
- **Only if**: tests that must all be true (or, with **any of these**, one of them). The player has an item, a quest's
  stage, in a place, a skill, attribute or level, the time of day, a global's value, a counter of yours, a chance,
  someone dead. **not** turns a test round.
- **Do**: steps, top to bottom. A message, a quest stage (its journal entry written), items or gold given or taken,
  something appearing or disappearing, the player moved, a global or a counter set, a spell cast, a sound, and
  **Wait** between steps.

Tick **Once** for a row that should happen only the first time. Names search as you type, and a row says ⚠ when it
names something that doesn't exist; such a row is kept but left out of the game until it's put right. **Start from an
example** lays out a common row for you to fill in.

**Save** keeps the sheet in your mod as one Undo and writes it as an OpenMW Lua script (an .omwaddon mod is needed).
**See the script** shows it: each row is a small function under its own heading, so you can learn from it. Rules made
with When… then… are listed under the rows and run as they are.

## Things that move: hidden doors and panels

Right-click a placed object for **🚪 Make this a door to…**, **↪ Rotating panel…** and **⇆ Sliding panel…** (a
panel that slides aside, used directly or pulled by another object, such as a lever or a book). The Workshop
writes the scripts in the game's own way. See *Building interiors*.

## Scripts on statics

Statics can't hold a script in the game. Right-click one for **⚙ Make scriptable (an activator)…**, or use the
button where its Script field would be: it becomes an activator with the same model, which looks and blocks the
same and shows no name. Your own statics change in place; one from the game or another mod gets an activator copy,
for this one, every one in the place or every one in the game. Select a group (a whole town, say) and right-click
it for **⚙ Make the statics scriptable…** to give all of them one script at once. One Undo takes it back.

The window can write the script too: **gone once a quest reaches a stage**, or **there only once it does**. A town
a quest destroys is one group made "gone", the ruins that replace it another made "there only", at the same stage.

### Buildings that burn

Burning buildings is a **When… then…** (Create › When… then…; **🔥 A house that burns** in its examples fills it in).
**When** a quest reaches a stage, **then** *Set buildings alight*: select the buildings on the World map and press
**＋ Those selected on the map**. The fire catches at one spot and spreads over the roofs, then the walls, until they
are engulfed in the game minutes you give; then it burns down (the fire and the buildings gone), goes out, or burns on.
It is the game's own fire and smoke, made by your mod's When… then… script as the minutes come, wherever the player is:
nothing placed, no script of its own.

## Scenes

A scene is a cutscene: camera shots, people playing their animations, spoken lines, music, fades, videos, and what
happens at the end. **🎬 Scenes** is in the Scripts and Dialogue menus.

**Making one.** Open the place on the World map, then **+ New scene**. The scene maker has:
- **People**: add the ones standing in the place. The player can be kept still, with the weapon put away.
- **Shots**: **+ Shot from the 3D view** takes the 3D view's camera as it is (frame it there first); **+ Shot on
  someone** aims at a person as a close-up, medium, wide or over the player's shoulder, and **push in** moves the
  camera slowly closer. **👁** shows a shot in the 3D view.
- **Animations**: what each person plays and when, from the animations they really have.
- **Lines**: who says what, and a voice file if you have one (their lips move).
- **Screen and sound**: fades, black bars, music, a video.
- **At the end**: the player gets the controls back; a quest stage or a global variable can be set.
- **Starts when**: only when asked (another script, or ▶ Play), the player coming near a spot, a quest reaching a
  stage, or a global variable set to 1 (from a dialogue result, for example).

The **timeline** shows what happens when; click it to pick the time new things start at. **Check** finds what would
stop it playing; **Save** keeps it in your mod with Undo (File › Save writes it). In a game started with **Play
here**, **▶ Play in the game** plays it as last saved.

In the game, Space or Enter skips a scene; its end always runs. Scenes play in an .omwaddon mod.

A coding agent can make scenes too (ask it for a cutscene: see *Coding with AI*), and so can a modding program
connected to the Workshop (**Settings › Connected programs**). Theirs show here with yours.

## Effects in the game

Your own magic effects can shake the ground, change the weather, summon, teleport and more, with no scripting of
your own. See *Items, spells and the Forge*.
