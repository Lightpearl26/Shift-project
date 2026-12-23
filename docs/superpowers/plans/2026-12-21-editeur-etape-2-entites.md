# Editeur, etape 2 (Entites) — plan d'implementation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** placer des entites sur la carte, les regler en langage clair, creer des types avec leur image et leurs
capacites, et choisir le comportement de chacune parmi les scripts existants, points a pointer sur la carte compris.

**Architecture :**
1. Cote jeu : une erreur d'IA n'arrete que son entite, les images fixes et partagees s'animent bien, un type porte
   un nom affiche et une image.
2. Les regles (vitesse, grille, capacites, lecture des scripts) sont des fonctions pures dans `editor/`, sans GPU.
   `EditorModel` les applique aux dictionnaires JSON, toujours a travers l'historique. Un type modifie est un
   document ouvert comme un autre : annulation, enregistrement et recuperation le couvrent.
3. Un onglet « Entites » active l'outil des entites. Le panneau de droite montre la selection : une entite,
   le joueur, un type, ou sinon le niveau.

**Tech stack :** Python 3.13, PyVkGame 0.4.1, PyAudioGame, pytest. Aucune nouvelle dependance.

**Spec :** `docs/superpowers/specs/2026-12-21-editeur-niveaux-design.md` (etape 2 ; sections Entites, Problemes,
changements cote jeu 4, 8 et 9). L'etape 1 est sur la branche `editeur-niveaux`.

## Constats qui fixent le plan (mesures le 2026-12-21)

- Vitesse au sol, pas de 0,05 s : `run_speed * dt / min(1, 10 * DRAG_BASE * dt * masse)`. 240 et 60 kg donnent
  80 px/s ; au-dela de 400 kg, la masse ne change plus la vitesse (240 donne 12 px/s).
- Se deplacer sans `Walk` leve `StopIteration`, un dialogue absent leve `FileNotFoundError` : les deux ferment la
  partie. Sauter sans `Jump` arrete l'IA de toutes les entites suivantes.
- Se deplacer sans `Jump` fonctionne, mais le graphe de chemins est alors calcule en pleine partie (gel de 0,5 s
  sur « Tests »), car `_build_nav` ne prepare que les entites qui ont `Jump`.
- Trois entites partageant une image : seule la derniere s'anime, trois fois trop vite (`frame_timer` est commun).
- Recharger le niveau dans l'editeur prend 2 ms pour 4 entites, 32 ms pour 50, 178 ms pour 200.

## Global Constraints

- Windows, Python 3.13, pas de nouvelle dependance, pas de pygame. `pyvkgame` n'est importe ni dans `scenes`,
  `transitions`, `dialog`, `ecs_core`, `level`, ni dans `editor/` sauf `app.py` et `viewport.py`.
- `editor/model.py`, `scripts.py`, `entity_rules.py`, `storage.py`, `validation.py`, `recovery.py` n'importent ni
  fenetre, ni GPU, ni `game_libs.ui`.
- `Hitbox.x/y` est le **centre** de l'entite, en pixels du monde. L'image est dessinee depuis le coin haut gauche.
- Interface en francais, sans nom interne (`Hitbox`, `AIPageLogic`…), sauf dans la section « Avance ». Code,
  docstrings et commentaires en anglais, avec l'en-tete de fichier du projet. Commits en francais.
- Une entite ne stocke que ce qui differe de son type ; des qu'un reglage de comportement differe, elle stocke
  tous les `args`. Cles et composants inconnus conserves.
- Le joueur n'est ni duplicable ni supprimable.
- Un geste ou un reglage vaut une annulation.
- Les tests n'ecrivent jamais dans `assets/` ni `cache/` : `tmp_path` ou la fixture `app`.
- Ne jamais toucher ni committer : `assets/ai_scripts/example.ai`, le plan `…-bilan.md`, et les cinq fichiers
  modifies par l'autre session tant qu'elle ne les a pas enregistres (`game.py`, `game_libs/managers/display.py`,
  `game_libs/rendering/gfx.py`, `game_libs/rendering/entity_renderer.py`, `tests/test_gameplay_scaling.py`).
  Toujours committer par chemin.
- Suite complete en deux moities paralleles : `.venv/Scripts/python.exe -m pytest -q -m gpu` et
  `-m "not gpu"`. Reference avant travaux : 546 tests verts.

## Review Focus

1. **Annuler, retablir ou supprimer pendant qu'une entite est selectionnee** : la selection ne designe jamais une
   autre entite que celle choisie (Tache 7).
