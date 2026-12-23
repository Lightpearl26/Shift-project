# Cinematiques, etape 3 : touche Action, scenes a part, changement de niveau, zoom Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Une entite repond a la touche Action, une scene peut se passer dans un autre niveau puis revenir, une scene peut mener a un autre niveau, et la camera sait zoomer et trembler.

**Architecture:** `Camera` porte le zoom et le tremblement, et calcule seule ce qui est montre ; le jeu et l'editeur l'utilisent tous les deux. `LevelSession` garde un niveau « suspendu » (moteur, niveau, musique, files d'attente) pendant une scene a part, et passe d'un niveau a l'autre sous un voile noir (`Travel`). La touche Action est une condition de situation : la session choisit qui repond, `AIPageLogic` la garde vraie jusqu'a la fin des actions.

**Tech Stack:** Python 3.13, PyVkGame 0.4.1, PyAudioGame, pytest.

**Spec:** `docs/superpowers/specs/2026-12-21-cinematiques-design.md` (etape 3).

## Constats qui fixent le plan (verifies le 2026-12-22)

- **Zoom :** `gfx.set_world_camera(x, y, zoom)` grossit deja autour du centre de l'ecran. Essai de 1 a 3, positions entieres ou
  non : aucune fente entre les tuiles. `gfx.py`, `display.py` et `entity_renderer.py`, modifies par une autre session, n'ont
  **pas besoin d'etre touches**.
- `gfx.view()`, utilise par l'editeur, s'ancre en haut a gauche ; `set_world_camera()` s'ancre au centre.
- `TilemapRenderer.render` accepte une `parallax_camera` : les fonds se placent d'apres elle.
- `variable(x!=True)` est fausse tant que `x` n'a jamais ete retenu : les scripts d'essai ecrivent `not(variable(x==True))`.
- Une situation est relue a chaque tic : sans rien faire, « appuie sur Action » ne serait vraie qu'un tic et ses actions seraient
  coupees aussitot.
- A la manette, un appui sur A donne `ACTION` et `JUMP` tous deux `PRESSED` au meme tic.
- `CinematicManager` et `DialogManager` sont communs a tout le jeu et connaissent les entites par leur numero, qui recommence a
  0 dans chaque niveau. `EntityRenderer._last_pos` aussi. Il faut donc les mettre de cote en changeant de niveau.
- `CinematicPlayer` refuse une scene d'un autre niveau ; l'editeur avertit « elle ne se jouera pas ici ».
- `load_level` peut durer plusieurs secondes la premiere fois (chemins de l'IA) et bloque le jeu.
- `PlayMode._stopped` associe les erreurs aux entites du niveau ouvert par leur rang : faux si le jeu est dans un autre niveau.

## Choix de ce plan (la spec ne tranchait pas)

- **Zoom :** de 100 a 300 %. Pas de dezoom : il montrerait le bord des fonds, dessines pour la taille de l'ecran. Sans
  position, il grossit le milieu de ce que l'on voit.
- **Tremblement :** de 0 a 100 %, 24 pixels au plus, calcule d'apres l'instant et non au hasard : l'editeur montre donc ce que
  montrera le jeu. L'image est grossie juste assez (4,7 % au plus) pour ne jamais montrer l'exterieur de la carte. Il s'arrete
  pendant un dialogue, comme toutes les pistes.
- **Action :** condition « le joueur appuie sur Action pres de moi, a moins de … », 96 px par defaut. Elle ne marche que comme
  condition d'une **situation**, seule ou combinee. Dans un « Si », elle ne se declenche pas, et l'editeur le dit.
- **Symbole :** montre seulement si appuyer change ce que fait l'entite. Un levier deja tire n'en a plus, et A y fait de
  nouveau sauter. C'est une bulle avec la touche reglee par le joueur (E au clavier, A si une manette est branchee).
- **Scene a part :** la musique est celle du decor, puis celle d'avant reprend. Le decor repart de zero a chaque fois. Sa propre
  cinematique de debut n'est pas jouee. Une scene a part au debut d'un niveau commence au noir.
- **Plusieurs scenes a la suite** peuvent changer de decor ; la derniere ramene au niveau de depart.
- **Passer** une scene ne passe pas la suivante si elle se passe dans un autre niveau : il faut relacher Action puis maintenir.
- **Aller a un autre niveau :** il commence de zero, comme une nouvelle partie. Rien n'est garde du precedent (pas de
  sauvegarde dans cette etape). Depuis une scene a part, on ne revient pas au niveau suspendu.
- **Niveau impossible a charger :** journal, puis on revient la ou l'on etait et la main est rendue.

## Global Constraints

- Windows, Python 3.13, pas de nouvelle dependance, pas de pygame. `pyvkgame` n'est importe ni dans `cinematic`, `dialog`,
  `level`, `ecs_core`, ni dans `editor/` sauf `app.py`, `play.py` et `viewport.py`.
- `script.py`, `scene_model.py`, `scene_edits.py`, `scene_checks.py` et `validation.py` n'importent ni fenetre, ni GPU, ni
  `game_libs.ui`.
- Les scenes, scripts et niveaux actuels restent valides et se jouent a l'identique. Ajouts facultatifs : `zoom`, `shake` (point
  cle de camera), `"next": {"level": nom}`, condition `action_pressed(distance)`.
- Aucune scene, meme abimee, n'empeche de reprendre la main : ni ecran reste noir, ni niveau suspendu pour toujours.
- Valeurs de la spec : passer = maintenir Action 1,5 s ; retour de camera 0,5 s. Fondu entre niveaux : 0,5 s dans chaque sens.
- Interface en francais, sans nom interne. Code, docstrings et commentaires en anglais, avec l'en-tete du projet. Commits en
  francais, par chemin, termines par la ligne `Co-Authored-By` de la session.
- Un geste ou un reglage vaut une annulation.
- Les tests n'ecrivent jamais dans `assets/` ni `cache/` : `tmp_path` ou les fixtures existantes.
- **Jamais committes :** `game.py`, `config.py`, `display.py`, `entity_renderer.py`, `gfx.py`, `fps_counter.py` et leurs tests (autre
  session) ; les fichiers de Franck dans `assets/` ; `…-bilan.md` ; la ligne F3 du README. Aucune tache n'a besoin d'y toucher.
- Suite complete : `.venv/Scripts/python.exe -m pytest -q -m gpu` et `-m "not gpu"`, dans une copie propre (`git archive HEAD` et
  les fichiers changes). Reference : 1502 tests. Les tests de duree se relancent seuls si la machine est occupee.

## Review Focus

