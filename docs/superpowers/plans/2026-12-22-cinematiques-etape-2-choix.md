# Cinematiques, etape 2 (les choix) — plan d'implementation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** le joueur repond a un dialogue pendant une cinematique, et sa reponse decide de la suite ; tout se cree dans
l'editeur.

**Architecture :**
1. Une scene devient un petit graphe de *passages*. `script.py` calcule un instant a partir de ce que le passage precedent
   a laisse (`frame_at(…, before)`), toujours sans fenetre ; `Stage` enchaine les passages, en jeu comme dans l'editeur.
2. `DialogRuntime` sait montrer des reponses quand il est mene par le joueur. Mene seul (hors cinematique), il ne change pas.
3. Dans l'editeur, `scene.data` devient le passage affiche et `scene.whole` la scene entiere : la ligne de temps, la carte et
   les reglages existants travaillent sur le passage sans etre reecrits.

**Tech stack :** Python 3.13, PyVkGame 0.4.1, PyAudioGame, pytest. Aucune nouvelle dependance.

**Spec :** `docs/superpowers/specs/2026-12-21-cinematiques-design.md` (etape 2). Branche `editeur-niveaux`.

## Constats qui fixent le plan (verifies le 2026-12-22)

- Le format `.dlg` et `parse_dialogs` gerent deja les choix. Un texte place apres un choix est dit apres chaque reponse qui
  ne renvoie pas vers un autre dialogue (verifie en l'executant).
- `DialogRuntime` arrete le dialogue a un choix, avec une ligne dans le journal.
- `CinematicPlayer`, `SceneEditor._restage`, `scene_edits` et `scene_checks` ne connaissent que `passages[0]`. Le format,
  `parse`, `shifted` et `named` parcourent deja tous les passages.
- `Stage._set_tiles` rend leur tuile aux cases qui ne sont plus demandees, et `Stage.start` oublie les personnages deja tenus :
  enchainer deux passages refermerait les barreaux et laisserait un personnage tenu pour toujours.
- `frame_at` part d'un ecran clair : un passage qui suit un fondu au noir se rallumerait d'un coup.
- Au clavier, **Haut est aussi une touche de saut** (`KEYS_JUMP` contient `KEYS_UP`), et Action n'est que `E`. A la manette, A est
  a la fois Action et Saut. Pendant un choix, Saut doit donc etre ignore.
- `maps_of` applique les tuiles de tous les passages a la suite : avec deux reponses, il preparerait un decor qui n'existe pas
  et manquerait les vrais.
- `_Checker._said` retient un dialogue deja verifie, qu'il soit dit par un script ou par une scene ; or un choix n'est un
  probleme que dans le premier cas.

## Choix de ce plan (la spec ne tranchait pas)

- **Ou est note le lien reponse → passage :** dans le point cle du dialogue, par le texte de la reponse. Il n'y a donc pas de
  piste « Reponses » a part : on regle les reponses en cliquant le dialogue. Renommer une reponse dans l'editeur suit dans les
  scenes du niveau ouvert, en une seule annulation.
- **Reponse liee :** le passage commence des la fin du dialogue ; le reste de la ligne de temps quittee n'est pas joue.
- **Personnage place par un passage :** il reste tenu, a sa derniere place, jusqu'a la fin de la scene, meme si le passage suivant
  n'a pas de piste pour lui. Sinon l'acolyte partirait suivre son script au milieu d'une reponse. Camera, noir, bandes, tuiles,
  apparence et pose imposee restent de meme.
- **Forme modifiable d'un dialogue :** des textes, un choix au plus (des reponses, chacune avec ses textes et son renvoi), puis
  des textes et un renvoi. Un choix dans une reponse se fait en renvoyant vers un autre dialogue. Ce qui sort de cette forme
  reste affiche sans etre modifiable, comme aujourd'hui.
- **Plus de 4 reponses** dans un fichier : les 4 premieres sont proposees, avec un avertissement dans l'editeur.
- **Passer la scene :** maintenir Action pendant un choix ne passe rien. Apres un arret sur un choix, il faut relacher Action.
  Un dialogue illisible rencontre en passant est saute.
- **Vers une autre cinematique :** elle s'enchaine sans rendre la main ni rallumer l'ecran, et la camera reste ou elle est si la
  suivante n'a pas de piste camera. Deja jouee ou injouable, elle est ignoree et la main est rendue comme d'habitude.
- **Annulation :** annuler un changement fait dans un autre passage affiche ce passage.
- **Reste a l'etape 3 :** aller a un autre niveau, scene a part, touche Action sur une entite, zoom.

## Global Constraints

- Windows, Python 3.13, pas de nouvelle dependance, pas de pygame. `pyvkgame` n'est importe ni dans `cinematic`, `dialog`,
  `level`, `ecs_core`, ni dans `editor/` sauf `app.py`, `play.py` et `viewport.py`.
- `script.py`, `speech.py`, `scene_model.py`, `scene_edits.py`, `scene_checks.py` et `validation.py` n'importent ni fenetre, ni GPU, ni
  `game_libs.ui`.
- Les scenes de l'etape 1 et les dialogues actuels restent valides et se jouent a l'identique. Cles ajoutees, facultatives :
  `next` (passage), `answers` (point cle d'un dialogue). Un document non modifie n'est pas reecrit.
- Hors d'une cinematique, rien ne change : les textes avancent seuls et un choix arrete le dialogue.
- Une scene sans choix n'a qu'un passage, et l'editeur n'en parle pas.
- Aucune scene, meme abimee, n'empeche de reprendre la main.
- Valeurs de la spec : 4 reponses au plus ; touches ignorees 0,3 s a l'apparition du choix ; Haut et Bas choisissent, Action
  valide ; passer = maintenir Action 1,5 s ; retour de camera 0,5 s.
- Interface en francais, sans nom interne. Code, docstrings et commentaires en anglais, avec l'en-tete du projet. Commits en
  francais, par chemin, termines par la ligne `Co-Authored-By` de la session.
- Un geste ou un reglage vaut une annulation.
- Les tests n'ecrivent jamais dans `assets/` ni `cache/` : `tmp_path` ou les fixtures existantes.
- **Jamais committes :** `game.py`, `display.py`, `entity_renderer.py`, `gfx.py`, `test_gameplay_scaling.py` (autre session),
  `example.ai`, `…-bilan.md` et les nouveaux sons de `assets/audio/` (Franck). Aucune tache n'a besoin d'y toucher.
- Suite complete : `.venv/Scripts/python.exe -m pytest -q -m gpu` et `-m "not gpu"`, decoupee en parties lancees ensemble.
  Reference : 1354 tests verts.

## Review Focus

1. Un joueur qui martele Action ou Saut quand le choix apparait : il ne repond pas sans l'avoir voulu (Tache 3).
2. Des passages qui tournent en rond sans choix : maintenir Action termine la scene au lieu de figer le jeu (Tache 4).
3. « Non » qui ramene a la question : la scene se rejoue autant de fois qu'il faut, et les personnages repartent de la ou ils
   sont (Taches 2 et 4).
4. Une reponse renommee, supprimee ou presente dans deux choix d'un meme dialogue : le lien suit, ou l'editeur le dit
   (Taches 6 et 10).
5. Une reponse tres longue, ou 4 reponses en 1280x720 : lisibles, sans couvrir le nom de celui qui parle (Taches 3 et 11).

## Fichiers

| Fichier | Role dans cette etape |
|---|---|
| `game_libs/cinematic/script.py` | format, etat herite, chemins entre passages |
| `game_libs/cinematic/stage.py` | enchainer les passages ; decors prepares par chemin |
| `game_libs/cinematic/player.py`, `game_libs/level_session.py` | reponses, passer, cinematique suivante |
| `game_libs/dialog/runtime.py` | reponses en jeu |
| `editor/speech.py`, `speech_editor.py`, `speech_panels.py` | choix dans un dialogue |
| `editor/scene_edits.py`, `scene_model.py`, `scene_editor.py` | passage affiche, liens |
| `editor/scene_passages.py` (nouveau) | onglets, chemin montre, reglages du passage |
| `editor/scene_settings.py`, `timeline.py` | suite de chaque reponse |
| `editor/scene_checks.py`, `validation.py` | problemes |

---

### Task 1: Format et etat herite

**Files:** Modify `game_libs/cinematic/script.py`. Test `tests/test_cinematic_script.py`, `tests/helpers_scene.py`.

**Interfaces — produces:**
- `Passage.next: tuple[str, str] | None = None` : `("passage", nom)` ou `("cinematic", nom)`. JSON : `"next": {"passage": "Oui"}`.
- Point cle d'un dialogue : `{"t": 2, "dialog": "evasion", "answers": {"Oui": "Aider"}}` → `key.values["answers"]`.
- `Cinematic.passage(name: str) -> Passage`.
- `Actor.pose: str | None = None` : l'animation imposee ; `Actor.anim` reste celle a montrer.
- `frame_at(passage, t, bases, before: Frame | None = None) -> Frame`.
- `links(passage) -> list[tuple[float, str]]` : (instant ou on le quitte, passage atteint), reponses puis `next`, sans doublon.
- `Way = tuple[tuple[str, float], ...]` ; `ways(cinematic, name, limit=20) -> list[Way]` : passages traverses avant `name`, chacun avec
  l'instant ou on le quitte, sans repasser deux fois au meme ; le plus court d'abord ; `[()]` pour le premier passage ; `[]` si
  rien n'y mene.
- `helpers_scene.scene(..., passages: list[dict] | None = None)` et `passage(name, *tracks, length=4, next=None) -> dict`.

- [ ] **Step 1 : tests qui echouent**

```python
def branching() -> Cinematic:
    say = {"kind": "dialog", "keys": [{"t": 2, "dialog": "d", "answers": {"Oui": "Aider", "Non": "Fuir"}}]}
    return parse("s", scene(passages=[passage("Debut", say), passage("Aider", next={"passage": "Fin"}),
                                      passage("Fuir", next={"passage": "Fin"}), passage("Fin"), passage("Perdu")]))


def test_ways() -> None:
    s = branching()
    assert ways(s, "Debut") == [()]
    assert ways(s, "Aider") == [(("Debut", 2),)]
    assert ways(s, "Fin") == [(("Debut", 2), ("Aider", 4)), (("Debut", 2), ("Fuir", 4))]
    assert ways(s, "Perdu") == []


def test_ways_of_a_loop_end() -> None:
    s = parse("s", scene(passages=[passage("A", next={"passage": "B"}), passage("B", next={"passage": "A"})]))
    assert ways(s, "B") == [(("A", 4),)] and ways(s, "A") == [()]


@pytest.mark.parametrize("passages", [
    [passage("A"), passage("A")],
    [passage("A", next={"passage": "Z"})],
    [passage("A", {"kind": "dialog", "keys": [{"t": 0, "dialog": "d", "answers": {"Oui": "Z"}}]})],
    [passage("A", next={"level": "x"})]])
def test_links_that_cannot_be_followed(passages) -> None:
    with pytest.raises(CinematicError, match="« s »"):
        parse("s", scene(passages=passages))


def test_a_passage_starts_from_what_the_last_one_left() -> None:
    first = parse("s", scene(
        actor("e1", {"t": 0, "pos": [10, 20]}, {"t": 1, "pos": [90, 20], "anim": "crouch", "visible": False}),
        {"kind": "tiles", "name": "b", "keys": [{"t": 1, "cells": [[1, 1, -1], [2, 1, -1]]}]},
        {"kind": "screen", "keys": [{"t": 1, "black": 1, "bars": 0.5}]},
        {"kind": "camera", "keys": [{"t": 0, "pos": [5, 6]}]})).passages[0]
    left = frame_at(first, 4, {})
    second = parse("s", scene(
        actor("e1", {"t": 1, "facing": -1}),
        {"kind": "tiles", "name": "b", "keys": [{"t": 1, "cells": [[2, 1, 7]]}]},
        {"kind": "screen", "keys": [{"t": 2, "black": 0}]})).passages[0]
    now = frame_at(second, 0, {}, left)
    assert now.actors["e1"].pos == (90, 20) and now.actors["e1"].anim == "crouch"
    assert now.actors["e1"].facing == 1 and now.actors["e1"].visible is False
    assert (now.black, now.bars, now.camera) == (1, 0.5, left.camera)
    end = frame_at(second, 4, {}, left)
    assert end.actors["e1"].facing == -1 and end.tiles == {(1, 1): -1, (2, 1): 7} and (end.black, end.bars) == (0, 0.5)


def test_who_has_no_track_in_a_passage_stays() -> None:
    left = frame_at(parse("s", scene(actor("e1", {"t": 0, "pos": [1, 2]}))).passages[0], 4, {})
    assert frame_at(parse("s", scene()).passages[0], 0, {}, left).actors["e1"].pos == (1, 2)


def test_a_pose_is_given_up_when_asked() -> None:
    left = frame_at(parse("s", scene(actor("e1", {"t": 0, "pos": [1, 2], "anim": "crouch"}))).passages[0], 4, {})
    free = parse("s", scene(actor("e1", {"t": 1, "anim": None}))).passages[0]
    assert [frame_at(free, t, {}, left).actors["e1"].anim for t in (0, 1)] == ["crouch", "idle"]
```

- [ ] **Step 2 :** `pytest tests/test_cinematic_script.py -q` → echecs : `passage`, `ways` introuvables.
- [ ] **Step 3 : implementer.** `parse` refuse deux passages du meme nom et un lien vers un passage absent (« elle mene au passage
  « Z », introuvable »). Un acteur herite garde position, regard, pose, presence et apparence ; sans pose, son `anim` est `idle`. Un
  passage sans `before` donne exactement l'image d'aujourd'hui.
- [ ] **Step 4 :** meme commande → tout passe, anciens tests compris.
- [ ] **Step 5 :** commit « Cinematiques : passages et suites dans le format ».

---

### Task 2: Enchainer les passages sur le niveau

**Files:** Modify `game_libs/cinematic/stage.py`. Test `tests/test_cinematic_stage.py`.

**Interfaces**
- Consumes : `frame_at(…, before)`, `ways`, `Cinematic.passage`.
- Produces : `Stage.start(passage)` peut etre rappele sans `release()` : il continue depuis la derniere image montree ;
  `Stage.follow(way: Way) -> None` : joue d'un coup un chemin, pour l'editeur ; `rewind()` revient a l'etat d'avant le premier
  passage.

- [ ] **Step 1 : tests qui echouent**

```python
def two(session, *second) -> Stage:
    data = scene(passages=[
        passage("A", actor("e1", {"t": 0, "pos": [600, FLOOR_Y]}), {"kind": "camera", "keys": [{"t": 0, "pos": [900, 700]}]},
                {"kind": "tiles", "name": "b", "keys": [{"t": 1, "cells": BARS}]}, next={"passage": "B"}),
        passage("B", *second)])
    stage = Stage(session.level, parse("s", data))
    stage.start(stage.cinematic.passages[0])
    stage.show(4)
    stage.start(stage.cinematic.passages[1])
    return stage


def test_the_next_passage_goes_on() -> None:
    session = open_prison(IDLE)
    before = [row[:] for row in session.level.tilemap.grid]
    stage = two(session)
    stage.show(0)
    e1 = session.level.find("e1").eid
    assert e1 in session.engine.held and pos(session, "e1") == (600, FLOOR_Y) and session.level.camera_held
    assert all(session.level.tilemap.grid[y][x] == -1 for x, y, _ in BARS)
    stage.rewind()
    assert pos(session, "e1") == COMPANION and session.level.tilemap.grid == before and not session.engine.held


def test_everyone_is_given_back_at_the_end() -> None:
    session = open_prison(IDLE)
    stage = two(session, actor("player", {"t": 0, "pos": None}))
    stage.show(4)
    stage.release()
    assert not session.engine.held and not session.level.camera_held
    assert all(session.level.tilemap.grid[y][x] == -1 for x, y, _ in BARS)


def test_a_place_not_said_is_where_the_passage_starts() -> None:
    session = open_prison(IDLE)
    stage = two(session, actor("e1", {"t": 0, "pos": None}, {"t": 2, "pos": [800, FLOOR_Y]}))
    stage.show(1)
    assert pos(session, "e1") == (700, FLOOR_Y)


def test_follow_gives_the_state_at_the_start_of_a_passage() -> None:
    session = open_prison(IDLE)
    stage = Stage(session.level, parse("s", scene(passages=[
        passage("A", actor("e1", {"t": 0, "pos": [600, FLOOR_Y]}, {"t": 4, "pos": [1000, FLOOR_Y]}), next={"passage": "B"}),
        passage("B")])))
    stage.follow((("A", 2),))
    stage.start(stage.cinematic.passage("B"))
    stage.show(0)
    assert pos(session, "e1") == (800, FLOOR_Y)


def test_maps_of_each_answer() -> None:
    """Two answers changing different tiles never happen together."""
    halves = (BARS[:12], BARS[12:])
    say = {"kind": "dialog", "keys": [{"t": 0, "dialog": "d", "answers": {"Oui": "A", "Non": "B"}}]}
    parts = [passage(name, {"kind": "tiles", "name": "x", "keys": [{"t": 0, "cells": cells}]})
             for name, cells in zip("AB", halves)]
    session = open_prison(IDLE, start="evasion", scenes={"evasion": scene(passages=[passage("Debut", say), *parts])})
    opened = [{(x, y) for x, y, _ in BARS if tilemap.grid[y][x] == -1} for tilemap in maps_of(session.level)]
    assert opened == [{(x, y) for x, y, _ in half} for half in halves]
```

- [ ] **Step 2 :** `pytest tests/test_cinematic_stage.py -q` → echecs : personnage lache ou barreaux refermes.
- [ ] **Step 3 : implementer.** `_cast` garde la premiere fiche de chaque personnage de la scene. `maps_of` : une suite de tuiles par
  chemin complet (chemin jusqu'a un passage dont aucun lien ne mene a un passage encore inconnu du chemin), combinee comme
  aujourd'hui avec les autres scenes, 24 decors au plus par niveau ; au-dela, une ligne dans le journal.
- [ ] **Step 4 :** `pytest tests/test_cinematic_stage.py tests/test_cinematic_play.py tests/test_navigation.py -q` → tout passe.
- [ ] **Step 5 :** commit « Cinematiques : un passage commence ou le precedent finit ».

---

### Task 3: Reponses dans la boite de dialogue

**Files:** Modify `game_libs/dialog/runtime.py`. Test `tests/test_dialog_manual.py`.

**Interfaces — produces (`DialogRuntime`, seulement apres `start()`) :**
- `choosing: bool` : la question est ecrite et les reponses sont montrees. `options: list[str]` (4 au plus). `selected: int`.
- `answers: list[str]` : reponses donnees depuis `start()`, dans l'ordre.
- `press()` valide la reponse choisie quand `choosing`, sinon comme aujourd'hui.
- `move(step: int)` : change de reponse, en boucle ; sans effet hors d'un choix.
- `skip() -> bool` : va au prochain choix (rend `True`) ou a la fin (rend `False`), sans temps d'attente.
- `answer_at(point, size) -> int | None` : reponse sous un point de l'ecran, pour l'editeur.
- `CHOICE_DELAY = 0.3`, `MAX_ANSWERS = 4`.

- [ ] **Step 1 : tests qui echouent.** `ask` demarre, par `start()`, un dialogue « Tu viens ? » (Oui → « Vite ! », Non → rien, « Peut-etre »
  → renvoi vers lui-meme) suivi du texte « Fin. ».

```python
def test_answers_show_once_the_question_is_written(ask) -> None:
    talk = ask()
    assert not talk.choosing
    talk.press()
    assert talk.choosing and talk.options == ["Oui", "Non", "Peut-etre"] and talk.selected == 0


def test_presses_are_ignored_at_first(ask) -> None:
    talk = ask()
    for _ in range(4):                          # hammering
        talk.press()
        talk.update(0.05)
    assert talk.choosing and talk.answers == []
    talk.update(0.15)
    talk.press()
    assert talk.answers == ["Oui"] and talk._lines == ["Vite !"]


def test_move_goes_round(ask) -> None:
    talk = choosing(ask())                      # past the delay
    assert [(talk.move(step), talk.selected)[1] for step in (1, 1, 1, -1)] == [1, 2, 0, 2]


def test_the_text_after_a_choice_is_said(ask) -> None:
    talk = choosing(ask())
    talk.move(1)
    talk.press()
    assert talk.answers == ["Non"] and talk._lines == ["Fin."]


def test_an_answer_may_ask_again(ask) -> None:
    talk = choosing(ask())
    talk.move(-1)
    talk.press()
    assert talk._lines == ["Tu viens ?"] and not talk.choosing and talk.answers == ["Peut-etre"]


def test_skip_stops_at_a_choice(ask) -> None:
    talk = ask()
    assert talk.skip() and talk.choosing and talk.answers == []
    assert not said("Un", "Deux").skip()


def test_skip_leaves_an_endless_dialog(endless) -> None:
    assert not endless.skip() and not endless.active


def test_choice_still_stops_a_dialog_going_on_alone(ask) -> None:
    talk = ask(auto=True)
    assert not talk.active


def test_no_more_than_four(ask_five) -> None:
    assert choosing(ask_five).options == ["1", "2", "3", "4"]


@pytest.mark.parametrize("size", [(1280, 720), (1920, 1080)])
def test_answers_fit(ask_long, size) -> None:
    """Four long answers: on the screen, apart from each other, from the box and from the name."""
    places = ask_long.answer_places(size)
    assert len(places) == 4 and all(0 <= p.x and p.right <= size[0] and p.y >= 0 for p in places)
    assert all(a.bottom <= b.y for a, b in zip(places, places[1:]))
    assert places[-1].bottom <= ask_long.panel(size)[1] - ask_long.speaker_height
    assert [ask_long.answer_at(p.center, size) for p in places] == [0, 1, 2, 3]
```

- [ ] **Step 2 :** `pytest tests/test_dialog_manual.py -q` → echecs : `choosing` introuvable.
- [ ] **Step 3 : implementer**, avec `answer_places(size) -> list[Rect]`. Les reponses sont alignees a droite de la boite, au-dessus du nom, larges
  de 60 % de la boite au plus, passant a la ligne au besoin ; la reponse choisie est encadree et precedee d'un triangle dessine.
  Un choix sans reponse se comporte comme un texte. `skip()` s'arrete apres 200 textes.
- [ ] **Step 4 :** `pytest tests/test_dialog_manual.py tests/test_dialog_play.py -q` → tout passe.
- [ ] **Step 5 :** commit « Dialogues : reponses du joueur ».

---

### Task 4: Repondre pendant une scene

**Files:** Modify `game_libs/cinematic/player.py`, `game_libs/level_session.py`. Test `tests/test_cinematic_play.py`, `tests/helpers_scene.py`.

**Interfaces**
- Consumes : Taches 1 a 3.
- Produces : `CinematicPlayer(session, name, by, carry: tuple[float, float] | None = None)` (noir et bandes laisses par la scene
  precedente) ; `CinematicPlayer.following: str | None` (cinematique demandee a la fin) ; `CinematicPlayer.passage: Passage`.
- `helpers_scene.choice_scene() -> dict` : « Debut » (dialogue « question » a 2 s, `Oui` → « Aider », `Non` sans suite, point cle de `e1`
  a 3 s en x = 700) et « Aider » (`e1` va en x = 900 en 1 s, barreaux ouverts a 1 s, musique « run », noir 100 % a 2 s).
- `helpers_scene.answer(session, hands, text)` : relache tout, attend le choix, passe le delai, va sur la reponse, valide.
- `helpers_scene.hold(session, hands, seconds)` : relache Action un pas (sinon elle ne compte pas), puis la maintient, et la
  laisse enfoncee.

- [ ] **Step 1 : tests qui echouent**

```python
def test_an_answer_leads_to_its_passage(hands) -> None:
    session = open_prison(IDLE, start="evasion", scenes={"evasion": choice_scene()})
    answer(session, hands, "Oui")
    run(session, 0.2)
    assert session.cinematic.passage.name == "Aider" and session.cinematic.t < 0.5
    run(session, 1.2)
    assert opened(session) and pos(session, "e1")[0] == 900 and session.bgm == "run"


def test_an_answer_without_passage_goes_on(hands) -> None:
    session = open_prison(IDLE, start="evasion", scenes={"evasion": choice_scene()})
    answer(session, hands, "Non")
    run(session, 1.2)
    assert session.cinematic.passage.name == "Debut" and pos(session, "e1")[0] == 700 and not opened(session)


def test_jump_does_not_answer_but_up_chooses(hands) -> None:
    """Up is a jump key too."""
    session = choosing(hands)                   # the choice shows, past the delay
    hands.tap(session, "JUMP")
    assert session.cinematic.dialog.answers == []
    hands.press(session, "UP", "JUMP")
    assert session.cinematic.dialog.selected == 1 and session.cinematic.dialog.answers == []


@pytest.mark.parametrize("reply", ["Oui", "Non"])
@pytest.mark.parametrize("when", ["start", "after"])
def test_skipping_waits_for_the_answer_and_ends_the_same(hands, reply, when) -> None:
    watched = played(hands, reply)              # end_state() of the scene watched to its end
    session = open_prison(IDLE, start="evasion", scenes={"evasion": choice_scene()})
    if when == "start":
        hold(session, hands, 1.6)
        assert session.cinematic.active and session.cinematic.dialog.choosing and session.cinematic.skip == 0
        run(session, 2)                         # still held: neither answers nor skips
        assert session.cinematic.dialog.answers == []
    answer(session, hands, reply)
    hold(session, hands, 1.6)
    run(session, 1)
    assert end_state(session) == watched


def test_the_last_answer_with_a_passage_wins(hands) -> None:
    """Two choices in one dialog: the first leads to « A », the second to « B », then to nothing."""
    for replies, expected in ((("a", "b"), "B"), (("a", "rien"), "A"), (("rien", "rien"), "Debut")):
        session = two_choices()
        for reply in replies:
            answer(session, hands, reply)
        run(session, 0.1)
        assert session.cinematic.passage.name == expected


def test_asking_again(hands) -> None:
    """« Non » leads back to « Debut »."""
    session = open_prison(IDLE, start="evasion", scenes={"evasion": again_scene()})
    for _ in range(3):
        answer(session, hands, "Non")
        run(session, DT)
        assert session.cinematic.passage.name == "Debut" and session.cinematic.t < 0.2
    answer(session, hands, "Oui")
    finish(session, hands)
    assert session.cinematic is None and not session.engine.held


def test_skipping_passages_going_round_ends(hands) -> None:
    loop = scene(passages=[passage("A", next={"passage": "B"}), passage("B", next={"passage": "A"})])
    session = open_prison(IDLE, start="evasion", scenes={"evasion": loop})
    hold(session, hands, 1.7)
    assert session.cinematic is None or not session.cinematic.active


def test_a_dialog_that_cannot_be_read_is_skipped(hands) -> None:
    session = open_prison(IDLE, start="evasion", scenes={"evasion": missing_dialog_then_bars()})
    hold(session, hands, 1.6)
    assert opened(session)


def test_another_scene_follows(hands) -> None:
    first = scene({"kind": "screen", "keys": [{"t": 0, "black": 1}]}, length=1)
    first["passages"][0]["next"] = {"cinematic": "suite"}
    session = open_prison(IDLE, start="evasion", scenes={"evasion": first, "suite": scene(length=2)})
    seen = []
    for _ in range(30):
        run(session, DT)
        seen.append((session.cinematic.name, session.cinematic.active, session.cinematic.black))
    assert [name for name, *_ in seen] == sorted(name for name, *_ in seen) and seen[-1][0] == "suite"
    assert all(active and black == 1 for _, active, black in seen)      # never a flash of the game


@pytest.mark.parametrize("name", ["absente", "evasion"])
def test_a_scene_that_cannot_follow_gives_the_hand_back(hands, name) -> None:
    first = scene(length=1)
    first["passages"][0]["next"] = {"cinematic": name}
    session = open_prison(IDLE, start="evasion", scenes={"evasion": first})
    run(session, 3)
    assert session.cinematic is None and not session.engine.held
```

- [ ] **Step 2 :** `pytest tests/test_cinematic_play.py -q` → echecs : le dialogue s'arrete au choix.
- [ ] **Step 3 : implementer.** `Haut`/`Bas` ne comptent qu'a l'etat `PRESSED`. `_finish` devient : jusqu'a la fin ou au prochain choix, faire
  passer chaque dialogue par `skip()`, appliquer la derniere musique, suivre `next` ; un passage revu sans choix depuis le debut
  du saut termine la scene. `LevelSession._step` remplace dans le meme pas un lecteur qui a un `following` jouable (regles
  « deja jouee » et « peut se rejouer » inchangees), et sinon le laisse revenir comme aujourd'hui.
- [ ] **Step 4 :** `pytest tests/test_cinematic_play.py tests/test_level_session.py tests/test_scenes_smoke.py -q` → tout passe.
- [ ] **Step 5 :** commit « Cinematiques : repondre, et suivre sa reponse ».

---

### Task 5: Un choix dans un dialogue de l'editeur (sans fenetre)

**Files:** Modify `editor/speech.py`. Test `tests/test_editor_speech.py`.

**Interfaces — produces:**

```python
@dataclass
class Answer:
    text: str
    paragraphs: list[str]
    speakers: list[str]
    goto: str | None = None

@dataclass
class Choice:
    question: str
    speaker: str
    answers: list[Answer]
    paragraphs: list[str]       # said after it, whatever the answer
    speakers: list[str]
```

- `Speech.choice: Choice | None = None` ; `paragraphs`/`speakers` = avant le choix ; `goto` = tout a la fin. `blocks` reste reserve a ce qui
  n'est pas modifiable.
- `following(speech) -> list[str]` : dialogues vers lesquels il mene, reponses comprises. Remplace `gotos(...)` dans `SpeechEditor.tied()`.
- `answers_of(name, find) -> list[str]` : reponses que le dialogue peut proposer, renvois compris, sans doublon, dans l'ordre.
- `loops(name, find)` : vrai seulement s'il existe un tour complet sans choix.

- [ ] **Step 1 : tests qui echouent**

```python
def test_main_can_be_changed() -> None:
    """The dialog of the project that has a choice."""
    text = Path("assets/dialogs/Main.dlg").read_text(encoding="utf-8")
    main = read(text)[0]
    assert main.blocks is None and main.paragraphs == ["Hello there.\nThis is a test dialog."]
    assert main.choice.question == "Do you want to continue?"
    assert [(a.text, a.paragraphs, a.goto) for a in main.choice.answers] == [
        ("Yes", [], "YesPath"), ("No", ["You chose no."], None), ("Maybe", [], "MaybePath")]
    assert main.choice.paragraphs == ["After the choice, we continue."]
    assert _words(write(read(text))) == _words(text)


@pytest.mark.parametrize("inside", [NESTED, TWO_CHOICES, AFTER_GOTO])
def test_other_shapes_are_only_shown(inside) -> None:
    speech = read(inside)[0]
    assert speech.choice is None and speech.blocks is not None and _words(write([speech])) == _words(inside)


@pytest.mark.parametrize("text", ["", "  ", 'dit "oui"', "deux\nlignes"])
def test_an_answer_the_language_cannot_say(text) -> None:
    with pytest.raises(Unwritable):
        write([asked(text)])


def test_two_answers_with_the_same_text() -> None:
    with pytest.raises(Unwritable, match="meme"):
        write([asked("Oui", "Oui")])


def test_answers_of_follows_the_dialogs() -> None:
    assert answers_of("a", find_in(A_THEN_B)) == ["Oui", "Non", "Encore"]
    assert answers_of("rond", find_in(ROUND)) == []


def test_a_question_asked_again_is_not_endless() -> None:
    assert not loops("a", find_in(ASKED_AGAIN)) and loops("rond", find_in(ROUND))
```

- [ ] **Step 2 :** `pytest tests/test_editor_speech.py -q` → echecs : `choice` introuvable.
- [ ] **Step 3 : implementer.** Un choix sans question s'ecrit sans `<paragraph>`.
- [ ] **Step 4 :** meme commande → tout passe.
- [ ] **Step 5 :** commit « Editeur : un choix dans un dialogue ».

---

### Task 6: Modifier un choix dans l'editeur

**Files:** Modify `editor/speech_editor.py`, `editor/speech_panels.py`, `editor/scene_model.py`. Test `tests/test_editor_speech_panels.py`,
`tests/test_editor_scene_model.py`.

**Interfaces**
- Consumes : Tache 5, `DialogRuntime` de la Tache 3.
- Produces : `EditorModel.rename_answer(dialogs: set[str], old: str, new: str) -> None` : dans les scenes de `scenes_here()`, change la cle
  `answers` des points cles disant un de ces dialogues ; a appeler entre `history.begin` et `history.end`.
- Un texte se designe par `Place = tuple[str | int, int]` : `("before", i)`, `("question", 0)`, `(reponse, i)`, `("after", i)`. `paragraph` et `typing` de
  `SpeechEditor` deviennent des `Place` ; `set_paragraph`, `move_paragraph`, `remove_paragraph`, `set_speaker` et
  `add_paragraph(part)` les prennent.
- `SpeechEditor` : `add_choice()`, `remove_choice()`, `add_answer()`, `set_answer(i, texte)`, `move_answer(i, pas)`, `remove_answer(i)`,
  `set_answer_goto(i, nom)`.

- [ ] **Step 1 : tests qui echouent**

```python
def test_make_a_choice_with_the_mouse(speech) -> None:
    app = speech("evasion")
    app.drive.click_on("speech:choice")
    fill(app, "question", "Tu viens ?")
    fill(app, "answer:0", "Oui")
    fill(app, "answer:1", "Non")
    app.drive.click_on("speech:answer:0:add")
    fill(app, (0, 0), "Alors vite !")
    assert app.speech.speech.choice == Choice("Tu viens ?", "", [Answer("Oui", ["Alors vite !"], [""]),
                                                                Answer("Non", [], [])], [], [])


def test_each_change_is_one_undo(speech) -> None: ...      # add_choice, set_answer, move_answer, remove_answer, remove_choice


def test_no_more_than_four_answers(speech) -> None:
    app = speech(FOUR)
    assert not enabled(app, "speech:answer:add") and "4 reponses au plus" in tooltip(app, "speech:answer:add")


def test_removing_the_choice_keeps_the_texts_after_it(speech) -> None:
    app = speech(WITH_TEXT_AFTER)
    app.speech.remove_choice()
    assert app.speech.speech.paragraphs == ["Avant", "Apres"] and app.speech.speech.choice is None


def test_renaming_an_answer_follows_in_the_scenes(speech_and_scene) -> None:
    app = speech_and_scene()                    # « evasion » says « question », Oui -> Aider
    app.speech.set_answer(0, "D'accord")
    assert said_key(app)["answers"] == {"D'accord": "Aider"}
    app.undo()
    assert said_key(app)["answers"] == {"Oui": "Aider"} and answers(app) == ["Oui", "Non"]


def test_an_answer_refused_changes_nothing(speech_and_scene) -> None:
    app = speech_and_scene()
    app.speech.set_answer(0, "Non")
    assert app.message_error and said_key(app)["answers"] == {"Oui": "Aider"} and not app.model.dirty


def test_the_preview_plays_the_choice(speech) -> None:
    app = speech(QUESTION)
    app.drive.click_on("speech:play")
    wait_until(app, lambda: app.speech.runtime.choosing)
    app.drive.click(*preview_answer(app, 1))
    assert app.speech.runtime.answers == ["Non"]
```

  `test_each_change_is_one_undo` parcourt les cinq actions : chacune change le texte du document, et une seule annulation le rend identique.
- [ ] **Step 2 :** `pytest tests/test_editor_speech_panels.py tests/test_editor_scene_model.py -q` → echecs : bouton `speech:choice` absent.
- [ ] **Step 3 : implementer.** « Ajouter un choix » met « Oui » et « Non ». Les textes d'une reponse sont en retrait sous elle, puis « Puis »
  (« La suite » par defaut, ou un dialogue). « Lire » avance seul sauf au choix, qui attend un clic ; il utilise donc `start()` et
  `press()` au rythme de `start_autorun`. Sous le choix : « Le joueur ne peut repondre que pendant une cinematique. »
- [ ] **Step 4 :** meme commande, plus `tests/test_editor_speech.py` → tout passe. Regarder une capture en 1280x720 et 1920x1080.
- [ ] **Step 5 :** commit « Editeur : creer un choix ».

---

### Task 7: Le passage affiche

**Files:** Modify `editor/scene_edits.py`, `editor/scene_model.py`, `editor/scene_editor.py`, `editor/scene_panels.py`. Test
`tests/test_editor_scene_edits.py`, `tests/test_editor_scene.py`, `tests/test_editor_scene_model.py`.

**Interfaces — produces:**
- `scene_edits` : toutes les fonctions qui prenaient une scene prennent un *passage* (`{"name", "length", "tracks", "next"?}`), sauf
  `new_scene`, `tidy` (tous les passages) et `shifted`. Nouvelles, sur la scene entiere : `passage_of(whole, name) -> dict`,
  `add_passage(whole, name=None) -> str` (« Passage 2 »… s'il n'est pas nomme), `rename_passage(whole, old, new)` (liens compris),
  `remove_passage(whole, name)` (liens retires), `link_answer(passage, track, t, answer, target: str | None)`,
  `set_next(passage, target: tuple[str, str] | None)`.
- `SceneEditor.whole: dict | None`, `SceneEditor.data` : le passage affiche ; `SceneEditor.shown: str` son nom.
- `edit(label, action, rank=None)` et `try_out(...)` donnent le passage a l'action ; `edit_scene(label, action)` donne la scene.
- `show_passage(name)`, `ways: list[Way]`, `way: int`, `choose_way(i)`.

- [ ] **Step 1 : tests qui echouent**

```python
def test_changes_go_to_the_passage_shown(branches) -> None:
    app = branches()                            # « Debut » (Oui -> Aider), « Aider »
    app.scene.show_passage("Aider")
    app.scene.add_track("sound")
    whole = app.model.cinematic("evasion")
    assert [len(p["tracks"]) for p in whole["passages"]] == [3, 2] and app.scene.shown == "Aider"


def test_a_passage_is_shown_from_where_it_starts(branches) -> None:
    app = branches()                            # e1 is at x = 700 when « question » is said
    app.scene.show_passage("Aider")
    app.scene.sync()
    assert places(app.scene.level)["e1"][0][0] == 700 and app.scene.cursor == 0


def test_the_way_shown_can_be_chosen(two_ways) -> None:
    app = two_ways()                            # « Fin » comes after « Aider » (x = 900) or « Fuir » (x = 300)
    app.scene.show_passage("Fin")
    app.scene.sync()
    assert places(app.scene.level)["e1"][0][0] == 900
    app.scene.choose_way(1)
    app.scene.sync()
    assert places(app.scene.level)["e1"][0][0] == 300 and not app.model.dirty


def test_a_passage_nothing_leads_to_starts_as_the_level(lost) -> None:
    app = lost()
    app.scene.show_passage("Perdu")
    app.scene.sync()
    assert app.scene.ways == [] and places(app.scene.level)["e1"][0] == COMPANION


def test_undo_shows_the_passage_it_changes(branches) -> None:
    app = branches()
    app.scene.show_passage("Aider")
    app.scene.add_track("sound")
    app.scene.show_passage("Debut")
    app.undo()
    assert app.scene.shown == "Aider" and len(app.scene.data["tracks"]) == 1


def test_undo_of_the_passage_shown(branches) -> None:
    app = branches()
    app.scene.edit_scene("Ajouter un passage", lambda whole: edits.add_passage(whole, "Neuf"))
    app.scene.show_passage("Neuf")
    app.undo()
    assert app.scene.shown == "Debut" and not app.message_error


def test_rename_and_remove_follow_the_links() -> None:
    whole = choice_scene()
    edits.rename_passage(whole, "Aider", "Secours")
    assert whole["passages"][0]["tracks"][0]["keys"][0]["answers"] == {"Oui": "Secours"}
    edits.remove_passage(whole, "Secours")
    assert whole["passages"][0]["tracks"][0]["keys"][0].get("answers", {}) == {} and len(whole["passages"]) == 1
```

- [ ] **Step 2 :** lancer les trois fichiers → echecs : `show_passage` introuvable.
- [ ] **Step 3 : implementer.** `_restage` : `stage.follow(way)` puis `start(passage)`, les pistes cassees des passages traverses etant laissees de
  cote elles aussi. Le chemin retenu est oublie s'il n'existe plus. `scene:replay` passe par `edit_scene`. Changer de passage vide la
  selection et remet le curseur a 0. Adapter les tests existants qui passaient une scene a `edits`, sans changer ce qu'ils verifient.
- [ ] **Step 4 :** `pytest tests/test_editor_scene*.py tests/test_editor_timeline.py -q` → tout passe.
- [ ] **Step 5 :** commit « Editeur : passages d'une cinematique ».

---

### Task 8: Onglets, suites et reponses a l'ecran

**Files:** Create `editor/scene_passages.py`. Modify `editor/scene_settings.py`, `editor/scene_panels.py`, `editor/timeline.py`, `editor/app.py`. Test
`tests/test_editor_scene_passages.py`.

**Interfaces**
- Consumes : Taches 5 et 7.
- Produces : `passage_tabs(app, rect) -> Rect` (rend la place restante, et `rect` inchange quand il n'y a qu'un passage),
  `passage_lines(app, lines)` (reglages : nom, « A la fin », « Supprimer ce passage… »), `answers_lines(panel)` (dans les reglages d'un
  dialogue). Identifiants : `passage:<nom>`, `passage:way`, `passage:name`, `passage:next`, `passage:remove`, `answer:<i>:to`.

- [ ] **Step 1 : tests qui echouent**

```python
def test_a_scene_without_choice_does_not_speak_of_passages(stage) -> None:
    app = stage()
    app.drive.frame()
    assert not shown(app, "passage:") and "passage" not in panel_text(app).casefold()


def test_make_a_passage_for_an_answer(stage) -> None:
    app = stage(scenes={"evasion": asking()})   # says « question », no answer linked yet
    select_dialog(app)
    assert panel_answers(app) == [("Oui", "La scene continue"), ("Non", "La scene continue")]
    pick(app, "answer:0:to", "Nouveau passage")
    assert app.scene.shown == "Oui"             # named after the answer, and shown
    assert link(app) == {"Oui": "Oui"} and shown(app, "passage:Oui")
    app.undo()
    assert app.scene.shown == "Debut" and link(app) == {} and not app.model.dirty


def test_link_to_a_passage_that_exists_then_none(branches) -> None:
    app = branches()
    select_dialog(app)
    pick(app, "answer:1:to", "Aider")
    assert link(app) == {"Oui": "Aider", "Non": "Aider"}
    pick(app, "answer:1:to", "La scene continue")
    assert link(app) == {"Oui": "Aider"}


def test_what_comes_after_a_passage(branches) -> None:
    app = branches(others=["suite"])
    app.drive.click_on("passage:Aider")
    assert options(app, "passage:next") == ["Rendre la main", "Passages", "Debut", "Cinematiques", "suite"]
    pick(app, "passage:next", "suite")
    assert app.model.cinematic("evasion")["passages"][1]["next"] == {"cinematic": "suite"}


def test_rename_a_passage(branches) -> None:
    app = branches()
    app.drive.click_on("passage:Aider")
    fill(app, "passage:name", "Debut")
    assert app.message_error and app.scene.shown == "Aider"
    fill(app, "passage:name", "Secours")
    assert app.scene.shown == "Secours" and link_from_start(app) == {"Oui": "Secours"}


def test_remove_a_passage_asks_when_something_leads_to_it(branches) -> None:
    app = branches()
    app.drive.click_on("passage:Aider")
    app.drive.click_on("passage:remove")
    assert "Oui" in app.dialog.text
    app.drive.click_on("dialog:0")
    assert app.scene.shown == "Debut" and not shown(app, "passage:")


def test_the_first_passage_cannot_be_removed(branches) -> None:
    app = branches()
    app.drive.frame()
    assert not enabled(app, "passage:remove")


def test_changing_the_dialog_forgets_its_answers(branches) -> None:
    app = branches()
    select_dialog(app)
    pick(app, "track:dialog", "autre")
    assert link(app) == {}
```

- [ ] **Step 2 :** `pytest tests/test_editor_scene_passages.py -q` → echecs : module absent.
- [ ] **Step 3 : implementer.** Les onglets sont sur une rangee au-dessus de la ligne de temps, le premier passage d'abord ; la rangee defile a
  la molette. A droite, « Vu apres : Debut → Aider » n'apparait que s'il y a plusieurs chemins. Un passage que rien n'atteint porte
  « ! » et l'infobulle « Aucune reponse n'y mene ». Une liaison vers une reponse disparue est listee avec un bouton ×. Sur la ligne de
  temps, le bloc d'un dialogue a choix se termine par « ? ». `cinematic_uses` compte aussi les scenes qui menent a une autre.
- [ ] **Step 4 :** meme commande, plus `tests/test_editor_scene_model.py tests/test_editor_timeline.py` → tout passe. Captures en 1280x720 et
  1920x1080 avec 1, 3 et 8 passages.
- [ ] **Step 5 :** commit « Editeur : suite de chaque reponse ».

---

### Task 9: Jouer un choix dans l'editeur

**Files:** Modify `editor/scene_editor.py`, `editor/viewport.py`. Test `tests/test_editor_scene_play.py`.

**Interfaces — consumes :** `DialogRuntime.move/answer_at/answers`, `show_passage`, `Viewport.game_place`. **Produces :**
`Viewport.game_pixel(screen) -> tuple[float, float] | None` : point de l'ecran du jeu sous la souris.

- [ ] **Step 1 : tests qui echouent**

```python
def test_answer_with_the_mouse_shows_its_passage(branches) -> None:
    app = playing_to_choice(branches())
    app.drive.click(*answer_on_map(app, "Oui"))
    wait(app, 0.2)
    assert app.scene.playing and app.scene.shown == "Aider" and 0 < app.scene.cursor < 0.5


def test_answer_with_the_keyboard(branches) -> None:
    app = playing_to_choice(branches())
    app.drive.key(keys.DOWN)
    app.drive.key(keys.SPACE)
    wait(app, 0.2)
    assert app.scene.shown == "Debut" and app.scene.playing and app.scene.cursor > 2


def test_a_click_beside_the_answers_does_not_answer(branches) -> None:
    app = playing_to_choice(branches())
    app.drive.click(*top_left_of_map(app))
    assert app.scene.talk.answers == []


def test_the_end_of_a_passage_goes_on(two_ways) -> None:
    app = two_ways()
    app.scene.show_passage("Aider")
    app.scene.play()
    wait(app, 4.3)
    assert app.scene.shown == "Fin" and app.scene.playing


def test_the_passage_reached_starts_from_the_way_played(two_ways) -> None:
    app = two_ways()
    app.scene.show_passage("Fuir")
    app.scene.play()
    wait(app, 4.3)
    assert app.scene.shown == "Fin" and places(app.scene.level)["e1"][0][0] == 300


def test_rewind_goes_back_to_where_play_started(branches) -> None:
    app = playing_to_choice(branches())
    app.drive.click(*answer_on_map(app, "Oui"))
    app.scene.rewind()
    assert app.scene.shown == "Debut" and app.scene.cursor == 0


def test_the_editor_and_the_game_show_the_same(branches, hands) -> None:
    """Same places, tiles, black and camera one second into the passage of the answer."""
    assert in_the_editor(branches(), "Aider", 1.0) == in_the_game(hands, "Oui", 1.0)
```

- [ ] **Step 2 :** `pytest tests/test_editor_scene_play.py -q` → echecs : le dialogue s'arrete au choix.
- [ ] **Step 3 : implementer.** Le chemin montre pour le passage atteint est celui qui vient d'etre joue ; apres plus d'un tour, le plus court. Une fin
  vers une autre cinematique arrete la lecture avec le message « La cinematique « suite » prend la suite. »
- [ ] **Step 4 :** meme commande → tout passe.
- [ ] **Step 5 :** commit « Editeur : repondre en jouant une scene ».

---

### Task 10: Problemes signales

**Files:** Modify `editor/scene_checks.py`, `editor/validation.py`, `editor/app.py`. Test `tests/test_editor_validation.py`.

**Interfaces — consumes :** `ways`, `frame_at(…, before)`, `answers_of`, `following`. **Produces :** `Problem.passage: str = ""`, qu'un clic ouvre.

| Probleme | Texte | Bloquant |
|---|---|---|
| cinematique suivante absente | « La cinematique « evasion » mene a « suite », introuvable. » | oui |
| cinematique suivante d'un autre niveau | « … mene a « suite », qui se passe dans un autre niveau : elle ne se jouera pas. » | non |
| passage jamais atteint | « Aucune reponse ne mene au passage « Perdu » de la cinematique « evasion ». » | non |
| reponse sans suite | « La reponse « Non » n'a pas de suite alors que d'autres en ont une : la scene continuera. » | non |
| lien vers une reponse disparue | « La reponse « Oui » n'existe plus dans le dialogue « question ». » | non |
| passages sans fin | « Les passages « A » et « B » se suivent sans fin. » | non |
| scenes sans fin | « Les cinematiques « a » et « b » se relancent sans fin. » (toutes « peut se rejouer ») | non |
| plus de 4 reponses | « Le dialogue « question » propose 5 reponses : seules les 4 premieres s'affichent. » | non |

- [ ] **Step 1 : tests qui echouent** : un test par ligne du tableau (texte exact, bloquant ou non, passage), et :

```python
def test_a_choice_is_a_problem_only_outside_scenes(staged) -> None:
    """The same dialog said by a scene and by a script: one warning, for the script."""
    problems = staged_with_script("question")
    assert [(p.script is not None, "choix" in p.message) for p in problems] == [(True, True)]


def test_each_answer_is_followed(staged) -> None:
    """A dialog missing at the end of the second answer is found."""
    assert "« perdu », introuvable" in staged(answer_goto="perdu")[0].message


def test_walls_are_looked_for_from_where_each_passage_starts(staged) -> None:
    """« Aider » opens the bars, « Fin » crosses them: right after « Aider », wrong after « Fuir »."""
    assert [(p.passage, "traverse un mur" in p.message) for p in staged(crossing())] == [("Fin", True)]


def test_the_end_is_that_of_the_last_passages(staged) -> None:
    """Black at the end of a passage followed by another: nothing to say."""
    assert staged(black_then_clear()) == []
```

- [ ] **Step 2 :** `pytest tests/test_editor_validation.py -q` → echecs attendus sur les nouveaux tests seulement.
- [ ] **Step 3 : implementer.** Chaque passage est verifie pour chacun de ses chemins, un meme probleme n'etant dit qu'une fois. « Finit au noir » et
  « le joueur est absent a la fin » ne valent que pour un passage dont la fin rend la main.
- [ ] **Step 4 :** meme commande → tout passe. Mesurer `check()` : 20 scenes de 4 passages, 10 pistes, 10 points → 100 ms au plus.
- [ ] **Step 5 :** commit « Editeur : problemes des choix et des passages ».

---

### Task 11: Parcours complet, fluidite, mode d'emploi

**Files:** Modify `README.md`, `tests/test_editor_scene_journey.py`.

- [ ] **Step 1 : parcours, a la souris et au clavier,** depuis un niveau vide : la scene de la prison, ou l'acolyte demande « Je te sors de la ? ».
  « Oui » ouvre les barreaux et il part devant ; « Pas encore » le fait patienter, puis repose la question. Enregistrer, rouvrir,
  jouer avec F5 : repondre « Pas encore » puis « Oui », et verifier barreaux ouverts, main rendue, acolyte qui suit le heros. Le meme
  test refait la scene en la passant avec Action et doit finir dans le meme etat.
- [ ] **Step 2 : fluidite :** 8 passages de 10 personnages et 50 points, dernier passage affiche : deplacer le curseur, modifier un point et jouer
  tiennent chacun en 16 ms (mediane), comme `test_a_long_scene_stays_fluid`.
- [ ] **Step 3 :** lancer les deux → s'ils echouent, corriger le code, pas la limite.
- [ ] **Step 4 : README**, a la suite de « Making a scene » : ajouter un choix a un dialogue, donner une suite a une reponse, revenir a la
  question, enchainer une autre cinematique, touches en jeu (Haut/Bas, Action).
- [ ] **Step 5 :** suite complete → aucun echec. Captures du choix en jeu, en 1280x720 et 1920x1080, avec et sans nom.
- [ ] **Step 6 :** commit « Cinematiques : parcours des choix, mode d'emploi ».

---

## Verification finale

- `git diff --stat <depart> HEAD` ne contient aucun fichier de la liste « Jamais committes ».
- Les scenes de l'etape 1 donnent la meme image : `tests/test_cinematic_script.py`, `test_cinematic_stage.py` et `test_cinematic_play.py` de
  l'etape 1 passent sans que leurs attentes aient change.
- A dire a Franck, faute de pouvoir le verifier ici : rendu avec ses vraies images, sons a l'oreille, manette.
