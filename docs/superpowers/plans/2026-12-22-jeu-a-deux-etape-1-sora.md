# Jeu a deux, etape 1 : deux joueurs dans une partie Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sora devient jouable : F2 passe de Kael a Sora en solo, et la partie accepte deux jeux de touches a la fois, pret pour le reseau.

**Architecture:** Un module sans fenetre, `game_libs/partner.py`, sait trouver, creer, prendre et rendre Sora. Qui dirige Sora se lit dans le niveau lui-meme (`Controlled.source == "partner"`), donc rien n'est a resynchroniser quand on change de niveau. `LevelSession` donne ses touches a chacun ; le solo et le jeu a deux ne different que par la provenance de ces touches, la camera et la limite de l'image.

**Tech Stack:** Python 3.13, PyVkGame, pytest. Aucune nouvelle dependance.

**Spec:** `docs/superpowers/specs/2026-12-22-jeu-a-deux-design.md` (sections « Les deux joueurs dans la partie » et « Le mode solo de test », etape 1 du decoupage). Les etapes 2 (liaison) et 3 (parcours complet) auront chacune leur plan.

## Constats qui fixent le plan (verifies le 2026-12-22)

- `Controlled.source` vaut deja `"player"` ou `"ai"` ; `player_control_system` agit sur les deux de la meme facon.
- `EntityData` ne garde pas le type (blueprint) de l'entite : il faut l'ajouter pour reconnaitre un `Acolyte`.
- Seul le niveau Introduction contient un Acolyte. `tests/data/assets` n'a pas ce blueprint : dans l'editeur teste, Sora
  est introuvable.
- Le blueprint Acolyte est `PHASABLE` : Sora et Kael se traversent deja.
- Le graphe de deplacement d'un personnage peut prendre plusieurs secondes a calculer la premiere fois, puis il est garde
  sur le disque.
- `PlayMode._stopped` associe chaque entite au niveau ouvert par son rang : une entite creee pendant la partie n'y a pas de
  rang.
