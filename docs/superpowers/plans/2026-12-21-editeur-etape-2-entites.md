# Éditeur, étape 2 (Entités) — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** placer des entités sur la carte, les régler en langage clair, créer des types avec leur image et leurs
capacités, et choisir le comportement de chacune parmi les scripts existants, points à pointer sur la carte compris.

**Architecture :**
1. Côté jeu : une erreur d'IA n'arrête que son entité, les images fixes et partagées s'animent bien, un type porte
   un nom affiché et une image.
2. Les règles (vitesse, grille, capacités, lecture des scripts) sont des fonctions pures dans `editor/`, sans GPU.
   `EditorModel` les applique aux dictionnaires JSON, toujours à travers l'historique. Un type modifié est un
   document ouvert comme un autre : annulation, enregistrement et récupération le couvrent.
3. Un onglet « Entités » active l'outil des entités. Le panneau de droite montre la sélection : une entité,
   le joueur, un type, ou sinon le niveau.

**Tech stack :** Python 3.13, PyVkGame 0.4.1, PyAudioGame, pytest. Aucune nouvelle dépendance.

**Spec :** `docs/superpowers/specs/2026-12-21-editeur-niveaux-design.md` (étape 2 ; sections Entités, Problèmes,
changements côté jeu 4, 8 et 9). L'étape 1 est sur la branche `editeur-niveaux`.

## Constats qui fixent le plan (mesurés le 2026-12-21)

- Vitesse au sol, pas de 0,05 s : `run_speed * dt / min(1, 10 * DRAG_BASE * dt * masse)`. 240 et 60 kg donnent
  80 px/s ; au-delà de 400 kg, la masse ne change plus la vitesse (240 donne 12 px/s).
- Se déplacer sans `Walk` lève `StopIteration`, un dialogue absent lève `FileNotFoundError` : les deux ferment la
  partie. Sauter sans `Jump` arrête l'IA de toutes les entités suivantes.
- Se déplacer sans `Jump` fonctionne, mais le graphe de chemins est alors calculé en pleine partie (gel de 0,5 s
  sur « Tests »), car `_build_nav` ne prépare que les entités qui ont `Jump`.
- Trois entités partageant une image : seule la dernière s'anime, trois fois trop vite (`frame_timer` est commun).
- Recharger le niveau dans l'éditeur prend 2 ms pour 4 entités, 32 ms pour 50, 178 ms pour 200.

## Global Constraints

- Windows, Python 3.13, pas de nouvelle dépendance, pas de pygame. `pyvkgame` n'est importé ni dans `scenes`,
  `transitions`, `dialog`, `ecs_core`, `level`, ni dans `editor/` sauf `app.py` et `viewport.py`.
- `editor/model.py`, `scripts.py`, `entity_rules.py`, `storage.py`, `validation.py`, `recovery.py` n'importent ni
  fenêtre, ni GPU, ni `game_libs.ui`.
- `Hitbox.x/y` est le **centre** de l'entité, en pixels du monde. L'image est dessinée depuis le coin haut gauche.
- Interface en français, sans nom interne (`Hitbox`, `AIPageLogic`…), sauf dans la section « Avancé ». Code,
  docstrings et commentaires en anglais, avec l'en-tête de fichier du projet. Commits en français.
- Une entité ne stocke que ce qui diffère de son type ; dès qu'un réglage de comportement diffère, elle stocke
  tous les `args`. Clés et composants inconnus conservés.
- Le joueur n'est ni duplicable ni supprimable.
- Un geste ou un réglage vaut une annulation.
- Les tests n'écrivent jamais dans `assets/` ni `cache/` : `tmp_path` ou la fixture `app`.
- Ne jamais toucher ni committer : `assets/ai_scripts/example.ai`, le plan `…-bilan.md`, et les cinq fichiers
  modifiés par l'autre session tant qu'elle ne les a pas enregistrés (`game.py`, `game_libs/managers/display.py`,
  `game_libs/rendering/gfx.py`, `game_libs/rendering/entity_renderer.py`, `tests/test_gameplay_scaling.py`).
  Toujours committer par chemin.
- Suite complète en deux moitiés parallèles : `.venv/Scripts/python.exe -m pytest -q -m gpu` et
  `-m "not gpu"`. Référence avant travaux : 546 tests verts.

## Review Focus

1. **Annuler, rétablir ou supprimer pendant qu'une entité est sélectionnée** : la sélection ne désigne jamais une
   autre entité que celle choisie (Tâche 7).