1. A la manette, A pres d'un levier : il repond et le heros ne saute pas, meme si A reste enfonce (Tache 3).
2. Un niveau introuvable ou abime pendant le noir : l'image revient et la main est rendue (Taches 5 et 6).
3. Un script ou un personnage du decor qui demande une scene ou un dialogue pendant un flashback : rien n'en reste au retour
   (Tache 6).
4. Un tremblement ou un zoom au bord de la carte, ou dans une carte plus petite que l'ecran : pas de bord noir en plus, et
   l'image revient a 100 % a la fin (Tache 2).
5. Deux niveaux dont les scenes de debut se renvoient l'une a l'autre : l'editeur previent (Tache 9).

## Fichiers

| Fichier | Role dans cette etape |
|---|---|
| `game_libs/cinematic/script.py` | zoom, tremblement, suite vers un niveau |
| `game_libs/level/components.py`, `game_libs/rendering/level_renderer.py` | ce que montre la camera |
| `game_libs/cinematic/stage.py`, `player.py` | camera ; fin de scene vers un autre niveau |
| `game_libs/ecs_core/ai/action.py` (nouveau) | qui repond a la touche Action |
| `game_libs/ecs_core/ai/components.py`, `runtime.py`, `vocabulary.py` | condition, gardee jusqu'a la fin des actions |
| `game_libs/rendering/action_prompt.py` (nouveau), `game_libs/managers/event.py` | symbole et nom de la touche |
| `game_libs/level_travel.py` (nouveau), `game_libs/level_session.py` | voile noir, niveau suspendu, changement |
| `game_libs/managers/cinematic.py`, `dialog.py`, `game_libs/assets_registry.py` | mise de cote ; decor prepare pour une scene |
| `editor/scene_settings.py`, `scene_tools.py`, `viewport.py`, `scene_editor.py` | reglages et vue de la camera |
| `editor/scene_passages.py`, `panels.py`, `play.py` | suites, scene de debut, partie dans un autre niveau |
| `editor/scene_checks.py`, `validation.py` | problemes |
| `assets/ai_scripts/templates/action.ai` (nouveau) | modele « Repond a la touche Action » |

---

### Task 1: Zoom, tremblement et niveau suivant dans le format

**Files:** Modify `game_libs/cinematic/script.py`. Test `tests/test_cinematic_script.py`.

**Interfaces — produces:**
- Point cle de camera : `zoom` (nombre de 1 a `MAX_ZOOM = 3.0`), `shake` (0 a 1), avec ou sans `pos`/`follow`.
- `Frame.zoom: float = 1.0`, `Frame.shake: float = 0.0` (derniers champs, avec defaut).
- `Passage.next` accepte `("level", nom)`. `links()` l'ignore, comme `("cinematic", …)`.
- `wave(t: float) -> Point` : deplacement du tremblement a un instant, chaque valeur entre -1 et 1.
- `cuts()` rend `True` au premier point cle de `zoom`, et a celui qui est atteint « d'un coup ».

- [ ] **Step 1 : tests qui echouent**

```python
def camera(*keys) -> dict:
    return {"kind": "camera", "keys": list(keys)}


def test_zoom_and_shake_glide() -> None:
    part = parse("s", scene(camera({"t": 1, "zoom": 1, "shake": 0}, {"t": 3, "zoom": 2, "shake": 1}))).passages[0]
    assert [frame_at(part, t, {CAMERA: (5, 6)}).zoom for t in (0, 1, 2, 3, 4)] == [1, 1, 1.5, 2, 2]
    middle = frame_at(part, 2, {CAMERA: (5, 6)})
    assert middle.shake == 0.5 and middle.camera is None


def test_zoom_does_not_move_the_camera() -> None:
    part = parse("s", scene(camera({"t": 0, "pos": [0, 0]}, {"t": 1, "zoom": 2}, {"t": 2, "pos": [100, 0]}))).passages[0]
    assert frame_at(part, 1, {}).camera.start == (50, 0)


def test_a_passage_keeps_the_zoom_of_the_last_one() -> None:
    left = frame_at(parse("s", scene(camera({"t": 0, "zoom": 2, "shake": 1}))).passages[0], 4, {})
    now = frame_at(parse("s", scene()).passages[0], 0, {}, left)
    assert (now.zoom, now.shake) == (2, 1)


@pytest.mark.parametrize("key", [{"zoom": 0.9}, {"zoom": 3.1}, {"zoom": "2"}, {"shake": 1.5}])
def test_zoom_out_of_reach(key) -> None:
    with pytest.raises(CinematicError, match="« s »"):
        parse("s", scene(camera({"t": 0, **key})))


def test_a_passage_may_lead_to_a_level() -> None:
    part = parse("s", scene(passages=[passage("A", next={"level": "Grotte"})])).passages[0]
    assert part.next == ("level", "Grotte") and links(part) == []


def test_the_shake_depends_on_the_instant_only() -> None:
    waves = [wave(t / 20) for t in range(200)]
    assert waves == [wave(t / 20) for t in range(200)] and len(set(waves)) > 15
    assert all(abs(x) <= 1 and abs(y) <= 1 for x, y in waves)


def test_a_sudden_zoom_is_a_cut() -> None:
    part = parse("s", scene(camera({"t": 1, "zoom": 1}, {"t": 2, "zoom": 2}, {"t": 3, "zoom": 3, "ease": "step"}))).passages[0]
    assert [cuts(part, t - 0.05, t) for t in (1, 2, 3)] == [True, False, True]
```

Le cas `[passage("A", next={"level": "x"})]` de `test_links_that_cannot_be_followed` devient `next={"map": "x"}`.

- [ ] **Step 2 :** `pytest tests/test_cinematic_script.py -q` → echecs : `wave` introuvable, « point cle illisible ».
- [ ] **Step 3 : implementer.** `wave(t) = (sin(2π·6·t), sin(2π·7·t + 1))` : assez lent pour 20 tics par seconde.
- [ ] **Step 4 :** meme commande → tout passe.
- [ ] **Step 5 :** commit « Cinematiques : zoom, tremblement et niveau suivant dans le format ».

---

### Task 2: La camera zoome et tremble

**Files:** Modify `game_libs/level/components.py`, `game_libs/rendering/level_renderer.py`, `game_libs/cinematic/stage.py`,
`game_libs/cinematic/player.py`. Test `tests/test_level_render.py`, `tests/test_cinematic_stage.py`, `tests/test_cinematic_play.py`.

