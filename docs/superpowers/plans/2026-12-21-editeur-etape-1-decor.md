# Editeur, etape 1 (Decor + Jouer) — plan d'implementation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** un editeur lance par double-clic, ou l'on cree un niveau, peint son decor et ses fonds, place
le joueur, enregistre sans risque et joue aussitot, avec le rendu et la simulation du jeu.

**Architecture :**
1. Cote jeu : les assets peuvent venir de la memoire, la partie devient une classe partagee
   (`LevelSession`), et la carte se dessine dans une zone quelconque avec un zoom.
2. Le modele de l'editeur (`editor/`, sans GPU) travaille directement sur les dictionnaires JSON lus,
   ce qui conserve les cles inconnues. Toute modification passe par un historique.
3. L'interface (`game_libs/ui/`) est en mode immediat : a chaque image, `ui.button(...)` dessine et
   repond. La carte est dessinee dans un render target, puis posee dans la fenetre a l'echelle 1.

**Tech stack :** Python 3.13, PyVkGame 0.4.1, PyAudioGame, numpy, pytest. Aucune nouvelle dependance.

**Spec :** `docs/superpowers/specs/2026-12-21-editeur-niveaux-design.md` (etape 1)

## Global Constraints

- Windows, Python 3.13, pas de nouvelle dependance (`tkinter.filedialog`, bibliotheque standard, est permis).
- Pas de pygame. `pyvkgame` n'est importe ni dans `scenes`, `transitions`, `dialog`, `ecs_core`, `level`,
  ni dans `editor/` sauf `app.py` et `viewport.py`.
- `editor/model.py`, `history.py`, `storage.py`, `tile_ops.py`, `validation.py`, `recovery.py` n'importent
  ni fenetre, ni GPU, ni `game_libs.ui`.
- Un seul `Renderer` par processus.
- `Hitbox.x/y` est le centre de l'entite, en pixels du monde. Taille de tuile : `tileset.tile_size`.
- Interface en francais, sans nom interne (`Hitbox`, `tilemap`…). Code, docstrings et commentaires en
  anglais, avec l'en-tete de fichier du projet. Messages de commit en francais.
- Fenetre minimum 1280x720. « Jouer » utilise le canvas 1920x1080.
- Peindre sur une carte 300x100 : moins de 16 ms par image.
- Recuperation : toutes les 60 s, dans `cache/editor/`, jamais dans `assets/`.
- Ne pas toucher a `assets/ai_scripts/example.ai`, ni au plan `…-bilan.md` : modifications en cours de
  Franck. Toujours committer par chemin (`git add -- <chemins>`).
- Les tests n'ecrivent jamais dans `assets/` ni `cache/` : `tmp_path` uniquement.
- Suite complete, en deux moities lancees en parallele :
  `.venv/Scripts/python.exe -m pytest -q -m gpu` et `.venv/Scripts/python.exe -m pytest -q -m "not gpu"`.
  Reference avant travaux : 189 tests verts.

## Review Focus

1. **Ecriture impossible** (fichier en lecture seule, disque plein) : l'original reste intact, le niveau reste
   marque modifie, un message le dit (Tache 6).
2. **Clavier AZERTY** : Ctrl+Z annule avec la touche marquee Z, pas la position US (Tache 4).
3. **Carte partagee par deux niveaux** : peindre previent, et « en faire une copie » laisse l'autre niveau
   intact (Tache 8).
4. **Taper dans un champ** : Suppr, Espace ou Ctrl+Z agissent sur le texte, pas sur la carte (Tache 5).
5. **Fichier de niveau abime ou incomplet** (JSON invalide, tileset absent, tuile inexistante) : message en
   francais, l'editeur reste ouvert (Taches 9 et 10).

---

## Fichiers

| Fichier | Role |
|---|---|
| `game_libs/assets_registry.py` | donnees en memoire, invalidation, graphe de navigation facultatif |
| `game_libs/level_session.py` (nouveau) | une partie : pas fixe, dialogues, musique, rendu |
| `game_libs/scenes/game_test.py` | delegue a `LevelSession` |
| `game_libs/level/components.py` | `clamp_camera` |
| `game_libs/rendering/tilemap_renderer.py` | lot vectorise, mise a jour partielle, camera des fonds |
| `game_libs/rendering/gfx.py`, `managers/display.py` | vue zoomee, canvas variable, curseur |
| `game_libs/ui/` (nouveau) | `input.py`, `theme.py`, `layout.py`, `core.py` (`Ui`), `widgets.py` |
| `editor/storage.py` | lecture, ecriture sure, noms, usages |
| `editor/history.py` | annulation |
| `editor/tile_ops.py` | cellules d'un trait, rectangle, remplissage, collage |
| `editor/model.py` | documents ouverts et actions |
| `editor/validation.py` | problemes |
| `editor/recovery.py` | sauvegarde automatique |
| `editor/viewport.py` | camera, zoom, dessin de la carte et des reperes |
| `editor/tools.py` | outils de dessin (sans GPU) |
| `editor/panels.py`, `dialogs.py` | palette, fonds, reglages ; fenetres nouveau, ouvrir… |
| `editor/play.py` | « Jouer » |
| `editor/app.py`, `editor.py`, `Editeur.bat` | boucle et lancement |

`editor.py` et le paquet `editor/` cohabitent : `import editor` trouve le paquet.

---

### Task 1: Assets depuis la memoire

**Files:**
- Modify: `game_libs/assets_registry.py`
- Test: `tests/test_assets_memory.py`

