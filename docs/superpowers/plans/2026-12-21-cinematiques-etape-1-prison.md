# Cinematiques, etape 1 (la scene de la prison) — plan d'implementation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** creer dans l'editeur, sur une ligne de temps a points cles, la scene de la prison, et la jouer dans le jeu.

**Architecture :**
1. `game_libs/cinematic/` : `script.py` lit le fichier et calcule l'etat de la scene a un instant (fonction pure) ;
   `stage.py` met un niveau dans cet etat ; `player.py` fait avancer le curseur en jeu ; `overlay.py` dessine le noir, les
   bandes et le cercle. L'editeur et le jeu utilisent les memes.
2. Le moteur sait qu'une entite est *tenue* (ni IA, ni commandes, ni physique, mais toujours un obstacle) ou *absente*
   (ni dessinee, ni obstacle).
3. Une cinematique est un document JSON de plus dans `EditorModel` : annulation, enregistrement, recuperation et
   « Jouer » la couvrent par les chemins existants. Un onglet montre la scene, avec la ligne de temps sous la carte.

**Tech stack :** Python 3.13, PyVkGame 0.4.1, PyAudioGame, pytest. Aucune nouvelle dependance.

**Spec :** `docs/superpowers/specs/2026-12-21-cinematiques-design.md` (etape 1). Branche `editeur-niveaux`.

## Constats qui fixent le plan (verifies le 2026-12-21)

- **Mettre en pause pendant un dialogue bloque le personnage qui l'a lance** (reproduit) : `LevelSession.enter()` vide
  `DialogManager` au retour de la pause, et la commande `dialog` attend alors sans fin. Une scene aurait le meme sort.
- `LevelSession.enter()` relance la musique de la carte : apres une pause, celle lancee par une scene serait perdue.
- `AssetsRegistry` garde les cartes en memoire et `Level.tilemap` est cet objet partage : des barreaux ouverts par une
  scene le resteraient au chargement suivant du niveau.
- Un `NavGraph` depend des tuiles et de la physique (`map_key`, `profile_key`) ; un `PathFollower` garde le sien dans
  `ai_comp._cmd_state["follower"]`. Changer les tuiles demande donc de changer de graphe et d'oublier ces suivis.
- Les systemes agissent sur `engine.get_entities_with(...)` ; `entity_collision_system` y cherche aussi les obstacles.
- `EditorModel.resize()` deplace tout ce qui est sur la carte quand elle grandit a gauche ou en haut : les scenes du
  niveau doivent suivre.
- `EntityRenderer`, `GameTestScene` : aucun moyen de masquer une entite ; l'etat `INVISIBLE` n'est pas lu.
- `assets/cinematics/` n'existe pas : `Storage.names` rend une liste vide, mais `AssetsRegistry.list_assets` leverait.

## Choix de ce plan (la spec ne tranchait pas)

- **Premier deplacement :** la spec dit qu'un element garde sa place jusqu'a son premier point cle ; il sauterait alors a
  ce point. L'editeur ajoute donc a 0 s un point « la ou il est », qui vaut la place reelle au debut de la scene.
- **Personnage qui a lance la scene par son script :** il reprend a l'action suivante, pas au debut. Sinon, une scene qui
  peut se rejouer se relancerait sans fin.
- **Dialogues demandes par d'autres scripts pendant la scene :** ils attendent la fin. Celui qui s'affichait au debut est
  arrete, et compte comme termine.
- **Points au meme instant qu'un dialogue :** appliques avant lui.
- **Touches au retour de la main :** Saut et Action ne comptent qu'une fois relachees, sinon le dernier « suivant » ferait sauter.
- **Navigation :** les graphes sont prepares pour chaque decor que montre une scene du niveau. Un decor obtenu en
  combinant plusieurs scenes est calcule quand il apparait, avec une ligne dans le journal.
- **« Enregistrer sous » et « Dupliquer » :** la copie du niveau n'a pas de cinematique de debut, car une scene appartient a
  un niveau. L'editeur le dit.
- **Apres la scene :** un personnage rendu invisible reste absent, une nouvelle apparence reste, comme les tuiles.
- **Reporte :** « a la fin, une autre cinematique » arrive avec les passages (etape 2), « un autre niveau » a l'etape 3. Le
  format garde la place ; l'editeur n'en parle pas.
- **Maj+F5** (jouer depuis un point) ne lance pas la cinematique de debut.
- **Onglets de l'editeur :** sur deux lignes, cinq noms ne tenant pas dans 300 pixels.

## Global Constraints

- Windows, Python 3.13, pas de nouvelle dependance, pas de pygame. `pyvkgame` n'est importe ni dans `cinematic`, `scenes`,
  `dialog`, `ecs_core`, `level`, ni dans `editor/` sauf `app.py`, `play.py` et `viewport.py`.
- `game_libs/cinematic/script.py`, `editor/scene_model.py`, `scene_edits.py` et `validation.py` n'importent ni fenetre, ni GPU,
  ni `game_libs.ui`.