2. **Type utilisé dans d'autres niveaux, ou modifié ailleurs** (git, éditeur de texte) : le nombre d'entités
   touchées est affiché, et le fichier n'est pas écrasé sans question (Tâches 5 et 10).
3. **Entité au type introuvable, ou avec des composants inconnus** : le niveau s'ouvre, elle est sélectionnable et
   supprimable, rien n'est perdu à l'enregistrement (Tâches 4 et 8).
4. **Image illisible, ou planche aux dimensions fausses** (case plus grande que l'image, zéro image) : message, rien
   n'est copié (Tâche 11).
5. **Zoom arrière** : à 12,5 %, une entité de 48 px fait 6 px à l'écran et reste cliquable (Tâche 7).

---

## Fichiers

| Fichier | Rôle |
|---|---|
| `game_libs/ecs_core/systems.py`, `level/level.py` | erreurs d'IA isolées |
| `game_libs/level/sprite.py` | animation par entité, ligne absente |
| `game_libs/assets_registry.py`, `level/entity.py` | `sprite` et `label` d'un type, chemins des marcheurs |
| `editor/scripts.py` (nouveau) | réglages, points et besoins d'un script |
| `editor/entity_rules.py` (nouveau) | vitesse, grille, capacités, valeurs effectives |
| `editor/model.py` | actions sur les entités et les types |
| `editor/storage.py` | catégorie `sprites`, usages d'un type, mise en page des types |
| `editor/validation.py` | problèmes des entités |
| `editor/tools.py` | sélection, déplacement, points |
| `editor/entity_panels.py` (nouveau) | liste des types, panneaux d'une entité, du joueur et d'un type |
| `editor/panels.py`, `dialogs.py`, `app.py`, `play.py`, `recovery.py` | raccords |
| `assets/blueprints/*.json` | `label` français ; `sprite` pour `pushable_block` |

---

### Task 1: Le jeu supporte des entités faites par l'éditeur

**Files:**
- Modify: `game_libs/ecs_core/systems.py`, `game_libs/level/level.py`, `game_libs/level/sprite.py`,
  `game_libs/level/entity.py`, `game_libs/assets_registry.py`, `assets/blueprints/*.json`
- Test: `tests/test_entity_types.py`

**Interfaces:**
- Produces:
  - `Level.ai_errors: dict[int, str]` (eid → message, vide par défaut).
  - `EntityBlueprint.sprite: str | None = None`, `EntityBlueprint.label: str = ""`.
  - Une entité utilise l'image de son type quand la clé `sprite` est absente ; `"sprite": null` veut dire « aucune ».

- [ ] **Step 1: Écrire les tests**

```python
def test_broken_ai_stops_alone(...):
    # deux entités : « jump » sans Jump, puis move_right 100 avec tout
    # 40 ticks : la seconde a avancé ; level.ai_errors == {première.eid: ...} ; une seule ligne d'erreur au journal
def test_walking_without_walk_does_not_stop_the_game(...):   # StopIteration
def test_missing_dialog_does_not_stop_the_game(...):         # FileNotFoundError
def test_each_entity_keeps_its_rhythm():
    # 1, 2, 3 puis 5 entités sur une planche de 4 images, 200 pas de 0,05 s :
    # chacune change d'image 66 ou 67 fois
def test_missing_row_uses_the_first():                       # image 48x48, état FALLING -> ligne 0
def test_type_gives_its_sprite(...):                         # clé absente -> type ; null -> None ; nom -> ce nom
def test_walker_without_jump_has_its_paths_ready(...):       # load_level : level.nav._graphs contient 1 graphe
def test_existing_types_have_a_label():
```

- [ ] **Step 2: Vérifier l'échec** — `pytest tests/test_entity_types.py -q` : les huit échouent.
- [ ] **Step 3: Implémenter.**
  - `ai_system` attrape `Exception` par entité, journalise une fois, remplit `ai_errors`, relâche ses touches
    (`release_ai_keys`) et ne rappelle plus son comportement.
  - `SpriteSheet.frame_timer` devient un temps par entité. `get_frame` retombe sur la ligne 0 quand
    `(row + 1) * frame_height > image.height`.
  - `_build_nav` prépare les entités ayant `AI`, `Mass` et `Walk` et dont le comportement n'est pas `Idle`.
  - Noms affichés : `player` « Joueur », `pushable_block` « Bloc à pousser » (image `cave_bricks`), `idle`
    « Personnage immobile », `TestAI` « Patrouilleur », `TestAI_ifelse` « Poursuivant ».
- [ ] **Step 4: Vérifier** — nouveaux tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « Jeu : erreurs d'IA isolées, images partagées, nom et image des types ».

### Task 2: Lire ce qu'un script demande

**Files:**
- Create: `editor/scripts.py`
- Modify: `editor/model.py` (`position_args` et `fixed_positions` y déménagent)
- Test: `tests/test_editor_scripts.py`

**Interfaces:**
- Produces:
```python
@dataclass(frozen=True)
class Setting:
    name: str; type: str; default: int | float | bool | str | None; text: str   # text : description, sinon le nom
def settings(script: str) -> list[Setting]
def points(script: str) -> list[tuple[str, str, str]]      # (réglage x, réglage y, libellé), ordre du script
def fixed_positions(script: str, args: dict) -> bool       # inchangé
@dataclass(frozen=True)
class Needs:
    capabilities: frozenset[str]        # "walk", "jump"
    dialogs: frozenset[str]; sounds: frozenset[str]
    unknown: frozenset[str]             # commandes et conditions que le jeu n'a pas
    destinations: tuple[tuple[float, float], ...]
def needs(script: str, args: dict) -> Needs                 # ScriptError si illisible
class ScriptError(Exception): ...                           # message en français
```

- [ ] **Step 1: Écrire les tests**

```python
def test_settings_of_patrol():
    assert [s.name for s in settings(PATROL)] == ["target1_x", "target1_y", "target2_x", "target2_y", "wait_time"]
    assert settings(PATROL)[4] == Setting("wait_time", "float", 1.0, "Durée d'attente entre les déplacements")
def test_points_of_patrol():
    assert points(PATROL) == [("target1_x", "target1_y", "Position première cible"),
                              ("target2_x", "target2_y", "Position deuxième cible")]
def test_needs_look_inside_conditions():      # jump dans un else, dialog dans un if, play_sound, condition « foo »
def test_needs_use_the_values_given():        # destinations avec args, puis avec les valeurs par défaut
def test_unreadable_script():                 # ScriptError, jamais une autre exception
```

- [ ] **Step 2: Vérifier l'échec** — `ModuleNotFoundError: editor.scripts`.
- [ ] **Step 3: Implémenter.** `needs` parcourt les pages de `decode_ai_script_dict`, branches et conditions
  imbriquées comprises. Marche : `move_to`, `move_to_player`, `move_left`, `move_right`. Saut : `jump`,
  `initiate_jump`. Les noms connus viennent des registres IA (importer `ecs_core.ai.runtime` les remplit). Libellé
  d'un point : description de `_x` sans le « X » isolé ; sans description, le nom sans `_x`.
- [ ] **Step 4: Vérifier** — nouveaux tests et `test_editor_model.py` verts, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : réglages, points et besoins d'un comportement ».

### Task 3: Règles des entités

**Files:**
- Create: `editor/entity_rules.py`
- Test: `tests/test_editor_entity_rules.py`

**Interfaces:**
- Produces:
```python
def speed_of(run_speed: float, mass: float) -> float        # px/s au sol
def run_speed_for(speed: float, mass: float) -> float       # l'inverse, arrondi à 3 décimales
def snap(center: Point, size: tuple[float, float], tile: int) -> Point
CAPABILITIES: dict[str, str]    # "walk": "Peut marcher", "jump": "Peut sauter", "stick": "S'accroche aux murs",
                                # "behaviour": "A un comportement", "push": "Peut être poussé"
def capabilities(blueprint: dict) -> set[str]
def with_capability(blueprint: dict, name: str, on: bool) -> dict       # copie, sans toucher au reste
def effective(blueprint: dict, overrides: dict, component: str) -> dict # défauts du moteur, type, entité
def display_name(name: str, blueprint: dict) -> str                     # label, sinon name
def advanced(blueprint: dict, overrides: dict) -> list[str]             # lignes « composant : valeurs » non réglables
```

- [ ] **Step 1: Écrire les tests**

```python
@pytest.mark.parametrize("run, mass, speed", [(240, 60, 80), (600, 60, 200), (240, 200, 24), (240, 400, 12),
                                              (240, 1000, 12)])
def test_speed(run, mass, speed):
    assert speed_of(run, mass) == pytest.approx(speed)
    assert run_speed_for(speed, mass) == pytest.approx(run)
def test_speed_is_the_one_of_the_game():      # physics.drag puis move, 2000 pas : même valeur à 0,1 près
def test_snap():
    assert snap((70, 100), (48, 48), 48) == (72, 120)
    assert snap((70, 100), (96, 48), 48) == (48, 120)       # bord gauche sur la grille
    assert snap((70, 100), (20, 30), 48) == (72, 81)        # plus étroite qu'une tuile : centrée, posée au sol
def test_capabilities_of_existing_types():
    # pushable_block == {"push"} ; TestAI == {"walk", "jump", "behaviour"} ; TestAI_ifelse a aussi "stick"
def test_capability_round_trip():             # retirer puis remettre redonne les mêmes composants et réglages
def test_other_action_is_not_replaced():      # EntityAction autre que push_block : "push" absent, conservée
```

- [ ] **Step 2: Vérifier l'échec** — `ModuleNotFoundError: editor.entity_rules`.
- [ ] **Step 3: Implémenter.** `dt = nav_dt()`. `snap` : bas de l'entité au plus proche bord de tuile ; en x, centre de
  la tuile sous le centre si `w < tile`, sinon bord gauche au plus proche. Retirer une capacité laisse ses
  réglages dans `overrides` (le moteur les ignore).
- [ ] **Step 4: Vérifier** — tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : règles des entités (vitesse, grille, capacités) ».

### Task 4: Actions sur les entités

**Files:**
- Modify: `editor/model.py`
- Test: `tests/test_editor_entities.py`

**Interfaces:**
- Consumes: `entity_rules`, `scripts.settings`.
- Produces (méthodes d'`EditorModel` ; une entité est désignée par son rang, `PLAYER = -1` pour le joueur) :
```python
def entities(self) -> list[dict]
def entity(self, index: int) -> dict                        # joueur : {"name": "player", "overrides": ...}
def blueprint(self, name: str) -> dict                      # document ouvert, sinon fichier ; StorageError
def value(self, index: int, component: str) -> dict         # valeurs effectives
def hitbox(self, index: int) -> tuple[float, float, float, float]    # centre x, y, largeur, hauteur
def add_entity(self, type_name: str, x: float, y: float) -> int
def move_entities(self, moves: dict[int, Point]) -> None    # nouveau centre de chacune, une seule action
def remove_entities(self, indices: Iterable[int]) -> None   # le joueur est ignoré
def paste_entities(self, entries: list[dict], dx: float, dy: float, label: str = "Coller") -> list[int]
def set_values(self, index: int, parts: dict[str, dict], label: str) -> None   # valeur None : retour au type
def set_weight(self, index: int, mass: float) -> None       # garde la vitesse affichée
def set_speed(self, index: int, speed: float) -> None
def set_sprite(self, index: int, name: str | None) -> None  # None : aucune image
def reset_sprite(self, index: int) -> None
def set_entity_type(self, index: int, name: str) -> None
```

- [ ] **Step 1: Écrire les tests**

```python
def test_add_then_undo(model):                 # {"name": "TestAI", "overrides": {"Hitbox": {"x": 72, "y": 120}}}
def test_only_differences_are_stored(model):   # largeur 96 -> stockée ; remise à 48 -> clé absente, x et y restent
def test_weight_keeps_the_speed(model):        # TestAI, 60 -> 30 kg : 80 px/s, Mass et Walk en une annulation
def test_move_several_with_the_player(model):  # une annulation remet tout en place
def test_player_is_never_removed_nor_copied(model):
def test_paste_is_independent(model):          # modifier la copie ne change pas l'original
def test_unknown_parts_survive(model):         # entité {"note": 1, "overrides": {"Foo": {"a": 1}}} déplacée, réglée,
                                               # enregistrée, relue : tout est là
def test_missing_type_can_be_moved_and_removed(model):
```

- [ ] **Step 2: Vérifier l'échec** — `AttributeError: add_entity`.
- [ ] **Step 3: Implémenter** sur `_set(..., self.level, {"entities": nouvelle_liste}, "level")`. Positions entières : `x`
  arrondi, `y` arrondi vers le bas (pour ne pas entrer dans le sol). Type introuvable : 48x48.
- [ ] **Step 4: Vérifier** — tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : actions sur les entités ».

### Task 5: Actions sur les types

**Files:**
- Modify: `editor/model.py`, `editor/storage.py`, `editor/recovery.py`
- Test: `tests/test_editor_types.py`

**Interfaces:**
- Produces:
  - `EditorModel.edit_type(name: str, values: dict, label: str) -> None` : remplace des clés du type (`components`,
    `overrides`, `sprite`, `label`) ; ouvre son document au premier changement ; notifie `Change("type")`.
  - `EditorModel.set_type_values(name: str, parts: dict[str, dict], label: str) -> None`,
    `set_type_weight(name, mass)`, `set_type_speed(name, speed)`, `set_capability(name, capability, on)`.
  - `EditorModel.create_type(source: str, name: str, behaviour: bool = False) -> None` : écrit aussitôt une copie du
    type source tel qu'il est à l'écran, `label` = `name`.
  - `EditorModel.delete_type(name: str) -> None` : `StorageError` s'il est utilisé, ou pour `player`.
  - `EditorModel.type_uses(name: str) -> dict[str, int]` : niveau → nombre, le niveau ouvert compté en mémoire.
  - `Storage.type_uses(name: str) -> dict[str, int]` ; `Storage.delete(kind: str, name: str) -> None`.
  - `check_documents` renvoie `(level, maps, types)`.

- [ ] **Step 1: Écrire les tests**

```python
def test_type_change_is_saved_with_the_level(model):   # undo après save ; un type non touché n'est pas réécrit
def test_uses_count_every_level(model):                # {"Tests": 2} pour TestAI ; +1 non enregistré -> 3
def test_used_type_cannot_be_deleted(model):           # message : nombre et niveaux
def test_create_type_copies_what_is_shown(model):      # source modifiée non enregistrée ; nom pris -> StorageError
def test_player_keeps_its_parts(model):                # Controlled et CameraFollow toujours là après modification
def test_type_modified_elsewhere(model):               # save -> ExternalChange « Le type d'entité « TestAI » »
def test_types_come_back_after_a_crash(model, tmp_path):      # Recovery.write puis restore
def test_type_file_keeps_its_layout(model):            # dump("blueprint", loads(texte)) == texte, player et pushable_block
```

- [ ] **Step 2: Vérifier l'échec** — `AttributeError: edit_type`.
- [ ] **Step 3: Implémenter.** Créer et supprimer un type écrit tout de suite et n'est pas annulable : ce sont des
  fichiers, comme « Dupliquer le niveau ». `dump` d'un type : un composant par ligne, une ligne par réglage.
  `script_of` et `player_size` lisent par `blueprint()`.
- [ ] **Step 4: Vérifier** — tests verts, `test_editor_recovery.py` compris, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : types d'entités ».

### Task 6: Problèmes des entités

**Files:**
- Modify: `editor/validation.py`
- Test: `tests/test_editor_validation.py`

**Interfaces:**
- Consumes: `scripts.needs`, `entity_rules.capabilities`, `EditorModel.blueprint`.
- Produces: `Problem.entity: int | None = None` (rang, `PLAYER` pour le joueur).

- [ ] **Step 1: Écrire les tests** — un par ligne, avec `blocking` et `entity` :

| Cas | Bloquant | Message |
|---|---|---|
| `move_to` sans « Peut marcher » | oui | « « Patrouilleur » se déplace, mais son type n'a pas « Peut marcher ». » |
| `jump` sans « Peut sauter » | oui | « « … » saute, mais son type n'a pas « Peut sauter ». » |
| dialogue sans fichier `.dlg` à son nom | oui | « Le dialogue « … » est introuvable. » |
| réglage sans valeur ni défaut | oui | « Donnez une valeur à « … » pour « … ». » |
| commande inconnue du jeu | oui | « Le comportement « … » utilise une action inconnue : … » |
| son introuvable | non | « Le son « … » est introuvable. » |
| destination dans un mur ou hors carte | non | « Une destination de « … » est dans un mur. » / « … est hors de la carte. » |
| comportement `Idle` avec un script resté dans le type | aucun problème | |
| largeur à virgule (`48.5`) | aucune exception | |

- [ ] **Step 2: Vérifier l'échec** — `pytest tests/test_editor_validation.py -q`.
- [ ] **Step 3: Implémenter.** Les messages utilisent `display_name`. Le script n'est lu que si le comportement effectif
  est `AIPageLogic`. Destination : la tuile sous le point.
- [ ] **Step 4: Vérifier** — aucun problème bloquant sur les niveaux existants, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : problèmes des entités ».

### Task 7: Onglet « Entités », sélection et déplacement

**Files:**
- Create: `editor/entity_panels.py`
- Modify: `editor/tools.py`, `editor/panels.py`, `editor/app.py`
- Test: `tests/test_editor_entity_tools.py`

**Interfaces:**
- Produces:
  - `ToolBox.tool == "entity"` ; `ToolBox.chosen: list[int]` (rangs, `PLAYER` compris) ;
    `ToolBox.moving: dict[int, Point]` (aperçu) ; `ToolBox.toggle: bool` (Ctrl tenu) ;
    `ToolBox.reach: float` (demi-côté minimum d'une cible, en pixels du monde).
  - `ToolBox.entity_at(world: Point) -> int | None` : la plus en avant, joueur d'abord.
  - `EditorApp.chosen_type: str | None` ; choisir une entité l'efface, et inversement.
  - `entity_panels.type_list(app: EditorApp, rect: Rect) -> None` ; onglet `"entities"` de `TABS`.

- [ ] **Step 1: Écrire les tests** (`ToolBox` sans GPU, puis parcours souris avec `app.drive`)

```python
def test_click_selects_the_front_one / test_ctrl_click_toggles / test_rectangle_selects_what_it_touches
def test_drag_moves_the_whole_selection():     # l'entité saisie s'aligne, les autres suivent du même écart
def test_alt_is_free / test_small_shake_does_not_move():      # moins de 4 px à l'écran : simple clic
def test_escape_gives_the_drag_up():
def test_selection_after_undo():               # ajout annulé -> vide ; déplacement annulé -> inchangée
def test_selection_after_delete_and_undo():    # vide
def test_click_when_zoomed_out(app):           # 12,5 % : clic à 5 px du centre
def test_drop_a_type_on_the_map(app):          # glisser depuis la liste : entité alignée, sélectionnée
def test_drop_elsewhere_adds_nothing(app)
def test_copy_paste_duplicate_delete(app):     # Ctrl+C/X/V/D, Suppr ; joueur ignoré ; tuiles intactes
def test_entities_tab_shows_the_level(app):    # un fond était affiché : retour à la carte du niveau
def test_two_hundred_entities(app):            # réglage d'une entité : moins de 50 ms (budget, à lancer seul)
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.**
  - Ouvrir l'onglet choisit l'outil `entity` et `edit_map(carte du niveau)` ; le quitter rend l'outil précédent.
    Les touches des outils de décor ramènent à « Décor ». L'outil « Joueur » (J) reste.
  - Liste : vignette 40x40 (première image, sinon le rectangle rouge du moteur) et nom affiché, dans un
    `scroll_area` ; `player` en premier, non glissable. `drag_source(..., ("type", nom), libellé)`, `drop_target` sur
    la zone de la carte, fantôme de l'entité à sa place alignée pendant le glisser.
  - Repères : contour de la sélection ; survol. Le collage va sous la souris, l'écart entre copies conservé.
    Ctrl+D copie une tuile à droite.
  - Rechargement (178 ms aujourd'hui) : supprimer la double création de `reload_level` et le journal par composant.
- [ ] **Step 4: Vérifier** — tests verts, capture 1280x720 regardée, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : placer, choisir et déplacer des entités ».

### Task 8: Réglages d'une entité

**Files:**
- Modify: `editor/entity_panels.py`, `editor/app.py`
- Test: `tests/test_editor_entity_panels.py`

**Interfaces:**
- Consumes: Tâche 4, `ToolBox.chosen`.
- Produces: `entity_panel(app: EditorApp, rect: Rect) -> None`, `settings_rows(app, area, target) -> Rect` (commun à une
  entité et à un type), `EditorApp.select_entity(index: int) -> None` (montre et choisit une entité).

```
Patrouilleur                 Type : [Modifier le type…]
Image     [cave_bricks ▾] [+]            ↺
Largeur   [48] px      Hauteur [48] px   ↺
          [Adapter la taille à l'image (64 x 96)]
Poids     [60] kg                        ↺
Vitesse   [80] px/s                      ↺
▸ Avancé
[Dupliquer]  [Supprimer]
```

- [ ] **Step 1: Écrire les tests**

```python
def test_panel_follows_the_selection(app):     # rien -> niveau ; 1 -> entité ; 3 -> « 3 entités », deux boutons
def test_edit_size_weight_speed(app):          # saisie, puis valeurs du modèle, puis image de la carte
def test_back_to_the_type(app):                # ↺ visible seulement si la valeur diffère, l'enlève de l'entité
def test_no_speed_without_walk(app):           # pushable_block
def test_fit_size_to_the_image(app):           # bouton absent si les tailles sont égales ; les pieds ne bougent pas
def test_player_panel(app):                    # ni image, ni dupliquer, ni supprimer
def test_missing_type(app):                    # le panneau le dit et permet de supprimer ou de choisir un autre type
def test_advanced_is_read_only(app)
def test_click_on_a_problem_selects(app)
def test_delete_key_in_a_field(app):           # efface le texte, pas l'entité
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Bornes : taille 4 à 960 px (entiers), poids 1 à 1000 kg, vitesse 0 à 1000 px/s.
  Changer la hauteur garde les pieds au sol. Infobulle du poids : « Plus lourd, il saute moins haut. La vitesse ne
  change pas. » Liste des images : « Celle du type », « Aucune », puis les images existantes.
- [ ] **Step 4: Vérifier** — tests verts, captures 1280x720 et 1920x1080, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : réglages d'une entité ».

### Task 9: Comportement et points sur la carte

**Files:**
- Modify: `editor/model.py`, `editor/entity_panels.py`, `editor/tools.py`, `editor/panels.py`
- Test: `tests/test_editor_behaviour.py`

**Interfaces:**
- Produces:
  - `EditorModel.behaviour(index: int) -> tuple[str | None, dict]` : script effectif et ses valeurs, défauts compris.
  - `EditorModel.set_behaviour(index: int, script: str | None) -> None`.
  - `EditorModel.set_arguments(index: int, values: dict, label: str = "Régler le comportement") -> None`.
  - `ToolBox.pointing: tuple[int, str, str] | None` : le prochain clic place ce point.

- [ ] **Step 1: Écrire les tests**

```python
def test_changing_one_argument_stores_them_all(model)
def test_no_behaviour(model):                  # {"name": "Idle"} stocké ; le moteur charge ; aucun problème
def test_same_as_type_stores_nothing(model)
def test_changing_script_keeps_common_values(model)          # wait_time gardé, le reste aux défauts
def test_unknown_argument_is_kept(model)       # tant que le script ne change pas
def test_fields_by_type(app):                  # nombre, case à cocher, texte ; un point : deux nombres et ⌖
def test_pick_a_point_on_the_map(app):         # ⌖ puis clic : aligné comme l'entité s'y tiendrait ; Échap renonce
def test_drag_a_point(app):                    # une annulation
def test_points_shown_only_when_selected(app)
def test_type_without_behaviour(app):          # « Créer un type avec un comportement… » : le bloc choisi prend le
                                               # nouveau type, l'ancien fichier est intact
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Repère d'un point : cercle de 10 px à l'écran, libellé, trait depuis l'entité ; il passe avant
  les entités pour la souris. Un réglage `int` reste entier. Liste : « Aucun », puis les scripts ; infobulle : premier
  commentaire du fichier. Les scripts ne sont pas modifiables à cette étape.
- [ ] **Step 4: Vérifier** — jouer « Tests » après avoir déplacé un point : l'entité y va ; puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : comportement d'une entité et points sur la carte ».

### Task 10: Panneau d'un type

**Files:**
- Modify: `editor/entity_panels.py`, `editor/dialogs.py`, `editor/app.py`
- Test: `tests/test_editor_type_panel.py`

**Interfaces:**
- Consumes: Tâche 5, `settings_rows`.
- Produces: `type_panel(app: EditorApp, rect: Rect) -> None`, `EditorApp.ask_new_type(source: str) -> None`,
  `EditorApp.ask_delete_type(name: str) -> None`.

- [ ] **Step 1: Écrire les tests**

```python
def test_click_on_a_type_shows_it(app)
def test_type_change_reaches_its_entities(app):    # largeur 96 : la carte montre 96, sauf l'entité qui a sa taille
def test_uses_are_shown(app):                      # « 2 entités l'utilisent (Tests) : elles changeront aussi. »
def test_rename_shown_name(app):                   # le fichier garde son nom, la liste montre le nouveau
def test_capabilities(app):                        # retirer « Peut marcher » à TestAI -> problème bloquant
def test_new_type(app):                            # nom pris ou interdit : message, dialogue ouvert
def test_delete_unused_type(app):                  # confirmation ; utilisé : bouton gris et raison en infobulle
def test_player_type(app):                         # ni suppression, ni « A un comportement », ni image
def test_play_uses_the_type_not_saved(app)
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Contenu : nom, image, taille, poids, vitesse, cinq cases à cocher, comportement et
  réglages par défaut du type, « Avancé », « Nouveau type à partir de celui-ci… », « Supprimer ». Sur `Change("type")`,
  `reload_level` donne les types ouverts au registre par `set_memory`.
- [ ] **Step 4: Vérifier** — tests verts, captures, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : créer et modifier des types d'entités ».

### Task 11: Importer une image d'entité

**Files:**
- Modify: `editor/storage.py`, `editor/dialogs.py`, `editor/app.py`
- Test: `tests/test_editor_sprites.py`

**Interfaces:**
- Consumes: `EditorApp.ask_file`, `Storage.import_file`.
- Produces: `IMPORTS["sprites"]` (`assets/sprites`, `IMAGES`) ; `sheet_problem(width: int, height: int, sheet: dict) -> str | None`
  dans `storage.py` ; `EditorApp.ask_sprite(then: Callable[[str], None]) -> None` ; dialogue `ImportSprite`.

- [ ] **Step 1: Écrire les tests**

```python
def test_sheet_problem():       # case plus grande que l'image ; 5 images de 48 dans 192 px ; zéro ; correct -> None
def test_still_image(app):      # 64x96 : fiche {"name", "image", "frame_width": 64, "frame_height": 96,
                                # "animation_nb_frames": 1, "frame_duration": 0.15}
def test_sheet(app):            # 192x96, cases 48x48, 4 images, 0,2 s ; la première image s'affiche dans la fenêtre
def test_same_name_twice(app):  # une autre image « mob.png » devient « mob-2 »
def test_not_an_image(app):     # message, aucun fichier créé
def test_cancel_copies_nothing(app)
def test_failed_sheet_leaves_no_image(app, monkeypatch)     # disque plein après la copie
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** L'image est chargée par le moteur avant toute copie ; la copie n'a lieu qu'à la validation.
  Texte pour une planche : « Une ligne par mouvement (repos, marche, chute, saut…), une colonne par image. S'il
  manque des lignes, la première sert. » L'image est ensuite choisie pour l'entité ou le type en cours.
- [ ] **Step 4: Vérifier** — tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : importer l'image d'une entité ».

### Task 12: Erreurs pendant la partie, parcours complet et mode d'emploi

**Files:**
- Modify: `editor/play.py`, `editor/app.py`, `README.md`, `tests/test_editor_journey.py`
- Test: `tests/test_editor_play.py`, `tests/test_editor_journey.py`

**Interfaces:**
- Consumes: `Level.ai_errors`, `Problem.entity`.
- Produces: `EditorApp.play_problems: list[Problem]`, ajoutés à la liste au retour de « Jouer », effacés à la modification
  suivante.

- [ ] **Step 1: Écrire les tests**

```python
def test_ai_error_is_listed_after_play(app):   # « « Poursuivant » s'est arrêté pendant la partie à cause d'une erreur. »
                                               # non bloquant ; le clic choisit l'entité ; disparaît après une modification
def test_journey_entities(app):
    # à la souris et au clavier : nouveau niveau, sol, nouveau type « Garde » depuis Patrouilleur, image importée,
    # glissé sur la carte, vitesse 120, deux points placés avec ⌖, enregistrer, rouvrir, jouer 6 s :
    # l'entité a atteint les deux points à une tuile près
def test_opening_and_saving_changes_nothing(app):   # niveau « Tests », déplacement annulé : aucun fichier modifié
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter**, puis compléter la section « Level Editor » du README (en anglais, comme le reste).
- [ ] **Step 4: Vérifier** — suite complète ; « Jouer » lancé pour de vrai sur « Tests » par `Editeur.bat` (pas si un jeu
  est en plein écran) ; captures 1280x720 et 1920x1080 envoyées à Franck.
- [ ] **Step 5: Commit** — « Éditeur : erreurs d'IA après la partie, parcours des entités, mode d'emploi ».

---

## Choix faits dans ce plan

- **Créer ou supprimer un type** écrit tout de suite le fichier et ne s'annule pas (confirmation avant de supprimer).
  Modifier un type s'annule normalement.
- **Le joueur** se règle comme une entité (taille, poids, vitesse, pour ce niveau) ; son image reste fixée par le jeu.
- **Renommer un type** change le nom affiché, pas le fichier : les niveaux qui l'utilisent restent valides.
- **La force du saut** n'est pas réglable (absente de la conception) ; elle apparaît dans « Avancé ».
- **Deux défauts du jeu hors conception** sont corrigés, car placer plusieurs entités les rend visibles : l'animation des
  images partagées et le gel au premier pas d'une entité qui ne saute pas.
- **Hors de cette étape :** modifier un comportement, blocs, modèles livrés, dialogues (étape 3), cinématiques (étape 4).
