# Éditeur, étape 3 (Comportements et dialogues) — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** choisir un comportement parmi des modèles, le modifier avec des blocs en français, et écrire les dialogues,
sans ouvrir un fichier ni connaître le langage des scripts.

**Architecture :**
1. Côté jeu : le lecteur de scripts et les dialogues lancés par une entité sont corrigés (voir « Constats »), et un
   vocabulaire français est rangé à côté des registres IA.
2. Le texte `.ai` ou `.dlg` reste la seule source. Un document ouvert contient ce texte ; les blocs et les
   paragraphes en sont une vue, relue après chaque action. Une action modifie la vue, la réécrit en texte, et passe
   par l'historique : annulation, enregistrement, récupération et « Jouer » la couvrent sans cas particulier.
3. L'éditeur de blocs occupe la place de la carte : actions à gauche, comportement au centre, valeurs du bloc choisi à
   droite. L'onglet « Dialogues » suit la même disposition, avec l'aperçu dans la boîte du jeu.

**Tech stack :** Python 3.13, PyVkGame 0.4.1, PyAudioGame, pytest. Aucune nouvelle dépendance.

**Spec :** `docs/superpowers/specs/2026-12-21-editeur-niveaux-design.md` (étape 3 ; sections Comportements, Dialogues,
Problèmes). Les étapes 1 et 2 sont sur la branche `editeur-niveaux`.

## Constats qui fixent le plan (vérifiés le 2026-12-21 en exécutant le code)

- **Le « Sinon » d'un « Si » peut aller au mauvais bloc.** Un « Si » sans « Sinon », dernier d'un autre « Si », prend
  le `else:` de celui-ci : la ligne qui suit est alors exécutée dans le mauvais cas. Les blocs produiront souvent cette forme.
- `wait 1.0  # note` donne deux paramètres de trop à la commande. Un commentaire entre `page:` et `condition:`, ou entre
  `condition:` et `commands:`, fait perdre la page.
- `variable(x==-5)` est mal lu (tout devient le nom) ; `variable(x, ==, -5)` est bien lu. De même
  `component_value(A.b > 5)` est mal lu, `component_value(A.b, 5, >)` est bien lu.
- **Un dialogue lancé par une entité s'affiche deux fois** : la commande le remet dans la file au moment où elle apprend
  qu'il est fini. Avec deux entités, il s'affiche trois fois.
- **Un dialogue sans paragraphe**, ou qui commence par un choix, n'est jamais déclaré fini : aucun autre ne s'affiche
  ensuite. Un renvoi vers un dialogue absent lève `FileNotFoundError` en pleine partie.
- **Une longue ligne disparaît avant d'être écrite** : 1,6 s par ligne, 0,02 s par lettre, donc environ 80 lettres
  sur 200. Et la boîte n'affiche que 4 lignes : la suite est perdue sans bruit.
- `Storage.names("ai_script")` et `AssetsRegistry.list_assets` ne regardent pas les sous-dossiers :
  `templates/patrouille` peut servir de nom de script sans apparaître parmi ceux de l'utilisateur.
- `EditorModel.check_documents` ne rend que niveau, cartes et types : un script ouvert serait oublié par la récupération.

## Global Constraints

- Windows, Python 3.13, pas de nouvelle dépendance, pas de pygame. `pyvkgame` n'est importé ni dans `scenes`,
  `transitions`, `dialog`, `ecs_core`, `level`, ni dans `editor/` sauf `app.py`, `play.py` et `viewport.py`.
- `editor/blocks.py`, `speech.py`, `script_model.py`, comme `model.py`, `scripts.py`, `entity_rules.py`, `storage.py`,
  `validation.py` et `recovery.py`, n'importent ni fenêtre, ni GPU, ni `game_libs.ui`.
- Pas de nouvelle commande ni condition IA. Les formats `.ai` et `.dlg` ne changent pas.
- Un script ou un dialogue que l'éditeur ne peut pas réécrire à l'identique de sens s'ouvre en lecture seule, avec la
  ligne et la raison. **Il n'est jamais réécrit.** Un document non modifié n'est pas réécrit non plus.
- Un modèle livré (`assets/ai_scripts/templates/`) n'est jamais modifié ni supprimé par l'éditeur.
- Interface en français, sans nom interne, sauf catégorie « Avancé » et blocs inconnus. Code, docstrings et
  commentaires en anglais, avec l'en-tête de fichier du projet. Commits en français.
- Un geste ou un réglage vaut une annulation.
- Les tests n'écrivent jamais dans `assets/` ni `cache/` : `tmp_path` ou la fixture `app`.
- Ne jamais toucher ni committer : `assets/ai_scripts/example.ai`, le plan `…-bilan.md`, et les fichiers modifiés par
  l'autre session tant qu'elle ne les a pas enregistrés (`game.py`, `game_libs/managers/display.py`,
  `game_libs/rendering/gfx.py`, `game_libs/rendering/entity_renderer.py`, `tests/test_gameplay_scaling.py`).
  Toujours committer par chemin.
- Suite complète : `.venv/Scripts/python.exe -m pytest -q -m gpu` et `-m "not gpu"`, en parallèle.
  Référence avant travaux : 719 tests verts.

## Review Focus

1. **Script écrit ou abîmé à la main** (tabulations, ligne inconnue, bloc vide) : lecture seule avec la ligne et la
   raison, fichier intact même après « Enregistrer » (Tâches 4 et 8).
