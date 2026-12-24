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

Install Python 3.13 (64 bits) and a Vulkan 1.3 GPU driver, on Windows. After cloning, double-click
`Installer.bat`, or use a terminal:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest        # the tests
.venv\Scripts\python game.py          # the game
```

No compiler is needed: the two libraries of the game, PyVkGame (graphics, input) and PyAudioGame
(sound), are already built in `libs/`. After changing one of them, build it again with
`pip wheel <its folder> --no-deps -w libs`, remove the old file, and change its version in
`pyproject.toml`. DLSS and Reflex need an RTX card and the NVIDIA Streamline SDK.

« Lancer la partie » gives a code, waits for the other player and starts the game as Kael, with its
introduction: the level « Introduction », which can be opened and changed in the editor like any
other. « Rejoindre la partie » asks for that code, and plays Sora. Both need the same version of the
game.

With our server (`RELAY_ADDRESS` in `game_libs/config.py`), the code has 9 letters and works from anywhere:
both games call the server, which hands to one what the other says, and nobody has anything to open. The
server is `server/relay.py`, alone in its container: `docker compose up -d --build` in `server/`, on a machine
that has a public IPv4 address and lets UDP port 50506 in. `python server/relay.py --check <address>` tells
whether it answers.

Without it, or when it does not answer, the code holds the address of the first computer, scrambled:

- 10 letters when the router lets the game open a way in (UPnP): it works from anywhere;
- 26 letters when the operator shares the address between several customers (CGNAT): it goes through
  IPv6, which the other player needs too. The game asks the router to let it in there as well;
- 6 or 8 letters otherwise: it only works in the same house. Allow UPnP in the router, then launch the game again.

In the game, F3 shows or hides the number of frames per second.

In the game, F2 switches between Kael and Sora, to test both alone. Sora flies with the four directions.
The pause of one player stops the game of both, and a level begins once both computers have loaded it.
With two players, each one has their own view and Sora explores the whole level freely; both see the
same picture during a scene.

When Kael touches spikes or falls out of the map, the level starts again from its beginning, after the scene
that opens it; the pause menu does the same on demand. Sora is only stunned for a moment. The level
« Mecaniques » shows each mechanic.

Sora has an impulse (Space, or X on a gamepad): it launches Kael, sends the blocks away (up, from below) and breaks what is
cracked, then recharges for 2 seconds. An icon in the corner shows when it is ready, and its key. Kael, Sora
and the menus each have their own keys, for the keyboard and for the gamepad, in the options.

Kael works levers with Action, and weighs on plates, as blocks do; both open doors. Some levers come back
after a while. A key opens one door of its colour. A closing door crushes who is under it, but a block holds
it. In the editor, choose a door, press « Relier a des mecanismes… », then click its levers and plates.
All of these are scripts that the block editor can open and change. Another action, « Teleporter », moves the
player to a point of the level, or to another level.

A script can also change the image of its entity, hide it, let others go through it, have it float, vanish and
come back, change its speed, draw a number, or make it dangerous. Entities tell each other things with signals:
one sends a signal, and each of those that wait for it does what its own script says. A script can create other
entities, or launch them (32 at once): « Lanceur » and « Projectile » are ready to be placed.

Kael reads books, posters and engravings with Action, and does not move meanwhile. Sora only sees signs, in a
small panel that does not stop her, sometimes with a hint for her alone; she can also look at a text without
him. Kael picks up the story objects: « Carnet », in the pause menu, shows those found and how many are
missing. They are kept once the level is finished, in `cache/notebook.json` on the computer of Kael. In the
editor, add a « Texte » or an « Objet d'histoire », then write its text, and the hint for Sora, in its settings.

To try everything: `Duo.bat` opens « Essais », a room whose levers lead to each level. `Duo.bat Mecaniques` opens one directly, as does « Jouer » in the editor. « Limites » takes each mechanic as far as it goes, one room each: `Duo.bat Limites`. « Entites » shows what a script can change of its entity: `Duo.bat Entites`.

Tests: `python -m pytest` (GPU tests are skipped without a Vulkan device).

## Level Editor

Double-click `Editeur.bat` (or run `python editor.py`). The editor runs on the engine of the
game: what it shows is what the game draws. Its interface is in French.

**Enregistrer** keeps the work in `brouillons/`, which Git ignores: the game, and the games with another
player, do not change. **Publier** shows the files that wait and puts them in the game; **Abandonner...**, in
the same window, goes back to those of the game. Images and sounds imported go straight into the game.
F5 plays the drafts, and `Duo.bat Limites brouillons` plays them with Kael and Sora on this computer.

- **Decor**: pick a tile in the palette and paint. Solid tiles have a red border.
- **Fonds**: images or other maps shown behind the level. Imported files are copied into the
  project.
- **Entites**: drag a type of entity onto the map, then click the entity to set its image, size,
  weight, speed and behaviour. The places of a behaviour are shown on the map: drag them, or use the
  ⌖ button and click the map. ↺ gives back the value of the type. Clicking a type in the list
  changes every entity of that type, in every level; create your own from an existing one.
- **Behaviours**: choose a template (guard, patrol, chase…) and set its values, or use **Modifier les
  actions…** to see what it does as blocks. Drag actions from the left, click a block to change its
  values on the right. A situation (« Quand… ») repeats its actions while it is the first one that
  is true. ⚙ turns a value into a setting that each entity can have its own value for.
- **Dialogues**: the texts entities say, with the box of the game below. A dialog can end with a
  question and its answers.
- **Cinematiques**: scenes where characters, camera, tiles, dialogs, sounds and black follow a
  timeline. See below.
- **Right panel**: what is selected or, with nothing selected, the level: size of the map, tileset,
  music, scene played at the start, starting view.
- **Bottom bar**: problems of the level. Click it for the list, click a problem to see it.
- **Jouer**: plays the level as it is on the screen, saved or not. Escape comes back. The button
  **Cinematiques** beside it turns the scenes off, to test the level without watching them again.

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
| F5, Shift+F5 | play from the start, play from the mouse without the first scene |
| Left, Right, Home, End (scenes) | move the cursor of the timeline |

### Making a scene

1. **Decor** tab, right panel, **Cinematique de debut**: choose « Nouvelle cinematique… », give it a
   name, then click ✎. For a scene that starts later, use the action « Lancer la cinematique » of a
   behaviour instead.
2. Click the ruler of the timeline to choose an instant, then drag a character on the map: it will be
   there at that instant, and walks there from its previous point. A character without a track keeps
   following its behaviour.
3. Drag the frame to move the camera, or draw a rectangle on an empty place of the map to change tiles
   (bars that open…). The settings of the camera also have **Zoom** and **Secousse**, a shake.
4. **+ Piste** adds the rest: dialogs, sounds, black and cinema bars. The right panel shows the
   settings of the point chosen. The scene waits for the end of each dialog.
5. Drag the points to change when things happen, and the end mark to change the length.
6. ▶ plays the scene on the spot, without the behaviours. **Vue de la camera** shows what the player
   will see. F5 plays the real game.

In the game, Jump or Action goes on with a dialog, and holding Action skips the scene.

### Asking the player

The player can answer only during a scene: a dialog said by a behaviour stops at its question.

1. **Dialogues** tab, in the dialog: **Ajouter un choix**, write the question and up to 4 answers.
   Under each answer: what is said next, and the dialog that follows.
2. In the scene, add this dialog to the **Dialogues** track and click its point. The right panel lists
   the answers: « La scene continue », or « Nouveau passage » for what happens only after this answer.
3. Each passage has a tab above the timeline and its own time. It starts where the one before stopped.
   Click its tab for its settings; **A la fin** says what comes next: the hand given back, another
   passage (the one of the question, to ask it again) or another scene.
4. When several ways lead to a passage, **Vu apres** chooses the one shown on the map.
5. ▶ plays the scene through its passages: click an answer, or use Up, Down and Space.

In the game, Up and Down choose an answer and Action gives it. Skipping a scene stops at each question.

### Pressing Action, other levels

1. **An entity answers Action.** In its behaviour, choose « le joueur appuie sur Action pres de moi » as
   the condition of a situation (« Quand… »), above « toujours ». Or start from the behaviour « Repond a
   la touche Action », which says a dialog. In the game, the key to press is shown above the entity while
   the player is close enough; only the nearest one answers.
2. **A flashback** is a scene of another level. Open that level and make the scene there. Then come back,
   and choose it like any other scene: its level is written after its name, « souvenir (Grotte) ». The
   game fades to black, plays it there, then comes back where the player was; nothing has moved.
3. **Going to another level.** In the settings of a scene, **A la fin**, **Aller au niveau**. The player
   starts that level from its beginning.

▶ stops at the end of a scene: what happens in another level is seen with F5.

Unsaved work is copied to `cache/editor/` every minute and offered at the next start after a
crash.