- Formats : niveaux et dialogues actuels valides tels quels ; cles facultatives ajoutees : `id` (entite), `cinematic`
  (niveau), nom dans `<paragraph "…">`. Cles inconnues conservees. Un document non modifie n'est pas reecrit.
- Hors d'une cinematique, dialogues et entites se comportent comme avant.
- Aucune scene, meme abimee, n'empeche de reprendre la main.
- Valeurs de la spec : attente au sol 2 s au plus ; passer = maintenir 1,5 s ; retour de camera 0,5 s ; pas de la ligne de
  temps 0,1 s, Alt pour s'en liberer.
- Interface en francais, sans nom interne. Code, docstrings et commentaires en anglais, avec l'en-tete du projet. Commits
  en francais, termines par la ligne `Co-Authored-By` de la session.
- Un geste ou un reglage vaut une annulation.
- Les tests n'ecrivent jamais dans `assets/` ni `cache/` : `tmp_path` ou la fixture `app`.
- **Fichiers d'une autre session** (`game.py`, `display.py`, `entity_renderer.py`, `gfx.py`, `test_gameplay_scaling.py`) et de
  Franck (`example.ai`, `…-bilan.md`) : jamais committes. Seul `entity_renderer.py` doit changer ici (Tache 2) : s'il a
  encore des modifications qui ne sont pas de ce plan, committer seulement les lignes de la tache
  (`git apply --cached`), et verifier que les autres restent dans le dossier. Toujours committer par chemin.
- Suite complete : `.venv/Scripts/python.exe -m pytest -q -m gpu` et `-m "not gpu"`. Reference : 1115 tests verts.

## Review Focus

1. **Pause, fermeture ou erreur au milieu d'une scene** : elle reprend ou elle en etait ; sinon la main est rendue, sans
   noir, bandes ni personnage fige (Taches 1, 6 et 7).
2. **Niveau rejoue apres une scene** : barreaux refermes, personnages et musique d'origine (Taches 2 et 6).
3. **Scene modifiee apres coup dans le niveau** : entite deplacee, supprimee, copiee, carte agrandie, niveau duplique
   (Taches 8 et 13).
4. **Joueur qui appuie partout** : saut au retour de la main, dialogue passe d'un coup, passer pendant un dialogue ou un
   fondu (Taches 5, 6 et 7).
5. **Annuler, changer d'onglet ou de scene pendant un geste** sur la ligne de temps ou la carte : rien n'est pose
   ailleurs, le point choisi n'en devient pas un autre (Taches 10 et 11).

---

## Fichiers

| Fichier | Role |
|---|---|
| `game_libs/cinematic/script.py`, `stage.py`, `player.py`, `overlay.py` (nouveaux) | lire et calculer ; appliquer ; jouer ; dessiner |
| `game_libs/managers/cinematic.py` (nouveau) | file des scenes demandees, scenes deja jouees |
| `game_libs/level_session.py` | fait avancer la scene, survit a la pause |
| `game_libs/ecs_core/engine.py`, `systems.py` | entites tenues et absentes |
| `game_libs/level/level.py`, `entity.py`, `assets_registry.py` | `id`, carte propre au niveau, chargement |
| `game_libs/navigation/service.py` | graphes de plusieurs decors |
| `game_libs/dialog/parser.py`, `component.py`, `runtime.py` | nom de celui qui parle, dialogue mene par le joueur |
| `game_libs/ecs_core/ai/runtime.py`, `vocabulary.py` | commande `cinematic` et sa phrase |
| `game_libs/rendering/entity_renderer.py` | ne dessine pas les absents |
| `editor/scene_model.py` (nouveau) | documents cinematiques, `id`, usages ; herite par `EditorModel` |
| `editor/scene_edits.py` (nouveau) | changements purs des points cles |
| `editor/scene_editor.py` (nouveau) | scene ouverte, curseur, lecture, gestes sur la carte |
| `editor/timeline.py`, `scene_panels.py` (nouveaux) | ligne de temps ; liste et reglages |
| `editor/speech.py`, `speech_editor.py`, `speech_panels.py` | champ « Qui parle » |
| `editor/model.py`, `entity_model.py`, `script_model.py`, `storage.py`, `recovery.py`, `play.py`, `scripts.py`, `validation.py`, `app.py`, `panels.py`, `block_edits.py`, `block_settings.py`, `entity_settings.py` | raccords |

## Format (reference de toutes les taches)

```json
{
    "level": "Prison",
    "replay": false,
    "passages": [{"name": "Debut", "length": 4.0, "tracks": [
        {"kind": "camera", "keys": [{"t": 0, "pos": null}, {"t": 2, "pos": [960, 540], "ease": "smooth"}]},
        {"kind": "entity", "entity": "e1", "keys": [{"t": 0, "pos": null}, {"t": 1, "pos": [480, 600], "facing": 1}]},
        {"kind": "tiles", "name": "Barreaux", "keys": [{"t": 3, "cells": [[12, 9, -1], [12, 10, -1]]}]},
        {"kind": "dialog", "keys": [{"t": 2, "dialog": "evasion"}]},
        {"kind": "sound", "keys": [{"t": 3, "se": "grille"}, {"t": 3, "bgm": "fuite"}, {"t": 3, "bgs": ""}]},
        {"kind": "screen", "keys": [{"t": 0, "black": 1}, {"t": 1, "black": 0}, {"t": 0, "bars": 1}]}
    ]}]
}
```