2. **Type utilise dans d'autres niveaux, ou modifie ailleurs** (git, editeur de texte) : le nombre d'entites
   touchees est affiche, et le fichier n'est pas ecrase sans question (Taches 5 et 10).
3. **Entite au type introuvable, ou avec des composants inconnus** : le niveau s'ouvre, elle est selectionnable et
   supprimable, rien n'est perdu a l'enregistrement (Taches 4 et 8).
4. **Image illisible, ou planche aux dimensions fausses** (case plus grande que l'image, zero image) : message, rien
   n'est copie (Tache 11).
5. **Zoom arriere** : a 12,5 %, une entite de 48 px fait 6 px a l'ecran et reste cliquable (Tache 7).

---

## Fichiers

| Fichier | Role |
|---|---|
| `game_libs/ecs_core/systems.py`, `level/level.py` | erreurs d'IA isolees |
| `game_libs/level/sprite.py` | animation par entite, ligne absente |
| `game_libs/assets_registry.py`, `level/entity.py` | `sprite` et `label` d'un type, chemins des marcheurs |
| `editor/scripts.py` (nouveau) | reglages, points et besoins d'un script |
| `editor/entity_rules.py` (nouveau) | vitesse, grille, capacites, valeurs effectives |
| `editor/model.py` | actions sur les entites et les types |
| `editor/storage.py` | categorie `sprites`, usages d'un type, mise en page des types |
| `editor/validation.py` | problemes des entites |
| `editor/tools.py` | selection, deplacement, points |
| `editor/entity_panels.py` (nouveau) | liste des types, panneaux d'une entite, du joueur et d'un type |
| `editor/panels.py`, `dialogs.py`, `app.py`, `play.py`, `recovery.py` | raccords |
| `assets/blueprints/*.json` | `label` francais ; `sprite` pour `pushable_block` |

---

### Task 1: Le jeu supporte des entites faites par l'editeur

**Files:**
- Modify: `game_libs/ecs_core/systems.py`, `game_libs/level/level.py`, `game_libs/level/sprite.py`,
  `game_libs/level/entity.py`, `game_libs/assets_registry.py`, `assets/blueprints/*.json`
- Test: `tests/test_entity_types.py`

**Interfaces:**
- Produces:
  - `Level.ai_errors: dict[int, str]` (eid → message, vide par defaut).
  - `EntityBlueprint.sprite: str | None = None`, `EntityBlueprint.label: str = ""`.
  - Une entite utilise l'image de son type quand la cle `sprite` est absente ; `"sprite": null` veut dire « aucune ».

- [ ] **Step 1: Ecrire les tests**

```python
def test_broken_ai_stops_alone(...):
    # deux entites : « jump » sans Jump, puis move_right 100 avec tout
    # 40 ticks : la seconde a avance ; level.ai_errors == {premiere.eid: ...} ; une seule ligne d'erreur au journal
def test_walking_without_walk_does_not_stop_the_game(...):   # StopIteration
def test_missing_dialog_does_not_stop_the_game(...):         # FileNotFoundError
def test_each_entity_keeps_its_rhythm():
    # 1, 2, 3 puis 5 entites sur une planche de 4 images, 200 pas de 0,05 s :
    # chacune change d'image 66 ou 67 fois
def test_missing_row_uses_the_first():                       # image 48x48, etat FALLING -> ligne 0
def test_type_gives_its_sprite(...):                         # cle absente -> type ; null -> None ; nom -> ce nom
def test_walker_without_jump_has_its_paths_ready(...):       # load_level : level.nav._graphs contient 1 graphe
def test_existing_types_have_a_label():
```

- [ ] **Step 2: Verifier l'echec** — `pytest tests/test_entity_types.py -q` : les huit echouent.
- [ ] **Step 3: Implementer.**
  - `ai_system` attrape `Exception` par entite, journalise une fois, remplit `ai_errors`, relache ses touches
    (`release_ai_keys`) et ne rappelle plus son comportement.
  - `SpriteSheet.frame_timer` devient un temps par entite. `get_frame` retombe sur la ligne 0 quand
    `(row + 1) * frame_height > image.height`.
  - `_build_nav` prepare les entites ayant `AI`, `Mass` et `Walk` et dont le comportement n'est pas `Idle`.
  - Noms affiches : `player` « Joueur », `pushable_block` « Bloc a pousser » (image `cave_bricks`), `idle`
    « Personnage immobile », `TestAI` « Patrouilleur », `TestAI_ifelse` « Poursuivant ».
- [ ] **Step 4: Verifier** — nouveaux tests verts, puis suite complete.
- [ ] **Step 5: Commit** — « Jeu : erreurs d'IA isolees, images partagees, nom et image des types ».

### Task 2: Lire ce qu'un script demande

**Files:**
- Create: `editor/scripts.py`
- Modify: `editor/model.py` (`position_args` et `fixed_positions` y demenagent)
- Test: `tests/test_editor_scripts.py`

**Interfaces:**
- Produces:
```python
@dataclass(frozen=True)
class Setting:
    name: str; type: str; default: int | float | bool | str | None; text: str   # text : description, sinon le nom
def settings(script: str) -> list[Setting]
def points(script: str) -> list[tuple[str, str, str]]      # (reglage x, reglage y, libelle), ordre du script
def fixed_positions(script: str, args: dict) -> bool       # inchange
@dataclass(frozen=True)
class Needs:
    capabilities: frozenset[str]        # "walk", "jump"
    dialogs: frozenset[str]; sounds: frozenset[str]
    unknown: frozenset[str]             # commandes et conditions que le jeu n'a pas
    destinations: tuple[tuple[float, float], ...]
def needs(script: str, args: dict) -> Needs                 # ScriptError si illisible
class ScriptError(Exception): ...                           # message en francais
```

- [ ] **Step 1: Ecrire les tests**

```python
def test_settings_of_patrol():
    assert [s.name for s in settings(PATROL)] == ["target1_x", "target1_y", "target2_x", "target2_y", "wait_time"]
    assert settings(PATROL)[4] == Setting("wait_time", "float", 1.0, "Duree d'attente entre les deplacements")
def test_points_of_patrol():
    assert points(PATROL) == [("target1_x", "target1_y", "Position premiere cible"),
                              ("target2_x", "target2_y", "Position deuxieme cible")]
def test_needs_look_inside_conditions():      # jump dans un else, dialog dans un if, play_sound, condition « foo »
def test_needs_use_the_values_given():        # destinations avec args, puis avec les valeurs par defaut
def test_unreadable_script():                 # ScriptError, jamais une autre exception
```

- [ ] **Step 2: Verifier l'echec** — `ModuleNotFoundError: editor.scripts`.
- [ ] **Step 3: Implementer.** `needs` parcourt les pages de `decode_ai_script_dict`, branches et conditions
  imbriquees comprises. Marche : `move_to`, `move_to_player`, `move_left`, `move_right`. Saut : `jump`,
  `initiate_jump`. Les noms connus viennent des registres IA (importer `ecs_core.ai.runtime` les remplit). Libelle
  d'un point : description de `_x` sans le « X » isole ; sans description, le nom sans `_x`.
- [ ] **Step 4: Verifier** — nouveaux tests et `test_editor_model.py` verts, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : reglages, points et besoins d'un comportement ».

### Task 3: Regles des entites

**Files:**
- Create: `editor/entity_rules.py`
- Test: `tests/test_editor_entity_rules.py`

**Interfaces:**
- Produces:
```python
def speed_of(run_speed: float, mass: float) -> float        # px/s au sol
def run_speed_for(speed: float, mass: float) -> float       # l'inverse, arrondi a 3 decimales
def snap(center: Point, size: tuple[float, float], tile: int) -> Point
CAPABILITIES: dict[str, str]    # "walk": "Peut marcher", "jump": "Peut sauter", "stick": "S'accroche aux murs",
                                # "behaviour": "A un comportement", "push": "Peut etre pousse"
def capabilities(blueprint: dict) -> set[str]
def with_capability(blueprint: dict, name: str, on: bool) -> dict       # copie, sans toucher au reste
def effective(blueprint: dict, overrides: dict, component: str) -> dict # defauts du moteur, type, entite
def display_name(name: str, blueprint: dict) -> str                     # label, sinon name
def advanced(blueprint: dict, overrides: dict) -> list[str]             # lignes « composant : valeurs » non reglables
```

- [ ] **Step 1: Ecrire les tests**

```python
@pytest.mark.parametrize("run, mass, speed", [(240, 60, 80), (600, 60, 200), (240, 200, 24), (240, 400, 12),
                                              (240, 1000, 12)])
def test_speed(run, mass, speed):
    assert speed_of(run, mass) == pytest.approx(speed)
    assert run_speed_for(speed, mass) == pytest.approx(run)
def test_speed_is_the_one_of_the_game():      # physics.drag puis move, 2000 pas : meme valeur a 0,1 pres
def test_snap():
    assert snap((70, 100), (48, 48), 48) == (72, 120)
    assert snap((70, 100), (96, 48), 48) == (48, 120)       # bord gauche sur la grille
    assert snap((70, 100), (20, 30), 48) == (72, 81)        # plus etroite qu'une tuile : centree, posee au sol
def test_capabilities_of_existing_types():
    # pushable_block == {"push"} ; TestAI == {"walk", "jump", "behaviour"} ; TestAI_ifelse a aussi "stick"
def test_capability_round_trip():             # retirer puis remettre redonne les memes composants et reglages
def test_other_action_is_not_replaced():      # EntityAction autre que push_block : "push" absent, conservee
```

- [ ] **Step 2: Verifier l'echec** — `ModuleNotFoundError: editor.entity_rules`.
- [ ] **Step 3: Implementer.** `dt = nav_dt()`. `snap` : bas de l'entite au plus proche bord de tuile ; en x, centre de
  la tuile sous le centre si `w < tile`, sinon bord gauche au plus proche. Retirer une capacite laisse ses
  reglages dans `overrides` (le moteur les ignore).
- [ ] **Step 4: Verifier** — tests verts, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : regles des entites (vitesse, grille, capacites) ».

### Task 4: Actions sur les entites

**Files:**
- Modify: `editor/model.py`
- Test: `tests/test_editor_entities.py`

**Interfaces:**
- Consumes: `entity_rules`, `scripts.settings`.
- Produces (methodes d'`EditorModel` ; une entite est designee par son rang, `PLAYER = -1` pour le joueur) :
```python
def entities(self) -> list[dict]
def entity(self, index: int) -> dict                        # joueur : {"name": "player", "overrides": ...}
def blueprint(self, name: str) -> dict                      # document ouvert, sinon fichier ; StorageError
def value(self, index: int, component: str) -> dict         # valeurs effectives
def hitbox(self, index: int) -> tuple[float, float, float, float]    # centre x, y, largeur, hauteur
def add_entity(self, type_name: str, x: float, y: float) -> int
def move_entities(self, moves: dict[int, Point]) -> None    # nouveau centre de chacune, une seule action
def remove_entities(self, indices: Iterable[int]) -> None   # le joueur est ignore
def paste_entities(self, entries: list[dict], dx: float, dy: float, label: str = "Coller") -> list[int]
def set_values(self, index: int, parts: dict[str, dict], label: str) -> None   # valeur None : retour au type
def set_weight(self, index: int, mass: float) -> None       # garde la vitesse affichee
def set_speed(self, index: int, speed: float) -> None
def set_sprite(self, index: int, name: str | None) -> None  # None : aucune image
def reset_sprite(self, index: int) -> None
def set_entity_type(self, index: int, name: str) -> None
```

- [ ] **Step 1: Ecrire les tests**

```python
def test_add_then_undo(model):                 # {"name": "TestAI", "overrides": {"Hitbox": {"x": 72, "y": 120}}}
def test_only_differences_are_stored(model):   # largeur 96 -> stockee ; remise a 48 -> cle absente, x et y restent
def test_weight_keeps_the_speed(model):        # TestAI, 60 -> 30 kg : 80 px/s, Mass et Walk en une annulation
def test_move_several_with_the_player(model):  # une annulation remet tout en place
def test_player_is_never_removed_nor_copied(model):
def test_paste_is_independent(model):          # modifier la copie ne change pas l'original
def test_unknown_parts_survive(model):         # entite {"note": 1, "overrides": {"Foo": {"a": 1}}} deplacee, reglee,
                                               # enregistree, relue : tout est la
def test_missing_type_can_be_moved_and_removed(model):
```

- [ ] **Step 2: Verifier l'echec** — `AttributeError: add_entity`.
- [ ] **Step 3: Implementer** sur `_set(..., self.level, {"entities": nouvelle_liste}, "level")`. Positions entieres : `x`
  arrondi, `y` arrondi vers le bas (pour ne pas entrer dans le sol). Type introuvable : 48x48.
- [ ] **Step 4: Verifier** — tests verts, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : actions sur les entites ».

### Task 5: Actions sur les types

**Files:**
- Modify: `editor/model.py`, `editor/storage.py`, `editor/recovery.py`
- Test: `tests/test_editor_types.py`

**Interfaces:**
- Produces:
  - `EditorModel.edit_type(name: str, values: dict, label: str) -> None` : remplace des cles du type (`components`,
    `overrides`, `sprite`, `label`) ; ouvre son document au premier changement ; notifie `Change("type")`.
  - `EditorModel.set_type_values(name: str, parts: dict[str, dict], label: str) -> None`,
    `set_type_weight(name, mass)`, `set_type_speed(name, speed)`, `set_capability(name, capability, on)`.
  - `EditorModel.create_type(source: str, name: str, behaviour: bool = False) -> None` : ecrit aussitot une copie du
    type source tel qu'il est a l'ecran, `label` = `name`.
  - `EditorModel.delete_type(name: str) -> None` : `StorageError` s'il est utilise, ou pour `player`.
  - `EditorModel.type_uses(name: str) -> dict[str, int]` : niveau → nombre, le niveau ouvert compte en memoire.
  - `Storage.type_uses(name: str) -> dict[str, int]` ; `Storage.delete(kind: str, name: str) -> None`.
  - `check_documents` renvoie `(level, maps, types)`.

- [ ] **Step 1: Ecrire les tests**

```python
def test_type_change_is_saved_with_the_level(model):   # undo apres save ; un type non touche n'est pas reecrit
def test_uses_count_every_level(model):                # {"Tests": 2} pour TestAI ; +1 non enregistre -> 3
def test_used_type_cannot_be_deleted(model):           # message : nombre et niveaux
def test_create_type_copies_what_is_shown(model):      # source modifiee non enregistree ; nom pris -> StorageError
def test_player_keeps_its_parts(model):                # Controlled et CameraFollow toujours la apres modification
def test_type_modified_elsewhere(model):               # save -> ExternalChange « Le type d'entite « TestAI » »
def test_types_come_back_after_a_crash(model, tmp_path):      # Recovery.write puis restore
def test_type_file_keeps_its_layout(model):            # dump("blueprint", loads(texte)) == texte, player et pushable_block
```

- [ ] **Step 2: Verifier l'echec** — `AttributeError: edit_type`.
- [ ] **Step 3: Implementer.** Creer et supprimer un type ecrit tout de suite et n'est pas annulable : ce sont des
  fichiers, comme « Dupliquer le niveau ». `dump` d'un type : un composant par ligne, une ligne par reglage.
  `script_of` et `player_size` lisent par `blueprint()`.
- [ ] **Step 4: Verifier** — tests verts, `test_editor_recovery.py` compris, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : types d'entites ».

### Task 6: Problemes des entites

**Files:**
- Modify: `editor/validation.py`
- Test: `tests/test_editor_validation.py`

**Interfaces:**
- Consumes: `scripts.needs`, `entity_rules.capabilities`, `EditorModel.blueprint`.
- Produces: `Problem.entity: int | None = None` (rang, `PLAYER` pour le joueur).

- [ ] **Step 1: Ecrire les tests** — un par ligne, avec `blocking` et `entity` :

| Cas | Bloquant | Message |
|---|---|---|
| `move_to` sans « Peut marcher » | oui | « « Patrouilleur » se deplace, mais son type n'a pas « Peut marcher ». » |
| `jump` sans « Peut sauter » | oui | « « … » saute, mais son type n'a pas « Peut sauter ». » |
| dialogue sans fichier `.dlg` a son nom | oui | « Le dialogue « … » est introuvable. » |
| reglage sans valeur ni defaut | oui | « Donnez une valeur a « … » pour « … ». » |
| commande inconnue du jeu | oui | « Le comportement « … » utilise une action inconnue : … » |
| son introuvable | non | « Le son « … » est introuvable. » |
| destination dans un mur ou hors carte | non | « Une destination de « … » est dans un mur. » / « … est hors de la carte. » |
| comportement `Idle` avec un script reste dans le type | aucun probleme | |
| largeur a virgule (`48.5`) | aucune exception | |

- [ ] **Step 2: Verifier l'echec** — `pytest tests/test_editor_validation.py -q`.
- [ ] **Step 3: Implementer.** Les messages utilisent `display_name`. Le script n'est lu que si le comportement effectif
  est `AIPageLogic`. Destination : la tuile sous le point.
- [ ] **Step 4: Verifier** — aucun probleme bloquant sur les niveaux existants, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : problemes des entites ».

### Task 7: Onglet « Entites », selection et deplacement

**Files:**
- Create: `editor/entity_panels.py`
- Modify: `editor/tools.py`, `editor/panels.py`, `editor/app.py`
- Test: `tests/test_editor_entity_tools.py`

**Interfaces:**
- Produces:
  - `ToolBox.tool == "entity"` ; `ToolBox.chosen: list[int]` (rangs, `PLAYER` compris) ;
    `ToolBox.moving: dict[int, Point]` (apercu) ; `ToolBox.toggle: bool` (Ctrl tenu) ;
    `ToolBox.reach: float` (demi-cote minimum d'une cible, en pixels du monde).
  - `ToolBox.entity_at(world: Point) -> int | None` : la plus en avant, joueur d'abord.
  - `EditorApp.chosen_type: str | None` ; choisir une entite l'efface, et inversement.
  - `entity_panels.type_list(app: EditorApp, rect: Rect) -> None` ; onglet `"entities"` de `TABS`.

- [ ] **Step 1: Ecrire les tests** (`ToolBox` sans GPU, puis parcours souris avec `app.drive`)

```python
def test_click_selects_the_front_one / test_ctrl_click_toggles / test_rectangle_selects_what_it_touches
def test_drag_moves_the_whole_selection():     # l'entite saisie s'aligne, les autres suivent du meme ecart
def test_alt_is_free / test_small_shake_does_not_move():      # moins de 4 px a l'ecran : simple clic
def test_escape_gives_the_drag_up():
def test_selection_after_undo():               # ajout annule -> vide ; deplacement annule -> inchangee
def test_selection_after_delete_and_undo():    # vide
def test_click_when_zoomed_out(app):           # 12,5 % : clic a 5 px du centre
def test_drop_a_type_on_the_map(app):          # glisser depuis la liste : entite alignee, selectionnee
def test_drop_elsewhere_adds_nothing(app)
def test_copy_paste_duplicate_delete(app):     # Ctrl+C/X/V/D, Suppr ; joueur ignore ; tuiles intactes
def test_entities_tab_shows_the_level(app):    # un fond etait affiche : retour a la carte du niveau
def test_two_hundred_entities(app):            # reglage d'une entite : moins de 50 ms (budget, a lancer seul)
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.**
  - Ouvrir l'onglet choisit l'outil `entity` et `edit_map(carte du niveau)` ; le quitter rend l'outil precedent.
    Les touches des outils de decor ramenent a « Decor ». L'outil « Joueur » (J) reste.
  - Liste : vignette 40x40 (premiere image, sinon le rectangle rouge du moteur) et nom affiche, dans un
    `scroll_area` ; `player` en premier, non glissable. `drag_source(..., ("type", nom), libelle)`, `drop_target` sur
    la zone de la carte, fantome de l'entite a sa place alignee pendant le glisser.
  - Reperes : contour de la selection ; survol. Le collage va sous la souris, l'ecart entre copies conserve.
    Ctrl+D copie une tuile a droite.
  - Rechargement (178 ms aujourd'hui) : supprimer la double creation de `reload_level` et le journal par composant.
- [ ] **Step 4: Verifier** — tests verts, capture 1280x720 regardee, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : placer, choisir et deplacer des entites ».

### Task 8: Reglages d'une entite

**Files:**
- Modify: `editor/entity_panels.py`, `editor/app.py`
- Test: `tests/test_editor_entity_panels.py`

**Interfaces:**
- Consumes: Tache 4, `ToolBox.chosen`.
- Produces: `entity_panel(app: EditorApp, rect: Rect) -> None`, `settings_rows(app, area, target) -> Rect` (commun a une
  entite et a un type), `EditorApp.select_entity(index: int) -> None` (montre et choisit une entite).

```
Patrouilleur                 Type : [Modifier le type…]
Image     [cave_bricks ▾] [+]            ↺
Largeur   [48] px      Hauteur [48] px   ↺
          [Adapter la taille a l'image (64 x 96)]
Poids     [60] kg                        ↺
Vitesse   [80] px/s                      ↺
▸ Avance
[Dupliquer]  [Supprimer]
```

- [ ] **Step 1: Ecrire les tests**

```python
def test_panel_follows_the_selection(app):     # rien -> niveau ; 1 -> entite ; 3 -> « 3 entites », deux boutons
def test_edit_size_weight_speed(app):          # saisie, puis valeurs du modele, puis image de la carte
def test_back_to_the_type(app):                # ↺ visible seulement si la valeur differe, l'enleve de l'entite
def test_no_speed_without_walk(app):           # pushable_block
def test_fit_size_to_the_image(app):           # bouton absent si les tailles sont egales ; les pieds ne bougent pas
def test_player_panel(app):                    # ni image, ni dupliquer, ni supprimer
def test_missing_type(app):                    # le panneau le dit et permet de supprimer ou de choisir un autre type
def test_advanced_is_read_only(app)
def test_click_on_a_problem_selects(app)
def test_delete_key_in_a_field(app):           # efface le texte, pas l'entite
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Bornes : taille 4 a 960 px (entiers), poids 1 a 1000 kg, vitesse 0 a 1000 px/s.
  Changer la hauteur garde les pieds au sol. Infobulle du poids : « Plus lourd, il saute moins haut. La vitesse ne
  change pas. » Liste des images : « Celle du type », « Aucune », puis les images existantes.
- [ ] **Step 4: Verifier** — tests verts, captures 1280x720 et 1920x1080, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : reglages d'une entite ».

### Task 9: Comportement et points sur la carte

**Files:**
- Modify: `editor/model.py`, `editor/entity_panels.py`, `editor/tools.py`, `editor/panels.py`
- Test: `tests/test_editor_behaviour.py`

**Interfaces:**
- Produces:
  - `EditorModel.behaviour(index: int) -> tuple[str | None, dict]` : script effectif et ses valeurs, defauts compris.
  - `EditorModel.set_behaviour(index: int, script: str | None) -> None`.
  - `EditorModel.set_arguments(index: int, values: dict, label: str = "Regler le comportement") -> None`.
  - `ToolBox.pointing: tuple[int, str, str] | None` : le prochain clic place ce point.

- [ ] **Step 1: Ecrire les tests**

```python
def test_changing_one_argument_stores_them_all(model)
def test_no_behaviour(model):                  # {"name": "Idle"} stocke ; le moteur charge ; aucun probleme
def test_same_as_type_stores_nothing(model)
def test_changing_script_keeps_common_values(model)          # wait_time garde, le reste aux defauts
def test_unknown_argument_is_kept(model)       # tant que le script ne change pas
def test_fields_by_type(app):                  # nombre, case a cocher, texte ; un point : deux nombres et ⌖
def test_pick_a_point_on_the_map(app):         # ⌖ puis clic : aligne comme l'entite s'y tiendrait ; Echap renonce
def test_drag_a_point(app):                    # une annulation
def test_points_shown_only_when_selected(app)
def test_type_without_behaviour(app):          # « Creer un type avec un comportement… » : le bloc choisi prend le
                                               # nouveau type, l'ancien fichier est intact
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Repere d'un point : cercle de 10 px a l'ecran, libelle, trait depuis l'entite ; il passe avant
  les entites pour la souris. Un reglage `int` reste entier. Liste : « Aucun », puis les scripts ; infobulle : premier
  commentaire du fichier. Les scripts ne sont pas modifiables a cette etape.
- [ ] **Step 4: Verifier** — jouer « Tests » apres avoir deplace un point : l'entite y va ; puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : comportement d'une entite et points sur la carte ».

### Task 10: Panneau d'un type

**Files:**
- Modify: `editor/entity_panels.py`, `editor/dialogs.py`, `editor/app.py`
- Test: `tests/test_editor_type_panel.py`

**Interfaces:**
- Consumes: Tache 5, `settings_rows`.
- Produces: `type_panel(app: EditorApp, rect: Rect) -> None`, `EditorApp.ask_new_type(source: str) -> None`,
  `EditorApp.ask_delete_type(name: str) -> None`.

- [ ] **Step 1: Ecrire les tests**

```python
def test_click_on_a_type_shows_it(app)
def test_type_change_reaches_its_entities(app):    # largeur 96 : la carte montre 96, sauf l'entite qui a sa taille
def test_uses_are_shown(app):                      # « 2 entites l'utilisent (Tests) : elles changeront aussi. »
def test_rename_shown_name(app):                   # le fichier garde son nom, la liste montre le nouveau
def test_capabilities(app):                        # retirer « Peut marcher » a TestAI -> probleme bloquant
def test_new_type(app):                            # nom pris ou interdit : message, dialogue ouvert
def test_delete_unused_type(app):                  # confirmation ; utilise : bouton gris et raison en infobulle
def test_player_type(app):                         # ni suppression, ni « A un comportement », ni image
def test_play_uses_the_type_not_saved(app)
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** Contenu : nom, image, taille, poids, vitesse, cinq cases a cocher, comportement et
  reglages par defaut du type, « Avance », « Nouveau type a partir de celui-ci… », « Supprimer ». Sur `Change("type")`,
  `reload_level` donne les types ouverts au registre par `set_memory`.
- [ ] **Step 4: Verifier** — tests verts, captures, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : creer et modifier des types d'entites ».

### Task 11: Importer une image d'entite

**Files:**
- Modify: `editor/storage.py`, `editor/dialogs.py`, `editor/app.py`
- Test: `tests/test_editor_sprites.py`

**Interfaces:**
- Consumes: `EditorApp.ask_file`, `Storage.import_file`.
- Produces: `IMPORTS["sprites"]` (`assets/sprites`, `IMAGES`) ; `sheet_problem(width: int, height: int, sheet: dict) -> str | None`
  dans `storage.py` ; `EditorApp.ask_sprite(then: Callable[[str], None]) -> None` ; dialogue `ImportSprite`.

- [ ] **Step 1: Ecrire les tests**

```python
def test_sheet_problem():       # case plus grande que l'image ; 5 images de 48 dans 192 px ; zero ; correct -> None
def test_still_image(app):      # 64x96 : fiche {"name", "image", "frame_width": 64, "frame_height": 96,
                                # "animation_nb_frames": 1, "frame_duration": 0.15}
def test_sheet(app):            # 192x96, cases 48x48, 4 images, 0,2 s ; la premiere image s'affiche dans la fenetre
def test_same_name_twice(app):  # une autre image « mob.png » devient « mob-2 »
def test_not_an_image(app):     # message, aucun fichier cree
def test_cancel_copies_nothing(app)
def test_failed_sheet_leaves_no_image(app, monkeypatch)     # disque plein apres la copie
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer.** L'image est chargee par le moteur avant toute copie ; la copie n'a lieu qu'a la validation.
  Texte pour une planche : « Une ligne par mouvement (repos, marche, chute, saut…), une colonne par image. S'il
  manque des lignes, la premiere sert. » L'image est ensuite choisie pour l'entite ou le type en cours.
- [ ] **Step 4: Verifier** — tests verts, puis suite complete.
- [ ] **Step 5: Commit** — « Editeur : importer l'image d'une entite ».

### Task 12: Erreurs pendant la partie, parcours complet et mode d'emploi

**Files:**
- Modify: `editor/play.py`, `editor/app.py`, `README.md`, `tests/test_editor_journey.py`
- Test: `tests/test_editor_play.py`, `tests/test_editor_journey.py`

**Interfaces:**
- Consumes: `Level.ai_errors`, `Problem.entity`.
- Produces: `EditorApp.play_problems: list[Problem]`, ajoutes a la liste au retour de « Jouer », effaces a la modification
  suivante.

- [ ] **Step 1: Ecrire les tests**

```python
def test_ai_error_is_listed_after_play(app):   # « « Poursuivant » s'est arrete pendant la partie a cause d'une erreur. »
                                               # non bloquant ; le clic choisit l'entite ; disparait apres une modification
def test_journey_entities(app):
    # a la souris et au clavier : nouveau niveau, sol, nouveau type « Garde » depuis Patrouilleur, image importee,
    # glisse sur la carte, vitesse 120, deux points places avec ⌖, enregistrer, rouvrir, jouer 6 s :
    # l'entite a atteint les deux points a une tuile pres
def test_opening_and_saving_changes_nothing(app):   # niveau « Tests », deplacement annule : aucun fichier modifie
```

- [ ] **Step 2: Verifier l'echec.**
- [ ] **Step 3: Implementer**, puis completer la section « Level Editor » du README (en anglais, comme le reste).
- [ ] **Step 4: Verifier** — suite complete ; « Jouer » lance pour de vrai sur « Tests » par `Editeur.bat` (pas si un jeu
  est en plein ecran) ; captures 1280x720 et 1920x1080 envoyees a Franck.
- [ ] **Step 5: Commit** — « Editeur : erreurs d'IA apres la partie, parcours des entites, mode d'emploi ».

---

## Choix faits dans ce plan

- **Creer ou supprimer un type** ecrit tout de suite le fichier et ne s'annule pas (confirmation avant de supprimer).
  Modifier un type s'annule normalement.
- **Le joueur** se regle comme une entite (taille, poids, vitesse, pour ce niveau) ; son image reste fixee par le jeu.
- **Renommer un type** change le nom affiche, pas le fichier : les niveaux qui l'utilisent restent valides.
- **La force du saut** n'est pas reglable (absente de la conception) ; elle apparait dans « Avance ».
- **Deux defauts du jeu hors conception** sont corriges, car placer plusieurs entites les rend visibles : l'animation des
  images partagees et le gel au premier pas d'une entite qui ne saute pas.
- **Hors de cette etape :** modifier un comportement, blocs, modeles livres, dialogues (etape 3), cinematiques (etape 4).
