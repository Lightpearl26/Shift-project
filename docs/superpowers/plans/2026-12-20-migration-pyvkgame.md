# Migration de Shift vers pyvkgame et PyAudioGame — plan d'implementation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** Shift tourne entierement sur pyvkgame (fenetre, rendu, entrees) et PyAudioGame (son), sans aucune dependance a pygame, avec DLSS / upscaler en jeu et l'architecture prete pour le ray tracing et les lumieres.

**Architecture :** les managers et le cycle de vie des scenes restent ; `render(surface)` devient `render(gfx)` ou `Gfx` (`game_libs/rendering/gfx.py`) est le seul point de contact avec pyvkgame pour dessiner, avec deux passes (monde sous camera, interface dans le calque UI). `Rect`/`Vector2` deviennent un module maison. La migration se fait par etapes : ce qui est independant de la fenetre d'abord (geometrie, audio, options, `Gfx` isole), puis la bascule fenetre/rendu/entrees, puis DLSS, l'ecran Options et le nettoyage.

**Tech Stack :** Python 3.13 (`.venv`), pyvkgame 0.4.1 (branche `v2` de `A:\PyProjects\PyVkGame`), PyAudioGame 0.1.0 (`A:\PyProjects\PyAudioGame`), numpy ≥ 2, opencv-python, pytest.

**Spec :** `docs/superpowers/specs/2026-12-20-migration-pyvkgame-design.md` (a lire en entier avant toute tache). References des libs : `A:\PyProjects\PyVkGame\docs\reference.md`, `A:\PyProjects\PyAudioGame\docs\reference.md`.

## Global Constraints