- `pos` : centre, en pixels du monde ; `null` : la place au debut du passage. Camera : `pos` ou `follow` (`id` d'entite).
- Le heros a l'`id` reserve `"player"`. Les autres recoivent `"e1"`, `"e2"`…, unique dans le niveau, jamais montre.
- Cles d'un personnage, toutes facultatives : `pos`, `facing` (1 ou -1), `anim`, `visible`, `sprite`. `anim` : `idle`, `walk`,
  `fall`, `jump`, `crouch`, `hang`, `wall`, `climb`, `dash`, ou `null` pour revenir a celle du mouvement.
- `ease` decrit l'arrivee au point : `linear` (par defaut), `smooth`, `step`, et `jump` pour la position d'un personnage.
- `""` arrete la musique ou l'ambiance. `black` et `bars` vont de 0 a 1.

---

### Task 1: Pause, dialogues et musique

**Files:**
- Modify: `game_libs/level_session.py`
- Test: `tests/test_level_session.py`

**Interfaces:**
- Produces: `LevelSession.bgm: str`, `LevelSession.bgs: str` (ce qui joue, remis a celui de la carte par `load()`) ;
  `LevelSession.set_music(category: str, name: str)` ; `enter()` ne perd plus rien.

- [ ] **Step 1: Ecrire les tests**

```python
def test_a_dialog_goes_on_after_a_pause():      # leave() puis enter() au milieu : meme texte, meme lettre, puis fin
def test_the_speaker_goes_on_after_a_pause():   # l'entite passe a l'action suivante une fois le dialogue fini
def test_loading_forgets_the_dialogs():         # load() vide la file et le dialogue affiche
def test_music_changed_in_game_comes_back_after_a_pause():     # set_music("bgm", "b") ; leave() ; enter() -> "b"
def test_loading_gives_back_the_music_of_the_map():
```

- [ ] **Step 2: Verifier l'echec** — `pytest tests/test_level_session.py -q` : les nouveaux tests echouent.
- [ ] **Step 3: Implementer.** Le nettoyage (`_dialog`, `DialogManager.clear()`) passe de `enter()` a `load()`.
  `GameTestScene.init` charge une seule fois : verifier que revenir du menu principal ne garde pas un dialogue fini.
- [ ] **Step 4: Verifier** — meme commande, puis `tests/test_dialog_play.py tests/test_scenes_smoke.py tests/test_editor_play.py`.
- [ ] **Step 5: Commit** — « Jeu : dialogues et musique conserves apres une pause ».

### Task 2: Entites tenues ou absentes, identite, carte du niveau

**Files:**
- Modify: `game_libs/ecs_core/engine.py`, `systems.py`, `game_libs/level/entity.py`, `level.py`, `game_libs/assets_registry.py`,
  `game_libs/rendering/entity_renderer.py`
- Test: `tests/test_held_entities.py` (nouveau), `tests/test_level_view.py`

**Interfaces:**
- Produces: `Engine.held: set[int]`, `Engine.absent: set[int]` (vides par `reset()`) ;
  `Engine.active_with(*ctypes) -> Iterator[int]` (ni tenues, ni absentes) ; `EntityData.id: str = ""` ;
  `Level.find(id: str) -> EntityData | None` (`"player"` : le joueur) ; `Level.camera_held: bool = False` ;
  `Level.cinematic: str = ""`. `Level.tilemap` a sa propre grille.

- [ ] **Step 1: Ecrire les tests**

```python
def test_a_held_entity_does_not_move():         # en l'air, IA et touches pressees : 60 ticks, position identique
def test_a_held_entity_is_still_an_obstacle():  # une autre s'y arrete
def test_an_absent_entity_is_crossed_and_not_drawn():      # image comparee avec et sans l'entite (gpu)
def test_a_held_camera_does_not_follow():
def test_entities_are_found_by_id():            # id du JSON ; "player" ; inconnu -> None ; sans id -> ""
def test_the_map_of_a_level_is_its_own():       # grid[y][x] change, load_level de nouveau : tuile d'origine
def test_levels_without_ids_load_as_before():   # chaque niveau d'assets/levels
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Les systemes qui agissent utilisent `active_with` ; la recherche d'obstacles garde
  `get_entities_with(C.HITBOX)` et saute les absentes ; `camera_system` rend la main si `level.camera_held`.
  Les tests appellent des systemes avec un `SimpleNamespace` sans `camera_held` : lire avec `getattr`, comme `nav`.
- [ ] **Step 4: Verifier** — `pytest tests/test_held_entities.py tests/test_physics.py tests/test_navigation.py tests/test_level_view.py -q`,
  puis suite complete.
- [ ] **Step 5: Commit** (`entity_renderer.py` : voir Global Constraints) — « Moteur : entites tenues par une scene, identite, carte propre au niveau ».

### Task 3: Lire une cinematique et calculer un instant

**Files:**
- Create: `game_libs/cinematic/__init__.py`, `game_libs/cinematic/script.py`
- Modify: `game_libs/assets_registry.py` (`ASSET_FILES["cinematic"] = (config.CINEMATICS_FOLDER, ".json")`,
  `load_cinematic(name) -> Cinematic`, `list_assets` : liste vide sans dossier), `game_libs/config.py`
- Test: `tests/test_cinematic_script.py` (nouveau)

**Interfaces:**
- Produces:

```python
class CinematicError(ValueError): ...           # message francais, montrable tel quel
@dataclass(frozen=True) class Key: t: float; values: dict[str, object]; ease: str = "linear"
@dataclass(frozen=True) class Track: kind: str; target: str; keys: tuple[Key, ...]     # target : id d'entite, nom de tuiles, ou ""
@dataclass(frozen=True) class Passage: name: str; length: float; tracks: tuple[Track, ...]
@dataclass(frozen=True) class Cinematic: name: str; level: str; replay: bool; passages: tuple[Passage, ...]
@dataclass(frozen=True) class Actor: pos: Point | None; facing: int | None; anim: str; visible: bool | None; sprite: str | None
@dataclass(frozen=True) class Frame: actors: dict[str, Actor]; camera: Point | str | None; tiles: dict[Cell, int]; black: float; bars: float
Bases = dict[str, Point]                        # id d'entite ou "camera" -> place au debut du passage
def parse(name: str, data: dict) -> Cinematic
def frame_at(passage: Passage, t: float, bases: Bases) -> Frame
def stops(passage: Passage) -> list[tuple[float, str]]             # (instant, dialogue), dans l'ordre
def sounds_between(passage: Passage, t0: float, t1: float) -> list[tuple[str, str]]    # t0 exclu, t1 inclus
def last_music(passage: Passage) -> dict[str, str]                 # "bgm"/"bgs" -> dernier nom demande
```

- [ ] **Step 1: Ecrire les tests**

```python
def test_a_position_goes_from_key_to_key():     # (0,0) a 0 s, (100,0) a 2 s : 50 a 1 s ; smooth : 50 a 1 s, < 50 a 0,5 s
def test_step_and_after_the_last_key():         # step : ancienne valeur jusqu'a l'instant ; apres le dernier : elle reste
def test_before_the_first_key_nothing_is_asked():      # pos None, donc place du niveau
def test_a_key_here_is_the_place_at_the_start():       # pos null -> bases["e1"]
def test_jump_makes_an_arc():                   # a mi-chemin, y plus haut que les deux points ; arrivee exacte
def test_animation_follows_the_movement():      # walk en avancant, idle a l'arret, jump puis fall dans l'arc, anim imposee, null
def test_facing_follows_the_movement_unless_told():
def test_tiles_add_up():                        # deux points sur la meme case : le dernier l'emporte
def test_camera_moves_then_follows():
def test_black_and_bars():
def test_dialogs_stop_in_order():               # deux au meme instant : ordre du fichier
def test_sounds_are_heard_once():               # bornes t0 exclu, t1 inclus ; un son a 0 s est entendu (t0 = -1)
def test_unsorted_keys_are_sorted():
@pytest.mark.parametrize("damage", [...])       # pas de passage, t negatif ou texte, kind inconnu, cells sans 3 nombres,
def test_damaged_file(damage):                  # ease inconnu, length nulle -> CinematicError en francais
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** `smooth` : `3u²-2u³`. Arc du saut : hauteur `max(48, |dx| / 4)` au-dessus du plus haut des deux
  points, en parabole passant par les deux. Mouvement lu par difference avec `t - 1/60`.
- [ ] **Step 4: Verifier**, puis `pytest tests/test_assets_memory.py -q`.
- [ ] **Step 5: Commit** — « Cinematiques : lecture et calcul d'un instant ».

### Task 4: Mettre le niveau dans l'etat d'un instant

**Files:**
- Create: `game_libs/cinematic/stage.py`
- Modify: `game_libs/navigation/service.py`, `game_libs/assets_registry.py` (`_build_nav`)
- Test: `tests/test_cinematic_stage.py` (nouveau), `tests/test_navigation.py`

**Interfaces:**
- Consumes: Taches 2 et 3.
- Produces: `Stage(level: Level, cinematic: Cinematic)` ; `start(passage: Passage)` (prend les places de depart, tient les
  personnages qui ont une position) ; `show(t: float) -> Frame` (dans les deux sens) ; `release(keep: int | None = None)`
  (rend entites et camera ; `keep` : eid dont le script n'est pas remis au debut) ; `free_place(level, eid) -> Vector2`.
  `NavService.prepare(template: Body, tilemap: TilemapData)`, `NavService.map_changed()`.
  `scenes_of(level) -> list[str]` : cinematique de debut, puis celles des scripts de ses entites.

- [ ] **Step 1: Ecrire les tests**

```python
def test_show_places_actors_and_camera():       # Hitbox, NextPosition, XDirection, drapeaux d'animation, vitesse nulle
def test_going_back_gives_back_the_tiles():     # show(4) ouvre, show(1) referme ; grille identique a l'origine
def test_only_actors_with_a_position_are_held():       # piste avec seulement visible : pas tenue
def test_release_gives_back_the_physics():      # tombe du bout d'une piste en l'air ; IA au debut, sauf keep
def test_an_actor_left_in_a_wall_is_moved_to_the_nearest_free_place():
def test_the_companion_goes_through_opened_bars():     # move_to player : bloque avant, arrive apres ouverture
def test_a_change_of_tiles_forgets_the_paths():
def test_graphs_of_the_scenes_are_ready():      # apres load_level, ouvrir les barreaux ne construit aucun graphe
def test_unknown_actor_raises():                # CinematicError nommant la scene
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** `show` compare avec l'etat affiche et n'applique que la difference ; les tuiles passent par
  `level.tilemap.grid` et `TilemapRenderer.update_tiles`. `NavService` range ses graphes par `(map_key, profile_key)`, le
  premier calcule une fois par changement. `free_place` cherche par anneaux de 8 px, 10 tuiles au plus, puis le depart.
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « Cinematiques : personnages, camera et tuiles d'un instant, navigation comprise ».

### Task 5: Dialogue mene par le joueur, avec un nom

**Files:**
- Modify: `game_libs/dialog/parser.py`, `component.py`, `runtime.py`
- Test: `tests/test_dialog_play.py`, `tests/test_editor_speech.py`

**Interfaces:**
- Produces: `ParagraphBlock.speaker: str = ""`, `DialogParagraph.speaker: str = ""` ;
  `DialogRuntime.start(name: str)` (rien n'avance seul) ; `DialogRuntime.press()` (tout ecrire, sinon passer au suivant) ;
  `DialogRuntime.waiting: bool` (tout est ecrit). `show(lines, speaker="")`.

- [ ] **Step 1: Ecrire les tests**

```python
def test_a_paragraph_may_have_a_speaker():      # <paragraph "Acolyte"> ; sans nom -> "" ; dans un choix aussi
def test_files_without_names_are_written_as_before():      # speech.write(read(texte)) inchange, chaque .dlg du projet
def test_nothing_goes_on_alone():               # start, 60 s : meme texte, waiting
def test_first_press_writes_all_then_goes_on(): # puis fin apres le dernier texte ; renvoi suivi
def test_a_held_key_counts_once():
def test_autorun_is_unchanged():                # durees de start_autorun identiques a avant
def test_the_speaker_is_drawn():                # image differente avec un nom (gpu) ; un signe quand waiting
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Le nom s'ecrit dans un petit cadre pose sur le bord superieur gauche de la boite ; `▼` en bas a
  droite quand `waiting`. Jusqu'a la Tache 12, un fichier avec des noms s'ouvre en lecture seule dans l'editeur : c'est le
  controle actuel de `speech.read`, rien n'est perdu. Un choix arrete encore le dialogue, avec l'avertissement actuel (etape 2).
- [ ] **Step 4: Verifier**, puis `pytest tests -q -k "dialog or speech"`.
- [ ] **Step 5: Commit** — « Dialogues : nom de celui qui parle, avance au bouton ».

### Task 6: Jouer une scene dans une partie

**Files:**
- Create: `game_libs/cinematic/player.py`, `overlay.py`, `game_libs/managers/cinematic.py`
- Modify: `game_libs/level_session.py`
- Test: `tests/test_cinematic_play.py` (nouveau)

**Interfaces:**
- Consumes: Taches 1 a 5.
- Produces: `CinematicManager.request(name: str, by: int | None = None)`, `.finished(name) -> int`, `.clear()` (meme forme que
  `DialogManager`) ; `CinematicPlayer(session, name, by)` avec `tick(keys, dt)`, `active: bool`, `skip: float` (0 a 1), `black`,
  `bars`, `render(gfx)` ; `LevelSession.cinematic: CinematicPlayer | None` ; `LevelSession(level_name, scenes: bool = True)` ;
  `draw_overlay(gfx, size, black, bars, skip)`.

- [ ] **Step 1: Ecrire les tests** (niveau en memoire : heros, acolyte, barreaux ; 60 ticks par seconde)

```python
def test_the_scene_of_the_level_starts_with_it():      # premier tick, heros sans commandes
def test_the_cursor_waits_for_the_dialog():     # 10 s sans appuyer : curseur au dialogue, pistes arretees
def test_others_live_their_script():            # une entite sans piste patrouille pendant la scene et le dialogue
def test_the_hero_lands_first():                # demandee en l'air : attend le sol ; 2 s au plus au-dessus du vide
def test_hand_is_given_back():                  # commandes, camera revenue en 0,5 s sans saut, noir et bandes partis
def test_the_last_press_does_not_jump():        # Saut encore tenu a la fin : pas de saut avant d'etre relache
@pytest.mark.parametrize("when", [0.1, 1.0, "dialog", 3.5])
def test_skipping_ends_in_the_same_state(when): # places, tuiles, musique, apparences == scene regardee ; aucun son joue
def test_a_short_press_does_not_skip():         # 1,4 s ; le cercle repart de zero
def test_once_only_unless_replay():             # once : la 2e demande finit aussitot
def test_scenes_wait_for_their_turn():
def test_dialogs_of_scripts_wait_for_the_end(): # celui affiche au debut est compte termine
def test_pause_keeps_the_scene():               # leave(), enter() : meme curseur, meme texte
def test_a_level_loaded_again_starts_fresh():   # barreaux fermes, scene rejouee, musique de la carte
@pytest.mark.parametrize("broken", ["file", "dialog", "actor", "level", "sprite"])
def test_a_broken_scene_gives_the_hand_back(broken):   # journal, plus rien de tenu, noir a 0, session vivante
def test_a_scene_ending_in_black_cuts():        # camera placee d'un coup, puis le noir s'efface
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Dans `_step` : memoriser le rendu, commandes (`{}` pendant une scene), `player.tick`, puis
  `engine.update`. Toute exception de `tick` passe par une seule fonction de fin, aussi utilisee par la fin normale et
  par « passer ». Dessin : niveau, noir, bandes, dialogue, cercle. Bandes : 12 % de la hauteur chacune.
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « Cinematiques : jouees dans une partie, passer, pause et retour de la main ».

### Task 7: Lancer une scene depuis le script d'une entite

**Files:**
- Modify: `game_libs/ecs_core/ai/runtime.py`, `vocabulary.py`, `editor/scripts.py`, `block_edits.py`, `block_settings.py`,
  `entity_settings.py`, `panels.py`
- Test: `tests/test_cinematic_play.py`, `tests/test_ai_vocabulary.py`, `tests/test_editor_block_settings.py`

**Interfaces:**
- Produces: commande IA `cinematic <name>` (attend la fin, puis action suivante) ;
  `Phrase("cinematic", "Lancer la cinematique {name} et attendre la fin", "Paroles et sons", {"name": Param("Cinematique", "cinematic")})` ;
  type de reglage de script `cinematic` ; `Needs.cinematics: frozenset[str]` ; `EditorApp.cinematics: list[str]` ;
  `cinematic_picker(app, rect, id, current, then)` (liste, « Nouvelle cinematique… », ✎ qui l'ouvre), comme `dialog_picker`.

- [ ] **Step 1: Ecrire les tests**

```python
def test_a_script_starts_a_scene_and_goes_on():        # action suivante apres la fin, une seule scene jouee
def test_a_replayed_scene_does_not_loop():      # replay, lanceur tenu par la scene : il passe a la suite
def test_already_played_goes_on_at_once():
def test_the_sentence_reads_and_writes():       # aller-retour blocs <-> texte ; reglage de type cinematic
def test_the_block_offers_the_scenes():         # liste, creation, ouverture
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer** comme la commande `dialog` : compteur de fins garde dans `_cmd_state`.
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « IA : lancer une cinematique ».

### Task 8: Documents cinematiques dans l'editeur

**Files:**
- Create: `editor/scene_model.py`, `editor/scene_edits.py`
- Modify: `editor/model.py`, `entity_model.py`, `script_model.py`, `storage.py`, `recovery.py`
- Test: `tests/test_editor_scene_model.py`, `tests/test_editor_scene_edits.py` (nouveaux)

**Interfaces:**
- Produces, dans `SceneActions` (herite par `EditorModel`) : `cinematic(name) -> dict`, `set_cinematic(name, data, label, base)`
  (`base` : comme `set_text`), `create_cinematic(name)`, `delete_cinematic(name)`, `cinematic_uses(name, saved=False) -> list[str]`,
  `scenes_here() -> list[str]`, `set_start_cinematic(name: str | None)`, `track_entity(index: int) -> str` (rend son `id`, en donne un
  s'il en manque), `rank_of(id: str) -> int | None`, `scenes_of_entity(index: int) -> list[str]`. `Change.kind` gagne `"cinematic"`.
- Produces, dans `scene_edits.py`, sur des copies : `new_scene(level) -> dict`, `add_track(data, kind, target="") -> int`,
  `remove_track(data, track)`, `put(data, track, t, values, ease=None)` (complete le point de cet instant ; premier point de
  position apres 0 : ajoute aussi « la ou il est » a 0), `move_keys(data, keys, dt)`, `remove_keys`, `copy_keys`,
  `paste_keys(data, keys, t)`, `set_length`. Un point se designe par `(piste, instant)`.

- [ ] **Step 1: Ecrire les tests**

```python
def test_create_change_undo_save_open():        # fichier dans assets/cinematics, une ligne par point cle, cles inconnues gardees
def test_putting_a_key_twice_changes_it():
def test_first_position_starts_from_the_place():
def test_keys_never_cross_zero_nor_merge_silently():   # deplaces sous 0 : arretes a 0 ; sur un autre : ses valeurs completees
def test_a_tracked_entity_gets_one_id():        # une annulation avec la piste ; id jamais reutilise dans le niveau
def test_copies_have_no_id():                   # copier, dupliquer, coller
def test_enlarging_the_map_moves_its_scenes():  # positions et cases, meme annulation ; scenes d'autres niveaux intactes
def test_a_copy_of_the_level_has_no_start_scene():     # save_as et duplicate_level
def test_used_scenes_and_dialogs_cannot_be_deleted():  # niveau, script, reglage, type ; dialog_uses voit les scenes
def test_changed_outside():                     # ExternalChange, rien d'ecrase
def test_recovered_after_a_crash():             # check_documents valide aussi une cinematique abimee
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Instants arrondis au millieme. Validation par `cinematic.script.parse`.
- [ ] **Step 4: Verifier**, puis `pytest tests -q -k editor`.
- [ ] **Step 5: Commit** — « Editeur : documents cinematiques ».

### Task 9: Onglet et scene dessinee a un instant

**Files:**
- Create: `editor/scene_editor.py`, `editor/scene_panels.py`
- Modify: `editor/app.py`, `panels.py`
- Test: `tests/test_editor_scene.py` (nouveau)

**Interfaces:**
- Consumes: `Stage` (Tache 4), Tache 8.
- Produces: `SceneEditor(app)` : `open(name)`, `close()`, `name`, `data`, `cursor: float`, `track: int | None`,
  `chosen: set[tuple[int, float]]`, `level: Level | None` (copie du niveau, propre a la scene), `move_cursor(t)`,
  `edit(label, action: Callable[[dict], object]) -> bool`, `changed(change)`. `EditorApp.scene: SceneEditor`,
  `open_scene(name)`, `ask_new_scene(then=None)`, `ask_delete_scene()`.

- [ ] **Step 1: Ecrire les tests** (fixture `app`)

```python
def test_create_a_scene_from_the_tab():         # deux lignes d'onglets ; nom ; ouverte ; liste
def test_the_cursor_shows_the_instant():        # image de la carte differente, niveau edite intact
def test_the_map_of_the_scene_is_the_one_of_the_game():    # memes positions que Stage en jeu, 10 instants
def test_scenes_of_other_levels_open_their_level():    # apres avoir propose d'enregistrer
def test_leaving_the_tab_shows_the_level_again():
def test_the_banner_says_what_is_edited():      # « vous modifiez la scene, pas le niveau » + personnages sans piste
def test_an_unreadable_scene_is_shown_as_a_problem():  # jamais reecrite
def test_undo_removing_the_scene_open_closes_it():
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** La copie du niveau a son propre `Engine`, sans navigation, et se refait quand le niveau
  change. `ToolBox` ne recoit rien dans cet onglet. Une erreur (`_on_error`) ferme aussi la scene.
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : onglet des cinematiques ».

### Task 10: Ligne de temps

**Files:**
- Create: `editor/timeline.py`
- Modify: `editor/app.py` (place sous la carte), `scene_editor.py`
- Test: `tests/test_editor_timeline.py` (nouveau)

**Interfaces:**
- Produces: `timeline(app: EditorApp, rect: Rect) -> None` ; hauteur `TIMELINE = 200`, noms sur 140 px, 22 px par piste.

- [ ] **Step 1: Ecrire les tests** (souris et clavier, par `app.drive`)

```python
def test_click_and_drag_the_ruler():            # curseur ; pas de 0,1 s ; Alt : libre ; jamais avant 0
def test_drag_a_key():                          # une annulation ; Echap abandonne ; un clic sans bouger ne change rien
def test_select_several_and_drag_them():        # Ctrl+clic, rectangle ; ecarts gardes
def test_copy_paste_delete():                   # colle au curseur ; Suppr ; meme piste
def test_wheel_zooms_and_middle_button_moves():        # l'instant sous la souris ne bouge pas
def test_many_tracks_scroll():
def test_the_end_can_be_dragged():              # duree ; jamais avant le dernier point cle
def test_undo_during_a_drag_moves_nothing_else():
def test_add_a_track():                         # menu : Camera, Personnage, Decor, Dialogue, Sons, Image ; une camera au plus
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Un dialogue se dessine en bloc portant son nom ; un trait relie les points dont une valeur
  glisse. Couleurs de `theme`.
- [ ] **Step 4: Verifier**, puis captures 1280x720 et 1920x1080 a regarder.
- [ ] **Step 5: Commit** — « Editeur : ligne de temps ».

### Task 11: Placer les points cles

**Files:**
- Modify: `editor/scene_editor.py`, `scene_panels.py`, `app.py`
- Test: `tests/test_editor_scene.py`

**Interfaces:**
- Produces: panneau de droite du point choisi, ou de la piste a l'instant du curseur ; gestes sur la carte.

- [ ] **Step 1: Ecrire les tests**

```python
def test_dragging_a_character_puts_a_key():     # a 1 s ; piste et id crees ; point de depart a 0 ; une annulation
def test_dragging_again_changes_the_key():
def test_the_path_is_drawn():                   # trajet et points de la piste choisie ; un point se glisse sur la carte
def test_settings_of_a_character():             # regard, animation, visible, apparence, facon d'arriver
def test_the_camera():                          # cadre 1920x1080 a glisser ; « Suivre » un personnage
def test_change_tiles_at_this_instant():        # rectangle sur la carte, puis tuile ou « Rien » ; nom de la piste
def test_dialog_sound_and_screen():             # listes, ecoute, noir, bandes
def test_rare_values_survive():                 # point regle ailleurs : « la ou il est », cles inconnues
def test_escape_and_tab_change_drop_the_gesture():
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Un personnage se pose sur la grille, Alt pour s'en liberer, comme dans l'onglet Entites.
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : points cles poses sur la carte ».

### Task 12: Voir et jouer la scene

**Files:**
- Modify: `editor/scene_editor.py`, `scene_panels.py`, `play.py`, `panels.py`, `speech.py`, `speech_editor.py`, `speech_panels.py`
- Test: `tests/test_editor_scene.py`, `test_editor_play.py`, `test_editor_speech.py`, `test_editor_speech_panels.py`

**Interfaces:**
- Produces: `SceneEditor.play()`, `stop()`, `update(dt)`, `through_camera: bool` ; `PlayMode.scenes: bool` (case « Jouer les
  cinematiques », cochee) ; `Speech.speakers: list[str]` (autant que `paragraphs`), `SpeechEditor.set_speaker(rank, name)`.

- [ ] **Step 1: Ecrire les tests**

```python
def test_play_on_the_spot():                    # curseur avance, s'arrete au dialogue, clic ou Espace continue, sons joues
def test_seen_through_the_camera():             # image == celle du jeu au meme instant, noir et bandes compris
def test_stop_goes_back_to_the_start():         # et coupe musique et dialogue ; Echap aussi
def test_f5_plays_the_scene_as_in_the_game():   # case decochee ou Maj+F5 : pas de scene de debut
def test_start_scene_of_the_level():            # reglages du niveau : liste, « Aucune », ✎
def test_who_speaks():                          # champ par texte ; suit ajouts, deplacements, suppressions ; apercu ; guillemet refuse
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** La lecture sur place n'execute aucun script : le bandeau dit que F5 montre la vraie partie.
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : lecture d'une scene, noms dans les dialogues ».

### Task 13: Problemes

**Files:**
- Modify: `editor/validation.py`, `editor/app.py` (`show_problem`)
- Test: `tests/test_editor_validation.py`

**Interfaces:**
- Produces: `Problem.scene: tuple[str, float] | None` (scene et instant ; un clic ouvre la scene a cet instant).

- [ ] **Step 1: Ecrire les tests**

```python
def test_missing_things_block():                # personnage, dialogue, cinematique introuvables, fichier illisible, si utilisee
def test_an_unused_scene_only_warns():          # celle qui est ouverte est verifiee aussi
def test_a_scene_of_another_level_warns():      # elle ne se jouera pas avant l'etape 3
def test_a_character_through_a_wall():          # tous les 0,05 s, avec les tuiles de cet instant : barreaux ouverts -> rien
def test_a_character_left_in_a_wall():
def test_scene_ending_in_black_and_missing_sound():
def test_dialog_with_a_choice_in_a_scene():     # il s'arretera la, en attendant l'etape 2
def test_removing_an_entity_of_a_scene_asks_first():   # supprimer, couper ; annuler la ramene avec sa piste
def test_checking_stays_quick():                # 20 scenes de 10 pistes : < 50 ms
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.**
- [ ] **Step 4: Verifier**, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : problemes des cinematiques ».

### Task 14: La prison, de bout en bout

**Files:**
- Modify: `README.md` (« Level Editor » : creer une cinematique, en etapes numerotees)
- Test: `tests/test_editor_scene_journey.py` (nouveau)

- [ ] **Step 1: Ecrire le parcours**, a la souris et au clavier, depuis un niveau vide : sol, murs, barreaux, heros, acolyte qui
  va vers le joueur ; cinematique de debut ; noir puis visible ; l'acolyte marche ; dialogue « evasion » avec deux noms, ecrit sur
  place ; barreaux ouverts a 3 s avec un son ; enregistrer, rouvrir, F5. Verifier que la main est rendue, que l'acolyte
  passe les barreaux et rejoint le heros, et que les fichiers relus sont ceux enregistres.
- [ ] **Step 2: Ajouter** : meme scene regardee dans `LevelSession` et dans l'editeur, positions des elements a piste
  egales a 20 instants ; budget de 16 ms par image avec 10 pistes de 50 points sur une carte 300x100.
- [ ] **Step 3: Corriger ce que le parcours revele**, chaque defaut avec un test qui echoue d'abord.
- [ ] **Step 4: Verifier** — suite complete ; captures 1280x720 et 1920x1080 de l'onglet et de la scene en jeu, regardees.
- [ ] **Step 5: Commit** — « Cinematiques : parcours de la prison, mode d'emploi ».
