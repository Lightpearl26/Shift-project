# Cinématiques, étape 1 (la scène de la prison) — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** créer dans l'éditeur, sur une ligne de temps à points clés, la scène de la prison, et la jouer dans le jeu.

**Architecture :**
1. `game_libs/cinematic/` : `script.py` lit le fichier et calcule l'état de la scène à un instant (fonction pure) ;
   `stage.py` met un niveau dans cet état ; `player.py` fait avancer le curseur en jeu ; `overlay.py` dessine le noir, les
   bandes et le cercle. L'éditeur et le jeu utilisent les mêmes.
2. Le moteur sait qu'une entité est *tenue* (ni IA, ni commandes, ni physique, mais toujours un obstacle) ou *absente*
   (ni dessinée, ni obstacle).
3. Une cinématique est un document JSON de plus dans `EditorModel` : annulation, enregistrement, récupération et
   « Jouer » la couvrent par les chemins existants. Un onglet montre la scène, avec la ligne de temps sous la carte.

**Tech stack :** Python 3.13, PyVkGame 0.4.1, PyAudioGame, pytest. Aucune nouvelle dépendance.

**Spec :** `docs/superpowers/specs/2026-12-21-cinematiques-design.md` (étape 1). Branche `editeur-niveaux`.

## Constats qui fixent le plan (vérifiés le 2026-12-21)

- **Mettre en pause pendant un dialogue bloque le personnage qui l'a lancé** (reproduit) : `LevelSession.enter()` vide
  `DialogManager` au retour de la pause, et la commande `dialog` attend alors sans fin. Une scène aurait le même sort.
- `LevelSession.enter()` relance la musique de la carte : après une pause, celle lancée par une scène serait perdue.
- `AssetsRegistry` garde les cartes en mémoire et `Level.tilemap` est cet objet partagé : des barreaux ouverts par une
  scène le resteraient au chargement suivant du niveau.
- Un `NavGraph` dépend des tuiles et de la physique (`map_key`, `profile_key`) ; un `PathFollower` garde le sien dans
  `ai_comp._cmd_state["follower"]`. Changer les tuiles demande donc de changer de graphe et d'oublier ces suivis.
- Les systèmes agissent sur `engine.get_entities_with(...)` ; `entity_collision_system` y cherche aussi les obstacles.
- `EditorModel.resize()` déplace tout ce qui est sur la carte quand elle grandit à gauche ou en haut : les scènes du
  niveau doivent suivre.
- `EntityRenderer`, `GameTestScene` : aucun moyen de masquer une entité ; l'état `INVISIBLE` n'est pas lu.
- `assets/cinematics/` n'existe pas : `Storage.names` rend une liste vide, mais `AssetsRegistry.list_assets` lèverait.

## Choix de ce plan (la spec ne tranchait pas)

- **Premier déplacement :** la spec dit qu'un élément garde sa place jusqu'à son premier point clé ; il sauterait alors à
  ce point. L'éditeur ajoute donc à 0 s un point « là où il est », qui vaut la place réelle au début de la scène.
- **Personnage qui a lancé la scène par son script :** il reprend à l'action suivante, pas au début. Sinon, une scène qui
  peut se rejouer se relancerait sans fin.
- **Dialogues demandés par d'autres scripts pendant la scène :** ils attendent la fin. Celui qui s'affichait au début est
  arrêté, et compte comme terminé.
- **Points au même instant qu'un dialogue :** appliqués avant lui.
- **Touches au retour de la main :** Saut et Action ne comptent qu'une fois relâchées, sinon le dernier « suivant » ferait sauter.
- **Navigation :** les graphes sont préparés pour chaque décor que montre une scène du niveau. Un décor obtenu en
  combinant plusieurs scènes est calculé quand il apparaît, avec une ligne dans le journal.
- **« Enregistrer sous » et « Dupliquer » :** la copie du niveau n'a pas de cinématique de début, car une scène appartient à
  un niveau. L'éditeur le dit.
- **Après la scène :** un personnage rendu invisible reste absent, une nouvelle apparence reste, comme les tuiles.
- **Reporté :** « à la fin, une autre cinématique » arrive avec les passages (étape 2), « un autre niveau » à l'étape 3. Le
  format garde la place ; l'éditeur n'en parle pas.
- **Maj+F5** (jouer depuis un point) ne lance pas la cinématique de début.
- **Onglets de l'éditeur :** sur deux lignes, cinq noms ne tenant pas dans 300 pixels.

## Global Constraints

- Windows, Python 3.13, pas de nouvelle dépendance, pas de pygame. `pyvkgame` n'est importé ni dans `cinematic`, `scenes`,
  `dialog`, `ecs_core`, `level`, ni dans `editor/` sauf `app.py`, `play.py` et `viewport.py`.
- `game_libs/cinematic/script.py`, `editor/scene_model.py`, `scene_edits.py` et `validation.py` n'importent ni fenêtre, ni GPU,
  ni `game_libs.ui`.
- Formats : niveaux et dialogues actuels valides tels quels ; clés facultatives ajoutées : `id` (entité), `cinematic`
  (niveau), nom dans `<paragraph "…">`. Clés inconnues conservées. Un document non modifié n'est pas réécrit.