2. **Annuler, rétablir ou supprimer pendant qu'un bloc est choisi ou qu'un texte est en cours de saisie** : le bloc
   choisi n'en devient jamais un autre, la saisie n'est ni perdue ni mise ailleurs (Tâches 8, 9 et 11).
3. **Script ou dialogue partagé** par d'autres entités, types ou niveaux : le nombre est annoncé avant de modifier, et
   ce qui sert encore ne peut pas être supprimé (Tâches 6 et 7).
4. **Texte collé** depuis un traitement de texte (plusieurs lignes, apostrophes et espaces spéciales, guillemets),
   ou ligne qui ressemble à une balise : gardé, ou refusé avec la raison (Tâches 10 et 11).
5. **Valeur transformée en réglage** : les entités qui utilisent déjà le comportement font la même chose qu'avant
   (Tâches 5 et 9).

---

## Fichiers

| Fichier | Rôle |
|---|---|
| `game_libs/ecs_core/ai/components.py`, `runtime.py` | lecteur de scripts, commande `dialog` |
| `game_libs/managers/dialog.py`, `dialog/runtime.py`, `level_session.py` | dialogues joués une fois, jusqu'au bout |
| `game_libs/dialog/parser.py` | `parse_dialog_blocks` public |
| `game_libs/ecs_core/ai/vocabulary.py` (nouveau) | phrases françaises des commandes et conditions |
| `assets/ai_scripts/templates/*.ai` (nouveaux) | cinq modèles |
| `editor/blocks.py` (nouveau) | lire, écrire et modifier un script |
| `editor/speech.py` (nouveau) | lire et écrire un fichier de dialogues (`dialogs.py` = fenêtres de l'éditeur) |
| `editor/script_model.py` (nouveau) | documents scripts et dialogues, usages, copies ; hérité par `EditorModel` |
| `editor/block_panels.py`, `block_settings.py` (nouveaux) | centre et gauche ; panneau de droite |
| `editor/speech_panels.py` (nouveau) | onglet « Dialogues » |
| `game_libs/ui/text_area.py` (nouveau) | texte sur plusieurs lignes |
| `editor/model.py`, `entity_model.py`, `recovery.py`, `play.py`, `scripts.py`, `validation.py`, `app.py`, `panels.py`, `entity_settings.py` | raccords |

---

### Task 1: Lecture fidèle des scripts par le jeu

**Files:**
- Modify: `game_libs/ecs_core/ai/components.py`
- Test: `tests/test_ai.py`

**Interfaces:**
- Produces: `parse_ai_script(script: str) -> dict`, `parse_condition`, `parse_command` inchangés de signature.

- [ ] **Step 1: Écrire les tests**

```python
def test_else_belongs_to_the_if_of_its_column():
    # if A(): / if B(): / jump / else: / idle     (else au niveau de A)
    outer = parse(...)["pages"][0]["commands"][0]["kargs"]
    assert outer["then"] == [if_block(B, then=[JUMP], otherwise=[])]
    assert outer["otherwise"] == [IDLE]
def test_else_of_the_inner_if():               # else au niveau de B : reste à B
def test_comment_at_the_end_of_a_line():       # "wait 1.0  # note" -> {"duration": 1.0} ; aussi condition et if
def test_comments_between_the_parts_of_a_page():       # après page:, après condition: -> page complète
def test_negative_value_in_a_condition():      # variable(x==-5) -> name "x", "==", -5 ; aussi x == -1.5
def test_scripts_of_the_project_mean_the_same():       # structure figée de patrol et dialog_trigger
```

- [ ] **Step 2: Vérifier l'échec** — `pytest tests/test_ai.py -q` : les cinq premiers échouent, le dernier passe.
- [ ] **Step 3: Implémenter.** Un `else:` n'est pris que si son retrait est celui du `if`. Hors du bloc `args`, tout ce
  qui suit une espace et `#` est ignoré. Les nombres acceptent un signe `-`.
- [ ] **Step 4: Vérifier** — `pytest tests/test_ai.py tests/test_editor_scripts.py -q`, puis suite complète.
- [ ] **Step 5: Commit** — « IA : sinon rattaché au bon si, commentaires et nombres négatifs ».

### Task 2: Un dialogue lancé s'affiche une fois, jusqu'au bout

**Files:**
- Modify: `game_libs/managers/dialog.py`, `game_libs/ecs_core/ai/runtime.py`, `game_libs/dialog/runtime.py`,
  `game_libs/level_session.py`
- Test: `tests/test_dialog_play.py` (nouveau)

**Interfaces:**
- Produces: `DialogManager.finished(name: str) -> int` (nombre de fois terminé, remis à zéro par `clear()`), qui
  remplace `is_done` ; `DialogRuntime.for_game() -> DialogRuntime` (police et marges du jeu, aussi pour l'aperçu) ;
  `DialogRuntime.render(gfx, size: tuple[int, int] | None = None)` ; `DialogRuntime.rows(lines: list[str]) -> int`
  (lignes affichées en 1920x1080 après retour à la ligne).

- [ ] **Step 1: Écrire les tests** (`LevelSession` avec un niveau en mémoire, comme `tests/test_editor_play.py`)

```python
def test_dialog_is_shown_once():               # une action dialog puis idle : un seul affichage
def test_two_entities_wait_for_the_same_dialog():      # un affichage, les deux continuent
def test_dialog_run_again_later():             # la seconde fois attend la fin, comme la première
def test_page_left_during_a_dialog():          # l'entité y revient : le dialogue se rejoue en entier
def test_empty_dialog_does_not_block_the_next_one()    # aussi : dialogue qui commence par un choix
def test_missing_goto_ends_the_dialog():       # erreur dans le journal, la partie et le script continuent
def test_long_line_is_typed_to_its_end():      # 200 lettres : toutes affichées avant la fin
def test_dialogs_of_the_project_keep_their_pace():     # durées de Lorem et Main inchangées
```

- [ ] **Step 2: Vérifier l'échec** — `pytest tests/test_dialog_play.py -q`.
- [ ] **Step 3: Implémenter.** `ai_dialog` met en file une fois, retient `finished(name)` dans `_cmd_state["dialog"]`, et
  finit quand ce nombre a augmenté. Un dialogue inactif dès son départ est déclaré fini aussitôt. `OSError` et
  `ValueError` pendant `update` terminent le dialogue. Durée d'un paragraphe :
  `max(1.6 * lignes, 0.02 * lettres + 0.5)` secondes.
- [ ] **Step 4: Vérifier** — tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « Dialogues : un seul affichage, texte montré en entier ».

### Task 3: Vocabulaire français

**Files:**
- Create: `game_libs/ecs_core/ai/vocabulary.py`
- Test: `tests/test_ai_vocabulary.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class Param:
    label: str                  # "Durée"
    kind: str                   # voir ci-dessous
    default: object = None      # valeur d'un bloc neuf ; None : à remplir
    unit: str = ""
    lo: float = 0
    hi: float = 100000
    choices: tuple[tuple[object, str], ...] = ()       # (valeur, texte)

@dataclass(frozen=True)
class Phrase:
    name: str                   # commande ou condition du registre
    text: str                   # "Attendre {duration}"
    category: str
    params: dict[str, Param]    # un paramètre absent d'ici mais présent dans un script est montré sous « Avancé »
    fixed: dict[str, object]    # paramètres qui distinguent ce bloc d'un autre de même nom
    offered: bool = True        # proposé dans la palette

COMMANDS: tuple[Phrase, ...]
CONDITIONS: tuple[Phrase, ...]
def phrase_of(name: str, params: dict, phrases: tuple[Phrase, ...]) -> Phrase | None      # `fixed` le plus précis d'abord
```

  `kind` : `number`, `whole`, `point` (rangé sous `target`, il prend aussi `y`), `sound`, `dialog`, `variable`, `operator`, `choice`,
  `text`, `value` (nombre, oui/non ou mot), `action` (cible de `jump_to`).

- [ ] **Step 1: Écrire les tests**

```python
def test_every_command_and_condition_has_words():      # registres == noms du vocabulaire, sauf "if"
def test_params_exist_in_the_registry():       # aucun paramètre inventé, valeurs de `fixed` comprises
def test_every_param_is_in_the_sentence():     # {duration} présent dans text, et l'inverse
def test_no_internal_name_outside_advanced()
def test_most_precise_phrase():                # variable(move_failed==True) -> « il n'a pas pu arriver »
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Écrire la table.** Textes à reprendre tels quels :

| Bloc | Phrase | Catégorie | Valeurs |
|---|---|---|---|
| `move_to`, `target="player"` | Aller vers le joueur | Déplacement | |
| `move_to x y` | Aller à {target} | Déplacement | point |
| `move_to_player` | Aller vers le joueur (non proposé) | Déplacement | |
| `move_left` / `move_right` | Aller à gauche / à droite de {distance} | Déplacement | 48 px |
| `jump` | Sauter et attendre l'atterrissage | Déplacement | |
| `initiate_jump` | Sauter sans attendre | Déplacement | |
| `wait` | Attendre {duration} | Temps | 1 s |
| `idle` | Ne rien faire | Temps | |
| `dialog` | Dire {name} et attendre la fin | Paroles et sons | dialogue |
| `play_sound` | Jouer le son {name} | Paroles et sons | son |
| `set_variable` | Retenir {name} = {value} | Mémoire | variable, valeur (oui) |
| `change_state` | {value} l'état {flag} | Avancé | ajouter / retirer |
| `jump_to` | Reprendre à l'action {commandline} | Avancé | action |
| `True` / `False` | toujours / jamais | Général | |
| `distance_to_player` `<` | le joueur est à moins de {distance} | Joueur | 200 px |
| `distance_to_player` `>` | le joueur est à plus de {distance} | Joueur | 200 px |
| `distance_to_player`, autre | la distance du joueur est {operator} {distance} (non proposé) | Joueur | |
| `line_of_sight` | je vois le joueur | Joueur | |
| `collision_at` | je touche {direction} | Décor | un mur à gauche / à droite, le plafond, le sol |
| `variable`, `move_failed == True` | je n'ai pas pu arriver | Déplacement | |
| `variable` | {name} {operator} {value} | Mémoire | |
| `not` / `and` / `or` | non : / toutes à la fois : / au moins une : | Général | |
| `has_flag`, `has_component`, `component_value` | l'état {flag} est actif ; possède {component_name} ; {component_path} {operator} {expected_value} | Avancé | |

  Opérateurs : est égal à, est différent de, est plus petit que, est au plus, est plus grand que, est au moins.
  `flag` propose les noms d'`EntityState`.
- [ ] **Step 4: Vérifier** — tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « IA : vocabulaire français des actions et conditions ».

### Task 4: Du texte aux blocs, et retour

**Files:**
- Create: `editor/blocks.py`
- Test: `tests/test_editor_blocks.py`

**Interfaces:**
- Consumes: Tâches 1 et 3.
- Produces:

```python
@dataclass(eq=False)                    # un bloc est lui-même, pas son contenu
class Condition: type: str; params: dict; inner: list[Condition]
@dataclass(eq=False)
class Block:
    cmd: str; params: dict; comment: str = ""
    condition: Condition | None = None                 # seulement pour "if"
    then: list[Block]; otherwise: list[Block]
    target: Block | None = None                        # seulement pour "jump_to" : la cible suit son bloc
@dataclass(eq=False)
class Situation: condition: Condition; blocks: list[Block]; comment: str = ""
@dataclass
class Arg: name: str; type: str; default: str | None; doc: str; comment: str = ""
@dataclass(eq=False)
class Script: head: str; args: list[Arg]; situations: list[Situation]; tail: str = ""

class Unreadable(Exception): line: int; reason: str
class Unwritable(Exception)             # message montrable tel quel
def read(text: str) -> Script           # lève Unreadable
def write(script: Script) -> str        # lève Unwritable
def literal(value: object) -> str       # texte d'une valeur dans le langage, lève Unwritable
def title(text: str) -> str | None      # première ligne de commentaire du fichier
```

- [ ] **Step 1: Écrire les tests**

```python
@pytest.mark.parametrize("path", every_ai_file())      # assets et modèles
def test_reading_and_writing_keeps_the_meaning(path):  # parse_ai_script identique ; write(read(t)) stable
def test_random_scripts():                     # 300 scripts tirés avec une graine fixe, « Si » imbriqués sur 4 niveaux
def test_comments_stay_with_their_block():     # au-dessus, en fin de ligne, en tête, avant page:, dans args, en fin de fichier
def test_jump_target():                        # jump_to 2 -> le troisième bloc de la page ; hors page : nombre gardé
def test_unknown_command_is_kept():            # "teleport 4 5" reste tel quel
@pytest.mark.parametrize("text, line, reason", [
    # tabulation ; ligne inconnue ; ligne d'args illisible ; page sans condition ou sans commands ;
    # condition illisible ; retrait inattendu ; mauvais nombre de paramètres ; deux blocs args
])
def test_unreadable(text, line, reason)
@pytest.mark.parametrize("value", ["", "La fin", "a#b", "a,b", "(x)", nan, inf])
def test_value_the_language_cannot_write(value)        # Unwritable
def test_numbers():                            # -5, 0.00001, 1.0 (reste à virgule), 200 ; aller-retour exact
def test_word_that_reads_as_something_else():  # "12", "true", "1_0" pour un nom : Unwritable
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Lecteur propre, ligne par ligne, qui consomme chaque ligne ou lève `Unreadable` ; les
  conditions et commandes passent par `parse_condition` et `parse_command`. Garde-fou des deux côtés : `read` compare
  `parse_ai_script(write(script))` à `parse_ai_script(text)`, et `write` relit ce qu'il a écrit ; une différence lève
  `Unreadable` ou `Unwritable`. Écriture : 4 espaces, une ligne vide entre les pages, forme à virgules pour
  `component_value` et pour ce que la forme courte ne sait pas dire, nombres sans exposant.
- [ ] **Step 4: Vérifier** — tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : lire et écrire un comportement en blocs ».

### Task 5: Modifier les blocs

**Files:**
- Modify: `editor/blocks.py`
- Test: `tests/test_editor_block_edits.py`

**Interfaces:**
- Produces (chaque fonction modifie le `Script` reçu ; l'appelant a relu le texte juste avant) :

```python
Path = tuple[int | str, ...]    # (situation, rang, "then" | "otherwise", rang, ...) ; (situation,) pour une situation
def at(script: Script, path: Path) -> Situation | Block | None
def new_block(phrase: Phrase) -> Block                         # valeurs par défaut
def insert(script: Script, path: Path, blocks: list[Block]) -> Path        # avant ce qui est à path
def remove(script: Script, path: Path) -> None
def move(script: Script, source: Path, target: Path) -> Path | None        # None : dans lui-même
def copy(item: Block | Situation) -> Block | Situation
def add_situation / move_situation(script, index, to)
def make_setting(script: Script, item: Block | Condition, names: tuple[str, ...], label: str) -> None
def fix_setting(script: Script, name: str) -> None             # chaque usage reprend la valeur par défaut
def variables(script: Script) -> list[str]
```

- [ ] **Step 1: Écrire les tests**

```python
def test_move_into_a_branch / test_move_down_in_the_same_list / test_cannot_go_into_itself
def test_jump_follows_its_block():             # réordonner, insérer avant : la cible reste la même action
def test_removed_jump_target():                # le saut vise l'action suivante, sinon la première
def test_jump_goes_to_another_situation():     # il vise la première action de sa nouvelle situation
def test_copy_with_inner_blocks():             # aucune partie commune avec l'original
def test_value_becomes_a_setting():            # « Durée d'attente » -> duree_d_attente: float = 1.0  # Durée d'attente
def test_point_becomes_two_settings():         # point_a_x, point_a_y ; scripts.points() rend « Point A »
def test_setting_name_already_taken():         # suffixe _2
def test_setting_keeps_the_behaviour():        # décodé sans args, le script est le même qu'avant
def test_fix_setting():                        # sans valeur par défaut : Unwritable avec la raison
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Type du réglage d'après le `kind` : `number` → `float`, `whole` et `point` → `int`,
  `dialog` → `dialog`, `sound` → `sound`, oui/non → `bool`, reste → `str`. Le langage accepte déjà n'importe quel mot
  comme type et lit les inconnus comme du texte.
- [ ] **Step 4: Vérifier** — tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : déplacer, copier et régler les blocs ».

### Task 6: Scripts et dialogues parmi les documents

**Files:**
- Create: `editor/script_model.py`
- Modify: `editor/model.py`, `editor/entity_model.py`, `editor/recovery.py`, `editor/play.py`, `editor/storage.py`,
  `editor/validation.py`, `editor/entity_settings.py`, `editor/entity_tools.py`, `editor/app.py`
- Test: `tests/test_editor_script_model.py`

**Interfaces:**
- Produces, dans `ScriptActions`, hérité par `EditorModel` :
  - `text(kind: str, name: str) -> str` : document ouvert, sinon fichier. **Seul chemin de lecture** d'un script ou d'un
    dialogue dans `editor/`.
  - `set_text(kind: str, name: str, text: str, label: str) -> None` : ouvre le document au besoin ; `Change("script")` ou
    `Change("dialog")`. Refuse un nom `templates/…`.
  - `create_text(kind: str, name: str, text: str) -> None`, `delete_text(kind: str, name: str) -> None` : écrits aussitôt.
  - `script_uses(name: str) -> dict[str, int]` : entités par niveau dont c'est le comportement effectif, niveau ouvert et
    types ouverts compris ; `script_types(name: str) -> list[str]`.
  - `dialog_uses(name: str) -> list[str]` : comportements, entités, types et dialogues qui le citent, prêts à afficher.
  - `Storage.templates() -> list[str]` (`templates/…`) ; `check_word(name: str) -> str | None` dans `storage.py` : nom que
    le langage sait écrire (ni espace, ni `# , ( ) $ "`, ni nombre, ni oui/non).

- [ ] **Step 1: Écrire les tests**

```python
def test_text_not_saved_is_used_everywhere(model):     # réglages, points, problèmes d'une entité
def test_undo_save_and_change_outside(model)
def test_recovery_keeps_scripts_and_dialogs(model)     # copie de secours puis reprise
def test_save_as_keeps_them_shared(model)
def test_play_uses_the_text_not_saved(app)
def test_level_is_drawn_with_a_script_not_saved(app)
def test_uses_across_levels_and_types(tmp_path)
def test_what_is_used_cannot_be_deleted(model)         # y compris par la version enregistrée du niveau ouvert
def test_template_is_never_written(model)
def test_check_word()                          # "la_fin", "Garde-1" acceptés ; "La fin", "12", "true", "a#b" refusés
def test_opening_a_level_forgets_the_documents_of_the_other_one(model)
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** `check_documents` rend aussi scripts et dialogues, vérifiés (`{"text": str}`). « Jouer » et
  `reload_level` donnent le texte, pas le dictionnaire, à `AssetsRegistry.set_memory`. `Change("script")` et
  `Change("dialog")` relancent les vérifications sans reconstruire le niveau.
- [ ] **Step 4: Vérifier** — `grep` : plus aucun `read("ai_script"` ni `read("dialog"` hors de `script_model.py` et de la
  validation des fichiers fermés ; tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : comportements et dialogues parmi les documents ouverts ».

### Task 7: Modèles et choix d'un comportement

**Files:**
- Create: `assets/ai_scripts/templates/patrouille.ai`, `poursuite.ai`, `garde.ai`, `parole.ai`, `saut.ai`
- Modify: `editor/entity_settings.py`, `editor/scripts.py`, `editor/app.py`
- Test: `tests/test_editor_templates.py`

**Interfaces:**
- Consumes: Tâche 6, `blocks.title`.
- Produces: `EditorApp.script_label(name: str) -> str` (titre du modèle, sinon nom du fichier) ;
  `EditorApp.ask_edit_script(target: Target) -> None` ; `EditorApp.open_script(name: str) -> None`.

| Modèle (première ligne du fichier) | Situations | Réglages |
|---|---|---|
| Immobile | aucun fichier : le choix « Aucun » actuel, renommé | |
| Patrouille entre deux points | toujours : aller à A, attendre, aller à B, attendre | Point A, Point B, Pause = 1.0 |
| Poursuit le joueur | joueur à moins de : aller vers le joueur | Distance = 400 |
| Garde | joueur à moins de : aller vers le joueur ; sinon : patrouille | Point A, Point B, Distance = 200, Pause = 1.0 |
| Parle quand le joueur approche | toujours : si le joueur est à moins de : si déjà dit, ne rien faire, sinon le dire et le retenir ; sinon oublier | Dialogue, Distance = 200 |
| Saute sur place | toujours : sauter, attendre | Pause = 1.0 |

- [ ] **Step 1: Écrire les tests**

```python
@pytest.mark.parametrize("template", TEMPLATES)
def test_template_in_a_real_game(template):    # 10 s de partie, 20 pas par seconde, aucune erreur d'IA
    # patrouille : atteint A et B ; poursuite : rejoint le joueur, immobile s'il est loin ; garde : les deux ;
    # parole : un dialogue par approche ; saut : au moins trois sauts
def test_list_of_behaviours(app):              # « Immobile », les modèles, puis les scripts du projet, séparés
def test_points_without_value_block_the_game(app):     # « Donnez une valeur à « Point A » pour « Garde ». »
def test_dialog_setting_is_a_list(app):        # aussi sound, avec écoute
def test_edit_shared_script(app):
    # « 3 entités l'utilisent (Tests, Caves). » [Pour toutes] [Pour celle-ci seulement] [Annuler]
def test_edit_for_one_makes_a_copy(app):       # réglages gardés, original intact, une annulation rend l'ancien
def test_script_of_one_entity_opens_at_once(app)
def test_template_is_copied(app):              # nom demandé, prérempli
def test_edit_from_a_type(app):                # « Pour ce type seulement »
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Bouton « Modifier les actions… » sous le choix du comportement. La copie est nommée d'après
  le titre du modèle, comme un nouveau type.
- [ ] **Step 4: Vérifier** — tests verts, captures 1280x720 du panneau, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : modèles de comportement ».

### Task 8: L'éditeur de blocs

**Files:**
- Create: `editor/block_panels.py`
- Modify: `editor/app.py`, `editor/panels.py`
- Test: `tests/test_editor_block_panels.py`

**Interfaces:**
- Consumes: Tâches 3 à 6, `drag_source`, `drop_target`, `scroll_area`.
- Produces: `EditorApp.script: str | None` (ouvert dans l'éditeur de blocs) ; `EditorApp.block: Path | None` ;
  `EditorApp.close_script() -> None` ; `EditorApp.edit_blocks(label: str, action: Callable[[Script], Path | None]) -> None`
  (relit, modifie, réécrit, choisit le bloc rendu ; `Unwritable` devient un message) ;
  `block_panels.palette(app, rect)`, `block_panels.script_view(app, rect)`.

```
┌ Actions ─────┬ Garde — 3 entités ── [Voir le texte] [Fermer] ┬ Attendre ───────┐
│ Déplacement  │ Quand le joueur est à moins de 200 px   ↑ ↓   │ Durée           │
│  Aller vers… │   1  Aller vers le joueur                     │ [1,0] s     [⚙] │
│ Temps        │ Sinon, toujours                         ↑ ↓   │                 │
│  Attendre    │   1  Aller à « Point A »                      │ Note            │
│ …            │   2  Attendre « Pause »               ◀       │ [            ]  │
│ Situations   │   3  Si je vois le joueur                     │ [Dupliquer]     │
│  + Quand…    │        Jouer le son JUMP                      │ [Supprimer]     │
│              │      Sinon                                    │                 │
└──────────────┴───────────────────────────────────────────────┴─────────────────┘
```

- [ ] **Step 1: Écrire les tests**

```python
def test_sentences(app):                       # « Attendre 1 s » ; réglage : « Attendre « Pause » » ; à remplir : …
def test_drag_an_action_from_the_palette(app)  # entre deux blocs, dans un « Si » vide, à la fin
def test_drag_a_block(app):                    # dans une branche ; un « Si » emmène son contenu ; une annulation
def test_click_adds_after_the_selection(app):  # clic sur une action de la palette
def test_keys(app):                            # Suppr, Ctrl+C, X, V, D, Échap ; les entités choisies ne bougent pas
def test_selection_after_undo(app):            # bloc disparu ou changé de place : plus rien de choisi, ou le même
def test_situations(app):                      # ajouter, monter, descendre, supprimer ; la dernière reste
def test_unreadable_script_is_text(app):       # ligne en rouge, raison, aucun bouton de modification
def test_unknown_command_is_a_plain_block(app)
def test_back_to_the_map(app):                 # vue, onglet et entité choisie intacts
def test_play_from_the_blocks(app):            # F5, puis Échap : retour aux blocs
def test_large_script(app):                    # 200 blocs, 1280x720 : moins de 16 ms par image (budget, à lancer seul)
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Le `Script` lu est gardé tant que le texte ne change pas ; seules les lignes visibles sont
  dessinées. Trait vert à l'endroit du dépôt ; la liste défile quand on glisse près d'un bord. Copier garde les blocs
  d'un comportement à l'autre. Raccourcis des outils de décor inactifs tant que les blocs sont ouverts.
- [ ] **Step 4: Vérifier** — tests verts, captures 1280x720 et 1920x1080 regardées, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : comportements en blocs ».

### Task 9: Valeurs, conditions et réglages d'un bloc

**Files:**
- Create: `editor/block_settings.py`
- Modify: `editor/app.py`, `editor/entity_tools.py`, `editor/panels.py`
- Test: `tests/test_editor_block_settings.py`

**Interfaces:**
- Consumes: Tâches 5 et 8, `ask_sound`, `listen`.
- Produces: `block_settings.block_panel(app: EditorApp, rect: Rect) -> None` ; `EditorApp.pick_point(then:
  Callable[[int, int], None]) -> None` (montre la carte jusqu'au prochain clic ou Échap, puis revient aux blocs).

- [ ] **Step 1: Écrire les tests**

```python
@pytest.mark.parametrize("kind", KINDS)
def test_field_of_each_kind(app, kind):        # saisie, texte .ai obtenu, une annulation
def test_pick_a_point(app):                    # ⌖ : la carte apparaît, clic, retour aux blocs ; Échap ne change rien
def test_condition(app):                       # changer de phrase garde les valeurs communes ; « non »
def test_conditions_together(app):             # « + condition » : toutes à la fois / au moins une ; en retirer
def test_nested_conditions_are_editable(app):  # and(a, or(b, not(c)))
def test_value_becomes_a_setting(app):         # ⚙, nom demandé ; il apparaît chez chaque entité, même comportement
def test_setting_becomes_a_value(app)
def test_settings_of_the_script(app):          # rien de choisi : nom affiché, valeur par défaut, supprimer s'il ne sert plus
def test_new_variable(app):                    # liste des noms déjà retenus, ou « Nouveau nom… » (check_word)
def test_dialogs_offered(app):                 # sans choix, au nom de leur fichier, que le langage sait écrire
def test_refused_value(app):                   # dialogue « La fin » : message, rien ne change
def test_action_of_a_jump(app):                # liste « 2. Attendre 1 s » de la même situation
def test_note(app):                            # commentaire sur plusieurs lignes
def test_undo_while_typing(app):               # Ctrl+S et F5 depuis un champ : la saisie est prise en compte
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Rien de choisi : nom, nombre d'entités, réglages du comportement, « Supprimer le
  comportement… » (gris tant qu'il sert, usages en infobulle). `SOUNDS` et `listen` acceptent aussi les effets (`se`). Un
  point sans valeur, ou dont la carte montrée est celle d'un fond, ramène à la carte du niveau.
- [ ] **Step 4: Vérifier** — tests verts, captures, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : valeurs, conditions et réglages des blocs ».

### Task 10: Fichiers de dialogues et texte sur plusieurs lignes

**Files:**
- Create: `editor/speech.py`, `game_libs/ui/text_area.py`
- Modify: `game_libs/dialog/parser.py`, `game_libs/ui/__init__.py`, `game_libs/ui/widgets.py`
- Test: `tests/test_editor_speech.py`, `tests/test_ui_text_area.py`

**Interfaces:**
- Produces:

```python
# parser.py
def parse_dialog_blocks(content: str) -> dict[str, list[Block]]        # parse_dialogs l'utilise ; nom en double : ValueError
# speech.py
@dataclass
class Speech: name: str; paragraphs: list[str]; goto: str | None; blocks: list | None      # blocks : avec un choix, lecture seule
def read(text: str) -> list[Speech]                  # lève blocks.Unreadable
def write(speeches: list[Speech]) -> str             # lève blocks.Unwritable
def loops(name: str, find: Callable[[str], Speech | None]) -> bool     # les renvois reviennent à leur départ
# text_area.py
def text_area(ui: Ui, id: str, rect: Rect, value: str) -> str | None   # rend le texte quand on quitte le champ
def text_height(text: str, width: float) -> float
```

- [ ] **Step 1: Écrire les tests**

```python
def test_reading_and_writing_keeps_the_meaning()       # Lorem, Main (choix compris) ; stable
def test_edit_beside_a_dialog_with_a_choice()          # l'autre dialogue du fichier reste le même
def test_text_after_a_goto_is_not_lost()               # lecture seule : le jeu ne l'affiche jamais
def test_line_that_looks_like_the_end():               # "</paragraph>" seul sur une ligne : Unwritable
def test_loops()                                       # A -> A, A -> B -> A, A -> B
def test_area_types_lines(ui):                         # Entrée : nouvelle ligne ; Ctrl+Entrée, Tab, clic dehors : valide ; Échap rend l'ancien
def test_area_moves(ui):                               # haut, bas, début, fin, clic, sélection sur deux lignes
def test_paste_lines(ui):                              # retours Windows, tabulations et espaces insécables -> espaces
def test_long_line_wraps(ui)
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** `text_area` réutilise `_Edit`. Le jeu enlève les espaces au bord de chaque ligne : `write`
  aussi. Une ligne vide dans un paragraphe reste une ligne vide.
- [ ] **Step 4: Vérifier** — tests verts, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : fichiers de dialogues, saisie sur plusieurs lignes ».

### Task 11: Onglet « Dialogues »

**Files:**
- Create: `editor/speech_panels.py`
- Modify: `editor/panels.py`, `editor/app.py`
- Test: `tests/test_editor_speech_panels.py`

**Interfaces:**
- Consumes: Tâches 2, 6 et 10.
- Produces: onglet `"dialogs"` de `TABS` ; `EditorApp.speech: tuple[str, str] | None` (fichier, dialogue) ;
  `EditorApp.open_speech(file: str, name: str | None = None) -> None` ; `EditorApp.ask_new_dialog(then: Callable[[str],
  None] | None = None) -> None` (aussi « Nouveau dialogue… » dans le champ `dialog` d'un bloc ou d'un réglage).

- [ ] **Step 1: Écrire les tests**

```python
def test_list(app):                            # fichiers ; Main montre ses trois dialogues
def test_new_dialog(app):                      # « La fin » refusé avec la raison ; « la_fin » créé, champ prêt
def test_edit_paragraphs(app):                 # texte, ajouter, monter, descendre, supprimer ; une annulation chacun
def test_goto(app):                            # « Puis : fin » ou un autre dialogue
def test_dialog_with_a_choice_is_read_only(app):       # tout est visible, choix et réponses compris
def test_overflow_is_shown(app):               # 5 lignes affichées : « Ce texte dépasse : 4 lignes au plus. »
def test_preview_is_the_box_of_the_game(app):  # mêmes pixels que LevelSession en 1920x1080 avant réduction
def test_preview_plays(app):                   # [Lire] tape le texte au rythme du jeu
def test_dialog_in_use_cannot_be_deleted(app)  # usages en infobulle
def test_undo_while_typing(app)
def test_tabs_fit(app):                        # quatre onglets lisibles en 1280x720
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Onglets de largeur proportionnelle à leur texte. Centre : paragraphes, puis « Puis », puis
  l'aperçu en bas, dessiné par `DialogRuntime.for_game()` dans une texture 1920x1080 dont on réduit la boîte. Droite :
  usages, « Dupliquer », « Supprimer… ». Nom d'un dialogue créé : celui de son fichier.
- [ ] **Step 4: Vérifier** — tests verts, captures 1280x720 et 1920x1080, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : onglet des dialogues ».

### Task 12: Problèmes des comportements et des dialogues

**Files:**
- Modify: `editor/validation.py`, `editor/scripts.py`, `editor/app.py`
- Test: `tests/test_editor_validation.py`

**Interfaces:**
- Consumes: Tâches 4, 6 et 10.
- Produces: `Problem.script: tuple[str, Path] | None`, `Problem.dialog: tuple[str, str] | None` ; le clic ouvre le bloc ou
  le dialogue.

- [ ] **Step 1: Écrire les tests**, un par ligne :

| Cas | Bloquant | Message |
|---|---|---|
| situation après « toujours » | non | « Dans « Garde », une situation placée après « toujours » ne servira jamais. » |
| bloc sans valeur (dialogue, son, point) | oui | « Dans « Garde », « Dire … » attend une valeur. » |
| script en lecture seule, utilisé | oui si le jeu ne peut pas le lire, sinon rien | « Le comportement « X » est illisible à la ligne 12 : … » |
| dialogue avec choix lancé par un script | non | « Le dialogue « Main » contient un choix : il s'arrêtera là, en attendant les cinématiques. » |
| renvoi vers un dialogue absent | oui | « Le dialogue « A » renvoie vers « B », introuvable. » |
| renvois en boucle | non | « Le dialogue « A » recommence sans fin. » |
| paragraphe de plus de 4 lignes | non | « Un texte du dialogue « A » dépasse de la boîte. » |
| dialogue sans texte | non | « Le dialogue « A » est vide. » |

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Implémenter.** Seuls comptent les comportements utilisés dans le niveau, celui qui est ouvert, et les
  dialogues qu'ils lancent. Le nombre de lignes vient d'une fonction reçue par `check` (`rows`), pour garder
  `validation.py` sans fenêtre ; sans elle, on ne compte que les lignes écrites. Chaque problème de comportement
  reste attaché à son entité.
- [ ] **Step 4: Vérifier** — aucun problème bloquant nouveau sur les niveaux existants, puis suite complète.
- [ ] **Step 5: Commit** — « Éditeur : problèmes des comportements et des dialogues ».

### Task 13: Parcours complet et mode d'emploi

**Files:**
- Modify: `README.md`, `tests/test_editor_journey.py`

- [ ] **Step 1: Écrire les tests**

```python
def test_journey_behaviour(app):
    # à la souris et au clavier, depuis rien : niveau, sol, type « Garde », modèle « Garde » et ses deux points,
    # « Modifier les actions… » en copie, ajout de « Dire » avec un dialogue créé sur place, enregistrer, rouvrir,
    # jouer 10 s : il patrouille, poursuit le joueur approché, et le dialogue s'affiche une fois
def test_opening_and_saving_changes_nothing(app):      # chaque .ai et .dlg ouvert, modifié, annulé : fichiers intacts
def test_same_run_in_the_game_and_in_play(app):        # mêmes touches : même trajectoire, script modifié compris
```

- [ ] **Step 2: Vérifier l'échec.**
- [ ] **Step 3: Corriger ce que le parcours révèle**, puis compléter la section « Level Editor » du README (en anglais).
- [ ] **Step 4: Vérifier** — suite complète ; partie réelle de 10 s sur « Tests » en fenêtre cachée ; captures envoyées à
  Franck. Ensuite, à faire par Franck : le scénario de l'objectif 1, par une personne qui n'a pas vu le code.
- [ ] **Step 5: Commit** — « Éditeur : parcours des comportements et des dialogues, mode d'emploi ».

---

## Choix faits dans ce plan

- **Quatre défauts du jeu sont corrigés**, hors conception, car les blocs et les dialogues les rendraient visibles :
  « Sinon » mal rattaché, dialogue affiché deux fois, dialogue vide qui bloque les suivants, longue ligne coupée. Le
  rythme des dialogues actuels ne change pas.
- **Les blocs remplacent la carte à l'écran** au lieu d'une fenêtre par-dessus ; ⌖ montre la carte le temps d'un clic.
- **Les valeurs se règlent à droite**, pas dans la phrase : elle reste lisible en 1280x720, même très imbriquée.
- **Un modèle peut être utilisé tel quel**, avec ses réglages ; il n'est copié que si on modifie ses actions. Ses points
  sont à placer : « Jouer » le demande.
- **Créer, copier ou supprimer** un comportement ou un dialogue écrit aussitôt le fichier et ne s'annule pas, comme pour
  les types. Modifier s'annule.
- **Pas d'espace dans le nom d'un dialogue** (« la_fin ») : le langage ne sait pas l'écrire, et il ne change pas.
- **Pas de renommage** d'un comportement ou d'un dialogue dans cette étape : dupliquer puis supprimer.
- **Un dialogue rangé dans un fichier à plusieurs** (`YesPath` dans `Main.dlg`) est modifiable, mais seul celui qui porte
  le nom du fichier est proposé aux comportements : le jeu ne sait pas lancer les autres.
- **Hors de cette étape :** jouer les choix et les cinématiques (étape 4).