- Le jeu tourne a 20 pas par seconde (`config.TPS_MAX`).
- Avant ce plan, `test_introduction.py::test_the_bars_open_and_the_two_escape` echoue a cause d'une modification non commitee
  de `assets/cinematics/introduction.json` (un barreau ne s'ouvre plus). Ce fichier est a Franck : ne pas y toucher.
  `test_options_scene.py::test_remap_gamepad_button` echoue parfois dans la suite complete et passe seul.

## Choix de ce plan (la spec ne tranchait pas)

- Un nouveau niveau, en solo, commence toujours avec Kael. A deux, Sora est pris des le debut.
- Une scene qui se passe dans un autre niveau n'y fait pas apparaitre Sora.
- Si une scene laisse Sora cache alors qu'on le dirige en solo, la main revient a Kael.
- Quand on dirige Sora en solo, le symbole de la touche Action ne s'affiche pas : seul Kael peut agir.
- « A cote de Kael » : 56 px a gauche, sinon 56 px a droite, sinon a la place meme de Kael. Aucun mur ne tient entre eux.
  Il faut un sol a cet endroit : l'essai a montre Sora creee au-dessus d'un trou.

## Global Constraints

- Aucun accent dans le projet : code, textes affiches, documents, messages de commit. Les « », … et → restent.
- Code, docstrings et commentaires en anglais, avec l'en-tete du projet. Textes affiches et commits en francais.
- Textes exacts affiches : `Kael`, `Sora`. Affiches 2 secondes apres F2.
- Sora est la premiere entite de type `Acolyte` du niveau.
- Sora hors de l'image 2 secondes de suite reapparait a cote de Kael. La limite de l'image n'existe qu'a deux.
- F2 ne fait rien pendant une cinematique, un changement de niveau, ni dans une partie a deux.
- Tant qu'on n'appuie pas sur F2, les parties solo se deroulent exactement comme avant.
- `partner.py` n'importe ni `pyvkgame`, ni fenetre.
- Commits par chemin (`git add -- <chemins>`), sans `assets/cinematics/introduction.json`, termines par la ligne
  `Co-Authored-By` de la session.
- Suite complete : la lancer en plusieurs processus simultanes, par groupes de fichiers independants, chacun avec
  `-p no:cacheprovider`.

## Review Focus

1. Saut maintenu pendant l'appui sur F2 : le personnage lache ne continue ni a sauter ni a courir (tache 2).
2. F2 sans blueprint Acolyte, ou avec un blueprint abime : rien ne change, la partie continue (tache 2).
3. Script de Sora arrete par une erreur : Sora reste jouable (tache 1).
4. Mur entre Sora et le bord de l'image : Sora ne le traverse pas (tache 3).
5. Erreur du script d'une Sora creee pendant un essai dans l'editeur : l'editeur revient sans planter (tache 4).

## Fichiers

| Fichier | Role |
|---|---|
| `game_libs/partner.py` (nouveau) | trouver, creer, prendre, rendre Sora ; la garder dans l'image |
| `game_libs/rendering/name_tag.py` (nouveau) | le nom affiche apres F2 |
| `game_libs/level/entity.py`, `game_libs/assets_registry.py` | type de chaque entite |
| `game_libs/level/level.py`, `game_libs/ecs_core/systems.py`, `ecs_core/ai/action.py` | camera, scripts, touche Action |
| `game_libs/level_session.py` | touches de chacun, F2, limite de l'image |
| `game_libs/scenes/game_test.py`, `editor/play.py` | lecture de F2 |
| `tests/test_partner.py` (nouveau) | tout ce qui precede |

---

### Task 1: Prendre et rendre Sora

**Files:**
- Create: `game_libs/partner.py`, `tests/test_partner.py`
- Modify: `game_libs/level/entity.py`, `game_libs/assets_registry.py` (`new_entity`), `game_libs/ecs_core/systems.py`
  (`ai_system`), `game_libs/ecs_core/ai/action.py` (`look`), `game_libs/ecs_core/components.py` (commentaire de `source`)

**Interfaces:**
- Consumes: `cinematic.stage.restart(level, eid)`, `AssetsRegistry.new_entity(engine, data)`, `Body.from_engine`,
  `level.nav.graph_for(body)`.
- Produces, dans `game_libs/partner.py` :
  - `KIND = "Acolyte"`, `SOURCE = "partner"`, `BESIDE = 56`
  - `find(level: Level) -> EntityData | None` : premiere entite dont `kind == KIND`
  - `beside_hero(level: Level, eid: int) -> Vector2` : la place decrite dans « Choix », pour la hitbox de `eid`
  - `summon(level: Level) -> EntityData | None` : `find()`, sinon cree et ajoute a `level.entities` ; `None` et un message
    dans le journal si le blueprint manque ou est abime
  - `take(level: Level) -> bool` : `summon()` puis `source = "partner"` ; `False` si Sora est introuvable ou dans
    `engine.absent`
  - `give_back(level: Level) -> None` : `source = "ai"`, le script reprend a sa premiere action
  - `directed(level: Level) -> int | None` : l'eid de Sora si un joueur la dirige
  - `EntityData.kind: str = ""`, rempli par `new_entity` (aussi pour `Player`)

- [ ] **Step 1: Write the failing tests** dans `tests/test_partner.py` (`pytestmark = pytest.mark.gpu`)

Fixture `hands(monkeypatch, tmp_path, dm, audio_session)` sur le modele de `tests/test_action_key.py` :
`service.DEFAULT_FOLDER` dans `tmp_path`, rend un `Hands`, et `forget_prison()` a la fin. `sora(x=1200)` designe
`entity(x, FLOOR_Y, "sora", kind="Acolyte")` de `helpers_scene`, dont le script `follow` marche vers Kael.

```python
def test_sora_is_the_first_acolyte(hands):
    session = open_prison(entity(900, FLOOR_Y, "other"), sora(1200), entity(1500, FLOOR_Y, "late", kind="Acolyte"))
    assert partner.find(session.level).id == "sora"
    assert session.level.player.kind == "player"

def test_taken_sora_no_longer_follows_its_script(hands):
    session = open_prison(sora())
    run(session, 0.5)
    assert partner.take(session.level)
    run(session, 0.5)                                   # it slows down
    x = pos(session, "sora")[0]
    run(session, 1)
    assert abs(pos(session, "sora")[0] - x) < 2
    partner.give_back(session.level)
    assert partner.directed(session.level) is None
    run(session, 1)
    assert pos(session, "sora")[0] < x - 20

def test_sora_is_created_beside_the_hero(hands):
    session = open_prison(entity(1200, FLOOR_Y, "e1"))
    count = len(session.level.entities)
    assert partner.take(session.level)
    made = partner.find(session.level)
    assert len(session.level.entities) == count + 1 and partner.directed(session.level) == made.eid
    where = session.engine.get_component(made.eid, C.HITBOX).pos
    assert abs(where.x - pos(session, "player")[0]) <= partner.BESIDE
    assert partner.summon(session.level) is made        # never two of them

def test_hidden_sora_cannot_be_taken(hands):
    session = open_prison(sora())
    session.engine.absent.add(session.level.find("sora").eid)
    assert not partner.take(session.level) and partner.directed(session.level) is None

def test_sora_whose_script_failed_can_be_taken(hands):
    session = open_prison(sora())
    session.level.ai_errors[session.level.find("sora").eid] = "ValueError: x"
    assert partner.take(session.level)
```

- [ ] **Step 2: Run them:** `.venv/Scripts/python -m pytest tests/test_partner.py -q`. Expected: FAIL, `partner` n'existe pas.

- [ ] **Step 3: Implement**
  - `take()` appelle `restart()` pendant que la source est encore `"ai"`, pour relacher les touches du script, puis vide
    `key_state` et `prev_held`. `take()` et `give_back()` remettent `jump.time_left = 0.0`, `jump.forced = False` et
    enlevent `WALKING`. Le composant `Controlled` est ajoute s'il manque.
  - `summon()` donne la place par l'`overrides` de `Hitbox` et de `NextPosition`. Si `level.nav` existe et que son script
    n'est pas `Idle`, il prepare le graphe avec `graph_for`.
  - `ai_system` et `look()` ignorent une entite dont `Controlled.source` vaut `"partner"`.

- [ ] **Step 4: Run** `.venv/Scripts/python -m pytest tests/test_partner.py tests/test_ai.py tests/test_action_key.py tests/test_cinematic_stage.py -q`. Expected: PASS.

- [ ] **Step 5: Commit** « Sora : trouver, creer, prendre et rendre le deuxieme personnage »

---

### Task 2: F2 en solo

**Files:**
- Modify: `game_libs/level_session.py`, `game_libs/level/level.py`, `game_libs/ecs_core/systems.py` (`camera_system`),
  `game_libs/scenes/game_test.py`
- Test: `tests/test_partner.py`

**Interfaces:**
- Consumes: `partner.take/give_back/directed` (tache 1).
- Produces:
  - `Level.watched: int | None = None` : l'entite que suit la camera a la place de Kael. `camera_system` garde les
    reglages `CameraFollow` de Kael et change seulement la hitbox suivie (`getattr`, car des tests utilisent un niveau
    reduit).
  - `apply_player_controls(engine: Engine, keys: dict, partner_keys: dict | None = None) -> None` : `keys` va aux sources
    `"player"`, `partner_keys or {}` aux sources `"partner"`.
  - `LevelSession.swap() -> bool` : passe de Kael a Sora et inversement ; `False` si rien n'a change.
  - `LevelSession.named: str` : `"Kael"`, `"Sora"` ou `""` ; `NAME_TIME: float = 2.0`.

- [ ] **Step 1: Write the failing tests**

```python
def test_f2_gives_the_keys_to_sora_then_back(hands):
    session = open_prison(sora())
    hero, x = pos(session, "player")[0], pos(session, "sora")[0]
    assert session.swap() and session.named == "Sora"
    hands.down = {"RIGHT"}
    run(session, 1)
    assert pos(session, "sora")[0] > x + 50 and abs(pos(session, "player")[0] - hero) < 2
    assert session.swap() and session.named == "Kael"
    run(session, 1)
    assert pos(session, "player")[0] > hero + 50

def test_the_hero_left_does_not_go_on(hands):                  # Review Focus 1
    session = open_prison(sora(), hero=CAVE_HERO)
    hands.down = {"RIGHT", "JUMP"}
    run(session, 0.1)
    session.swap()
    run(session, 1.5)
    assert abs(pos(session, "player")[1] - FLOOR_Y) <= 1
    x = pos(session, "player")[0]
    run(session, 1)
    assert abs(pos(session, "player")[0] - x) < 2

def test_the_camera_follows_who_is_directed(hands):
    session = open_prison(sora(2000))
    session.swap()
    run(session, 3)
    assert session.level.camera.rect.collidepoint(pos(session, "sora"))
    session.swap()
    run(session, 3)
    assert session.level.camera.rect.collidepoint(pos(session, "player"))

def test_the_name_goes_away(hands):
    session = open_prison(sora())
    session.swap()
    run(session, 1.9)
    assert session.named == "Sora"
    run(session, 0.2)
    assert session.named == ""

def test_no_swap_during_a_scene(hands):
    session = open_prison(sora(), entity(1300, FLOOR_Y, "e1"), start="evasion")
    run(session, 0.2)
    assert session.cinematic.active and not session.swap()

def test_no_swap_without_sora(hands, monkeypatch):             # Review Focus 2
    session = open_prison(entity(1200, FLOOR_Y, "e1"))
    def missing(name): raise FileNotFoundError(name)
    monkeypatch.setattr(AssetsRegistry, "load_blueprint", missing)
    assert not session.swap() and session.named == ""
    run(session, 0.5)

def test_the_hand_comes_back_when_sora_disappears(hands):
    session = open_prison(sora())
    session.swap()
    session.engine.absent.add(session.level.find("sora").eid)
    run(session, 0.1)
    assert partner.directed(session.level) is None and session.level.watched is None

def test_only_the_hero_answers_action(hands):
    session = open_prison(sora(), entity(HERO[0] + 60, FLOOR_Y, "lever", script="lever"), scripts={"lever": LEVER})
    run(session, 0.1)
    assert session.level.action.near is not None
    session.swap()
    run(session, 0.1)
    assert session.level.action.near is None

def test_a_new_level_starts_with_the_hero(hands):
    session = open_prison(sora())
    write_cave(entity(1200, FLOOR_Y, "sora", kind="Acolyte"))
    session.swap()
    session.go_to("Grotte")
    run(session, 2)
    assert session.level.name == "Grotte"
    assert partner.directed(session.level) is None and session.level.watched is None
```

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_partner.py -q`. Expected: FAIL, `swap` n'existe pas.

- [ ] **Step 3: Implement**
  - `swap()` refuse si aucun niveau n'est charge, si une cinematique est active ou si `travel` n'est pas `None`. Il regle
    `level.watched` et `named`, et met `_late = True` quand Sora vient d'etre creee : le calcul de son chemin n'est pas du
    temps joue.
  - `_step` : quand Sora est dirigee en solo, Kael recoit `{}` et `action.near` reste `None`. Avant de donner les touches,
    si Sora dirigee est absente et qu'aucune scene n'est active, rendre la main a Kael.
  - L'ecoute des sons (`set_listener`) suit `level.watched`, sinon Kael.
  - `GameTestScene.handle_events` appelle `self.session.swap()` quand `keys.F2` vient d'etre appuyee
    (`self.event_manager.window.keyboard.pressed`).

- [ ] **Step 4: Run** `.venv/Scripts/python -m pytest tests/test_partner.py tests/test_level_session.py tests/test_level_travel.py tests/test_cinematic_play.py tests/test_scenes_smoke.py -q`. Expected: PASS.

- [ ] **Step 5: Commit** « Solo : F2 passe de Kael a Sora »

---

### Task 3: Deux jeux de touches a la fois, et la limite de l'image

**Files:**
- Modify: `game_libs/partner.py`, `game_libs/level_session.py`
- Test: `tests/test_partner.py`

**Interfaces:**
- Consumes: taches 1 et 2.
- Produces, pour l'etape 2 (liaison) :
  - `LevelSession(level_name: str, scenes: bool = True, shared: bool = False)` ; `shared` : deux joueurs a la fois
  - `LevelSession.partner_keys: dict[str, KeyState]` : ce que tient le joueur de Sora, lu a chaque pas
  - `partner.Leash` avec `hold(level: Level, dt: float) -> None` ; `AWAY: float = 2.0`

- [ ] **Step 1: Write the failing tests** ; `open_shared(*entities, **options)` fait comme `open_prison` avec `shared=True`

```python
def test_both_play_at_once(hands):
    session = open_shared(sora(), hero=CAVE_HERO)
    hero, x = pos(session, "player")[0], pos(session, "sora")[0]
    hands.down, session.partner_keys = {"RIGHT"}, {"LEFT": KeyState.HELD}
    run(session, 1)
    assert pos(session, "player")[0] > hero + 50 and pos(session, "sora")[0] < x - 50
    assert session.level.watched is None and not session.swap()

def test_sora_is_there_from_the_start(hands):
    session = open_shared(entity(1200, FLOOR_Y, "e1"))
    assert partner.directed(session.level) is not None

def test_the_edge_of_the_picture_stops_sora(hands):
    session = open_shared(sora(1700))
    session.partner_keys = {"RIGHT": KeyState.HELD}
    run(session, 4)
    box = session.engine.get_component(session.level.find("sora").eid, C.HITBOX).rect
    view = session.level.camera.rect
    assert abs(box.right - view.right) <= 1

def test_a_wall_keeps_sora_then_it_comes_back(hands):          # Review Focus 4
    session = open_shared(sora(144), hero=CAVE_HERO)            # the bars are between them
    session.level.camera.pos = Vector2(1500, 700)               # placed by hand: its left edge is at x = 540
    session.level.systems = [name for name in session.level.systems if name != "camera_system"]
    run(session, 1.8)
    assert pos(session, "sora")[0] < 8 * 48                     # it has not gone through
    run(session, 0.4)
    assert abs(pos(session, "sora")[0] - pos(session, "player")[0]) <= partner.BESIDE + 1

def test_no_edge_when_alone(hands):
    session = open_prison(sora(1700))
    session.swap()
    hands.down = {"RIGHT"}
    run(session, 4)
    assert pos(session, "sora")[0] > 1920

def test_a_scene_takes_both(hands):
    session = open_shared(sora(), entity(1300, FLOOR_Y, "e1"), start="evasion")
    x = pos(session, "sora")[0]
    session.partner_keys = {"RIGHT": KeyState.HELD}
    run(session, 1)
    assert session.cinematic.active and abs(pos(session, "sora")[0] - x) < 2

def test_sora_is_taken_again_in_the_next_level(hands):
    session = open_shared(sora())
    write_cave()
    session.go_to("Grotte")
    run(session, 2)
    assert session.level.name == "Grotte" and partner.directed(session.level) is not None
```

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_partner.py -q`. Expected: FAIL, `shared` est inconnu.

- [ ] **Step 3: Implement**
  - `_begin()` appelle `partner.take(level)` quand `shared` ; `_go_to_scene()` ne le fait pas. `swap()` refuse quand
    `shared`.
  - `_step` donne `partner_keys` a Sora, ou `{}` pendant une scene. Il appelle `Leash.hold` apres `engine.update`, sauf
    pendant une scene ou si `camera_held`.
  - `Leash.hold` : ramene la hitbox de Sora dans `camera.rect`, un axe apres l'autre, avec `tilemap.free_steps`. Annule la
    vitesse de l'axe corrige. Met a jour `Hitbox.pos` et `NextPosition.value`. Si la hitbox depasse encore, compte le
    temps ; a `AWAY` secondes de suite, la place a `beside_hero` sans vitesse. Le compte repart de zero des qu'elle est
    dans l'image, et a chaque nouveau niveau.

- [ ] **Step 4: Run** la commande de la tache 2, etape 4. Expected: PASS.

- [ ] **Step 5: Commit** « Partie a deux : les touches de chacun, et Sora reste dans l'image »

---

### Task 4: Nom affiche, editeur et mode d'emploi

**Files:**
- Create: `game_libs/rendering/name_tag.py`
- Modify: `game_libs/level_session.py` (`render`), `editor/play.py` (`update`, `_stopped`), `README.md`
- Test: `tests/test_partner.py`, `tests/test_editor_play.py`

**Interfaces:**
- Consumes: `LevelSession.swap()`, `LevelSession.named`.
- Produces: `draw_name(gfx: Gfx, name: str) -> None`, dans `gfx.ui()`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_partner.py
def test_the_name_is_drawn(hands, monkeypatch):
    drawn = []
    monkeypatch.setattr("game_libs.level_session.draw_name", lambda gfx, name: drawn.append(name))
    session = open_prison(sora())
    session.swap()
    assert DisplayManager.begin_frame()
    session.render(DisplayManager.gfx)
    DisplayManager.end_frame()
    assert drawn == ["Sora"]

# tests/test_editor_play.py
def test_f2_reaches_the_game(app, monkeypatch):
    _open(app, "Tests")
    session, asked = _play(app), []
    monkeypatch.setattr(session, "swap", lambda: asked.append(True))
    app.drive.key(keys.F2)
    assert asked == [True]

def test_an_entity_made_while_playing_is_not_reported(app):     # Review Focus 5
    _open(app, "Tests")
    session = _play(app)
    made = AssetsRegistry.new_entity(session.engine, {"name": "TestAI"})
    session.level.entities.append(made)
    session.level.ai_errors[made.eid] = "ValueError: x"
    app.play.stop()
    app.drive.frame()
    assert app.mode == "edit" and app.play_problems == []
```

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_partner.py tests/test_editor_play.py -q`. Expected: FAIL.

- [ ] **Step 3: Implement**
  - `draw_name` : texte centre en haut de l'ecran, sur le meme fond sombre que `FpsCounter`, avec la police du jeu en 32.
    `level_session` l'importe sous le nom `draw_name`.
  - `PlayMode.update` lit F2 dans `window.events`, comme Echap.
  - `_stopped` ignore une entite dont le rang depasse les entites du niveau ouvert.
  - `README.md`, apres la ligne sur F3 : `In the game, F2 switches between Kael and Sora, to test both alone.`

- [ ] **Step 4: Run the whole suite** en plusieurs processus. Expected: seuls les echecs notes dans « Constats » peuvent
  rester ; relancer seul `test_remap_gamepad_button` s'il echoue.

- [ ] **Step 5: Try it in the real game:** `.venv/Scripts/python game.py`, « Lancer le test », F2 : Sora apparait a cote de
  Kael, le nom s'affiche, la camera suit, F2 rend la main. Puis « Nouvelle partie », passer la scene, F2 : l'Acolyte de
  l'introduction devient jouable. Garder une capture d'ecran de Sora dirigee.

- [ ] **Step 6: Commit** « Solo : nom du personnage dirige, F2 dans l'editeur, mode d'emploi »
