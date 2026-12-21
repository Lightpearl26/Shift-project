# Shift project

---

**Project name** : Shift project  
**Authors**      : Lafiteau Franck | Castaing Guillaume  
**version**      : a0.1  

---

This project is a fanmade game where two players are playing a platformer game. One of the player is
controlling the main character trying to pass the game and the other plays his sidekick that is here
to help him during his journey

---

(c) Copyrights *Lafiteau Franck* | *Castaing Guillaume*

---

## Installation Guide

Install python version 3.13.2 or later, a Vulkan 1.3 GPU driver, and get the two local
libraries the game runs on: PyVkGame (graphics, input) and PyAudioGame (sound). The NVIDIA
Streamline SDK is optional: with it, DLSS and Reflex are available on RTX cards.

Then on terminal use:

```powershell
python -m venv .venv

.\.venv\Scripts\activate

pip install -r requirements.txt

$env:PYVKGAME_STREAMLINE_SDK = "A:\AppData\Streamline\2.14.16"   # optional, for DLSS / Reflex

pip install A:\PyProjects\PyVkGame A:\PyProjects\PyAudioGame

python game.py
```

Tests: `python -m pytest` (GPU tests are skipped without a Vulkan device).

## Level Editor

Double-click `Editeur.bat` (or run `python editor.py`). The editor runs on the engine of the
game: what it shows is what the game draws. Its interface is in French.

- **Décor**: pick a tile in the palette and paint. Solid tiles have a red border.
- **Fonds**: images or other maps shown behind the level. Imported files are copied into the
  project.
- **Entités**: drag a type of entity onto the map, then click the entity to set its image, size,
  weight, speed and behaviour. The places of a behaviour are shown on the map: drag them, or use the
  ⌖ button and click the map. ↺ gives back the value of the type. Clicking a type in the list
  changes every entity of that type, in every level; create your own from an existing one.
- **Behaviours**: choose a template (guard, patrol, chase…) and set its values, or use **Modifier les
  actions…** to see what it does as blocks. Drag actions from the left, click a block to change its
  values on the right. A situation (« Quand… ») repeats its actions while it is the first one that
  is true. ⚙ turns a value into a setting that each entity can have its own value for.
- **Dialogues**: the texts entities say, with the box of the game below. A dialog with a choice can
  only be read for now.
- **Right panel**: what is selected or, with nothing selected, the level: size of the map, tileset,
  music, starting view.
- **Bottom bar**: problems of the level. Click it for the list, click a problem to see it.
- **Jouer**: plays the level as it is on the screen, saved or not. Escape comes back.

| Keys | |
|---|---|
| Wheel, middle button or Space + drag | zoom, move the view |
| B, R, F, E, I, S, J | brush, rectangle, fill, eraser, picker, selection, player |
| Right click | pick the tile under the mouse |
| Alt (player, entities) | place off the grid |
| Ctrl + click, or drag a rectangle | select several entities |
| Ctrl+D | duplicate the selected entities |
| Ctrl+Z, Ctrl+Y | undo, redo |
| Ctrl+C, Ctrl+X, Ctrl+V, Delete | copy, cut, paste, erase the selection, blocks included |
| Ctrl+D (blocks) | duplicate the block |
| Ctrl+Enter, Tab | end a text of several lines |
| Ctrl+N, Ctrl+O, Ctrl+S | new, open, save |
| F5, Shift+F5 | play from the start, play from the mouse |

Unsaved work is copied to `cache/editor/` every minute and offered at the next start after a
crash.