**Interfaces:**
- Produces (classmethods de `AssetsRegistry`) :
  - `set_memory(kind: str, name: str, raw: dict | str) -> None` : les prochains `load_*` lisent `raw` au lieu
    du fichier. `kind` : `"tilemap" | "level" | "blueprint" | "tileset" | "spritesheet"` (dict),
    `"ai_script" | "dialog"` (texte).
  - `clear_memory() -> None` : oublie toutes ces donnees et les objets construits a partir d'elles.
  - `invalidate(kind: str, name: str) -> None` : retire un element du cache et ce qui en depend.
  - `load_level(level_name: str, engine: Engine, nav: bool = True) -> Level`.

- [ ] **Step 1: Ecrire les tests**

```python
RAW = {"size": [2, 1], "bgm": "", "bgs": "", "tileset": "Cave", "tiles": [[0, -1]], "parallax": []}

@pytest.mark.gpu
def test_memory_replaces_file(dm):
    AssetsRegistry.set_memory("tilemap", "tests", RAW)
    tm = AssetsRegistry.load_tilemap("tests")
    assert (tm.width, tm.height) == (2, 1)
    tm.grid[0][0] = -1
    assert RAW["tiles"] == [[0, -1]]              # deep copy: play never edits the document
    AssetsRegistry.clear_memory()
    assert AssetsRegistry.load_tilemap("tests").width == 70

def test_memory_level_uses_memory_tilemap(dm): ...   # level "Tests" + RAW -> level.tilemap.width == 2
def test_memory_ai_script(): ...                     # set_memory("ai_script", "patrol", "page:\n    condition: True\n    commands:\n        idle\n")
                                                     # -> load_ai_script("patrol")["pages"][0]["commands"][0]["cmd"] == "idle"
def test_memory_dialog(): ...                        # load_dialog("Lorem").node.lines == ["Bonjour"]
def test_level_without_nav(dm): ...                  # load_level("Tests", Engine(), nav=False).nav is None
def test_clear_cache_drops_spritesheets(dm): ...     # _spritesheets == {} after clear_cache()
```

  La fixture `dm` est celle de `tests/test_level_render.py` : la deplacer dans `tests/conftest.py`
  (portee module) et l'y reutiliser. Une fixture autouse du fichier appelle `clear_memory()` apres chaque test.

- [ ] **Step 2: Verifier l'echec** — `pytest tests/test_assets_memory.py -q` : `AttributeError: set_memory`.
- [ ] **Step 3: Implementer.** Une seule fonction privee `_read(kind, name) -> dict | str` choisit memoire
  (copie profonde) ou fichier ; tous les `load_*` passent par elle. `load_dialog` utilise `parse_dialogs(texte)`.
  Dependances d'invalidation : tileset → tilemaps ; tilemap → levels et parallax ; le reste, lui seul.
- [ ] **Step 4: Verifier** — les nouveaux tests passent, puis la suite complete.
- [ ] **Step 5: Commit** — « Assets : chargement depuis la memoire et invalidation ciblee ».

### Task 2: Une partie partagee (`LevelSession`) et la musique des niveaux

**Files:**
- Create: `game_libs/level_session.py`
- Modify: `game_libs/scenes/game_test.py`
- Test: `tests/test_level_session.py`

**Interfaces:**
- Consumes: `AssetsRegistry.load_level`.
- Produces :

```python
class LevelSession:
    engine: Engine; level: Level | None
    def __init__(self, level_name: str) -> None: ...
    def load(self) -> None: ...           # (re)load the level and reset render state
    def enter(self) -> None: ...          # clear dialogs, start bgm/bgs, DisplayManager.enter_gameplay()
    def leave(self) -> None: ...          # stop bgm/bgs, DisplayManager.leave_gameplay()
    def update(self, dt: float) -> None: ...
    def render(self, gfx: Gfx) -> None: ...
```

  `apply_player_controls` reste importable depuis `game_libs.scenes.game_test`.

- [ ] **Step 1: Ecrire les tests** (marques `gpu`, audio hors ligne comme `test_scenes_smoke`)

```python
def test_session_matches_direct_engine(dm):
    """Same inputs -> same trajectory as stepping the engine by hand (300 ticks, RIGHT held)."""
    # monkeypatch EventManager.get_keys / update; compare Hitbox.pos of the player at every tick, exactly

def test_scene_uses_session(dm):  # GameTestScene().init() -> isinstance(scene.session, LevelSession), level "Tests"

def test_music_follows_level(dm, monkeypatch):
    # tilemap in memory with bgm="theme", bgs="wind"; spies on AudioManager
    # enter() -> play_bgm("theme"), play_bgs("wind"); leave() -> stop_bgm(), stop("bgs")

def test_no_music_no_call(dm, monkeypatch):  # bgm "" and None -> play_bgm never called
```

- [ ] **Step 2: Verifier l'echec** — `ModuleNotFoundError: game_libs.level_session`.
- [ ] **Step 3: Implementer.** Deplacer le code de `GameTestScene` tel quel (pas fixe, 5 sous-pas au plus,
  dialogues). La scene garde le nom « Tests », la touche PAUSE et ses transitions. Fondu de musique : 500 ms.
- [ ] **Step 4: Verifier** — nouveaux tests et suite complete, dont `test_scenes_smoke` et `test_ai`.
- [ ] **Step 5: Commit** — « Partie partagee entre le jeu et le futur editeur, musique des niveaux ».

### Task 3: Carte vectorisee, mise a jour partielle et vue zoomee

**Files:**
- Modify: `game_libs/rendering/tilemap_renderer.py`, `rendering/gfx.py`, `rendering/level_renderer.py`,
  `managers/display.py`, `level/components.py`, `ecs_core/systems.py`
- Test: `tests/test_level_view.py`