- Hors d'une cinématique, dialogues et entités se comportent comme avant.
- Aucune scène, même abîmée, n'empêche de reprendre la main.
- Valeurs de la spec : attente au sol 2 s au plus ; passer = maintenir 1,5 s ; retour de caméra 0,5 s ; pas de la ligne de
  temps 0,1 s, Alt pour s'en libérer.
- Interface en français, sans nom interne. Code, docstrings et commentaires en anglais, avec l'en-tête du projet. Commits
  en français, terminés par la ligne `Co-Authored-By` de la session.
- Un geste ou un réglage vaut une annulation.
- Les tests n'écrivent jamais dans `assets/` ni `cache/` : `tmp_path` ou la fixture `app`.
- **Fichiers d'une autre session** (`game.py`, `display.py`, `entity_renderer.py`, `gfx.py`, `test_gameplay_scaling.py`) et de
  Franck (`example.ai`, `…-bilan.md`) : jamais committés. Seul `entity_renderer.py` doit changer ici (Tâche 2) : s'il a
  encore des modifications qui ne sont pas de ce plan, committer seulement les lignes de la tâche
  (`git apply --cached`), et vérifier que les autres restent dans le dossier. Toujours committer par chemin.
- Suite complète : `.venv/Scripts/python.exe -m pytest -q -m gpu` et `-m "not gpu"`. Référence : 1115 tests verts.

## Review Focus

1. **Pause, fermeture ou erreur au milieu d'une scène** : elle reprend où elle en était ; sinon la main est rendue, sans
   noir, bandes ni personnage figé (Tâches 1, 6 et 7).
2. **Niveau rejoué après une scène** : barreaux refermés, personnages et musique d'origine (Tâches 2 et 6).
3. **Scène modifiée après coup dans le niveau** : entité déplacée, supprimée, copiée, carte agrandie, niveau dupliqué
   (Tâches 8 et 13).
4. **Joueur qui appuie partout** : saut au retour de la main, dialogue passé d'un coup, passer pendant un dialogue ou un
   fondu (Tâches 5, 6 et 7).
5. **Annuler, changer d'onglet ou de scène pendant un geste** sur la ligne de temps ou la carte : rien n'est posé
   ailleurs, le point choisi n'en devient pas un autre (Tâches 10 et 11).

---

## Fichiers

| Fichier | Rôle |
|---|---|
| `game_libs/cinematic/script.py`, `stage.py`, `player.py`, `overlay.py` (nouveaux) | lire et calculer ; appliquer ; jouer ; dessiner |
| `game_libs/managers/cinematic.py` (nouveau) | file des scènes demandées, scènes déjà jouées |
| `game_libs/level_session.py` | fait avancer la scène, survit à la pause |
| `game_libs/ecs_core/engine.py`, `systems.py` | entités tenues et absentes |
| `game_libs/level/level.py`, `entity.py`, `assets_registry.py` | `id`, carte propre au niveau, chargement |
| `game_libs/navigation/service.py` | graphes de plusieurs décors |
| `game_libs/dialog/parser.py`, `component.py`, `runtime.py` | nom de celui qui parle, dialogue mené par le joueur |
| `game_libs/ecs_core/ai/runtime.py`, `vocabulary.py` | commande `cinematic` et sa phrase |
| `game_libs/rendering/entity_renderer.py` | ne dessine pas les absents |
| `editor/scene_model.py` (nouveau) | documents cinématiques, `id`, usages ; hérité par `EditorModel` |
| `editor/scene_edits.py` (nouveau) | changements purs des points clés |
| `editor/scene_editor.py` (nouveau) | scène ouverte, curseur, lecture, gestes sur la carte |
| `editor/timeline.py`, `scene_panels.py` (nouveaux) | ligne de temps ; liste et réglages |
| `editor/speech.py`, `speech_editor.py`, `speech_panels.py` | champ « Qui parle » |
| `editor/model.py`, `entity_model.py`, `script_model.py`, `storage.py`, `recovery.py`, `play.py`, `scripts.py`, `validation.py`, `app.py`, `panels.py`, `block_edits.py`, `block_settings.py`, `entity_settings.py` | raccords |

## Format (référence de toutes les tâches)

```json
{
    "level": "Prison",
    "replay": false,
    "passages": [{"name": "Début", "length": 4.0, "tracks": [
        {"kind": "camera", "keys": [{"t": 0, "pos": null}, {"t": 2, "pos": [960, 540], "ease": "smooth"}]},
        {"kind": "entity", "entity": "e1", "keys": [{"t": 0, "pos": null}, {"t": 1, "pos": [480, 600], "facing": 1}]},
        {"kind": "tiles", "name": "Barreaux", "keys": [{"t": 3, "cells": [[12, 9, -1], [12, 10, -1]]}]},
        {"kind": "dialog", "keys": [{"t": 2, "dialog": "evasion"}]},
        {"kind": "sound", "keys": [{"t": 3, "se": "grille"}, {"t": 3, "bgm": "fuite"}, {"t": 3, "bgs": ""}]},
        {"kind": "screen", "keys": [{"t": 0, "black": 1}, {"t": 1, "black": 0}, {"t": 0, "bars": 1}]}
    ]}]
}
```

