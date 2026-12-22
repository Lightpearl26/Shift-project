# Pathfinding des entites — plan d'implementation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** `move_to player` / `move_to x y` / `move_to $dest` dans un `.ai` fait courir et sauter
une entite jusqu'a sa cible, avec exactement la physique du jeu, en reagissant a une cible mobile.

**Architecture :**
1. Les etapes physiques des systemes ECS deviennent des fonctions qui agissent sur un `Body`
   (vue ou copie des composants d'une entite). `physics.step()` rejoue un tick hors moteur.
2. Les IA pilotent leur entite par un `Controlled(source="ai")`, comme le joueur.
3. Un graphe de navigation (points d'appui sur des segments de sol, aretes de chute et de
   saut simulees avec `step`) est construit par (carte, profil), mis en cache, et parcouru
   par A\*.
4. Un `PathFollower` execute le chemin et replanifie.

**Tech stack :** Python 3.13, pytest, pas de nouvelle dependance.

**Spec :** `docs/superpowers/specs/2026-12-20-pathfinding-entites-design.md`

## Global Constraints

- Pas fixe : `dt = 1 / config.TPS_MAX`, et `1 / 20` si `TPS_MAX == 0`. Fonction unique :
  `navigation.nav_dt()`.
- Une seule physique : aucun calcul physique n'est duplique hors de `ecs_core/physics.py`.
- L'IA ne touche jamais `Velocity` ni `Hitbox` pour se deplacer : seulement
  `Controlled.key_state`.
- Aretes : delai maximal de 3 s avant atterrissage. Prediction d'atterrissage : 1,5 s au plus.
- Replanification : changement du segment cible, atterrissage imprevu, aucun progres depuis
  0,5 s, et au minimum toutes les 0,5 s. Jamais en plein vol. Au plus une recherche A\* par tick.
- Arrivee : contact des hitboxes (`rect.inflate(2, 2)`) pour une entite, moins de 8 px
  (`tolerance`) sur le meme segment pour un point.
- Echec : aucun chemin, ou 3 blocages successifs, donne `_ai_state["move_failed"] = True`.
  La variable est remise a False au debut de chaque `move_to`.
- Construction d'un graphe 70×40 non mis en cache : ≤ 2 s. Cache : `cache/navgraphs/`.
- Langue : code et docstrings en anglais, comme le reste du projet ; messages de commit en
  francais.

## Review Focus

1. **Cible inatteignable** (ile isolee) : `move_to` se termine avec `move_failed`, sans boucle
   infinie ni recherche a chaque tick (Tache 9).
2. **Cible hors surface** (point en l'air, joueur sur une entite) : projection sur le segment
   en dessous (Tache 3).
3. **Changement de page pendant un `move_to`** : les touches IA sont relachees et l'entite
   s'arrete (Tache 2).
4. **Entite deviee** (poussee, teleportee) en cours de chemin : replanification et arrivee
   quand meme (Tache 8).
5. **Carte modifiee** : la cle du cache change et le graphe est reconstruit, sans graphe
   perime (Tache 5).

---

## Fichiers

| Fichier | Role |
|---|---|
| `game_libs/ecs_core/physics.py` (nouveau) | `Body`, fonctions par etape, `step`, `key_states` |
| `game_libs/ecs_core/systems.py` | Les systemes physiques appellent `physics` |
| `game_libs/ecs_core/components.py` | `Controlled.source`, `Controlled.prev_held` |
| `game_libs/ecs_core/ai_input.py` (nouveau) | `set_ai_keys`, `release_ai_keys` |
| `game_libs/navigation/__init__.py` (nouveau) | `nav_dt()`, exports |
| `game_libs/navigation/graph.py` (nouveau) | `Segment`, `Edge`, `NavGraph`, segments, localisation |
| `game_libs/navigation/build.py` (nouveau) | Generation des aretes par simulation |
| `game_libs/navigation/cache.py` (nouveau) | Cle de profil et de carte, cache disque |
| `game_libs/navigation/search.py` (nouveau) | A\* |
| `game_libs/navigation/predict.py` (nouveau) | Atterrissage prevu, distance d'arret |
| `game_libs/navigation/follower.py` (nouveau) | `PathFollower`, `Target` |
| `game_libs/navigation/service.py` (nouveau) | `NavService` (graphes par profil, budget A\*) |
| `game_libs/ecs_core/ai/runtime.py`, `ai/components.py` | Nouveau `move_to`, relachement des touches |
| `game_libs/level/level.py`, `assets_registry.py` | `level.nav`, preconstruction au chargement |
| `game_libs/scenes/game_test.py` | `_apply_controls` ne vise que `source == "player"` |
| `game_libs/rendering/nav_debug.py` (nouveau), `level_renderer.py`, `config.py` | Debug |
| `assets/blueprints/TestAI.json` | Ajout de `Mass`, `Jump` |
| `tests/test_physics.py`, `tests/test_navigation.py`, `tests/test_ai.py` | Tests |

Les tests reutilisent les helpers de `tests/test_ai.py` (`_tilemap`, `_body`, `_ai`, `_level`,
`DT`, `TILE`). Deplacez-les dans `tests/helpers_ecs.py` a la Tache 1 et importez-les depuis
les trois fichiers de test. Dans les tests de navigation, utilisez `DT = 1 / 20`.

---

### Task 1: pas physique pur

**Files :** Create `game_libs/ecs_core/physics.py`, `tests/test_physics.py`,
`tests/helpers_ecs.py` ; Modify `game_libs/ecs_core/systems.py`, `tests/test_ai.py`.

**Interfaces — Produces :**
```python
@dataclass
class Body:
    hitbox: Hitbox; vel: Velocity; next_pos: NextPosition; state: State; props: Properties
    xdir: XDirection; walk: Walk | None; jump: Jump | None; mass: Mass | None
    col: MapCollision | None; wstick: WallSticking | None
    keys: dict[str, KeyState]          # Controlled.key_state, {} if none
    @classmethod
    def view(cls, engine: Engine, eid: int) -> Body       # live components, no copy
    @classmethod
    def from_engine(cls, engine: Engine, eid: int) -> Body  # deep copy
    def copy(self) -> Body
def control(body: Body) -> None            # body of player_control_system
def drag(body: Body, dt: float) -> None
def gravity(body: Body, dt: float) -> None
def jump(body: Body, dt: float) -> None
def move(body: Body, dt: float) -> None
def predict(body: Body, dt: float) -> None
def map_collide(body: Body, tilemap: TilemapData, dt: float) -> None
def sync(body: Body) -> None
def step(body: Body, keys: dict[str, KeyState], tilemap: TilemapData, dt: float) -> None
def key_states(prev: frozenset[str], cur: frozenset[str]) -> dict[str, KeyState]
```
- `step` met `body.keys = keys` puis appelle les fonctions dans l'ordre de
  `config.SYSTEM_PRIORITY`, en sautant les etapes dont `body` n'a pas les composants, selon
  les memes filtres que les systemes.
- `key_states` : PRESSED si la touche est dans `cur` mais pas dans `prev`, HELD si elle est
  dans les deux ; les touches absentes ne figurent pas dans le dict.

- [ ] **Step 1 : deplacer les helpers** de `tests/test_ai.py` vers `tests/helpers_ecs.py`.
  Ajouter `_body(..., controlled=False)` qui pose `Controlled` (source `"ai"` des la
  Tache 2) quand c'est demande. `pytest tests/test_ai.py` doit passer.
- [ ] **Step 2 : ecrire le test d'or qui echoue**

```python
def test_step_matches_engine_tick_by_tick():
    engine = Engine(); level = _level(engine, FLOOR, player_pos=(900, 100))
    eid = _body(engine, 200, 8 * TILE - 24, controlled=True)
    engine.get_component(eid, C.STATE).add_flag("ON_GROUND")
    shadow = physics.Body.from_engine(engine, eid)
    held = [frozenset({"RIGHT"})] * 5 + [frozenset({"RIGHT", "JUMP"})] * 4 + [frozenset()] * 30
    prev = frozenset()
    for cur in held:
        keys = physics.key_states(prev, cur); prev = cur
        engine.get_component(eid, C.CONTROLLED).key_state = dict(keys)
        engine.update(level, DT)
        physics.step(shadow, keys, level.tilemap, DT)
        live = engine.get_component(eid, C.HITBOX).pos
        assert (shadow.hitbox.pos.x, shadow.hitbox.pos.y) == pytest.approx((live.x, live.y))
        assert shadow.state.flags == engine.get_component(eid, C.STATE).flags
```
  Avec `test_key_states_pressed_then_held`, qui verifie `{"JUMP": PRESSED}` puis
  `{"JUMP": HELD}`.
- [ ] **Step 3 :** `pytest tests/test_physics.py -v` → FAIL (module `physics` absent).
- [ ] **Step 4 : implementer `physics.py`** en deplacant le corps de chaque systeme. Chaque
  systeme garde sa boucle et ses filtres d'entites et appelle
  `physics.<etape>(Body.view(engine, eid), ...)`. `map_collide` recoit `wstick` via le `Body`
  au lieu de `engine.has_component`. `AudioManager.play_se("JUMP")` reste dans `control` et
  passe `position=tuple(body.hitbox.pos)`. Pendant les simulations, `step` coupe le son
  (parametre `sound: bool = False`, que le systeme passe a True).
- [ ] **Step 5 :** `pytest -q` → toute la suite passe.
- [ ] **Step 6 : commit** « Physique : etapes extraites dans ecs_core/physics (step rejouable) ».

### Task 2: les IA pilotent par entrees

**Files :** Create `game_libs/ecs_core/ai_input.py` ; Modify `components.py` (`Controlled`), `scenes/game_test.py`, `ai/components.py`
(`AIPageLogic`), `tests/test_ai.py`.

**Interfaces — Produces :**
- `Controlled.source: str = "player"`, lu dans `from_dict(data)` via `data.get("source", "player")`.
- `ecs_core.ai_input.set_ai_keys(engine, eid, held: frozenset[str]) -> None` (module a part : `navigation` l'importe sans dependre de `ai.runtime`, qui importe `navigation`) : cree
  `Controlled(source="ai")` si absent et ecrit `key_states(precedent, held)`. Le precedent est
  garde dans `Controlled.prev_held: frozenset = frozenset()`.
- `ecs_core.ai_input.release_ai_keys(engine, eid) -> None` : `set_ai_keys(engine, eid, frozenset())`.

- [ ] **Step 1 : tests qui echouent**
  - `test_apply_controls_only_feeds_player_sources` : instancier `GameTestScene` est lourd,
    donc extraire `_apply_controls` en fonction `apply_player_controls(engine, keys)` dans
    `game_test.py` et la tester avec une entite `source="ai"` dont `key_state` ne change pas.
  - `test_page_switch_releases_ai_keys` : script a deux pages, la premiere tient `RIGHT` via
    `set_ai_keys` (commande de test enregistree dans le test avec `@ai_command`). Apres le
    passage a la page 2, `key_state == {}`.
- [ ] **Step 2 :** lancer → FAIL.
- [ ] **Step 3 : implementer.** Au changement de page, `AIPageLogic` appelle
  `release_ai_keys` si l'entite a un `Controlled` de source `"ai"`.
- [ ] **Step 4 :** `pytest -q` → PASS.
- [ ] **Step 5 : commit** « IA : controle par entrees (Controlled source ai) ».

### Task 3: segments et localisation

**Files :** Create `navigation/__init__.py`, `navigation/graph.py`, `tests/test_navigation.py`.

**Interfaces — Produces :**
```python
def nav_dt() -> float
@dataclass(frozen=True)
class Segment:
    id: int; row: int; x0: int; x1: int  # floor tile row, inclusive tile columns
    y: float                              # body center y when standing = row*ts - h/2
@dataclass(frozen=True)
class Edge:
    src: int; dst: int                   # point ids
    kind: str                            # "walk" | "fall" | "jump"
    cost: float                          # seconds
    inputs: tuple[frozenset[str], ...]   # held keys per tick, empty for "walk"
@dataclass
class NavGraph:
    tile_size: int; body_size: tuple[int, int]
    segments: list[Segment]
    points: list[tuple[int, float]]      # (segment id, center x)
    edges: dict[int, list[Edge]]         # by src point
    max_speed: float                     # px/s, heuristic bound
    def point_pos(self, pid: int) -> Vector2
    def segment_at(self, pos: Vector2) -> int | None        # feet on that segment (±2 px)
    def project(self, pos: Vector2) -> int | None           # first segment straight below, else nearest
    def nearest_point(self, seg: int, x: float) -> int
def find_segments(tilemap: TilemapData, body_size: tuple[int, int]) -> list[Segment]
def make_points(segments: list[Segment], tile_size: int) -> list[tuple[int, float]]
```
- Segment : suite horizontale maximale de colonnes `x` telles que `(x, row)` est solide et
  `(x, row-1) … (x, row-h)` sont libres, avec `h = ceil(height / ts)`.
- Points : un par colonne, au centre de la tuile.
- Les aretes `walk` relient les points voisins d'un meme segment, dans les deux sens, avec
  `cost = ts / max_speed`. Elles sont ajoutees par `build_navgraph` (Tache 4).

- [ ] **Step 1 : tests qui echouent**
  - `test_find_segments_floor_and_platform` : FLOOR plus une plateforme `#####` sur la rangee
    5, colonnes 6 a 10 → 2 segments, avec `row`, `x0`, `x1` exacts. La partie du sol situee
    sous la plateforme reste dans un segment si la hauteur libre suffit (`h = 1`).
  - `test_segment_needs_headroom` : une rangee solide juste au-dessus du sol sur les
    colonnes 3 et 4 coupe le segment du sol en deux.
  - `test_project_point_in_air_lands_on_segment_below` (Review Focus 2) et
    `test_segment_at_standing_body`.
- [ ] **Step 2 :** FAIL. **Step 3 :** implementer. **Step 4 :** PASS.
- [ ] **Step 5 : commit** « Navigation : segments et localisation ».

### Task 4: aretes par simulation

**Files :** Create `navigation/build.py` ; tests dans `tests/test_navigation.py`.

**Interfaces — Consumes :** `physics.Body`, `physics.step`, `physics.key_states`, Tache 3.
**Produces :** `build_navgraph(tilemap: TilemapData, template: Body, dt: float) -> NavGraph`.
`template` est une copie du corps de l'entite. On la place sur chaque point : `vel = 0`,
flags `ON_GROUND`, `jump.time_left = 0`.

Variantes simulees depuis chaque point de depart :
- **Points de depart :** les extremites de chaque segment, plus un point sur deux.
- **Chute :** depuis chaque extremite, `{dir}` maintenu vers l'exterieur jusqu'a l'atterrissage.
- **Saut :**
  - duree d'appui `n ∈ {1, 2, ceil(Jump.duration / dt)}` ticks ;
  - direction `dir ∈ {LEFT, RIGHT, ∅}` ;
  - elan `∈ {0, R}` (pas d'elan avec la direction `∅`).

  `inputs = [{dir}] * elan + [{dir, JUMP}] * n + [{dir}] * …` jusqu'a l'atterrissage.
  `R` = nombre de ticks pour atteindre 90 % de la vitesse de course, mesure une fois sur un
  sol plat simule, plafonne a 10.
- **Atterrissage :** premier tick avec `ON_GROUND` apres au moins 1 tick en l'air. L'arete va
  au `nearest_point(segment_at(pos), x)`. Abandon apres 3 s (`ceil(3 / dt)` ticks).
- **Retenue :** l'arete n'est gardee que si `dst != src` et si elle est la plus rapide parmi
  les aretes `(src, dst)`.
- `max_speed` = la plus grande vitesse `|vel|` observee sur toutes les simulations.

- [ ] **Step 1 : tests qui echouent**
  - `test_jump_edge_reaches_reachable_platform` : plateforme 2 tuiles au-dessus du sol → au
    moins une arete `jump` du sol vers la plateforme.
  - `test_no_edge_to_platform_too_high` : plateforme 8 tuiles au-dessus → aucune arete.
  - `test_fall_edge_from_platform_to_floor`.
  - `test_ceiling_blocks_jump` : la meme plateforme accessible, mais un plafond juste
    au-dessus de la tete au depart → aucune arete `jump` vers elle.
  - `test_edges_replay_exactly` : pour chaque arete, rejouer `inputs` avec `step` depuis
    `point_pos(src)` → atterrit sur le segment de `dst`.
- [ ] **Step 2 :** FAIL. **Step 3 :** implementer. **Step 4 :** PASS.
- [ ] **Step 5 : commit** « Navigation : aretes de chute et de saut simulees ».

### Task 5: cache et budget de construction

**Files :** Create `navigation/cache.py` ; Modify `navigation/build.py` si le budget n'est pas
tenu ; tests dans `tests/test_navigation.py`.

**Produces :**
- `profile_key(template: Body, dt: float) -> str` : sha1 de `body_size`, `mass`, `walk`, de
  `jump.strength/duration`, de `config.GRAVITY` et `config.DRAG_BASE`, de `dt` et de `wstick`
  present ou non.
- `map_key(tilemap) -> str` : sha1 du nom, de la grille et des flags `hitbox` des tuiles.
- `load_or_build(tilemap, template, dt, folder=join("cache", "navgraphs")) -> NavGraph` : fichier
  pickle `<map_key>_<profile_key>.pkl`, reconstruit s'il est absent ou illisible.

- [ ] **Step 1 : tests qui echouent**
  - `test_cache_roundtrip(tmp_path)` : le second appel ne simule rien (`build_navgraph`
    monkeypatche pour lever une erreur).
  - `test_map_key_changes_with_grid` (Review Focus 5).
  - `test_build_budget_tests_map` : `AssetsRegistry.load_tilemap("tests")`, profil du
    blueprint `TestAI_ifelse` → `build_navgraph` en ≤ 2,0 s, mesure avec
    `time.perf_counter`.

    `load_tilemap` charge le tileset et ses textures. Si ca exige un GPU, marquez ce test
    `gpu`, ou construisez la `TilemapData` a partir du JSON (grille et `hitbox` du tileset)
    sans textures, ce qui est preferable.
- [ ] **Step 2 :** FAIL.
- [ ] **Step 3 : implementer.** Si le budget depasse 2 s, appliquer l'optimisation par
  gabarit :
  - pour chaque variante, simuler une fois sur un sol plat infini et garder le `Body` de
    chaque tick ;
  - depuis un point, reutiliser l'etat du gabarit, decale, tant que la hitbox decalee ne
    touche aucune tuile et que les cases sous les pieds pendant la phase au sol sont solides
    comme dans le gabarit ;
  - au premier tick qui differe, reprendre avec `step` depuis l'etat decale.

  Le test `test_edges_replay_exactly` garantit que le resultat ne change pas.
- [ ] **Step 4 :** PASS. **Step 5 : commit** « Navigation : cache disque des graphes ».

### Task 6: A\*

**Files :** Create `navigation/search.py` ; tests.

**Produces :** `find_path(graph: NavGraph, start: int, goal_seg: int, goal_x: float) -> list[Edge] | None`
- Les noeuds sont les points, et les aretes `graph.edges` (walk, fall, jump).
- Le but est n'importe quel point de `goal_seg`, avec en cout final
  `|x − goal_x| / max_speed`.
- Heuristique : `distance(point, goal) / max_speed`.
- Renvoie `[]` si `start` est deja dans `goal_seg`, et `None` si aucun chemin n'existe.

- [ ] **Step 1 : tests**
  - `test_path_prefers_fastest` : deux routes, le cout total retenu est le minimum.
  - `test_no_path_to_island` (Review Focus 1, partie recherche) : retour `None`.
  - `test_same_segment_returns_empty`.
- [ ] **Step 2-4 :** FAIL → implementer (`heapq`) → PASS. **Step 5 : commit**
  « Navigation : recherche A\* ».

### Task 7: prediction

**Files :** Create `navigation/predict.py` ; tests.

**Produces :**
- `predict_landing(body: Body, tilemap, dt, max_time=1.5) -> Vector2 | None` : copie du corps,
  ses `keys` HELD (PRESSED converti en HELD) maintenues, `step` jusqu'a `ON_GROUND`. Renvoie
  `hitbox.pos` a l'atterrissage, ou `None` au-dela du delai.
- `stop_x(body: Body, tilemap, dt) -> float` : x ou s'arrete le corps si toutes les touches
  sont relachees. On simule au plus 40 ticks, jusqu'a `|vel.x| < 1`.

- [ ] **Step 1 : tests**
  - `test_predict_landing_of_jumping_body` : le corps saute vers la droite, et l'atterrissage
    prevu est egal a l'atterrissage reel obtenu en simulant avec `step`.
  - `test_stop_x_is_ahead_when_running`.
- [ ] **Step 2-4 :** FAIL → implementer → PASS. **Step 5 : commit** « Navigation : prediction ».

### Task 8: suivi de chemin et service

**Files :** Create `navigation/follower.py`, `navigation/service.py` ; tests.

**Interfaces — Produces :**
```python
@dataclass
class Target:
    kind: str                 # "player" | "point"
    pos: Vector2              # point, or refreshed each tick from the target hitbox
    eid: int | None = None
class NavService:
    def __init__(self, tilemap: TilemapData, dt: float, cache_folder: str | None = None)
    def graph_for(self, template: Body) -> NavGraph      # memory, then load_or_build
    def new_tick(self) -> None                           # resets the A* budget
    def try_search(self) -> bool                         # True once per tick
class PathFollower:
    status: str                # "running" | "arrived" | "failed"
    path: list[Edge]           # for debug drawing
    def __init__(self, graph: NavGraph, service: NavService, tolerance: float = 8.0)
    def update(self, engine: Engine, eid: int, level, target: Target, dt: float) -> str
```

`update` decide des touches tenues pour ce tick et les ecrit avec `set_ai_keys` :
- **En l'air :** si une arete est en cours, on continue ses `inputs`. Sinon, aucune touche.
  Pas de replanification.
- **Arrivee :** si la condition d'arrivee est remplie, on relache les touches et on renvoie
  `"arrived"`.
- **But :** si la cible est un joueur en l'air, le but est `predict_landing(Body.from_engine(target))`,
  ou sa position si la prediction echoue. `goal_seg = graph.project(but)`. Si le resultat est
  `None`, on renvoie `"failed"`.
- **Replanification** selon les declencheurs de Global Constraints, et seulement si
  `service.try_search()` est vrai. Sinon on reessaie au tick suivant, en gardant l'ancien
  chemin. Le point de depart est `nearest_point(segment_at(pos), x)`.
- **Meme segment que le but :** on se dirige vers `goal_x`. On tient la direction, puis on
  relache quand `stop_x` atteint ou depasse `goal_x`.
- **Arete suivante walk :** on se dirige vers le point `dst`.
- **Arete suivante fall/jump :** on se dirige vers `point_pos(src)`. Quand on est a 4 px ou
  moins avec `|vel.x| < 20`, on joue `inputs` tick par tick.
- **Atterrissage :** si le segment atteint est celui de `dst`, on passe a l'arete suivante.
  Sinon on force une replanification.
- **Blocage :** si la distance au point vise ne diminue pas de plus de 2 px en 0,5 s, c'est
  un blocage. On replanifie et, au troisieme blocage consecutif, on renvoie `"failed"`.
  Le compteur repart a zero a chaque arete terminee.
- **Aucun chemin :** si `find_path` renvoie `None`, on renvoie `"failed"`.

- [ ] **Step 1 : tests**, sur un niveau de test avec `level.nav = NavService(tilemap, DT, tmp_path)`,
  en faisant avancer avec `engine.update` :
  - `test_follower_reaches_point_on_platform` : `"arrived"` en moins de 10 s simulees.
  - `test_follower_chases_player_changing_platform` : le joueur est teleporte sur une autre
    plateforme a mi-course. L'entite arrive au contact, et au moins deux recherches ont eu
    lieu (compteur `service.searches`).
  - `test_follower_recovers_when_knocked_off` (Review Focus 4) : teleporter l'entite ailleurs
    pendant le chemin → `"arrived"` quand meme.
  - `test_one_search_per_tick` : deux suiveurs, un seul `try_search()` vrai par tick.
- [ ] **Step 2-4 :** FAIL → implementer → PASS. **Step 5 : commit**
  « Navigation : suivi de chemin et service ».

### Task 9: commande `move_to` et branchement dans le jeu

**Files :** Modify `ai/runtime.py`, `level/level.py`, `assets_registry.py`, `systems.py`
(`ai_system`), `assets/blueprints/TestAI.json`, `tests/test_ai.py`.

**Interfaces — Produces :**
- `ai_move_to(eid, engine, level, dt, target, y=None, tolerance: float = 8.0) -> int`
  - `y is None` et `target == "player"` → `Target("player", …, level.player.eid)` ;
  - sinon → `Target("point", Vector2(float(target), float(y)))`.
  - Au demarrage (pas de `"follower"` dans `_cmd_state`) : `_ai_state["move_failed"] = False`,
    creation du `PathFollower` avec `level.nav.graph_for(Body.from_engine(engine, eid))`.
  - `"arrived"` → 1. `"failed"` → `move_failed = True`, touches relachees, 1. Sinon 0.
  - Le follower est retire de `_cmd_state` quand la commande se termine.
- `move_to_player` appelle `ai_move_to(..., "player")`. `_move_by` passe `target=x, y=y`.
- `Level.nav: NavService | None = None` (dernier champ, avec une valeur par defaut).
- `AssetsRegistry.load_level` cree `level.nav = NavService(level.tilemap, nav_dt())` et appelle
  `graph_for` pour chaque entite qui a `AI`, `Mass` et `Jump`.
- `ai_system` appelle `level.nav.new_tick()` si `getattr(level, "nav", None)`.
- `TestAI.json` : ajouter `"Mass"`, `"Jump"` et l'override `"Mass": {"value": 100}`.

- [ ] **Step 1 : tests**
  - reecrire `test_move_right_is_relative_to_the_entity` sur FLOOR avec `engine.update` :
    arrivee a x ≈ 148 (±8) ;
  - `test_move_to_player_script_reaches_player` : script `move_to $dest` avec `dest=player`
    → la variable `arrived` est posee ;
  - `test_move_to_unreachable_sets_move_failed` (Review Focus 1) : la commande se termine
    en ≤ 2 s simulees, et `_ai_state["move_failed"] is True` ;
  - `test_move_to_resets_move_failed_on_start`.
- [ ] **Step 2-4 :** FAIL → implementer → `pytest -q` PASS.
- [ ] **Step 5 : verification en jeu.** Lancer `python game.py`, scene de test : l'entite
  `TestAI` patrouille et `TestAI_ifelse` poursuit le joueur a moins de 200 px. Noter tout
  comportement visible anormal.
- [ ] **Step 6 : commit** « IA : move_to par pathfinding (player, point, $dest) ».

### Task 10: affichage de debug

**Files :** Create `rendering/nav_debug.py` ; Modify `rendering/level_renderer.py`, `config.py`.

**Produces :**
- `config.DEBUG_NAVGRAPH: bool = False`.
- `NavDebugRenderer.render(gfx: Gfx, level) -> None`, appele dans le bloc `gfx.world()` de
  `LevelRenderer.render` quand le flag est actif. Il dessine :
  - les segments : `draw_line` vert a la hauteur des pieds ;
  - les aretes : `draw_line` gris de `src` a `dst` ;
  - le chemin courant de chaque follower (`_cmd_state["follower"].path`) en jaune, epaisseur 3.

- [ ] **Step 1 : test `gpu`** `test_nav_debug_renders` : niveau `Tests` charge et flag actif,
  une frame rendue sans exception.
- [ ] **Step 2-4 :** FAIL → implementer → PASS.
- [ ] **Step 5 : commit** « Debug : affichage du graphe de navigation ».