**Interfaces:**
- Produces :
  - `level.components.clamp_camera(pos: Vector2, size: tuple[int, int], tilemap: TilemapData) -> Vector2` :
    bornes de `camera_system` (centree sur l'axe ou la carte est plus petite), que `camera_system` utilise.
  - `TilemapRenderer.render(tilemap, gfx, camera, parallax_camera: Camera | None = None)`.
  - `TilemapRenderer.update_tiles(tilemap: TilemapData, cells: Iterable[tuple[int, int]]) -> None` : met a jour
    ces cellules et leurs 8 voisines. Le lot est reconstruit si l'objet `TilemapData` ou sa taille a change.
  - `Gfx.view(target: Texture, x: float, y: float, zoom: float)` : gestionnaire de contexte ; dessine dans
    `target`, le point monde `(x, y)` etant en haut a gauche quel que soit le zoom.
  - `DisplayManager.init(window=None, renderer=None, show_cursor: bool = config.SHOW_CURSOR)`.
  - `DisplayManager.set_canvas(size: tuple[int, int] | None) -> None` : `None` suit la fenetre ;
    `gfx.size` reste toujours egal a `renderer.logical_size`, y compris apres un redimensionnement.

- [ ] **Step 1: Ecrire les tests**

```python
def _reference_batch(tm): ...   # copy of the current TileBatch.__init__ loops (kept in the test as oracle)

@pytest.mark.parametrize("name", ["tests", "Tuto-1", "Caves_parallax_falls"])
def test_vectorised_batch_matches_reference(dm, name):   # pos, uvs, tids, texture, same order, holes removed
def test_update_tiles_equals_rebuild(dm):      # 200 random edits (seeded), incl. corners and -1: arrays equal a fresh TileBatch
def test_update_large_map_under_budget(dm):    # 300x100, 5x5 brush: median of 30 update_tiles + render < 16 ms
def test_same_name_other_object_rebuilds(dm):  # two TilemapData named "a" with different grids -> different pixels
def test_view_matches_game_pixels(dm):
    # "Tuto-1" (nav=False) + one image parallax in memory, camera clamped, map larger than the view:
    # LevelRenderer.render on the canvas == TilemapRenderer+EntityRenderer in gfx.view(target 1920x1080, zoom 1), exactly
def test_view_zoom_top_left(dm):               # zoom 2, world rect (100, 50, 10, 10), view at (100, 50) -> pixels [0:20, 0:20]
def test_clamp_camera_small_map(): ...         # map 480x480, view 1920x1080 -> (240, 240)
def test_set_canvas_follows_gfx_size(dm): ...  # (1920,1080) -> gfx.size equal; restored in a finally
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** `TileBatch` garde 4 enregistrements par cellule, dans l'ordre des lignes ; une
  cellule vide a `tid = -1` et est exclue par le masque de `draw`. Une seule fonction calcule n'importe quel
  ensemble de cellules, appelee pour toute la carte ou pour les cellules modifiees : table
  `uv[tid, coin, bits, image]` precalculee par tileset, voisins par comparaison du tableau elargi d'une
  case (hors carte = voisin identique). Mesure : environ 9 ms pour 300x100.
  Pour `Gfx.view` : la camera pyvkgame zoome autour du centre, donc `cam.x = x + (w / zoom - w) / 2`,
  de meme en y. `layer` et `view` retablissent cible et camera dans un `finally`.
- [ ] **Step 4: Verifier** — nouveaux tests, `test_level_render` (budget de 4 ms compris), suite complete.
- [ ] **Step 5: Commit** — « Rendu : carte vectorisee, tuiles modifiables et vue zoomee ».

### Task 4: Boite a outils : entrees, boutons, fenetres

**Files:**
- Create: `game_libs/ui/__init__.py`, `input.py`, `theme.py`, `layout.py`, `core.py`
- Test: `tests/test_ui_core.py`

**Interfaces:**
- Produces :

```python
@dataclass
class InputFrame:
    mouse: tuple[float, float]; down: frozenset[int]; pressed: frozenset[int]; released: frozenset[int]
    scroll: float; text: str; keys: tuple[KeyPress, ...]; mods: Mods; dropped: tuple[str, ...]; dt: float
    @classmethod
    def from_window(cls, window, renderer, dt) -> InputFrame: ...
    def shortcut(self, combo: str) -> bool: ...    # "ctrl+z", "ctrl+shift+s", "delete", "f5", "shift+f5", "escape"

class Ui:
    def begin(self, gfx: Gfx, frame: InputFrame) -> None: ...
    def end(self) -> None: ...                     # draws popups, modals and tooltips last
    def panel(self, rect: Rect) -> None: ...
    def label(self, rect: Rect, text: str, *, color=None, align="left", icon=False) -> None: ...
    def button(self, id: str, rect: Rect, text: str, *, icon="", enabled=True, selected=False, tooltip="") -> bool: ...
    def modal(self, title: str, size: tuple[int, int]) -> ContextManager[Rect]: ...   # inner content rect
    wants_mouse: bool; wants_keyboard: bool        # the map must ignore this input
```

  `layout.py` : `cut_left/cut_right/cut_top/cut_bottom(rect: Rect, size: float) -> tuple[Rect, Rect]`
  (morceau, reste) et `pad(rect, n) -> Rect`.
  `theme.py` : couleurs, tailles, `text_font()` (`C:/Windows/Fonts/segoeui.ttf`, 18 px) et `icon_font()`
  (`seguisym.ttf`), avec repli sur `assets/fonts/Pixel Game.otf`. Verifie : « Pixel Game » n'a ni oe
  ni icones ; Segoe UI Symbol a ↶ ↷ ▶ ⚠ ⌖.

- [ ] **Step 1: Ecrire les tests** (fenetre cachee, evenements injectes)

```python
def test_button_clicks_on_release_inside(ui): ...        # press + release inside -> True once; release outside -> False
def test_disabled_button_ignores_click(ui): ...
def test_overlapping_modal_blocks_below(ui): ...         # button under a modal never fires
def test_shortcut_uses_layout(monkeypatch):
    # key code of US position W, key_name -> "z" (AZERTY), ctrl held: shortcut("ctrl+z") is True, shortcut("ctrl+w") False
def test_shortcut_mods_are_exact(): ...                  # ctrl+shift+s does not match "ctrl+s"
def test_wants_mouse_over_panel(ui): ...
def test_cut_functions(): ...                            # cut_left(Rect(0,0,100,50), 30) == (Rect(0,0,30,50), Rect(30,0,70,50))
def test_label_accents_drawn(ui): ...                    # "e" differs from a missing glyph
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Mode immediat, trois etats : survole, enfonce, focus. Un modal ouvert a l'image
  precedente prend toutes les entrees de l'image courante. Touches nommees par `pyvkgame.key_name`, sauf
  Suppr, Echap, Entree, Tab, fleches et F1 a F12, reconnues par code. Infobulle apres 0,5 s de survol.
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « Interface : entrees, boutons, fenetres modales ».

### Task 5: Boite a outils : champs, listes, defilement, glisser-deposer

**Files:**
- Create: `game_libs/ui/widgets.py`
- Test: `tests/test_ui_widgets.py`

**Interfaces:**
- Consumes: `Ui`, `InputFrame`, `cut_*`.
- Produces (fonctions prenant `ui` en premier) :

```python
text_field(ui, id, rect, value: str, *, placeholder="", error="") -> str | None      # new value on Enter/blur, else None
number_field(ui, id, rect, value: float, *, lo, hi, step=1, unit="", integer=False) -> float | None
checkbox(ui, id, rect, text, value: bool) -> bool | None
dropdown(ui, id, rect, options: Sequence[str], index: int) -> int | None
scroll_area(ui, id, rect, content_height: float) -> ContextManager[Rect]             # content rect, clipped, in ui coordinates
list_box(ui, id, rect, rows: Sequence[str], selected: int | None) -> int | None
drag_source(ui, id, rect, payload: object, label: str) -> None
drop_target(ui, rect) -> object | None                                               # payload released here
```

- [ ] **Step 1: Ecrire les tests**

```python
def test_text_field_edits(ui): ...            # focus, type "e", Left, Backspace, Home, End, Ctrl+A, Enter -> committed value
def test_text_field_clipboard(ui): ...        # Ctrl+C / Ctrl+X / Ctrl+V through window.clipboard
def test_text_field_escape_cancels(ui): ...   # value unchanged, returns None
def test_focused_field_wants_keyboard(ui): ...  # Delete, Space and Ctrl+Z typed in a field: ui.wants_keyboard True
def test_number_field_clamps_and_accepts_comma(ui): ...   # "1,5" -> 1.5 ; 999 with hi=100 -> 100 ; "abc" -> None
def test_dropdown_above_other_widgets(ui): ...  # choosing an option does not press the button beneath
def test_scroll_clips_and_hides_input(ui): ...  # a row outside the area is neither drawn nor clickable; wheel moves it
def test_drag_and_drop(ui): ...                 # payload delivered once to the target under the mouse; Escape cancels
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Decoupe d'une zone par render target de meme taille (reutilise par `id`), dessine
  a l'echelle 1 : identique au pixel pres, verifie. Zones imbriquees permises.
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « Interface : champs, listes, defilement, glisser-deposer ».

### Task 6: Fichiers de l'editeur

**Files:**
- Create: `editor/__init__.py`, `editor/storage.py`
- Test: `tests/test_editor_storage.py`

**Interfaces:**
- Produces :

```python
class StorageError(Exception): ...        # message is ready to show, in French
class ExternalChange(StorageError): ...

class Storage:
    def __init__(self, root: Path = Path(".")) -> None: ...
    def names(self, kind: str) -> list[str]: ...                 # kind: "level" | "tilemap" | "tileset"
    def exists(self, kind: str, name: str) -> bool: ...          # case-insensitive
    def read(self, kind: str, name: str) -> dict: ...            # remembers the content hash
    def write(self, kind: str, name: str, data: dict, *, force: bool = False) -> None: ...   # ExternalChange when the file changed
    def levels_using(self, tilemap: str) -> list[str]: ...
    def import_file(self, source: Path, category: str) -> str: ...   # "parallax" | "bgm" | "bgs" | "se" -> project-relative "/" path
def check_name(name: str) -> str | None: ...                     # French reason when invalid
def dump(kind: str, data: dict) -> str: ...
```

- [ ] **Step 1: Ecrire les tests** (`tmp_path` rempli par une copie des JSON d'`assets/`)

```python
@pytest.mark.parametrize("path", sorted(Path("assets/levels").glob("*.json")) + sorted(Path("assets/tilemaps").glob("*.json")))
def test_round_trip(path, tmp_path): ...               # json.loads(dump(kind, data)) == data
def test_dump_one_row_per_line(): ...                  # a 70x40 map has 40 lines matching r"^\t\t\[[-\d, ]+\],?$"
def test_unknown_keys_kept(storage): ...
def test_failed_write_keeps_original(storage, monkeypatch):   # os.replace raises PermissionError -> StorageError, bytes unchanged, no temp file left
def test_external_change_detected(storage): ...        # file edited after read -> ExternalChange; force=True writes
def test_rewrite_after_write_is_not_external(storage): ...
def test_read_reports_bad_json(storage): ...           # StorageError naming the file and the line
@pytest.mark.parametrize("bad", ["", " ", "a/b", "CON", "nul", "x.", "a?", "a" * 101])
def test_bad_names(bad): assert check_name(bad)
@pytest.mark.parametrize("good", ["Tuto-1", "Foret 2", "Caves"])
def test_good_names(good): assert check_name(good) is None
def test_levels_using(storage): assert storage.levels_using("temp") == ["Caves", "temp"]
def test_import_does_not_overwrite(storage): ...       # second file with the same name and other content -> "name-2.png"; same content -> same path
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Fichier temporaire dans le meme dossier, `flush` + `fsync`, puis `os.replace`.
  Dossiers cibles crees au besoin. Extensions : images PNG, JPEG, BMP, TGA ; sons `audio.EXTENSIONS`.
- [ ] **Step 4: Verifier.**
- [ ] **Step 5: Commit** — « Editeur : lecture et ecriture sures des niveaux ».

### Task 7: Historique et dessin des tuiles

**Files:**
- Create: `editor/history.py`, `editor/tile_ops.py`
- Test: `tests/test_editor_history.py`, `tests/test_editor_tile_ops.py`

**Interfaces:**
- Produces :

```python
class History:
    def apply(self, label: str, do: Callable[[], None], undo: Callable[[], None]) -> None: ...  # runs do
    def begin(self, label: str) -> None: ...   # everything until end() is one step
    def end(self) -> None: ...                 # an empty group leaves no step
    def undo(self) -> str | None: ...          # label undone
    def redo(self) -> str | None: ...
    state: int                                 # token of the current state; undo restores the previous token

Cell = tuple[int, int]; Changes = dict[Cell, int]
def line(a: Cell, b: Cell) -> list[Cell]: ...                       # no gap, both ends included
def rectangle(a: Cell, b: Cell) -> list[Cell]: ...                  # any corner order
def flood(grid: list[list[int]], start: Cell) -> list[Cell]: ...    # 4-neighbour, same tile, iterative
def copy_block(grid, a: Cell, b: Cell) -> list[list[int]]: ...
def paste(block: list[list[int]], at: Cell) -> Changes: ...
def clip(changes: Changes, width: int, height: int) -> Changes: ...
def resized(grid, left: int, top: int, right: int, bottom: int, fill: int = -1) -> list[list[int]]: ...  # negative = remove
```

- [ ] **Step 1: Ecrire les tests** : `test_undo_redo_order`, `test_group_is_one_step`, `test_empty_group_no_step`,
  `test_new_action_clears_redo`, `test_state_token_returns_after_undo`, `test_do_error_leaves_history_unchanged` ;
  `test_line_no_gap` (chaque cellule touche la suivante, diagonale comprise), `test_rectangle_any_corner`,
  `test_flood_300x100_no_recursion` (30 000 cellules), `test_flood_stops_at_other_tile`,
  `test_copy_paste_round_trip`, `test_paste_clipped`, `test_resized_add_and_remove`.
- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Historique sans limite.
- [ ] **Step 4: Verifier.**
- [ ] **Step 5: Commit** — « Editeur : annulation et operations sur les tuiles ».

### Task 8: Modele de l'editeur

**Files:**
- Create: `editor/model.py`
- Test: `tests/test_editor_model.py`

**Interfaces:**
- Consumes: `Storage`, `History`, `tile_ops`.
- Produces :

```python
@dataclass
class Document:
    kind: str; name: str; data: dict; state: int; saved_state: int | None
    dirty: bool                                     # property

@dataclass(frozen=True)
class Change:
    kind: str                                       # "tiles" | "map" | "level" | "open"
    tilemap: str | None = None
    cells: frozenset[Cell] = frozenset()

class EditorModel:
    storage: Storage; history: History; level: Document | None; documents: dict[tuple[str, str], Document]
    active_map: str                                 # map being painted: the level's, or a background's
    listeners: list[Callable[[Change], None]]
    def new_level(self, name: str, width: int, height: int, tileset: str) -> None: ...
    def open_level(self, name: str) -> None: ...    # loads its map and background maps
    def save(self, *, force: bool = False) -> list[str]: ...    # names written, dirty documents only
    def save_as(self, name: str) -> None: ...
    def duplicate_level(self, name: str) -> None: ...           # save_as without switching to the copy
    def shared_with(self) -> list[str]: ...         # other levels using the level's map
    def detach_map(self, name: str) -> None: ...
    def paint(self, changes: Changes) -> None: ...  # on active_map; ignores cells that do not change
    def resize(self, left: int, top: int, right: int, bottom: int) -> None: ...
    def set_map_field(self, key: str, value: object) -> None: ...     # "bgm", "bgs"
    def set_tileset(self, name: str) -> None: ...
    def tiles_lost(self, tileset: str) -> int: ...
    def move_player(self, x: float, y: float) -> None: ...
    def set_camera(self, x: float, y: float) -> None: ...
    def add_background(self, entry: dict, index: int = 0) -> None: ...  # {"type": "img", "path": ...} | {"type": "tilemap", "name": ...}
    def remove_background(self, index: int) -> None: ...
    def move_background(self, index: int, to: int) -> None: ...
    def undo(self) -> None: ...
    def redo(self) -> None: ...
def position_args(script: str) -> list[tuple[str, str]]: ...   # declared numeric pairs "<n>_x" / "<n>_y"
def fixed_positions(script: str, args: dict) -> bool: ...      # `move_to <number> <number>`, or a position arg missing from the entity's args
```

- [ ] **Step 1: Ecrire les tests**

```python
def test_new_level_files(model): ...
    # save() -> level {"tilemap": name, "systems": config.SYSTEM_PRIORITY, player and camera present}, map of the same name, tiles all -1
def test_new_level_refuses_existing_name(model): ...    # "TUTO-1" -> StorageError
def test_only_dirty_documents_written(model): ...       # paint -> save() returns the map only
def test_undo_after_save_is_dirty_again(model): ...     # paint, save, undo -> dirty ; redo -> clean
def test_failed_save_stays_dirty(model, monkeypatch): ...
def test_paint_same_value_no_step(model): ...
def test_changes_notified_with_cells(model): ...        # also on undo and redo
def test_shared_map_and_detach(model):
    # open "Caves": shared_with() == ["temp"]; detach_map("Caves 2"), paint, save -> temp.json bytes unchanged
def test_resize_left_top_shifts_everything(model):
    # level "Tests" copied with its own map; resize(left=2, top=1): player, camera, entities += (96, 48),
    # entity AI args target1_x += 96, target1_y += 48; wait_time unchanged; undo restores all
def test_resize_left_refused_when_shared(model): ...    # StorageError suggesting a copy; right/bottom allowed
def test_resize_refuses_empty(model): ...               # width or height < 1
def test_set_tileset_clears_missing_tiles(model): ...   # tiles_lost() count == cells set to -1 ; undo restores
def test_backgrounds_order_and_undo(model): ...
def test_background_cannot_be_the_map_itself(model): ...  # directly or through another map's backgrounds
def test_save_as_copies_level_and_map(model): ...
def test_duplicate_keeps_original_open(model): ...
def test_entities_untouched(model): ...                 # open/paint/save keeps "entities" equal
def test_position_args(): assert position_args(PATROL) == [("target1_x", "target1_y"), ("target2_x", "target2_y")]
def test_fixed_positions(): ...                         # "move_to 10 20" True, "move_to player" False, PATROL with {} True, with its 4 targets False
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** `level["player"]` et chaque `overrides` gardent leurs autres cles. Nouveau niveau :
  joueur au centre de la case (1, 1), camera au centre de la carte. `save_as` et `detach_map` gardent
  l'historique et marquent les copies comme modifiees jusqu'a l'ecriture.
- [ ] **Step 4: Verifier.**
- [ ] **Step 5: Commit** — « Editeur : modele des niveaux, cartes et fonds ».

### Task 9: Problemes

**Files:**
- Create: `editor/validation.py`
- Test: `tests/test_editor_validation.py`

**Interfaces:**
- Consumes: `EditorModel`.
- Produces :

```python
@dataclass(frozen=True)
class Problem:
    blocking: bool; message: str; position: tuple[float, float] | None = None   # world point to show
def check(model: EditorModel) -> list[Problem]: ...      # blocking first
```

  Lit les JSON des tilesets et blueprints par `Storage` ; aucune texture. `Storage.names` et `read` acceptent
  aussi `"blueprint"`, `"spritesheet"` et `"ai_script"` (ce dernier : `{"text": ...}`).

- [ ] **Step 1: Ecrire les tests**, un par regle, chacun verifiant `blocking`, la position et un mot-cle du message :
  - bloquants : tuile absente du tileset, dimensions differentes de `size`, tileset illisible ou absent,
    image d'un fond absente, carte de fond absente, type d'entite absent, image d'entite absente, script absent
    ou illisible (`parse_ai_script`) ;
  - avertissements : joueur ou entite dans une tuile solide ou hors carte, musique ou ambiance absente,
    carte partagee ;
  - `test_shipped_levels_not_blocking` : aucun niveau d'`assets/levels` n'a de probleme bloquant.
    Si un niveau livre en a reellement un, le signaler a Franck au lieu d'assouplir la regle ;
  - `test_check_300x100_under_20ms` (mediane de 5, premier appel exclu).
- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Exemples de phrases exactes : « Le joueur est dans un mur. », « Une tuile du decor
  n'existe pas dans « Cave ». », « L'image de fond « x.png » est introuvable. »
- [ ] **Step 4: Verifier.**
- [ ] **Step 5: Commit** — « Editeur : verification des niveaux ».

### Task 10: Fenetre de l'editeur et vue de la carte

**Files:**
- Create: `editor/viewport.py`, `editor/dialogs.py`, `editor/app.py`, `editor.py`
- Test: `tests/test_editor_app.py`

**Interfaces:**
- Consumes: taches 1 a 9.
- Produces :

```python
class Viewport:
    x: float; y: float; zoom: float                 # world top-left; zoom among 0.125, 0.25, 0.5, 1, 2, 4
    def world_at(self, screen: tuple[float, float]) -> tuple[float, float]: ...
    def cell_at(self, screen) -> Cell: ...
    def zoom_at(self, screen, steps: int) -> None: ...
    def center_on(self, x: float, y: float) -> None: ...
    def render(self, gfx: Gfx, rect: Rect, level: Level, overlays: Overlays) -> None: ...
@dataclass
class Overlays: grid: bool; collisions: bool; game_frame: bool

class EditorApp:
    model: EditorModel; ui: Ui; viewport: Viewport; mode: str      # "edit" | "play"
    level: Level | None                             # engine objects mirroring the model, nav=False
    def __init__(self, root: Path = Path(".")) -> None: ...
    def init(self, window=None, renderer=None, session=None) -> None: ...
    def run_frame(self) -> None: ...
    def notify(self, message: str, error: bool = False) -> None: ...   # status bar, 6 s
    def should_close(self) -> bool: ...
    def ask_file(self, title: str, extensions: Sequence[str]) -> Path | None: ...   # tkinter.filedialog, replaced in tests
def main() -> None: ...
```

- [ ] **Step 1: Ecrire les tests** (fenetre cachee, evenements injectes, dossier `tmp_path` ; la fixture `app` restaure
  canvas, curseur, effets, cache et memoire d'`AssetsRegistry`)

```python
def test_zoom_keeps_point_under_cursor(): ...            # world_at(p) unchanged by zoom_at(p, ±1), all levels
def test_open_level_draws_map(app): ...                  # map zone equals the game render of the same view, exactly
def test_paint_updates_engine_level(app): ...            # model.paint -> level.tilemap.grid and pixels change, no full rebuild (spy)
def test_undo_shortcut(app): ...                         # Ctrl+Z / Ctrl+Y
def test_shortcut_ignored_in_text_field(app): ...
def test_open_broken_level_shows_message(app): ...       # invalid JSON, missing tileset: message, previous level still open
def test_exception_in_frame_keeps_running(app): ...      # a panel raising once -> error message, next frame fine, journal has the traceback
def test_close_with_changes_asks(app): ...               # window.close() -> dialog; "Annuler" keeps running; "Enregistrer" saves then closes
def test_external_change_dialog(app): ...                # Recharger / Ecraser / Annuler, each with its effect
def test_resize_window_relayout(app): ...                # 1280x720 and 2560x1440: map takes the rest, text size unchanged
def test_settings_file_untouched(app): ...               # OptionsManager.save never called
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.**
  - Fenetre avec bordure, curseur visible, `set_canvas(None)`, correction de couleur neutre, sans DLSS.
    `OptionsManager.load()` ne sert qu'a reprendre touches et volumes du joueur ; ne jamais appeler
    `init()` ni `save()`.
  - Disposition : barre du haut 44 px, panneau gauche 300 px, panneau droit 320 px, problemes 28 px (depliable).
  - Le modele est pousse dans `AssetsRegistry` par `set_memory`. « tiles » → modifie la grille du `Level` et
    appelle `update_tiles` ; tout autre changement → recharge le `Level` (`nav=False`).
  - Fonds : camera de jeu 1920x1080 centree sur la vue et bornee par `clamp_camera` si `zoom >= 1`, sinon
    camera de la vue elle-meme, bornee aussi.
  - Barre du haut : Nouveau, Ouvrir, Enregistrer, Enregistrer sous, Dupliquer, ↶, ↷, grille, collisions,
    cadre du jeu, ▶ Jouer. Titre de fenetre : « Editeur Shift – Tuto-1 * ».
  - A l'ouverture d'une carte partagee : « Cette carte est aussi utilisee par temp. », avec « En faire une
    copie » et « Continuer ».
  - `run_frame` entoure la mise a jour et le dessin d'un `try/except Exception`. L'image commencee est
    toujours terminee. Trois erreurs de suite au meme endroit ferment proprement, apres recuperation.
- [ ] **Step 4: Verifier**, puis suite complete. Lancer `python editor.py`, ouvrir Tuto-1, regarder une capture.
- [ ] **Step 5: Commit** — « Editeur : fenetre, ouverture et navigation dans la carte ».

### Task 11: Outils de decor

**Files:**
- Create: `editor/tools.py`, `editor/panels.py`
- Modify: `editor/app.py`, `editor/viewport.py`
- Test: `tests/test_editor_tools.py`

**Interfaces:**
- Consumes: `EditorModel.paint`, `tile_ops`, `Viewport.cell_at`.
- Produces :

```python
class ToolBox:
    tool: str       # "brush" | "rectangle" | "fill" | "eraser" | "picker" | "select" | "player"
    tile: int; size: int                            # brush side, 1 to 9
    selection: tuple[Cell, Cell] | None; preview: Changes
    def press(self, cell: Cell, world: tuple[float, float]) -> None: ...
    def drag(self, cell: Cell, world) -> None: ...
    def release(self) -> None: ...
    def cancel(self) -> None: ...
    def copy(self) -> None: ...
    def cut(self) -> None: ...
    def paste(self, cell: Cell) -> None: ...
    def delete(self) -> None: ...
def tile_palette(ui, rect, tileset: TilesetData, box: ToolBox) -> None: ...
```

- [ ] **Step 1: Ecrire les tests**

```python
def test_stroke_is_one_undo(model): ...          # press, 40 drags, release -> one undo restores the grid
def test_fast_drag_leaves_no_gap(model): ...     # drag from (0,0) to (20,7) in one move
def test_drag_outside_map(model): ...            # no error, inside part painted
def test_rectangle_preview_then_commit(model): ...  # grid unchanged until release
def test_cancel_restores(model): ...             # Escape during a stroke: grid as before, no undo step
def test_picker_returns_to_brush(model): ...
def test_picker_on_empty_selects_eraser(model): ...
def test_select_move_copy_paste(model): ...      # moved block leaves holes, one undo
def test_player_tool_snaps_to_grid(model): ...   # centre of the hitbox so that it stands on the cell floor; Alt: free
def test_release_outside_window_ends_stroke(app): ...
def test_palette_marks_solid_tiles(app): ...
def test_paint_frame_budget(app): ...            # 300x100: median frame while painting < 16 ms (vsync off)
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Raccourcis B, R, F, E, I, S, J (d'apres le caractere), affiches dans les infobulles.
  Clic droit : pipette. Bouton du milieu ou Espace + glisser : deplacement de la vue. Palette : vignettes de
  48 px tirees de l'image du tileset, avec un lisere et l'infobulle « Solide » pour les tuiles solides.
  Icones d'`assets/Editor/`.
- [ ] **Step 4: Verifier**, puis suite complete. Peindre a la main dans une copie de niveau, regarder une capture.
- [ ] **Step 5: Commit** — « Editeur : pinceau, remplissage, selection et palette ».

### Task 12: Fonds, reglages du niveau et imports

**Files:**
- Modify: `editor/panels.py`, `editor/dialogs.py`, `editor/app.py`
- Test: `tests/test_editor_panels.py`

**Interfaces:**
- Consumes: `EditorModel` (fonds, taille, tileset, musique), `Storage.import_file`, `EditorApp.ask_file`,
  `AudioManager.register`.
- Produces: `backgrounds_panel(app, rect)`, `level_panel(app, rect)`, `problems_bar(app, rect)`,
  `resize_dialog(app)`, `sound_picker(app, rect, category: str, current: str) -> str | None`.

- [ ] **Step 1: Ecrire les tests**

```python
def test_import_background_image(app): ...       # ask_file -> png outside the project: copied to assets/parallax/, path relative with "/", drawn
def test_import_unreadable_image(app): ...       # text file renamed .png: message, nothing copied, list unchanged
def test_cancelled_file_dialog(app): ...         # None -> no change
def test_paint_background_map(app): ...          # active_map = background; paint goes there; banner "Vous modifiez le fond …" and return button
def test_reorder_and_remove_background(app): ...
def test_resize_dialog_warns_when_tiles_lost(app): ...   # count shown before confirming
def test_resize_warns_fixed_positions(app): ...  # level with a script containing fixed positions, left > 0
def test_change_tileset_confirms(app): ...
def test_import_and_listen_music(app): ...       # copied to assets/audio/bgm/, listed at once, play_bgm then stop_bgm called
def test_problem_click_centers_view(app): ...
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Une image est ouverte (`cv2.imdecode`) avant d'etre copiee. Un fichier depose sur le
  panneau des fonds est importe aussi. La liste des sons commence par « Aucun » (valeur `""`).
  L'ecoute s'arrete en quittant le panneau et avant « Jouer ». Les problemes sont recalcules
  0,3 s apres la derniere modification.
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : fonds, reglages du niveau et imports ».

### Task 13: Jouer

**Files:**
- Create: `editor/play.py`
- Modify: `editor/app.py`
- Test: `tests/test_editor_play.py`

**Interfaces:**
- Consumes: `LevelSession`, `AssetsRegistry.set_memory`, `check`, `DisplayManager.set_canvas`.
- Produces :

```python
class PlayMode:
    def __init__(self, app: EditorApp) -> None: ...
    def start(self, at: tuple[float, float] | None = None) -> bool: ...   # False when a blocking problem exists
    def update(self, dt: float) -> None: ...
    def render(self, gfx: Gfx) -> None: ...
    def stop(self, error: str | None = None) -> None: ...
```

- [ ] **Step 1: Ecrire les tests**

```python
def test_play_uses_unsaved_edits(app): ...        # paint a floor without saving: the player lands on it
def test_play_never_changes_the_document(app): ...  # 120 ticks, stop: model data equal to before, dirty unchanged
def test_play_matches_game(app): ...              # saved "Tests": same trajectory as LevelSession("Tests"), 200 ticks, exactly
def test_escape_restores_view(app): ...           # viewport, selection, tool, canvas, cursor as before
def test_play_from_cursor(app): ...               # Shift+F5: player and camera start at the given point
def test_blocking_problem_refuses(app): ...       # message shown, mode stays "edit"
def test_exception_returns_to_editor(app, monkeypatch): ...   # engine.update raises KeyError -> edit mode, French message, traceback logged
def test_play_twice(app): ...                     # the second run starts from the document, not from the first run
def test_escape_does_not_leak_to_editor(app): ... # the key that stops play cancels nothing in the editor
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Afficher une image « Preparation du niveau… » avant `load()`, qui peut durer
  quelques secondes (graphe de navigation). `EventManager.update` n'est appele que par `LevelSession`. Echap est
  lu sur la touche elle-meme, quels que soient les reglages. En quittant, l'editeur recharge son
  `Level` avec `nav=False`, car le moteur et les caches ont servi a la partie.
- [ ] **Step 4: Verifier**, puis suite complete. Jouer Tuto-1 a la main depuis l'editeur.
- [ ] **Step 5: Commit** — « Editeur : jouer le niveau en cours ».

### Task 14: Recuperation, lancement et parcours complet

**Files:**
- Create: `editor/recovery.py`, `Editeur.bat`
- Modify: `editor/app.py`, `README.md`
- Test: `tests/test_editor_recovery.py`, `tests/test_editor_journey.py`

**Interfaces:**
- Produces :

```python
class Recovery:
    def __init__(self, folder: Path = Path("cache/editor"), interval: float = 60.0) -> None: ...
    def update(self, dt: float, model: EditorModel) -> None: ...   # writes only when something is dirty and changed since
    def pending(self) -> RecoveredSession | None: ...              # level name, date, documents; None when unreadable
    def restore(self, model: EditorModel) -> None: ...             # documents open as modified
    def clear(self) -> None: ...                                   # after a save or a clean exit
```

- [ ] **Step 1: Ecrire les tests**

```python
def test_written_after_60s_when_dirty(...): ...    # nothing at 59 s; nothing when clean; never under assets/
def test_restore_marks_dirty_and_save_works(...): ...   # including a level never saved
def test_corrupt_recovery_is_ignored(...): ...     # truncated file: pending() is None, file kept aside as .bad
def test_failed_recovery_write_does_not_crash(...): ...  # message once, editing goes on
def test_two_editors_do_not_mix(...): ...          # one sub-folder per process; pending() ignores a running one
def test_journey(app):
    """New level 'Essai' 40x23 with 'Cave' -> paint a floor -> image background -> move the player ->
    save -> close -> reopen -> play 60 ticks: the player stands on the floor. Only through injected input."""
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** `Editeur.bat` se place dans son dossier (`cd /d "%~dp0"`), lance
  `.venv\Scripts\python.exe editor.py`, et garde la console ouverte avec un message en francais si l'editeur
  s'arrete sur une erreur ou si `.venv` manque. README : une section « Editeur de niveaux », en anglais
  comme le reste : lancement, raccourcis, « Jouer ».
- [ ] **Step 4: Verifier** — suite complete, puis double-clic reel sur `Editeur.bat` ; captures aux tailles
  1280x720 et 1920x1080 montrees a Franck.
- [ ] **Step 5: Commit** — « Editeur : recuperation, lancement et parcours complet ».