- Aucun `import pygame` ni `OpenGL` a la fin (Task 11 le verifie) ; pendant les Tasks 1 a 4, pygame reste installe et le jeu doit encore se lancer.
- pyvkgame n'est importe que dans `game_libs/managers/`, `game_libs/rendering/` et `game_libs/assets_cache.py` / `assets_registry.py` ; jamais dans `game_libs/scenes/`, `transitions/`, `dialog/`, `ecs_core/`, `level/` (Task 11 le verifie).
- Canvas logique : `config.WINDOW_SIZE = (1920, 1080)`.
- Un seul `pv.Renderer` par processus.
- Sprites et tuiles dessines en `Filter.NEAREST` par defaut ; mise a l'echelle finale du canvas en `LINEAR`.
- Codes de touche = codes **de position** `pyvkgame.keys` (ZQSD AZERTY = `keys.W/A/S/D`).
- `cache/settings.json` passe en `"version": 2`.
- Build pyvkgame avec `PYVKGAME_STREAMLINE_SDK=A:\AppData\Streamline\2.14.16` (deja dans l'environnement).
- Commits sur la branche `migration-pyvkgame`, messages en francais, termines par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tests GPU marques `@pytest.mark.gpu` et sautes si `pv.probe_vulkan()` ne trouve pas de GPU ; fenetres de test creees `visible=False`.

## Conventions d'ecriture et qualite (demande de Franck)

Chaque tache respecte les conventions existantes du projet, et chaque relecture de tache les verifie au meme titre que les tests :

- **En-tete de module** identique aux fichiers actuels : `# -*- coding: utf-8 -*-`, docstring `game_libs.<chemin>` / `File infos` (Author: Franck Lafiteau, Version) / `Description` / `@copyright: Franck Lafiteau 2026`, avec les lignes de soulignement `___`. Un fichier modifie en profondeur voit sa `Version` incrementee et sa `Description` mise a jour (plus de mention de pygame).
- **Imports** groupes et commentes comme aujourd'hui (`# import built-in modules`, `# import logger`…), imports de typage sous `if TYPE_CHECKING:`, `from __future__ import annotations`.
- **Separateurs** `# ----- NomClasse class ----- #` ; managers en classes a methodes de classe (`@classmethod`, attributs `_prives` de classe) ; dataclasses pour les donnees.
- **Type hints** partout ; docstrings des methodes publiques au format actuel (`Args:` avec `- nom (type): description`).
- **Logs** prefixes par `[NomDuManager]`, comme `logger.info(f"[DisplayManager] ...")`.
- Code, noms et docstrings en anglais, comme l'existant ; les commentaires peuvent rester en francais la ou ils le sont deja.

**Proprete et optimisation**, verifiees a chaque relecture :

- Pas d'allocation inutile par frame dans les chemins chauds (rendu, systemes ECS) : objets `Rect`/`Vector2`/tuples recrees en boucle, listes construites pour etre jetees, recherches de dict repetees dans une boucle ; preferer les caches calcules au chargement.
- Rendu : tout passe par des dessins batchables (`draw_image` / `draw_sprites`) ; pas de changement de cible, de camera ou de mode de melange au milieu d'une boucle de sprites ; les tuiles hors champ ne sont jamais dessinees.
- Les `logger.debug(f"...")` dans des boucles par entite et par frame (ex. `entity_collision_system`, `entity_action_system`) sont gardes derriere un test de niveau (`if config.LOG_DEBUG:`) ou retires : le formatage d'une f-string coute meme si le log est filtre.
- Code mort, imports inutilises, branches pygame/OpenGL de repli : supprimes.
- `geometry.Rect` / `Vector2` utilisent `__slots__`.
- **Nombre de lignes au plus juste (demande de Franck)** : le code ecrit ou reecrit doit etre aussi court que possible sans sacrifier la lisibilite ni les conventions ci-dessus (en-tetes et docstrings publiques restent). Concretement : pas de duplication (ex. les getters/setters de volume ou d'options repetitifs factorises quand c'est possible, les 4 canaux audio geres par une table plutot que 4 blocs), pas de wrappers qui ne font que relayer, pas de commentaires qui repetent le code, pas d'abstraction prevue « pour plus tard ». Chaque relecture de tache signale tout bloc qui pourrait etre nettement plus court ; la Task 11 compare le nombre de lignes de `game_libs/` avant/apres (`git diff --stat main`) et le note dans le commit.
- Mesure : la Task 6 a un budget (< 4 ms pour la tilemap) ; la Task 11 ajoute une mesure de la frame complete sur Tuto-1 (voir Task 11, Step 4) consignee dans le message de commit.

## Review Focus

1. **Ancien `settings.json` sans version** (celui du depot, codes pygame `1073741906`…) : le jeu demarre, touches remises par defaut, volumes et luminosite conserves, `backend` supprime → test `test_migrate_v1_settings` (Task 3).
2. **Fenetre reduite** : `begin_frame()` renvoie `False` ; la boucle ne dessine pas, ne plante pas et l'audio continue → test `test_minimized_skips_render` (Task 5).
3. **DLSS indisponible** (pas de RTX, DLL absentes, module factice) : l'entree en jeu retombe sur `ScaleMode.UPSCALE` sans erreur → test `test_enter_gameplay_without_dlss_uses_upscale` (Task 9).
4. **Aucune manette, ou manette debranchee en jeu** : les actions clavier marchent, aucune exception → test `test_gamepad_absent_or_disconnected` (Task 5).
5. **Aucun peripherique audio** : `AudioSession` leve `PyAudioGameError` ; l'`AudioManager` retombe sur `backend="null"` et le jeu continue en silence → test `test_audio_init_without_device_falls_back_to_null` (Task 2).

---

## Structure des fichiers

| Fichier | Role |
|---|---|
| `game_libs/geometry.py` (nouveau) | `Rect`, `Vector2` en Python pur |
| `game_libs/rendering/gfx.py` (nouveau) | `Gfx` : seul point de dessin, passes monde / UI |
| `assets/shaders/color_grade.frag` (nouveau) | luminosite, contraste, gamma, daltonisme |
| `game_libs/managers/display.py` | `Window` + `Renderer` + effets + temps + passage en jeu |
| `game_libs/managers/event.py` | clavier/manette pyvkgame, libelles, capture pour remappage |
| `game_libs/managers/audio.py` | PyAudioGame, canaux, positionnel |
| `game_libs/managers/options.py` | settings v2, migration, nouvelles options |
| `game_libs/assets_cache.py`, `assets_registry.py` | textures, polices, atlas, sons |
| `game_libs/level/sprite.py`, `rendering/*.py`, `scenes/*.py`, `transitions/*.py`, `dialog/runtime.py` | passage a `Gfx` |
| `tests/` (nouveau) | `conftest.py` (fixtures GPU, session audio offline), un fichier par tache |

---

### Task 0 : Environnement

**Files :**
- Modify : `requirements.txt` (reecrit en UTF-8 ; on y ajoute `pytest` ; pygame/PyOpenGL restent jusqu'a la Task 11)
- Create : `tests/conftest.py`, `tests/test_environment.py`, `pytest.ini` (marker `gpu`)

**Interfaces :**
- Produces : fixture `renderer` (session pytest : `pv.Window(visible=False)` + `pv.Renderer(window, logical_size=(1920, 1080))`, sautee sans GPU) ; fixture `audio_session` (`pyaudiogame.AudioSession.offline()`).

- [ ] **Step 1 :** `.venv\Scripts\python -m pip install pytest` puis `pip install -e A:\PyProjects\PyVkGame` (branche `v2`, SDK Streamline dans l'env) et `pip install -e A:\PyProjects\PyAudioGame`.
- [ ] **Step 2 :** Ecrire `test_environment.py` : `test_pyvkgame_version` (`pv.__version__ >= "0.4.1"`), `test_streamline_built` (marque gpu : `pyvkgame.streamline` n'est pas le module factice — utiliser l'attribut de disponibilite decrit dans `docs/guide/streamline.md`), `test_audio_offline_renders` (`session.render(480).shape == (480, 2)`).
- [ ] **Step 3 :** `pytest -v` → 3 PASS. `python -m pyvkgame.info` liste le GPU.
- [ ] **Step 4 :** Commit « Environnement : pyvkgame, PyAudioGame, pytest ».

### Task 1 : `geometry.py` et bascule de l'ECS

**Files :**
- Create : `game_libs/geometry.py`, `tests/test_geometry.py`
- Modify : tous les `from pygame import Rect/Vector2` de `ecs_core/`, `level/`, `ecs_core/ai/runtime.py`, `assets_registry.py`

**Interfaces :**
- Produces : `Vector2(x=0.0, y=0.0)` / `Vector2((x, y))` / `Vector2(v)` ; attributs `x`, `y` ; `+ - * /` (scalaire), `-v`, `==`, iteration / indexation / `len == 2`, `length()`, `length_squared()`, `normalize()`, `distance_to(v)`, `lerp(v, t)`, `copy()`, `update(...)`.
  `Rect(x, y, w, h)` / `Rect((x, y), (w, h))` / `Rect(rect)` avec des `Vector2` acceptes ; entiers comme pygame (troncature) ; proprietes lisibles **et assignables** `x y w h width height left right top bottom centerx centery center topleft size` (+ `bottomleft topright bottomright midbottom` si utilisees) ; `colliderect`, `clip`, `inflate`, `copy`, `move`, `update`, iteration `(x, y, w, h)`.
  Recenser d'abord exactement les membres utilises (`grep` sur `game_libs`) et n'implementer que ceux-la.

- [ ] **Step 1 : tests en miroir de pygame.** `test_geometry.py` parametre des cas et compare `geometry` a `pygame` (encore installe) : `test_rect_edges_assign` (assigner `bottom`, `right`, `centerx`, `center` deplace le rect comme pygame), `test_rect_truncation` (`Rect(1.7, 2.2, 3.9, 4.1)` == pygame), `test_colliderect_touching_edges_false` (rects qui se touchent : `False` comme pygame), `test_clip_disjoint_zero_size`, `test_inflate_odd`, `test_vector_ops` (`+ - * / length normalize distance_to lerp(…, 0.25)`), `test_normalize_zero_raises_valueerror`. Le module de test fait `pytest.importorskip("pygame")` (il sera supprime ou fige en valeurs litterales a la Task 11).
- [ ] **Step 2 :** `pytest tests/test_geometry.py` → FAIL (module absent).
- [ ] **Step 3 :** Implementer `game_libs/geometry.py`.
- [ ] **Step 4 :** Tests PASS ; remplacer les imports dans l'ECS/niveau/IA/registry ; lancer `python game.py`, jouer Tuto-1 30 s (collisions, saut, camera identiques).
- [ ] **Step 5 :** Commit « Rect et Vector2 maison pour l'ECS ».

### Task 2 : `AudioManager` sur PyAudioGame, son positionnel

**Files :**
- Modify : `game_libs/managers/audio.py`, `game_libs/assets_cache.py` (`load_sound`), `game_libs/ecs_core/ai/runtime.py` (lignes ~193, 250), `game_libs/scenes/game_test.py` (listener), `game.py` (`AudioManager.shutdown()`)
- Create : `tests/test_audio.py`

**Interfaces :**
- Consumes : fixture `audio_session`.
- Produces :
  - `AudioManager.init(session: AudioSession | None = None) -> None` (sans argument : `AudioSession(name="Shift", icon="icon.ico")`, repli `backend="null"` sur `PyAudioGameError`).
  - API publique actuelle conservee (volumes, `load_*`, `play_bgm(name, loops=-1, start=0.0, fadein_ms=0)`, `stop_bgm(fadeout_ms=0)`, `play_bgs`, `play_me(name, pause_bgm=True)`, `pause_all`, `resume_all`, `stop_all`, `update`, `busy`, `is_bgm_playing`) ; les `Channel` pygame renvoyes deviennent des `pyaudiogame.Voice`.
  - `play_se(name: str, volume_modifier: float = 1.0, position: tuple[float, float] | None = None) -> Voice | None`.
  - `set_listener(x: float, y: float) -> None`, `shutdown() -> None`.
  - `AssetsCache.load_sound(path) -> pyaudiogame.Sound` (via la session de l'`AudioManager` : `session.load_sound`) ; la BGM utilise `session.open_stream`.
  - Canaux nommes `"bgm"`, `"bgs"`, `"me"`, `"se"` ; volume de canal = volume categorie ; `session.master_volume` = master.
  - Spatial : `set_spatial(model="linear", min_distance=48, max_distance=1000)`.
  - Ordre dans `game.py` : `AudioManager.init()` passe **avant** `AssetsRegistry.load_all_assets()` (les sons ont besoin de la session).

- [ ] **Step 1 : tests** (session offline) : `test_channel_volumes` (`set_se_volume(0.2)` → `session.channel("se").volume == 0.2`), `test_me_pauses_and_resumes_bgm` (apres `play_me` : canal bgm `paused` ; apres fin du ME + `update()` : reprise), `test_play_se_positioned` (`play_se("x", position=(500, 0))` → `voice.location == (500, 0)`), `test_spatial_silent_beyond_1000` (`session.spatial.model == "linear"`, `max_distance == 1000`), `test_audio_init_without_device_falls_back_to_null` (monkeypatcher `AudioSession` pour lever au premier appel → l'init reussit avec `backend="null"`). Fichiers son de test generes via `Sound.from_array`.
- [ ] **Step 2 :** FAIL.
- [ ] **Step 3 :** Implementer ; remplacer le calcul de volume de l'IA par `position=(x, y)` de l'entite ; `game_test.py` appelle `AudioManager.set_listener(*position_joueur)` dans `update`.
- [ ] **Step 4 :** Tests PASS ; `python game.py` : musique du menu, SE du curseur, sauts d'IA audibles et panoramiques.
- [ ] **Step 5 :** Commit « AudioManager sur PyAudioGame avec son positionnel ».

### Task 3 : Options v2 et migration des sauvegardes

**Files :**
- Modify : `game_libs/managers/options.py`
- Create : `tests/test_options.py`, `tests/data/settings_v1.json` (copie du `cache/settings.json` actuel)

**Interfaces :**
- Produces :
  - `OptionsManager.migrate(data: dict, defaults: dict) -> dict` (fonction pure, `staticmethod`).
  - Getters/setters : `get_vsync/set_vsync(bool)` (defaut `True`), `get_dlss/set_dlss(bool)` (defaut `False`), `get_reflex/set_reflex(bool)` (defaut `False`), `get_gamepad_bindings() -> dict[str, list[str]]`, `set_action_buttons(action, buttons: list[str])` (noms de `pv.GamepadButton`, ex. `"A"`, `"START"`).
  - `get_backend` / `set_backend` supprimes (et leurs appels dans `scenes/options.py` / `display.py`).
  - Les valeurs par defaut des touches viennent de `config.DEFAULT_KEY_BINDINGS: dict[str, list[int]]` et `config.DEFAULT_GAMEPAD_BINDINGS: dict[str, list[str]]` (crees ici a partir des `KEYS_*` actuels ; leurs codes passent en `pv.keys` a la Task 5).

- [ ] **Step 1 : tests** : `test_migrate_v1_settings` (charger `settings_v1.json` → `version == 2`, `key_bindings == defaults["key_bindings"]`, `se_volume == 0.2`, `"backend" not in`, `vsync is True`, `dlss is False`), `test_migrate_v2_untouched` (un dict v2 ressort identique), `test_gamepad_defaults` (`ACTION == ["A"]`, `JUMP == ["A"]`, `GRAB == ["B"]`, `SPELL == ["X"]`, `FUSION == ["Y"]`, `PAUSE == ["START"]`).
- [ ] **Step 2 :** FAIL. **Step 3 :** Implementer (log `info` quand les touches sont reinitialisees). **Step 4 :** PASS ; le jeu se lance encore.
- [ ] **Step 5 :** Commit « Options v2 et migration des reglages ».

### Task 4 : `Gfx` et le shader de post-traitement (isoles)

**Files :**
- Create : `game_libs/rendering/gfx.py`, `assets/shaders/color_grade.frag`, `tests/test_gfx.py`

**Interfaces :**
- Consumes : fixture `renderer`.
- Produces : `class Gfx` (construit par `DisplayManager`, testable seul) :
  - `Gfx(renderer: pv.Renderer, logical_size: tuple[int, int])`, `size -> tuple[int, int]`.
  - `begin(world_camera: Camera | None = None) -> None` / `end() -> None` (appeles par `DisplayManager` dans la frame).
  - `world() -> ContextManager` : dessins sous la `pv.Camera` du monde, dans le canvas. `ui() -> ContextManager` : dessins dans le calque UI. Hors contexte : passe UI.
  - `draw_image(image: pv.Texture | pv.Region, x, y, *, size=None, src=None, flip_x=False, alpha=1.0, tint=None, filter=None)` (filter `None` → `NEAREST`).
  - `draw_rect(rect, color, thickness=0)`, `draw_line(p1, p2, color, thickness=1)`, `draw_circle(center, radius, color, thickness=0)`, `draw_polygon(points, color)`, `fill(color)`.
  - `draw_text(font: pv.Font, text, x, y, color=(255,255,255), max_width=0, align="left") -> tuple[float, float]`, `measure_text(font, text, max_width=0) -> tuple[float, float]`.
  - `layer(target: pv.Texture) -> ContextManager` (rend dans une render target puis restaure la cible).
  - `set_world_camera(x: float, y: float, zoom: float = 1.0)`.
  - Couleurs `(r, g, b)` ou `(r, g, b, a)` 0–255 ; `rect` = `geometry.Rect` ou tuple.
  - `color_grade.frag` : parametres `luminosity`, `contrast`, `gamma` (defauts 1.0), `colorblind_mode` (int : 0 aucun, 1 protanopie, 2 deuteranopie, 3 tritanopie, matrices reprises du GLSL actuel de `display.py`).

- [ ] **Step 1 : tests** (gpu, capture par `end_frame(capture=True)`) : `test_fill_and_rect` (pixel au centre d'un `draw_rect` rouge == rouge), `test_polygon_triangle` (pixel interieur colore, pixel exterieur = fond), `test_text_returns_size` (`w > 0 and h > 0`), `test_world_camera_offsets` (rect a (100,100) avec camera (100,100) → pixel (0..10) colore), `test_ui_pass_not_affected_by_camera`, `test_color_grade_identity` (effet aux valeurs 1.0 : pixel inchange a ±2), `test_color_grade_luminosity` (luminosite 0.5 : pixel plus sombre).
- [ ] **Step 2 :** FAIL. **Step 3 :** Implementer ; `draw_polygon` au choix (pipeline triangles ou decoupage), documente dans la docstring. **Step 4 :** PASS.
- [ ] **Step 5 :** Commit « Couche de rendu Gfx et shader de correction colorimetrique ».

### Task 5 : Bascule fenetre, boucle et entrees

A partir d'ici le jeu ne se lance plus jusqu'a la fin de la Task 7 : c'est attendu, chaque tache a ses tests.

**Files :**
- Modify : `game.py`, `game_libs/managers/display.py` (reecriture), `game_libs/managers/event.py`, `game_libs/config.py` (`KEYS_*`, `DEFAULT_KEY_BINDINGS` en `pv.keys`, retrait de `NOFRAME`), `game_libs/scenes/main_menu.py` (quitter)
- Create : `tests/test_display.py`, `tests/test_events.py`

**Interfaces :**
- Consumes : `Gfx` (Task 4), options (Task 3).
- Produces :
  - `DisplayManager.init()`, `tick()` (poll + `dt` + plafond FPS si vsync coupee), `get_delta_time() -> float`, `should_close() -> bool`, `request_quit()`, `begin_frame() -> bool`, `end_frame()`, `gfx -> Gfx`, `window`, `renderer`, `toggle_fullscreen()` (`WindowMode.BORDERLESS` ↔ `WINDOWED`), `is_fullscreen()`, `set_vsync(bool)`, `set_fps_cap(int)`, `set_luminosity/contrast/gamma(float)`, `set_colorblind_mode(str)`, `shutdown()`. Supprimes : `get_surface`, `flip`, `set_post_backend`, `set_icon`, tout OpenGL. Fenetre `decorated=False` ; `cursor_mode = CursorMode.HIDDEN` si `config.SHOW_CURSOR` est faux.
  - `EventManager` : API actuelle conservee (`update(dt)`, `get_keys() -> dict[str, KeyState]`, timers, `set_key_mapping(dict[str, list[int]])`) + `set_gamepad_mapping(dict[str, list[str]])`, `key_label(code: int) -> str`, `button_label(name: str) -> str`, `last_key_pressed() -> int | None`, `last_button_pressed() -> str | None`, `bind(window: pv.Window)`.
  - Table `key_label` en francais pour : fleches (« Fleche haut »…), `ESCAPE` « Echap », `SPACE` « Espace », `ENTER` « Entree », `TAB` « Tab », `BACKSPACE` « Retour arriere », `DELETE` « Suppr », `LEFT_SHIFT`/`RIGHT_SHIFT` « Maj gauche/droite », `LEFT_CONTROL`/`RIGHT_CONTROL` « Ctrl gauche/droite », `LEFT_ALT` « Alt », `RIGHT_ALT` « Alt Gr », `F1`–`F12` « F1 »… ; sinon `pv.key_name(code).upper()`.
  - Manette : `window.gamepad(0)`, boutons par nom `pv.GamepadButton[name]`, directions croix puis `left_stick` (seuil 0.5).

- [ ] **Step 1 : tests** (gpu, fenetre cachee, `window.inject_key` / `set_virtual_gamepad`) : `test_key_pressed_then_held` (injection `keys.W` → `UP` PRESSED puis HELD frame suivante), `test_azerty_position_defaults` (`DEFAULT_KEY_BINDINGS["UP"]` contient `keys.W` et `keys.UP`), `test_virtual_gamepad_actions` (bouton `A` → `JUMP` et `ACTION` PRESSED ; `START` → `PAUSE`), `test_gamepad_absent_or_disconnected` (aucun pad, puis `clear_virtual_gamepad` en cours de partie : pas d'exception, clavier OK), `test_key_label_arrows_and_escape` (`key_label(keys.UP) == "Fleche haut"`, `key_label(keys.ESCAPE) == "Echap"`), `test_minimized_skips_render` (monkeypatcher `renderer.begin_frame` → `False` : une iteration de boucle n'appelle pas `SceneManager.render` et `AudioManager.update` est appele), `test_request_quit` (`request_quit()` → `should_close()`).
- [ ] **Step 2 :** FAIL. **Step 3 :** Implementer ; `game.py` suit la boucle du §1 du design. **Step 4 :** PASS.
- [ ] **Step 5 :** Commit « Fenetre, boucle et entrees sur pyvkgame ».

### Task 6 : Assets, niveaux et renderers du monde

**Files :**
- Modify : `game_libs/assets_cache.py` (images, polices), `game_libs/assets_registry.py` (tilesets en atlas, parallaxes), `game_libs/level/tilemap.py`, `game_libs/level/entity.py`, `game_libs/level/sprite.py`, `game_libs/rendering/tilemap_renderer.py`, `entity_renderer.py`, `level_renderer.py`, `scripts/generate_player_test_sprite.py` (numpy + `cv2.imwrite`)
- Create : `tests/test_level_render.py`

**Interfaces :**
- Consumes : `Gfx`, `DisplayManager.renderer`.
- Produces :
  - `AssetsCache.load_image(path) -> pv.Texture`, `load_font(path, size) -> pv.Font` (exigent `DisplayManager.init()` avant ; `AssetsRegistry.load_all_assets()` reste apres).
  - `TileData.graphics: tuple[pv.Region, ...]` (une region par frame, couvrant la forme d'autotiling).
  - `SpriteSheet.image: pv.Texture`, `SpriteSheet.get_frame(eid, engine) -> tuple[int, int, int, int]` (rect `src`).
  - `LevelRenderer.render(gfx: Gfx, level: Level, alpha: float)`, `EntityRenderer.render(level, gfx, camera_interp, alpha)` (flip par `flip_x`), `TilemapRenderer.render(tilemap, gfx, camera_interp)` : tuiles visibles redessinees chaque frame, autotile = 4 `draw_image` avec `src` ; les caches de Surface disparaissent. Parallaxe tilemap non animee : pre-rendue une fois dans une render target (`gfx.layer`).
  - `Level.solid_rects() -> list[geometry.Rect]` : hitbox des tuiles solides et des entites (preparation ombres, non consommee).

- [ ] **Step 1 : tests** (gpu) : `test_tileset_regions` (Tuto-1 : chaque tuile a ≥ 1 `Region` de taille `tile_size × forme`), `test_spritesheet_src` (frame RUNNING colonne 2 → `src == (2*fw, 1*fh, fw, fh)`), `test_tuto1_renders_nonblank` (charger Tuto-1, rendre une frame monde, capture : > 10 % de pixels ≠ fond), `test_solid_rects_nonempty`, `test_render_budget` (Tuto-1, moyenne sur 60 frames de `TilemapRenderer.render` < 4 ms ; si echec, passer aux `draw_sprites` numpy comme le prevoit le design et relancer).
- [ ] **Step 2 :** FAIL. **Step 3 :** Implementer. **Step 4 :** PASS.
- [ ] **Step 5 :** Commit « Assets, tilesets et rendu du monde sur pyvkgame ».

### Task 7 : Scenes, transitions, dialogue

**Files :**
- Modify : `game_libs/scenes/base.py`, `main_menu.py`, `options.py` (rendu et capture de touche via `EventManager`, sans refonte), `pause_menu.py`, `welcome.py`, `game_test.py`, `game_libs/managers/scene.py`, `game_libs/transitions/base.py`, `fade.py`, `polygon.py`, `particles.py`, `video.py`, `game_libs/dialog/runtime.py`
- Create : `tests/test_scenes_smoke.py`

**Interfaces :**
- Consumes : `Gfx`, `EventManager.key_label/last_key_pressed`, assets (Task 6).
- Produces : `render(self, gfx: Gfx) -> None` sur `BaseScene`, toutes les scenes, `SceneManager.render(gfx)`, `BaseTransition.render(gfx)`, `DialogRuntime.render(gfx)` (texte via `draw_text(max_width=...)`, `_wrap_line` remplace par `Font.wrap`). Transitions et HUD/dialogues/menus dans `gfx.ui()`, monde de `game_test` dans `gfx.world()`. Particules : palette fixe par type (`PALETTES: dict[str, list[tuple[int,int,int]]]` dans `particles.py`). Video : une `pv.Texture` creee au premier frame, `texture.update(rgba)` ensuite, dessinee plein ecran.

- [ ] **Step 1 : test** `test_every_scene_renders` (gpu, parametre sur chaque scene de `SceneManager` et chaque transition : `change_scene`, 30 iterations de boucle en fenetre cachee avec touches injectees (bas, confirmer), aucune exception, derniere capture non uniforme). `test_options_capture_key` (dans la scene Options, entrer en capture, injecter `keys.E` → binding de l'action mis a jour et libelle « E »).
- [ ] **Step 2 :** FAIL. **Step 3 :** Implementer. **Step 4 :** PASS, puis `python game.py` : parcours complet menu → options → Tuto-1 → dialogue → pause → menu.
- [ ] **Step 5 :** Commit « Scenes, transitions et dialogues sur Gfx ».

### Task 8 : Post-traitement, capture d'ecran, plafond FPS

**Files :**
- Modify : `game_libs/managers/display.py`
- Create : `tests/test_display_extras.py`

**Interfaces :**
- Produces : `color_grade` dans `renderer.post_effects` des `init` (parametres depuis les options) ; `DisplayManager.screenshot() -> Path` (PNG dans `config.SCREENSHOTS_FOLDER`, nom horodate, via `end_frame(capture=True)` a la frame suivante + `cv2.imwrite` en BGR) ; plafond FPS actif seulement si `vsync` est faux.

- [ ] **Step 1 : tests** : `test_screenshot_written` (fichier PNG cree, taille = taille de la capture), `test_fps_cap_when_vsync_off` (vsync off, cap 60, 30 ticks → duree ≥ 0.45 s), `test_no_cap_when_vsync_on` (le limiteur ne dort pas), `test_colorblind_setting_applied` (`set_colorblind_mode("tritanopia")` → parametre de l'effet == 3).
- [ ] **Step 2–4 :** FAIL, implementer, PASS. **Step 5 :** Commit « Post-traitement GPU, captures et plafond FPS ».

### Task 9 : Preparation DLSS, upscaler en jeu, calque UI

**Files :**
- Modify : `game_libs/managers/display.py`, `game_libs/rendering/gfx.py`, `game_libs/scenes/game_test.py`, `game_libs/assets_registry.py` (`dlss_reset` au chargement de niveau)
- Create : `tests/test_gameplay_scaling.py`

**Interfaces :**
- Produces : `pv.Renderer(..., streamline=True)` ; `DisplayManager.enter_gameplay()` : si `get_dlss()` et `renderer.dlss_available` → `ScaleMode.DLSS` + `logical_size = renderer.dlss_render_size(qualite)` (qualite choisie par `pyvkgame.streamline.dlss_quality_for_ratio`), sinon `ScaleMode.UPSCALE` avec le meme canvas reduit (facteur 0.67) ; `Gfx` compense par le zoom camera (monde toujours en unites 1920×1080) ; `renderer.motion_camera` = camera monde ; `dlss_reset()`. `leave_gameplay()` : `FIT`, `logical_size = (1920, 1080)`. Calque UI : `create_render_target` a la taille du framebuffer, `set_ui_layer`, efface chaque frame par `Gfx.begin`, recree au redimensionnement ; `Gfx.ui()` y dessine en unites 1920×1080 (mise a l'echelle par une camera). `reflex` : `renderer.reflex_mode = ReflexMode.ON` si l'option est vraie et disponible. `game_test.on_enter/on_exit` appellent `enter_gameplay/leave_gameplay`.

- [ ] **Step 1 : tests** (gpu) : `test_enter_gameplay_without_dlss_uses_upscale` (option dlss vraie mais `dlss_available` monkeypatche a `False` → `scale_mode == UPSCALE`, pas d'exception), `test_leave_gameplay_restores_fit` (`FIT`, `(1920, 1080)`), `test_world_units_preserved` (en jeu, un rect monde a (960, 540) apparait au centre de la capture), `test_ui_layer_crisp_size` (taille du calque == `framebuffer_size`), `test_dlss_reset_on_level_load` (spy sur `dlss_reset`).
- [ ] **Step 2–4 :** FAIL, implementer, PASS ; sur ta machine RTX, `python game.py` avec `dlss: true` dans les reglages → `renderer.dlss_active` vrai en jeu (log).
- [ ] **Step 5 :** Commit « DLSS et upscaler en jeu, calque UI ».

### Task 10 : Ecran Options refait, remappage manette

**Files :**
- Modify : `game_libs/scenes/options.py`
- Create : `tests/test_options_scene.py`

**Interfaces :**
- Consumes : `OptionsManager.get/set_action_buttons`, `get/set_vsync`, `get/set_dlss`, `get/set_reflex`, `EventManager.last_button_pressed/button_label`, `EventManager.set_gamepad_mapping`.
- Produces : ecran avec sections Audio / Affichage (plein ecran, vsync, plafond FPS, luminosite, contraste, gamma, daltonisme, DLSS, Reflex — DLSS et Reflex grises si indisponibles) / Clavier / Manette ; en Clavier et Manette : liste des actions, « appuyez sur une touche / un bouton », Suppr (clavier) ou `BACK` (manette) retire la derniere association, Echap / `B` annule. Navigation clavier et manette. Mise en page au choix de l'implementeur, coherente avec les menus existants.

- [ ] **Step 1 : tests** : `test_remap_gamepad_button` (section Manette, action SPELL, bouton virtuel `RIGHT_SHOULDER` → `get_gamepad_bindings()["SPELL"] == ["RIGHT_SHOULDER"]` et mapping de l'`EventManager` a jour), `test_cancel_remap_keeps_binding`, `test_dlss_greyed_when_unavailable`.
- [ ] **Step 2–4 :** FAIL, implementer, PASS ; verification a la main avec ta manette.
- [ ] **Step 5 :** Commit « Ecran Options : sections et remappage manette ».

### Task 11 : Nettoyage, suppression de pygame

**Files :**
- Delete : `Editor.py`, `pygame_ui.py` ; vider `build/` et `dist/` (ignores par git)
- Modify : `requirements.txt` (UTF-8 : `miniupnpc==2.3.3`, `opencv-python==4.10.0.84`, `numpy==2.2.1`, `pytest`, et en commentaire la commande d'installation locale des deux libs avec `PYVKGAME_STREAMLINE_SDK`), `README.md` (installation), `tests/test_geometry.py` (valeurs attendues figees en litteraux, plus d'import pygame)
- Create : `tests/test_no_pygame.py`

- [ ] **Step 1 : tests** : `test_no_pygame_imports` (aucun fichier `.py` hors `.venv` ne contient `import pygame` / `from pygame` / `OpenGL`), `test_pyvkgame_confined` (aucun `pyvkgame` importe dans `scenes/ transitions/ dialog/ ecs_core/ level/`).
- [ ] **Step 2 :** FAIL. **Step 3 :** Supprimer, nettoyer, `pip uninstall pygame PyOpenGL`. **Step 4 :** suite complete `pytest -v` PASS, puis `python game.py` parcours complet. Mesurer sur Tuto-1 le temps moyen de `SceneManager.update + render` sur 600 frames (avec `renderer.frame_stats` : sprites, draw calls) et le noter dans le commit ; reperer avec `cProfile` les 5 fonctions les plus couteuses et corriger celles qui enfreignent les regles d'optimisation.
- [ ] **Step 5 :** Commit « Retrait de pygame, PyOpenGL et de l'ancien editeur ».