**Interfaces**
- Consumes : `Frame.zoom`, `Frame.shake`, `wave(t)`, `cuts()`.
- Produces :
  - `Camera.zoom: float = 1.0`, `Camera.shake: float = 0.0`, `Camera.wave: tuple[float, float] = (0.0, 0.0)`.
  - `Camera.shown() -> tuple[Vector2, float]` : centre et grossissement de ce qui est montre.
    `a = SHAKE * shake` ; centre = `pos + wave * a / zoom` ; grossissement = `zoom / (1 - 2 * a / size[1])`. `SHAKE = 24`.
  - `Camera.view_size() -> tuple[float, float]` : `size` divisee par `zoom`, a passer a `clamp_camera`.
  - `LevelRenderer.shown: tuple[Vector2, float]` : centre et grossissement de la derniere image dessinee.
  - `Stage.show(t)` regle les trois champs. `CinematicPlayer` les ramene a 1 et 0 en `RETURN` s, aussitot si la scene finit
    au noir ou sur une erreur.

- [ ] **Step 1 : tests qui echouent**

```python
# test_level_render.py (sans GPU)
@pytest.mark.parametrize("zoom", [1, 1.7, 3])
@pytest.mark.parametrize("corner", [(0, 0), (99999, 99999)])
def test_a_shake_never_shows_outside_the_map(zoom, corner) -> None:
    tilemap = _tilemap([[0] * 50 for _ in range(30)])          # 2400 x 1440
    camera = Camera(Vector2(corner), (1920, 1080), zoom, 1.0)
    camera.pos = clamp_camera(camera.pos, camera.view_size(), tilemap)
    for t in range(200):
        camera.wave = wave(t / 20)
        center, scale = camera.shown()
        w, h = 960 / scale, 540 / scale
        assert center.x - w >= -1e-6 and center.y - h >= -1e-6
        assert center.x + w <= 2400 + 1e-6 and center.y + h <= 1440 + 1e-6


def test_a_still_camera_shows_what_it_did() -> None:
    assert Camera(Vector2(960, 700), (1920, 1080)).shown() == (Vector2(960, 700), 1)


# test_cinematic_stage.py
def test_the_edges_are_nearer_when_zoomed() -> None:
    session = open_prison(IDLE)
    stage = Stage(session.level, parse("s", scene({"kind": "camera", "keys": [{"t": 0, "pos": [0, 0], "zoom": 2, "shake": 0.5}]})))
    stage.start(stage.cinematic.passages[0])
    stage.show(1)
    camera = session.level.camera
    assert (tuple(camera.pos), camera.zoom, camera.shake, camera.wave) == ((480, 270), 2, 0.5, wave(1))
    stage.rewind()
    assert (camera.zoom, camera.shake) == (1, 0)


# test_cinematic_play.py
ZOOMED = {"kind": "camera", "keys": [{"t": 0, "pos": [1500, 700], "zoom": 2, "shake": 1}]}


def test_the_zoom_goes_back_with_the_camera() -> None:
    session = open_prison(IDLE, start="s", scenes={"s": scene(ZOOMED, length=1)})
    run(session, 1.1)
    zooms = []
    while session.cinematic is not None:
        zooms.append(session.level.camera.zoom)
        run(session, DT)
    assert len(zooms) in (10, 11) and zooms == sorted(zooms, reverse=True) and zooms[0] > 1.5
    assert (session.level.camera.zoom, session.level.camera.shake) == (1, 0)


@pytest.mark.parametrize("more", [{"kind": "screen", "keys": [{"t": 1, "black": 1}]}, None])
def test_no_zoom_is_left(more, hands) -> None:
    """Whether the scene ends in the dark or is skipped."""
    session = open_prison(IDLE, start="s", scenes={"s": scene(ZOOMED, *([more] if more else []), length=3)})
    run(session, 0.2)
    hold(session, hands, 1.6)
    run(session, 0.7)
    assert session.cinematic is None and (session.level.camera.zoom, session.level.camera.shake) == (1, 0)


def test_the_next_scene_starts_from_the_zoom() -> None:
    first = scene(passages=[passage("A", ZOOMED, length=1, next={"cinematic": "b"})])
    session = open_prison(IDLE, start="a", scenes={"a": first, "b": scene(length=1)})
    run(session, 1.5)
    assert session.cinematic.name == "b" and session.level.camera.zoom == 2


def test_the_middle_of_the_picture_is_enlarged(dm) -> None:
    """A tile at the centre of the view covers twice as many pixels; the return is exact at 100 %."""
```

Le dernier test dessine la prison a zoom 1 puis 2 avec `LevelRenderer.render`, une tuile isolee au centre, et compare les largeurs
mesurees dans `end_frame(capture=True)` : 48 puis 96 a 2 pixels pres. L'image a zoom 1 est identique, au pixel, a celle d'avant ce plan
(`gfx.set_world_camera(*camera.rect.topleft)` appele directement par le test).

- [ ] **Step 2 :** `pytest tests/test_level_render.py tests/test_cinematic_stage.py tests/test_cinematic_play.py -q` → echecs : `zoom` inconnu.
- [ ] **Step 3 : implementer.** `LevelRenderer.update` retient aussi `zoom`, `shake` et `wave` ; `render` les interpole avec `alpha`, puis
  arrondit le centre a `1 / grossissement` pixel. A zoom 1 et sans tremblement, l'arrondi reste celui d'aujourd'hui. Les fonds
  recoivent `parallax_camera` = la camera de taille entiere ramenee dans la carte par `clamp_camera`.
- [ ] **Step 4 :** meme commande, plus `tests/test_level_view.py tests/test_held_entities.py` → tout passe.
- [ ] **Step 5 :** commit « Cinematiques : la camera zoome et tremble ».

---

### Task 3: La touche Action sur une entite

**Files:** Create `game_libs/ecs_core/ai/action.py`. Modify `game_libs/ecs_core/ai/components.py`, `runtime.py`, `vocabulary.py`,
`game_libs/level/level.py`, `game_libs/level_session.py`, `game_libs/cinematic/stage.py` (`restart`). Test `tests/test_action_key.py` (nouveau),
`tests/test_ai_vocabulary.py`, `tests/helpers_scene.py`.