- `pos` : centre, en pixels du monde ; `null` : la place au début du passage. Caméra : `pos` ou `follow` (`id` d'entité).
- Le héros a l'`id` réservé `"player"`. Les autres reçoivent `"e1"`, `"e2"`…, unique dans le niveau, jamais montré.
- Clés d'un personnage, toutes facultatives : `pos`, `facing` (1 ou -1), `anim`, `visible`, `sprite`. `anim` : `idle`, `walk`,
  `fall`, `jump`, `crouch`, `hang`, `wall`, `climb`, `dash`, ou `null` pour revenir à celle du mouvement.
- `ease` décrit l'arrivée au point : `linear` (par défaut), `smooth`, `step`, et `jump` pour la position d'un personnage.
- `""` arrête la musique ou l'ambiance. `black` et `bars` vont de 0 à 1.

---

### Task 1: Pause, dialogues et musique

**Files:**
- Modify: `game_libs/level_session.py`
- Test: `tests/test_level_session.py`

**Interfaces:**
- Produces: `LevelSession.bgm: str`, `LevelSession.bgs: str` (ce qui joue, remis à celui de la carte par `load()`) ;
  `LevelSession.set_music(category: str, name: str)` ; `enter()` ne perd plus rien.

- [ ] **Step 1: Écrire les tests**

```python
def test_a_dialog_goes_on_after_a_pause():      # leave() puis enter() au milieu : même texte, même lettre, puis fin
def test_the_speaker_goes_on_after_a_pause():   # l'entité passe à l'action suivante une fois le dialogue fini
def test_loading_forgets_the_dialogs():         # load() vide la file et le dialogue affiché
def test_music_changed_in_game_comes_back_after_a_pause():     # set_music("bgm", "b") ; leave() ; enter() -> "b"
def test_loading_gives_back_the_music_of_the_map():
```

- [ ] **Step 2: Vérifier l'échec** — `pytest tests/test_level_session.py -q` : les nouveaux tests échouent.
- [ ] **Step 3: Implémenter.** Le nettoyage (`_dialog`, `DialogManager.clear()`) passe de `enter()` à `load()`.
  `GameTestScene.init` charge une seule fois : vérifier que revenir du menu principal ne garde pas un dialogue fini.
- [ ] **Step 4: Vérifier** — même commande, puis `tests/test_dialog_play.py tests/test_scenes_smoke.py tests/test_editor_play.py`.
- [ ] **Step 5: Commit** — « Jeu : dialogues et musique conservés après une pause ».

### Task 2: Entités tenues ou absentes, identité, carte du niveau

**Files:**
- Modify: `game_libs/ecs_core/engine.py`, `systems.py`, `game_libs/level/entity.py`, `level.py`, `game_libs/assets_registry.py`,
  `game_libs/rendering/entity_renderer.py`
- Test: `tests/test_held_entities.py` (nouveau), `tests/test_level_view.py`

**Interfaces:**
- Produces: `Engine.held: set[int]`, `Engine.absent: set[int]` (vidés par `reset()`) ;
  `Engine.active_with(*ctypes) -> Iterator[int]` (ni tenues, ni absentes) ; `EntityData.id: str = ""` ;
  `Level.find(id: str) -> EntityData | None` (`"player"` : le joueur) ; `Level.camera_held: bool = False` ;
  `Level.cinematic: str = ""`. `Level.tilemap` a sa propre grille.

- [ ] **Step 1: Écrire les tests**

```python
def test_a_held_entity_does_not_move():         # en l'air, IA et touches pressées : 60 ticks, position identique
def test_a_held_entity_is_still_an_obstacle():  # une autre s'y arrête
def test_an_absent_entity_is_crossed_and_not_drawn():      # image comparée avec et sans l'entité (gpu)
def test_a_held_camera_does_not_follow():
def test_entities_are_found_by_id():            # id du JSON ; "player" ; inconnu -> None ; sans id -> ""
def test_the_map_of_a_level_is_its_own():       # grid[y][x] changé, load_level de nouveau : tuile d'origine
def test_levels_without_ids_load_as_before():   # chaque niveau d'assets/levels
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Les systèmes qui agissent utilisent `active_with` ; la recherche d'obstacles garde
  `get_entities_with(C.HITBOX)` et saute les absentes ; `camera_system` rend la main si `level.camera_held`.
  Les tests appellent des systèmes avec un `SimpleNamespace` sans `camera_held` : lire avec `getattr`, comme `nav`.
- [ ] **Step 4: Vérifier** — `pytest tests/test_held_entities.py tests/test_physics.py tests/test_navigation.py tests/test_level_view.py -q`,
  puis suite complète.
- [ ] **Step 5: Commit** (`entity_renderer.py` : voir Global Constraints) — « Moteur : entités tenues par une scène, identité, carte propre au niveau ».

### Task 3: Lire une cinématique et calculer un instant

**Files:**
- Create: `game_libs/cinematic/__init__.py`, `game_libs/cinematic/script.py`
- Modify: `game_libs/assets_registry.py` (`ASSET_FILES["cinematic"] = (config.CINEMATICS_FOLDER, ".json")`,
  `load_cinematic(name) -> Cinematic`, `list_assets` : liste vide sans dossier), `game_libs/config.py`
- Test: `tests/test_cinematic_script.py` (nouveau)

**Interfaces:**
- Produces:

```python
class CinematicError(ValueError): ...           # message français, montrable tel quel
@dataclass(frozen=True) class Key: t: float; values: dict[str, object]; ease: str = "linear"
@dataclass(frozen=True) class Track: kind: str; target: str; keys: tuple[Key, ...]     # target : id d'entité, nom de tuiles, ou ""
@dataclass(frozen=True) class Passage: name: str; length: float; tracks: tuple[Track, ...]
@dataclass(frozen=True) class Cinematic: name: str; level: str; replay: bool; passages: tuple[Passage, ...]
@dataclass(frozen=True) class Actor: pos: Point | None; facing: int | None; anim: str; visible: bool | None; sprite: str | None
@dataclass(frozen=True) class Frame: actors: dict[str, Actor]; camera: Point | str | None; tiles: dict[Cell, int]; black: float; bars: float
Bases = dict[str, Point]                        # id d'entité ou "camera" -> place au début du passage
def parse(name: str, data: dict) -> Cinematic
def frame_at(passage: Passage, t: float, bases: Bases) -> Frame
def stops(passage: Passage) -> list[tuple[float, str]]             # (instant, dialogue), dans l'ordre
def sounds_between(passage: Passage, t0: float, t1: float) -> list[tuple[str, str]]    # t0 exclu, t1 inclus
def last_music(passage: Passage) -> dict[str, str]                 # "bgm"/"bgs" -> dernier nom demandé
```

- [ ] **Step 1: Écrire les tests**

```python
def test_a_position_goes_from_key_to_key():     # (0,0) à 0 s, (100,0) à 2 s : 50 à 1 s ; smooth : 50 à 1 s, < 50 à 0,5 s
def test_step_and_after_the_last_key():         # step : ancienne valeur jusqu'à l'instant ; après le dernier : elle reste
def test_before_the_first_key_nothing_is_asked():      # pos None, donc place du niveau
def test_a_key_here_is_the_place_at_the_start():       # pos null -> bases["e1"]
def test_jump_makes_an_arc():                   # à mi-chemin, y plus haut que les deux points ; arrivée exacte
def test_animation_follows_the_movement():      # walk en avançant, idle à l'arrêt, jump puis fall dans l'arc, anim imposée, null
def test_facing_follows_the_movement_unless_told():
def test_tiles_add_up():                        # deux points sur la même case : le dernier l'emporte
def test_camera_moves_then_follows():
def test_black_and_bars():
def test_dialogs_stop_in_order():               # deux au même instant : ordre du fichier
def test_sounds_are_heard_once():               # bornes t0 exclu, t1 inclus ; un son à 0 s est entendu (t0 = -1)
def test_unsorted_keys_are_sorted():
@pytest.mark.parametrize("damage", [...])       # pas de passage, t négatif ou texte, kind inconnu, cells sans 3 nombres,
def test_damaged_file(damage):                  # ease inconnu, length nulle -> CinematicError en français
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** `smooth` : `3u²-2u³`. Arc du saut : hauteur `max(48, |dx| / 4)` au-dessus du plus haut des deux
  points, en parabole passant par les deux. Mouvement lu par différence avec `t - 1/60`.
- [ ] **Step 4: Vérifier**, puis `pytest tests/test_assets_memory.py -q`.
- [ ] **Step 5: Commit** — « Cinématiques : lecture et calcul d'un instant ».

### Task 4: Mettre le niveau dans l'état d'un instant

**Files:**
- Create: `game_libs/cinematic/stage.py`
- Modify: `game_libs/navigation/service.py`, `game_libs/assets_registry.py` (`_build_nav`)
- Test: `tests/test_cinematic_stage.py` (nouveau), `tests/test_navigation.py`

**Interfaces:**
- Consumes: Tâches 2 et 3.
- Produces: `Stage(level: Level, cinematic: Cinematic)` ; `start(passage: Passage)` (prend les places de départ, tient les
  personnages qui ont une position) ; `show(t: float) -> Frame` (dans les deux sens) ; `release(keep: int | None = None)`
  (rend entités et caméra ; `keep` : eid dont le script n'est pas remis au début) ; `free_place(level, eid) -> Vector2`.
  `NavService.prepare(template: Body, tilemap: TilemapData)`, `NavService.map_changed()`.
  `scenes_of(level) -> list[str]` : cinématique de début, puis celles des scripts de ses entités.

- [ ] **Step 1: Écrire les tests**

```python
def test_show_places_actors_and_camera():       # Hitbox, NextPosition, XDirection, drapeaux d'animation, vitesse nulle
def test_going_back_gives_back_the_tiles():     # show(4) ouvre, show(1) referme ; grille identique à l'origine
def test_only_actors_with_a_position_are_held():       # piste avec seulement visible : pas tenue
def test_release_gives_back_the_physics():      # tombe du bout d'une piste en l'air ; IA au début, sauf keep
def test_an_actor_left_in_a_wall_is_moved_to_the_nearest_free_place():
def test_the_companion_goes_through_opened_bars():     # move_to player : bloqué avant, arrive après ouverture
def test_a_change_of_tiles_forgets_the_paths():
def test_graphs_of_the_scenes_are_ready():      # après load_level, ouvrir les barreaux ne construit aucun graphe
def test_unknown_actor_raises():                # CinematicError nommant la scène
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** `show` compare avec l'état affiché et n'applique que la différence ; les tuiles passent par
  `level.tilemap.grid` et `TilemapRenderer.update_tiles`. `NavService` range ses graphes par `(map_key, profile_key)`, le
  premier calculé une fois par changement. `free_place` cherche par anneaux de 8 px, 10 tuiles au plus, puis le départ.
- [ ] **Step 4: Vérifier**, puis suite complète.
- [ ] **Step 5: Commit** — « Cinématiques : personnages, caméra et tuiles d'un instant, navigation comprise ».

### Task 5: Dialogue mené par le joueur, avec un nom

**Files:**
- Modify: `game_libs/dialog/parser.py`, `component.py`, `runtime.py`
- Test: `tests/test_dialog_play.py`, `tests/test_editor_speech.py`

**Interfaces:**
- Produces: `ParagraphBlock.speaker: str = ""`, `DialogParagraph.speaker: str = ""` ;
  `DialogRuntime.start(name: str)` (rien n'avance seul) ; `DialogRuntime.press()` (tout écrire, sinon passer au suivant) ;
  `DialogRuntime.waiting: bool` (tout est écrit). `show(lines, speaker="")`.

- [ ] **Step 1: Écrire les tests**

```python
def test_a_paragraph_may_have_a_speaker():      # <paragraph "Acolyte"> ; sans nom -> "" ; dans un choix aussi
def test_files_without_names_are_written_as_before():      # speech.write(read(texte)) inchangé, chaque .dlg du projet
def test_nothing_goes_on_alone():               # start, 60 s : même texte, waiting
def test_first_press_writes_all_then_goes_on(): # puis fin après le dernier texte ; renvoi suivi
def test_a_held_key_counts_once():
def test_autorun_is_unchanged():                # durées de start_autorun identiques à avant
def test_the_speaker_is_drawn():                # image différente avec un nom (gpu) ; un signe quand waiting
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Le nom s'écrit dans un petit cadre posé sur le bord supérieur gauche de la boîte ; `▼` en bas à
  droite quand `waiting`. Jusqu'à la Tâche 12, un fichier avec des noms s'ouvre en lecture seule dans l'éditeur : c'est le
  contrôle actuel de `speech.read`, rien n'est perdu. Un choix arrête encore le dialogue, avec l'avertissement actuel (étape 2).
- [ ] **Step 4: Vérifier**, puis `pytest tests -q -k "dialog or speech"`.
- [ ] **Step 5: Commit** — « Dialogues : nom de celui qui parle, avance au bouton ».

### Task 6: Jouer une scène dans une partie

**Files:**
- Create: `game_libs/cinematic/player.py`, `overlay.py`, `game_libs/managers/cinematic.py`
- Modify: `game_libs/level_session.py`
- Test: `tests/test_cinematic_play.py` (nouveau)

**Interfaces:**
- Consumes: Tâches 1 à 5.
- Produces: `CinematicManager.request(name: str, by: int | None = None)`, `.finished(name) -> int`, `.clear()` (même forme que
  `DialogManager`) ; `CinematicPlayer(session, name, by)` avec `tick(keys, dt)`, `active: bool`, `skip: float` (0 à 1), `black`,
  `bars`, `render(gfx)` ; `LevelSession.cinematic: CinematicPlayer | None` ; `LevelSession(level_name, scenes: bool = True)` ;
  `draw_overlay(gfx, size, black, bars, skip)`.

- [ ] **Step 1: Écrire les tests** (niveau en mémoire : héros, acolyte, barreaux ; 60 ticks par seconde)

```python
def test_the_scene_of_the_level_starts_with_it():      # premier tick, héros sans commandes
def test_the_cursor_waits_for_the_dialog():     # 10 s sans appuyer : curseur au dialogue, pistes arrêtées
def test_others_live_their_script():            # une entité sans piste patrouille pendant la scène et le dialogue
def test_the_hero_lands_first():                # demandée en l'air : attend le sol ; 2 s au plus au-dessus du vide
def test_hand_is_given_back():                  # commandes, caméra revenue en 0,5 s sans saut, noir et bandes partis
def test_the_last_press_does_not_jump():        # Saut encore tenu à la fin : pas de saut avant d'être relâché
@pytest.mark.parametrize("when", [0.1, 1.0, "dialog", 3.5])
def test_skipping_ends_in_the_same_state(when): # places, tuiles, musique, apparences == scène regardée ; aucun son joué
def test_a_short_press_does_not_skip():         # 1,4 s ; le cercle repart de zéro
def test_once_only_unless_replay():             # once : la 2e demande finit aussitôt
def test_scenes_wait_for_their_turn():
def test_dialogs_of_scripts_wait_for_the_end(): # celui affiché au début est compté terminé
def test_pause_keeps_the_scene():               # leave(), enter() : même curseur, même texte
def test_a_level_loaded_again_starts_fresh():   # barreaux fermés, scène rejouée, musique de la carte
@pytest.mark.parametrize("broken", ["file", "dialog", "actor", "level", "sprite"])
def test_a_broken_scene_gives_the_hand_back(broken):   # journal, plus rien de tenu, noir à 0, session vivante
def test_a_scene_ending_in_black_cuts():        # caméra placée d'un coup, puis le noir s'efface
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Dans `_step` : mémoriser le rendu, commandes (`{}` pendant une scène), `player.tick`, puis
  `engine.update`. Toute exception de `tick` passe par une seule fonction de fin, aussi utilisée par la fin normale et
  par « passer ». Dessin : niveau, noir, bandes, dialogue, cercle. Bandes : 12 % de la hauteur chacune.
- [ ] **Step 4: Vérifier**, puis suite complète.
- [ ] **Step 5: Commit** — « Cinématiques : jouées dans une partie, passer, pause et retour de la main ».

### Task 7: Lancer une scène depuis le script d'une entité

**Files:**
- Modify: `game_libs/ecs_core/ai/runtime.py`, `vocabulary.py`, `editor/scripts.py`, `block_edits.py`, `block_settings.py`,
  `entity_settings.py`, `panels.py`
- Test: `tests/test_cinematic_play.py`, `tests/test_ai_vocabulary.py`, `tests/test_editor_block_settings.py`

**Interfaces:**
- Produces: commande IA `cinematic <name>` (attend la fin, puis action suivante) ;
  `Phrase("cinematic", "Lancer la cinématique {name} et attendre la fin", "Paroles et sons", {"name": Param("Cinématique", "cinematic")})` ;
  type de réglage de script `cinematic` ; `Needs.cinematics: frozenset[str]` ; `EditorApp.cinematics: list[str]` ;
  `cinematic_picker(app, rect, id, current, then)` (liste, « Nouvelle cinématique… », ✎ qui l'ouvre), comme `dialog_picker`.

- [ ] **Step 1: Écrire les tests**

```python
def test_a_script_starts_a_scene_and_goes_on():        # action suivante après la fin, une seule scène jouée
def test_a_replayed_scene_does_not_loop():      # replay, lanceur tenu par la scène : il passe à la suite
def test_already_played_goes_on_at_once():
def test_the_sentence_reads_and_writes():       # aller-retour blocs <-> texte ; réglage de type cinematic
def test_the_block_offers_the_scenes():         # liste, création, ouverture
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter** comme la commande `dialog` : compteur de fins gardé dans `_cmd_state`.
- [ ] **Step 4: Vérifier**, puis suite complète.
- [ ] **Step 5: Commit** — « IA : lancer une cinématique ».

### Task 8: Documents cinématiques dans l'éditeur

**Files:**
- Create: `editor/scene_model.py`, `editor/scene_edits.py`
- Modify: `editor/model.py`, `entity_model.py`, `script_model.py`, `storage.py`, `recovery.py`
- Test: `tests/test_editor_scene_model.py`, `tests/test_editor_scene_edits.py` (nouveaux)

**Interfaces:**
- Produces, dans `SceneActions` (hérité par `EditorModel`) : `cinematic(name) -> dict`, `set_cinematic(name, data, label, base)`
  (`base` : comme `set_text`), `create_cinematic(name)`, `delete_cinematic(name)`, `cinematic_uses(name, saved=False) -> list[str]`,
  `scenes_here() -> list[str]`, `set_start_cinematic(name: str | None)`, `track_entity(index: int) -> str` (rend son `id`, en donne un
  s'il en manque), `rank_of(id: str) -> int | None`, `scenes_of_entity(index: int) -> list[str]`. `Change.kind` gagne `"cinematic"`.
- Produces, dans `scene_edits.py`, sur des copies : `new_scene(level) -> dict`, `add_track(data, kind, target="") -> int`,
  `remove_track(data, track)`, `put(data, track, t, values, ease=None)` (complète le point de cet instant ; premier point de
  position après 0 : ajoute aussi « là où il est » à 0), `move_keys(data, keys, dt)`, `remove_keys`, `copy_keys`,
  `paste_keys(data, keys, t)`, `set_length`. Un point se désigne par `(piste, instant)`.

- [ ] **Step 1: Écrire les tests**

```python
def test_create_change_undo_save_open():        # fichier dans assets/cinematics, une ligne par point clé, clés inconnues gardées
def test_putting_a_key_twice_changes_it():
def test_first_position_starts_from_the_place():
def test_keys_never_cross_zero_nor_merge_silently():   # déplacés sous 0 : arrêtés à 0 ; sur un autre : ses valeurs complétées
def test_a_tracked_entity_gets_one_id():        # une annulation avec la piste ; id jamais réutilisé dans le niveau
def test_copies_have_no_id():                   # copier, dupliquer, coller
def test_enlarging_the_map_moves_its_scenes():  # positions et cases, même annulation ; scènes d'autres niveaux intactes
def test_a_copy_of_the_level_has_no_start_scene():     # save_as et duplicate_level
def test_used_scenes_and_dialogs_cannot_be_deleted():  # niveau, script, réglage, type ; dialog_uses voit les scènes
def test_changed_outside():                     # ExternalChange, rien d'écrasé
def test_recovered_after_a_crash():             # check_documents valide aussi une cinématique abîmée
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Instants arrondis au millième. Validation par `cinematic.script.parse`.
- [ ] **Step 4: Vérifier**, puis `pytest tests -q -k editor`.
- [ ] **Step 5: Commit** — « Éditeur : documents cinématiques ».

### Task 9: Onglet et scène dessinée à un instant

**Files:**
- Create: `editor/scene_editor.py`, `editor/scene_panels.py`
- Modify: `editor/app.py`, `panels.py`
- Test: `tests/test_editor_scene.py` (nouveau)

**Interfaces:**
- Consumes: `Stage` (Tâche 4), Tâche 8.
- Produces: `SceneEditor(app)` : `open(name)`, `close()`, `name`, `data`, `cursor: float`, `track: int | None`,
  `chosen: set[tuple[int, float]]`, `level: Level | None` (copie du niveau, propre à la scène), `move_cursor(t)`,
  `edit(label, action: Callable[[dict], object]) -> bool`, `changed(change)`. `EditorApp.scene: SceneEditor`,
  `open_scene(name)`, `ask_new_scene(then=None)`, `ask_delete_scene()`.

- [ ] **Step 1: Écrire les tests** (fixture `app`)

```python
def test_create_a_scene_from_the_tab():         # deux lignes d'onglets ; nom ; ouverte ; liste
def test_the_cursor_shows_the_instant():        # image de la carte différente, niveau édité intact
def test_the_map_of_the_scene_is_the_one_of_the_game():    # mêmes positions que Stage en jeu, 10 instants
def test_scenes_of_other_levels_open_their_level():    # après avoir proposé d'enregistrer
def test_leaving_the_tab_shows_the_level_again():
def test_the_banner_says_what_is_edited():      # « vous modifiez la scène, pas le niveau » + personnages sans piste
def test_an_unreadable_scene_is_shown_as_a_problem():  # jamais réécrite
def test_undo_removing_the_scene_open_closes_it():
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** La copie du niveau a son propre `Engine`, sans navigation, et se refait quand le niveau
  change. `ToolBox` ne reçoit rien dans cet onglet. Une erreur (`_on_error`) ferme aussi la scène.
- [ ] **Step 4: Vérifier**, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : onglet des cinématiques ».

### Task 10: Ligne de temps

**Files:**
- Create: `editor/timeline.py`
- Modify: `editor/app.py` (place sous la carte), `scene_editor.py`
- Test: `tests/test_editor_timeline.py` (nouveau)

**Interfaces:**
- Produces: `timeline(app: EditorApp, rect: Rect) -> None` ; hauteur `TIMELINE = 200`, noms sur 140 px, 22 px par piste.

- [ ] **Step 1: Écrire les tests** (souris et clavier, par `app.drive`)

```python
def test_click_and_drag_the_ruler():            # curseur ; pas de 0,1 s ; Alt : libre ; jamais avant 0
def test_drag_a_key():                          # une annulation ; Échap abandonne ; un clic sans bouger ne change rien
def test_select_several_and_drag_them():        # Ctrl+clic, rectangle ; écarts gardés
def test_copy_paste_delete():                   # collé au curseur ; Suppr ; même piste
def test_wheel_zooms_and_middle_button_moves():        # l'instant sous la souris ne bouge pas
def test_many_tracks_scroll():
def test_the_end_can_be_dragged():              # durée ; jamais avant le dernier point clé
def test_undo_during_a_drag_moves_nothing_else():
def test_add_a_track():                         # menu : Caméra, Personnage, Décor, Dialogue, Sons, Image ; une caméra au plus
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Un dialogue se dessine en bloc portant son nom ; un trait relie les points dont une valeur
  glisse. Couleurs de `theme`.
- [ ] **Step 4: Vérifier**, puis captures 1280x720 et 1920x1080 à regarder.
- [ ] **Step 5: Commit** — « Éditeur : ligne de temps ».

### Task 11: Placer les points clés

**Files:**
- Modify: `editor/scene_editor.py`, `scene_panels.py`, `app.py`
- Test: `tests/test_editor_scene.py`

**Interfaces:**
- Produces: panneau de droite du point choisi, ou de la piste à l'instant du curseur ; gestes sur la carte.

- [ ] **Step 1: Écrire les tests**

```python
def test_dragging_a_character_puts_a_key():     # à 1 s ; piste et id créés ; point de départ à 0 ; une annulation
def test_dragging_again_changes_the_key():
def test_the_path_is_drawn():                   # trajet et points de la piste choisie ; un point se glisse sur la carte
def test_settings_of_a_character():             # regard, animation, visible, apparence, façon d'arriver
def test_the_camera():                          # cadre 1920x1080 à glisser ; « Suivre » un personnage
def test_change_tiles_at_this_instant():        # rectangle sur la carte, puis tuile ou « Rien » ; nom de la piste
def test_dialog_sound_and_screen():             # listes, écoute, noir, bandes
def test_rare_values_survive():                 # point réglé ailleurs : « là où il est », clés inconnues
def test_escape_and_tab_change_drop_the_gesture():
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Un personnage se pose sur la grille, Alt pour s'en libérer, comme dans l'onglet Entités.
- [ ] **Step 4: Vérifier**, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : points clés posés sur la carte ».

### Task 12: Voir et jouer la scène

**Files:**
- Modify: `editor/scene_editor.py`, `scene_panels.py`, `play.py`, `panels.py`, `speech.py`, `speech_editor.py`, `speech_panels.py`
- Test: `tests/test_editor_scene.py`, `test_editor_play.py`, `test_editor_speech.py`, `test_editor_speech_panels.py`

**Interfaces:**
- Produces: `SceneEditor.play()`, `stop()`, `update(dt)`, `through_camera: bool` ; `PlayMode.scenes: bool` (case « Jouer les
  cinématiques », cochée) ; `Speech.speakers: list[str]` (autant que `paragraphs`), `SpeechEditor.set_speaker(rank, name)`.

- [ ] **Step 1: Écrire les tests**

```python
def test_play_on_the_spot():                    # curseur avance, s'arrête au dialogue, clic ou Espace continue, sons joués
def test_seen_through_the_camera():             # image == celle du jeu au même instant, noir et bandes compris
def test_stop_goes_back_to_the_start():         # et coupe musique et dialogue ; Échap aussi
def test_f5_plays_the_scene_as_in_the_game():   # case décochée ou Maj+F5 : pas de scène de début
def test_start_scene_of_the_level():            # réglages du niveau : liste, « Aucune », ✎
def test_who_speaks():                          # champ par texte ; suit ajouts, déplacements, suppressions ; aperçu ; guillemet refusé
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** La lecture sur place n'exécute aucun script : le bandeau dit que F5 montre la vraie partie.
- [ ] **Step 4: Vérifier**, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : lecture d'une scène, noms dans les dialogues ».

### Task 13: Problèmes

**Files:**
- Modify: `editor/validation.py`, `editor/app.py` (`show_problem`)
- Test: `tests/test_editor_validation.py`

**Interfaces:**
- Produces: `Problem.scene: tuple[str, float] | None` (scène et instant ; un clic ouvre la scène à cet instant).

- [ ] **Step 1: Écrire les tests**

```python
def test_missing_things_block():                # personnage, dialogue, cinématique introuvables, fichier illisible, si utilisée
def test_an_unused_scene_only_warns():          # celle qui est ouverte est vérifiée aussi
def test_a_scene_of_another_level_warns():      # elle ne se jouera pas avant l'étape 3
def test_a_character_through_a_wall():          # tous les 0,05 s, avec les tuiles de cet instant : barreaux ouverts -> rien
def test_a_character_left_in_a_wall():
def test_scene_ending_in_black_and_missing_sound():
def test_dialog_with_a_choice_in_a_scene():     # il s'arrêtera là, en attendant l'étape 2
def test_removing_an_entity_of_a_scene_asks_first():   # supprimer, couper ; annuler la ramène avec sa piste
def test_checking_stays_quick():                # 20 scènes de 10 pistes : < 50 ms
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4: Vérifier**, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : problèmes des cinématiques ».

### Task 14: La prison, de bout en bout

**Files:**
- Modify: `README.md` (« Level Editor » : créer une cinématique, en étapes numérotées)
- Test: `tests/test_editor_scene_journey.py` (nouveau)

- [ ] **Step 1: Écrire le parcours**, à la souris et au clavier, depuis un niveau vide : sol, murs, barreaux, héros, acolyte qui
  va vers le joueur ; cinématique de début ; noir puis visible ; l'acolyte marche ; dialogue « evasion » avec deux noms, écrit sur
  place ; barreaux ouverts à 3 s avec un son ; enregistrer, rouvrir, F5. Vérifier que la main est rendue, que l'acolyte
  passe les barreaux et rejoint le héros, et que les fichiers relus sont ceux enregistrés.
- [ ] **Step 2: Ajouter** : même scène regardée dans `LevelSession` et dans l'éditeur, positions des éléments à piste
  égales à 20 instants ; budget de 16 ms par image avec 10 pistes de 50 points sur une carte 300x100.
- [ ] **Step 3: Corriger ce que le parcours révèle**, chaque défaut avec un test qui échoue d'abord.
- [ ] **Step 4: Vérifier** — suite complète ; captures 1280x720 et 1920x1080 de l'onglet et de la scène en jeu, regardées.
- [ ] **Step 5: Commit** — « Cinématiques : parcours de la prison, mode d'emploi ».