**Interfaces — produces:**
- `ActionKey` (dataclass, `Level.action`) : `near: int | None` (qui montre le symbole), `asked: int | None` (qui vient d'etre appele),
  `answering: set[int]` (situations en cours).
- `look(level: Level) -> int | None` dans `action.py` : l'entite la plus proche qui repondrait. Sont ecartees celles qui sont tenues,
  absentes, arretees par une erreur ou deja en train de repondre.
- `uses_action(condition: AICondition) -> bool` : elle parle de la touche, meme au fond d'un `and`, `or`, `not`.
- `AIPageLogic.page_for(eid, engine, level, runtime) -> int` : rang de la situation a suivre, -1 sinon.
- Condition `action_pressed(distance)`. Phrase : `Phrase("action_pressed", "le joueur appuie sur Action pres de moi, a moins de {distance}",
  "Joueur", {"distance": Param("Distance", "number", 96, "px")})`.
- `helpers_scene.LEVER`, script ci-dessous ; `Hands.pad(*boutons)` : manette branchee, ces boutons enfonces.

**Regles :**
- `action_pressed` est vraie si l'entite est dans `answering`, ou si elle est `asked` et que le joueur est a moins de `distance`.
- Une entite repondrait si `page_for` avec `asked = elle` donne une autre situation que sans, et que cette situation parle de la touche.
- Quand une situation qui parle de la touche est choisie alors que l'entite est `asked`, elle entre dans `answering`. Elle en sort a la
  fin des actions, au passage a une situation qui n'en parle pas, ou dans `restart()`.
- `_step` : `near = look(level)` seulement si aucune scene n'a les commandes, `None` sinon. `ACTION` `PRESSED` et `near` → `asked = near`
  pour ce tic seulement. Si `JUMP` est `PRESSED` au meme tic, il rejoint `_waited` : il ne compte pas avant d'etre relache.

- [ ] **Step 1 : tests qui echouent.** Le levier (`e1`) est a 60 px du heros.

```python
LEVER = ("page:\n    condition: and(action_pressed(96), not(variable(tire==True)))\n    commands:\n        set_variable debut True\n"
         "        wait 1\n        set_variable tire True\n\npage:\n    condition: True\n    commands:\n        idle\n")


def lever(x: float = HERO[0] + 60, id: str = "e1", script: str = "lever") -> dict:
    return entity(x, FLOOR_Y, id, script)


def test_action_plays_the_whole_situation(hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.2)
    assert near(session) == "e1"
    hands.tap(session, "ACTION")
    assert memory(session, "e1") == {"debut": True} and near(session) is None      # it answers already
    run(session, 1.2)
    assert memory(session, "e1")["tire"] is True and not session.level.action.answering


def test_nothing_to_answer_no_sign(hands) -> None:
    """The lever is pulled: Action does nothing there any more, and says so."""
    session = open_prison(lever(), scripts={"lever": LEVER})
    hands.tap(session, "ACTION")
    run(session, 1.5)
    assert near(session) is None


def test_too_far(hands) -> None:
    session = open_prison(lever(HERO[0] + 150), scripts={"lever": LEVER})
    hands.tap(session, "ACTION")
    assert near(session) is None and memory(session, "e1") == {}


def test_only_the_nearest_answers(hands) -> None:
    session = open_prison(lever(HERO[0] + 80, "e1"), lever(HERO[0] + 50, "e2"), scripts={"lever": LEVER})
    hands.tap(session, "ACTION")
    assert memory(session, "e2") == {"debut": True} and memory(session, "e1") == {}


def test_a_does_not_jump_near_a_lever(hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.5)
    ground = pos(session, "player")
    hands.pad("A")
    run(session, 0.6)                                   # held after the answer has begun
    assert pos(session, "player") == ground and memory(session, "e1")["debut"] is True
    hands.pad()
    run(session, 1)
    hands.pad("A")                                      # pulled: A jumps again
    run(session, 0.2)
    assert pos(session, "player")[1] < ground[1]


def test_space_still_jumps_near_a_lever(hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.5)
    ground = pos(session, "player")
    hands.down.add("SPACE")
    run(session, 0.2)
    assert pos(session, "player")[1] < ground[1] and memory(session, "e1") == {}


def test_a_more_urgent_situation_takes_over(hands) -> None:
    """A situation placed before it becomes true: the answer is dropped, not kept for later."""
    script = LEVER.replace("page:", "page:\n    condition: variable(stop==True)\n    commands:\n        idle\n\npage:", 1)
    session = open_prison(lever(), scripts={"lever": script})
    hands.tap(session, "ACTION")
    memory(session, "e1")["stop"] = True
    run(session, 0.2)
    assert not session.level.action.answering


def test_no_sign_during_a_scene_nor_for_who_it_holds(hands) -> None:
    held = scene(actor("e1", {"t": 0, "pos": None}), length=2)
    session = open_prison(lever(), scripts={"lever": LEVER}, start="s", scenes={"s": held})
    run(session, 0.5)
    hands.tap(session, "ACTION")
    assert near(session) is None and memory(session, "e1") == {}


def test_a_scene_started_with_action(hands) -> None:
    """The press that starts a scene does not skip it; the situation ends after it."""
    script = "page:\n    condition: action_pressed(96)\n    commands:\n        cinematic s\n        set_variable vu True\n"
    session = open_prison(lever(script="talk"), scripts={"talk": script}, scenes={"s": scene(length=3)})
    hands.down.add("ACTION")
    run(session, 2)
    assert session.cinematic is not None and session.cinematic.skip == 0
    hands.down.clear()
    run(session, 2.5)
    assert memory(session, "e1") == {"vu": True} and session.cinematic is None


def test_inside_an_if_it_never_starts(hands) -> None:
    script = "page:\n    condition: True\n    commands:\n        if action_pressed(96):\n            set_variable a True\n"
    session = open_prison(lever(script="si"), scripts={"si": script})
    hands.tap(session, "ACTION")
    assert near(session) is None and memory(session, "e1") == {}
```

`near(session)` rend l'`id` de `level.action.near` ou `None` ; `memory(session, id)` rend `_ai_state` ; `pos` est celui de `test_cinematic_play.py`, a
deplacer dans `helpers_scene.py`. Dans `test_ai_vocabulary.py` : la phrase est proposee, et `parse_condition("action_pressed(96)")` donne
`{"distance": 96}`.

- [ ] **Step 2 :** `pytest tests/test_action_key.py -q` → echecs : condition introuvable.
- [ ] **Step 3 : implementer.** Dans un « Si », la condition ne lit que `answering` : `ai_if` met `asked` a `None` le temps de la resoudre.
- [ ] **Step 4 :** `pytest tests/test_action_key.py tests/test_ai.py tests/test_ai_vocabulary.py tests/test_cinematic_play.py tests/test_level_session.py -q` → tout passe.
- [ ] **Step 5 :** commit « Jeu : une entite repond a la touche Action ».

---

### Task 4: Le symbole

**Files:** Create `game_libs/rendering/action_prompt.py`. Modify `game_libs/managers/event.py`, `game_libs/level_session.py`. Test
`tests/test_action_key.py`, `tests/test_events.py`.

**Interfaces**
- Consumes : `Level.action.near`, `LevelRenderer.shown`.
- Produces : `EventManager.label_of(action: str) -> str` : premier bouton si une manette est branchee et que l'action en a un, sinon
  premiere touche, sinon « ? ». `prompt_place(gfx_size, level, eid, alpha) -> Point` : bas de la bulle, a l'ecran, 14 px au-dessus de
  l'entite, ramene dans l'ecran. `draw_prompt(gfx, level, eid, alpha, label) -> None`.

- [ ] **Step 1 : tests qui echouent.** `draw(session)` dessine une image du jeu et rend ses pixels (`end_frame(capture=True)[..., :3].copy()`).

```python
def test_the_sign_is_above_who_answers(hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.5)
    box = session.engine.get_component(session.level.find("e1").eid, C.HITBOX).rect
    draw(session)
    center, _ = LevelRenderer.shown
    x, y = prompt_place((1920, 1080), session.level, session.level.action.near, 1.0)
    assert (x, y) == pytest.approx((box.centerx - center.x + 960, box.top - center.y + 540 - 14), abs=1)


def test_the_sign_is_drawn_only_when_it_answers(hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.5)
    shown = draw(session)
    session.level.action.near = None
    changed = np.argwhere((shown != draw(session)).any(axis=2))
    assert 300 < len(changed) < 6000


def test_label_of_an_action(hands) -> None:
    assert EventManager.label_of("ACTION") == "E"
    hands.pad()
    assert EventManager.label_of("ACTION") == "A"
```

- [ ] **Step 2 :** `pytest tests/test_action_key.py tests/test_events.py -q` → echecs : `prompt_place`, `label_of` introuvables.
- [ ] **Step 3 : implementer.** Bulle sombre a bord clair avec une petite pointe, police `theme.text_font()`, dessinee dans `gfx.ui()` apres le
  niveau et avant la boite de dialogue. La position suit l'entite entre deux tics comme `EntityRenderer`.
- [ ] **Step 4 :** meme commande → tout passe. Regarder une capture en 1920x1080 et en 1280x720 : lisible, sans cacher l'entite.
- [ ] **Step 5 :** commit « Jeu : un symbole montre qui repond a Action ».

---

### Task 5: Aller a un autre niveau

**Files:** Create `game_libs/level_travel.py`. Modify `game_libs/level_session.py`, `game_libs/cinematic/player.py`. Test
`tests/test_level_travel.py` (nouveau), `tests/helpers_scene.py`.

**Interfaces — produces:**
- `Travel(go: Callable[[], None], black: float = 0.0)` ; `tick(dt) -> None` ; `black: float` ; `waiting: bool` (le jeu est arrete) ; `done: bool`.
  `FADE = 0.5`. Le noir complet reste un tour de boucle, pour etre affiche, puis `go()` est appele ; le noir s'efface ensuite
  pendant que le jeu a repris.
- `LevelSession.travel: Travel | None`. `LevelSession.go_to(level: str, black: float = 0.0) -> bool` : `False` si le niveau n'existe pas.
- `helpers_scene.write_cave(*entities, scenes=None, start="")` : niveau « Grotte », meme taille que la prison, sans barreaux, musique
  « cave », heros en `CAVE_HERO = (600, FLOOR_Y)`. `until(session, test, limit=10.0)` : avance tic par tic, echoue passe la limite.

- [ ] **Step 1 : tests qui echouent**

```python
def leads(level: str = "Grotte", *tracks, length: float = 1) -> dict:
    return scene(passages=[passage("A", *tracks, length=length, next={"level": level})])


def test_the_black_is_seen_before_the_game_stops() -> None:
    gone = []
    travel = Travel(lambda: gone.append(travel.black))
    for _ in range(10):
        travel.tick(0.05)
    assert travel.black == pytest.approx(1) and travel.waiting and not gone
    travel.tick(0.05)
    assert gone == [1] and not travel.waiting and not travel.done
    for _ in range(10):
        travel.tick(0.05)
    assert travel.done and travel.black == 0


def test_a_scene_leads_to_a_level(hands) -> None:
    write_cave(entity(*COMPANION, "c1", None))
    session = open_prison(IDLE, start="s", scenes={"s": leads()})
    until(session, lambda: session.level.name == "Grotte")
    assert session.travel.black == 1 and session.bgm == "cave" and session.cinematic is None
    until(session, lambda: session.travel is None)
    x, _ = pos(session, "player")
    hands.down.add("RIGHT")
    run(session, 0.5)
    assert pos(session, "player")[0] > x


def test_the_new_level_plays_its_own_start() -> None:
    write_cave(scenes={"arrivee": scene(level="Grotte")}, start="arrivee")
    session = open_prison(IDLE, start="s", scenes={"s": leads()})
    until(session, lambda: session.level.name == "Grotte")
    run(session, 0.2)
    assert session.cinematic.name == "arrivee"


def test_skipping_leads_there_too(hands) -> None:
    write_cave()
    session = open_prison(IDLE, start="s", scenes={"s": leads(length=60)})
    run(session, 0.1)
    hold(session, hands, 1.6)
    until(session, lambda: session.level.name == "Grotte", 2)


def test_already_dark_there_is_no_second_fade() -> None:
    write_cave()
    session = open_prison(IDLE, start="s", scenes={"s": leads("Grotte", {"kind": "screen", "keys": [{"t": 1, "black": 1}]})})
    until(session, lambda: session.travel is not None)
    assert session.travel.black == 1


@pytest.mark.parametrize("damage", ["missing", "unreadable"])
def test_a_level_that_cannot_be_loaded(damage, hands) -> None:
    if damage == "unreadable":
        write_cave()
        AssetsRegistry.set_memory("tilemap", "Grotte", {"size": "?"})
    session = open_prison(IDLE, start="s", scenes={"s": leads()})
    run(session, 4)
    assert session.level.name == "Prison" and session.travel is None and session.cinematic is None
    assert not session.level.camera_held and session.bgm == "calm"
    x, _ = pos(session, "player")
    hands.down.add("RIGHT")
    run(session, 0.5)
    assert pos(session, "player")[0] > x


def test_the_time_spent_loading_is_not_played(monkeypatch) -> None:
    write_cave(scenes={"arrivee": scene(level="Grotte")}, start="arrivee")
    session = open_prison(IDLE, start="s", scenes={"s": leads()})
    until(session, lambda: session.level.name == "Grotte")
    session.update(3.0)                                 # what the clock says after a long loading
    assert session.cinematic is None or session.cinematic.t <= 0
```

- [ ] **Step 2 :** `pytest tests/test_level_travel.py -q` → echecs : module introuvable.
- [ ] **Step 3 : implementer.** `update` : tant que `travel.waiting`, seul le voile avance ; la boucle des tics s'arrete des qu'un voyage
  commence. Le niveau suivant est charge dans un nouveau `Engine` **avant** d'oublier quoi que ce soit du niveau actuel ; `load()` et
  `go_to()` partagent cette partie. `set_music` passe d'une musique a l'autre. Le voile est dessine par `draw_overlay` au-dessus de tout.
  `CinematicPlayer._finish` recoit la suite entiere (`passage.next`) ; pour un niveau, il appelle `go_to(nom, self.black)`, puis `_end`.
- [ ] **Step 4 :** `pytest tests/test_level_travel.py tests/test_cinematic_play.py tests/test_level_session.py tests/test_scenes_smoke.py -q` → tout passe.
- [ ] **Step 5 :** commit « Jeu : une scene peut mener a un autre niveau ».

---

### Task 6: Scene a part

**Files:** Modify `game_libs/level_session.py`, `game_libs/cinematic/player.py`, `game_libs/managers/cinematic.py`, `game_libs/managers/dialog.py`,
`game_libs/assets_registry.py`. Test `tests/test_level_travel.py`, `tests/test_cinematic_play.py`.

**Interfaces**
- Consumes : `Travel`, `write_cave`, `until`.
- Produces :
  - `CinematicManager.suspend() -> object` et `resume(state: object) -> None`, de meme pour `DialogManager` : mettre tout de cote et
    repartir a vide, puis tout reprendre.
  - `AssetsRegistry.load_level(level_name, engine, nav=True, scene: str | None = None)` : `scene` remplace la cinematique de debut, pour
    que les decors qu'elle modifie soient prepares.
  - `LevelSession.main: Level` (propriete) : le niveau de la partie, meme pendant une scene a part.

**Regles :**
- Une scene demandee dont le decor n'est pas le niveau montre lance un `Travel`, noir d'emblee si elle est demandee par le debut du
  niveau. A l'arrivee, le niveau montre est suspendu s'il est celui de la partie, sinon oublie.
- Une scene dont le decor est le niveau suspendu y ramene, et s'y joue.
- La derniere scene finie dans un decor a part ramene au niveau suspendu : files reprises, scene demandee marquee finie, musique
  d'avant, camera posee a sa place de jeu a zoom 1.
- Une scene deja jouee ou `scenes=False` : aucun voyage.
- En changeant de niveau : `EntityRenderer._last_pos` vide, `LevelRenderer` sans image precedente, `DisplayManager.reset_history()`.

- [ ] **Step 1 : tests qui echouent.** `TELLS` : `cinematic souvenir`, puis `set_variable vu True`, puis `wait 60`, pour l'entite `e1`.

```python
FLASH = scene({"kind": "sound", "keys": [{"t": 0, "bgm": "run"}]}, actor("player", {"t": 0, "pos": [900, FLOOR_Y]}),
              level="Grotte", length=1)


def flashback(**options):
    write_cave(entity(*COMPANION, "c1", None), scenes={"souvenir": FLASH, **options.pop("scenes", {})})
    return open_prison(entity(*COMPANION, "e1", "tells"), scripts={"tells": TELLS}, **options)


def test_there_and_back(hands) -> None:
    session = flashback()
    run(session, 0.1)
    prison, engine, hero = session.level, session.engine, pos(session, "player")
    until(session, lambda: session.level.name == "Grotte")
    assert session.main is prison and session.bgm == "cave"
    run(session, 0.3)
    assert pos(session, "player") == (900, FLOOR_Y) and session.bgm == "run"
    until(session, lambda: session.level is prison)
    assert session.engine is engine and pos(session, "player") == hero and session.bgm == "calm"
    until(session, lambda: session.travel is None)
    assert memory(session, "e1") == {"vu": True} and session.cinematic is None
    x, _ = pos(session, "player")
    hands.down.add("RIGHT")
    run(session, 0.5)
    assert pos(session, "player")[0] > x


def test_time_stands_still_in_the_level_left() -> None:
    """A companion on its way is found where it was."""
    write_cave(scenes={"souvenir": FLASH})
    session = open_prison(entity(*COMPANION, "e1", "tells"), entity(1500, FLOOR_Y, "e2", "walks"),
                          scripts={"tells": TELLS, "walks": "page:\n    condition: True\n    commands:\n        move_left 600\n"})
    until(session, lambda: session.travel is not None)
    place = pos(session, "e2")
    until(session, lambda: session.level.name == "Grotte")
    until(session, lambda: session.level.name == "Prison")
    assert pos(session, "e2") == place


def test_a_level_may_start_with_a_flashback() -> None:
    session = flashback(start="souvenir")
    run(session, DT)
    assert session.travel.black == 1


def test_what_the_set_asks_for_is_forgotten() -> None:
    noisy = "page:\n    condition: True\n    commands:\n        dialog evasion\n        cinematic evasion\n"
    write_cave(entity(*COMPANION, "c1", "noisy"), scenes={"souvenir": FLASH})
    session = open_prison(entity(*COMPANION, "e1", "tells"), scripts={"tells": TELLS, "noisy": noisy})
    until(session, lambda: session.level.name == "Grotte")
    until(session, lambda: session.level.name == "Prison")
    run(session, 1)
    assert session.cinematic is None and session._dialog_name is None and memory(session, "e1") == {"vu": True}


def test_scenes_in_several_sets() -> None:
    """Prison, cave, prison: the last one plays in the level left, then gives the hand back."""
    there = scene(level="Grotte", passages=[passage("A", length=0.5, next={"cinematic": "retour"})])
    zoomed = scene(passages=[passage("A", ZOOMED, length=0.5, next={"cinematic": "souvenir"})])
    session = flashback(start="depart", scenes={"souvenir": there, "depart": zoomed, "retour": scene(length=0.5)})
    seen = {}                                           # in the order they are met
    for _ in range(160):
        run(session, DT)
        if session.cinematic is not None:
            seen[session.level.name, session.cinematic.name] = True
    assert list(seen) == [("Prison", "depart"), ("Grotte", "souvenir"), ("Prison", "retour")]
    assert session.cinematic is None and session.travel is None
    assert not session.level.camera_held and session.level.camera.zoom == 1


def test_skipping_a_flashback(hands) -> None:
    long = {**FLASH, "passages": [{**FLASH["passages"][0], "length": 60}]}
    session = flashback(scenes={"souvenir": long})
    until(session, lambda: session.level.name == "Grotte")
    hold(session, hands, 1.6)
    until(session, lambda: session.level.name == "Prison" and session.travel is None, 3)
    assert memory(session, "e1") == {"vu": True}


@pytest.mark.parametrize("damage", ["level", "scene"])
def test_a_flashback_that_cannot_be_played(damage) -> None:
    session = flashback(scenes={"souvenir": scene(actor("nobody", {"t": 0, "pos": None}), level="Grotte")} if damage == "scene" else {})
    if damage == "level":
        AssetsRegistry.set_memory("tilemap", "Grotte", {"size": "?"})
    run(session, 4)
    assert session.level.name == "Prison" and session.travel is None and session.bgm == "calm"
    assert memory(session, "e1") == {"vu": True}


def test_a_flashback_may_lead_to_a_level() -> None:
    away = scene(level="Grotte", passages=[passage("A", length=0.5, next={"level": "Grotte"})])
    session = flashback(scenes={"souvenir": away})
    until(session, lambda: session.level.name == "Grotte" and session.main is session.level)
    until(session, lambda: session.travel is None)
    assert session.cinematic is None


def test_no_travel_without_scenes() -> None:
    session = flashback()
    session.scenes = False
    run(session, 1)
    assert session.travel is None and memory(session, "e1") == {"vu": True}
```

Dans `test_cinematic_play.py`, le test qui attend qu'une scene d'un autre niveau soit refusee devient : niveau introuvable, la main est rendue.

- [ ] **Step 2 :** `pytest tests/test_level_travel.py -q` → echecs : la scene a part n'est pas jouee.
- [ ] **Step 3 : implementer.** Le niveau suspendu est une petite dataclass `_Suspended` (moteur, niveau, `bgm`, `bgs`, dialogue en cours, etats des
  deux files, `by`). La scene d'un decor a part est creee avec `by=None`. Quand elle finit, la session prend la suite : le retour de
  camera du lecteur n'a pas lieu dans le decor.
- [ ] **Step 4 :** `pytest tests/test_level_travel.py tests/test_cinematic_play.py tests/test_cinematic_stage.py tests/test_navigation.py -q` → tout passe.
- [ ] **Step 5 :** commit « Cinematiques : scenes a part, le niveau quitte attend ».

---

### Task 7: Zoom et tremblement dans l'editeur

**Files:** Modify `editor/scene_settings.py`, `editor/scene_tools.py`, `editor/viewport.py`, `editor/scene_editor.py`, `editor/scene_edits.py`. Test
`tests/test_editor_scene_play.py`, `tests/test_editor_scene_tools.py`, `tests/test_editor_scene_edits.py`.

**Interfaces**
- Consumes : `Camera.shown()`, `Camera.view_size()`, `MAX_ZOOM`, `Frame.zoom`, `Frame.shake`.
- Produces : champs `track:zoom` (« Zoom », 100 a 300 %, pas de 10) et `track:shake` (« Secousse », 0 a 100 %, pas de 10) dans le panneau de la
  piste Camera, avec le bouton « Ne rien demander a cet instant ». Texte : « Zoom : 100 % montre l'image normale. Secousse : comme un choc ou
  un seisme ; 0 pour l'arreter. »

- [ ] **Step 1 : tests qui echouent**
  - `test_setting_the_zoom` : curseur a 1 s, 200 dans `track:zoom` → le point cle `{"t": 1, "zoom": 2}` ; `scene.level.camera.zoom == 2` ; une annulation l'enleve.
  - `test_the_frame_is_what_is_seen` : a zoom 2, le cadre dessine par l'outil fait la moitie de `CAMERA_SIZE`, et se saisit par ce bord.
  - `test_dragging_a_zoomed_camera_to_the_corner` : a zoom 2, glisser vers (0, 0) ecrit `pos` = (480, 270).
  - `test_the_view_of_the_camera_is_that_of_the_game` : etendre le test existant de comparaison (`test_editor_scene_play.py:155`) avec les couples
    zoom et tremblement `(1, 0)`, `(1.5, 0)`, `(2, 1)` : ecart de 1 au plus par pixel avec `LevelRenderer.render`.
  - `test_pointing_in_a_zoomed_view` : `viewport.game_point` au milieu du bord gauche rend `camera.pos.x - 480` a zoom 2.
  - `test_moving_the_camera_keeps_its_zoom` : deplacer la camera sur un point cle qui a un zoom garde ce zoom.
- [ ] **Step 2 :** `pytest tests/test_editor_scene_play.py tests/test_editor_scene_tools.py tests/test_editor_scene_edits.py -q` → echecs : `track:zoom` introuvable.
- [ ] **Step 3 : implementer.** `render_game` et `game_point` partent de `camera.shown()`. `gfx.view` s'ancre en haut a gauche : lui passer
  `centre - taille / 2 / grossissement`. Le bouton « Agrandir la carte » qui decale les scenes ne touche pas au zoom.
- [ ] **Step 4 :** meme commande → tout passe. Regarder une capture du panneau en 1280x720.
- [ ] **Step 5 :** commit « Editeur : zoom et tremblement de la camera ».

---

### Task 8: La touche Action dans l'editeur

**Files:** Create `assets/ai_scripts/templates/action.ai`. Modify `editor/validation.py`. Test `tests/test_editor_templates.py`,
`tests/test_editor_validation.py`, `tests/test_editor_block_settings.py`.

**Interfaces — consumes :** la phrase `action_pressed` (Tache 3), deja proposee par la liste des conditions.

- [ ] **Step 1 : tests qui echouent**

Le modele :

```
# Repond a la touche Action

args:
    dialogue: dialog  # Dialogue
    distance: int = 96  # Distance

page:
    condition: action_pressed($distance)
    commands:
        dialog $dialogue
```

  - `test_the_action_template` : une entite avec ce modele et le dialogue `evasion` : rien n'est dit avant l'appui ; apres, le dialogue est dit une
    fois ; a sa fin le symbole revient.
  - `test_the_sentence_of_action` : choisir la condition dans la liste d'une situation ecrit `action_pressed(96)`, relu a l'identique ; la situation se
    lit « Quand le joueur appuie sur Action pres de moi, a moins de 96 px ».
  - `test_action_inside_an_if` : avertissement « Dans « x », « le joueur appuie sur Action » ne se declenche pas dans un « Si » : mettez-la dans une
    situation (« Quand… »). », cliquable vers le bloc. Aucun avertissement si la situation qui contient ce « Si » parle deja de la touche.
  - `test_action_after_always` : la situation placee apres « toujours » garde l'avertissement existant.
- [ ] **Step 2 :** `pytest tests/test_editor_templates.py tests/test_editor_validation.py tests/test_editor_block_settings.py -q` → echecs.
- [ ] **Step 3 : implementer** dans `_Checker._blocks`, avec `walk()` et une recherche dans `Condition.inner`.
- [ ] **Step 4 :** meme commande → tout passe.
- [ ] **Step 5 :** commit « Editeur : modele et verification de la touche Action ».

---

### Task 9: Autres niveaux dans l'editeur

**Files:** Modify `editor/scene_passages.py`, `editor/panels.py`, `editor/scene_checks.py`, `editor/validation.py`, `editor/play.py`,
`editor/scene_edits.py` (`set_next` accepte `("level", nom)`). Test `tests/test_editor_scene_passages.py`, `tests/test_editor_validation.py`,
`tests/test_editor_scene_play.py`, `tests/test_editor_panels.py`.

**Interfaces**
- Consumes : `Passage.next == ("level", nom)`, `LevelSession.main`.
- Produces : liste « A la fin » : Rendre la main ; **Passages** ; **Cinematiques** ; **Cinematiques d'autres niveaux**, chacune ecrite « souvenir
  (Grotte) » ; **Aller au niveau**, tous les niveaux. « Cinematique de debut » propose aussi celles des autres niveaux, ecrites de meme, apres
  celles du niveau. Sous la liste, pour une scene d'ailleurs : « Elle se passe dans « Grotte », puis le jeu revient ici. »

- [ ] **Step 1 : tests qui echouent**
  - `test_going_to_a_level` : choisir « Grotte » sous « Aller au niveau » ecrit `{"level": "Grotte"}` ; une annulation rend la main.
  - `test_a_scene_of_another_level_can_follow` et `test_starting_with_a_scene_of_another_level` : le nom ecrit dans le fichier est « souvenir », sans « (Grotte) ».
  - `test_a_scene_elsewhere_is_not_a_problem` : scene lancee par un script, dont le decor est « Grotte » : aucun probleme ; l'ancien message « elle ne se
    jouera pas ici » a disparu, de meme que « qui se passe dans un autre niveau ».
  - `test_a_level_that_does_not_exist` : blocage « La cinematique « s » mene au niveau « Z », introuvable. » ; et « La cinematique « s » se passe dans le niveau
    « Z », introuvable. » ; simple avertissement si rien ne joue la scene.
  - `test_levels_that_send_back_for_ever` : debut de Prison → niveau Grotte, debut de Grotte → niveau Prison : « Les niveaux « Grotte » et « Prison » se
    renvoient l'un a l'autre sans fin, sans rendre la main. » Aucun avertissement si l'un des deux n'a pas de scene de debut, ou si une
    reponse permet d'en sortir.
  - `test_problems_of_the_level_left` : pendant un flashback puis dans un autre niveau, Echap : une erreur de script de Prison est signalee sur la
    bonne entite ; une erreur de Grotte ne l'est sur aucune entite de Prison.
  - `test_escape_in_the_middle_of_a_travel` : Echap pendant le noir : l'editeur revient, niveau intact, sans musique restee.
  - `test_play_here_stops_at_the_end` : ▶ sur une scene qui mene a un niveau s'arrete a sa fin, sans changer de niveau, et dit « La suite se voit avec
    Jouer (F5). »
- [ ] **Step 2 :** `pytest tests/test_editor_scene_passages.py tests/test_editor_validation.py tests/test_editor_scene_play.py tests/test_editor_panels.py -q` → echecs.
- [ ] **Step 3 : implementer.** `check_scene` d'une scene d'ailleurs s'arrete apres avoir verifie que son niveau existe : le reste se verifie en
  ouvrant ce niveau. Elle suit pourtant sa suite (`_follower`), pour que rien d'introuvable ne passe. `_stopped` lit `session.main`, et rien si
  son nom n'est pas celui du niveau ouvert.
- [ ] **Step 4 :** meme commande, plus `tests/test_editor_play.py tests/test_editor_scene_model.py` ; `test_checking_stays_quick` reste sous 100 ms → tout passe.
- [ ] **Step 5 :** commit « Editeur : scenes a part et niveau suivant ».

---

### Task 10: Parcours complet et mode d'emploi

**Files:** Modify `README.md` (par morceaux : la ligne F3 n'est pas a committer), `docs/superpowers/specs/2026-12-21-cinematiques-design.md` (statut :
etapes 1 a 3 faites). Test `tests/test_editor_scene_journey.py`.

- [ ] **Step 1 : test `test_a_lever_a_memory_and_the_way_out`.** A la souris et au clavier, dans l'editeur : dans « Grotte », creer la scene
  « souvenir » avec un zoom ; dans « Prison », donner a une entite une situation « le joueur appuie sur Action pres de moi » avec l'action « Lancer la
  cinematique souvenir » ; creer la scene « sortie » qui mene au niveau « Grotte ». Enregistrer, verifier qu'aucun probleme n'est signale, puis F5 :
  le symbole apparait, Action montre la Grotte zoomee, le jeu revient a la meme place, et la sortie mene a la Grotte pour de bon.
- [ ] **Step 2 :** `pytest tests/test_editor_scene_journey.py -q` → tout passe. S'il echoue, corriger la tache en cause, avec un test a elle.
- [ ] **Step 3 : README.** Section « Making a scene » : zoom et tremblement. Nouvelle section « Pressing Action, other levels » : faire repondre une
  entite, creer un flashback (ouvrir le niveau decor, y creer la scene, revenir et la choisir), aller a un autre niveau.
- [ ] **Step 4 :** commit « Cinematiques : parcours de l'etape 3, mode d'emploi ».

---

## Verification finale

- [ ] Suite complete dans une copie propre : tout passe, 1502 tests d'avant compris.
- [ ] Les scenes de Franck (`assets/cinematics/`) et le niveau « Tests » se chargent et se jouent sans erreur, sans etre modifies.
- [ ] Captures regardees : symbole au clavier et a la manette, vue zoomee, panneau Camera, liste « A la fin », en 1920x1080 et 1280x720.
- [ ] `git status` : aucun des fichiers « jamais committes » dans les commits de cette etape.
- [ ] A dire a Franck, non verifiable ici : la manette reelle, le son a l'oreille, la force du tremblement au gout, DLSS avec le zoom.
