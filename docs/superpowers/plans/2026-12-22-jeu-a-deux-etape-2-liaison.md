# Jeu a deux, etape 2 : la liaison Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deux jeux relies jouent la meme partie, l'un avec Kael, l'autre avec Sora, lances par une ligne de commande ou par `Duo.bat`.

**Architecture:** Un paquet `game_libs/net`. `HostedSession` est une `LevelSession` a deux : elle calcule tout, prend les touches de Sora sur le reseau et envoie apres chaque pas une image complete de l'etat. `MirrorSession` a la meme interface mais ne calcule rien : elle charge le meme niveau, y pose l'etat recu et le dessine avec les moteurs de rendu actuels. Comme chaque image est complete, rejoindre en cours de partie ne demande rien de special.

**Tech Stack:** Python 3.13 (`socket`, `threading`, `json`), PyVkGame, pytest. Aucune nouvelle dependance.

**Spec:** `docs/superpowers/specs/2026-12-22-jeu-a-deux-design.md`, sections « La partie en reseau » et « Tester vite ». Restent pour l'etape 3 : menus, pause partagee, noir commun pendant les chargements, messages de coupure a l'ecran.

> **Change en cours de route (2026-12-22) :** UDP au lieu de TCP, code de partage, ouverture de la box et menus, comme
> l'explique « Changements du 2026-12-22 » dans la conception. Elle l'emporte sur les taches 2 et 5 ci-dessous.

## Constats qui fixent le plan (verifies le 2026-12-22)

- Une image de l'etat de 40 entites pese 1,6 Ko, soit 32 Ko/s. L'encoder, l'envoyer en local et la relire prend 0,06 ms.
- Comparer le decor entier au decor d'origine prend 4 microsecondes : la liste complete des cases changees peut partir a
  chaque pas.
- L'empreinte des 44 fichiers de jeu prend 6 ms.
- Git ecrit les textes en CRLF sous Windows : l'empreinte doit ignorer la difference entre CRLF et LF.
- Une fenetre qui perd le clavier relache ses touches : deux fenetres sur un PC ne se genent pas.
- Les numeros d'entites sont attribues dans l'ordre du fichier : les deux PC donnent les memes au meme niveau.
- `LevelRenderer.update(level)` retient les places d'avant ; `render(gfx, level, alpha)` dessine entre les deux.
- Pendant un fondu entre niveaux, `LevelSession.update` rend la main sans faire de pas : rien ne partirait.
- Charger un niveau bloque la boucle du jeu plusieurs secondes : la liaison doit vivre dans son propre fil.
- Deux jeux ouverts ensemble ont deja chacun leur journal (`Latest-<numero>.log`) : rien a faire la.
- `PlayMode` et les scenes n'utilisent d'une session que `load`, `enter`, `update`, `render`, `leave` et `swap`.

## Choix de ce plan (la spec ne tranchait pas)

- Avec `--heberger`, la partie commence sans attendre. Sora suit son script jusqu'a ce que son joueur arrive, et de
  nouveau s'il part.
- Pendant que le PC de Sora charge un niveau, son ecran est noir et la partie de Kael continue (l'etape 3 fera attendre).
- Deux images ou plus en retard : le PC de Sora en joue deux par pas. Plus de cinq : il saute a la derniere, sans les sons.
- Une entite ou la camera qui bouge de plus de 200 px en un pas est montree tout de suite a sa place, sans glisser.
- Un jeu lance avec une option de reseau s'ouvre en fenetre et n'enregistre pas les reglages.
- `Duo.bat` n'ecoute que sur ce PC (`--local`) : Windows ne demande alors aucune autorisation.

## Global Constraints

- Aucun accent dans le projet. Code et docstrings en anglais, avec l'en-tete du projet ; textes affiches et commits en
  francais.
- TCP, port 50505, sans regroupement des petits messages. Messages JSON precedes de leur taille, 1 Mo au plus.
- Un message illisible ou trop long ferme la connexion. Jamais de `pickle`, aucun fichier ne passe par le reseau.
- Le reseau ne bloque jamais l'affichage. Sans nouvelle pendant 5 secondes, la liaison est perdue.
- L'etat part 20 fois par seconde (`config.TPS_MAX`).
- Textes exacts : `La partie est deja complete`, `Les deux jeux n'ont pas la meme version`, `La connexion est perdue`,
  `La partie est terminee`, `Aucune partie a cette adresse`.
- Le PC de Sora ne lance ni script, ni physique, ni recherche de chemin.
- `game_libs/net` n'importe pas `pyvkgame` (regle de `test_no_pygame.py`).
- Le jeu solo et l'editeur se comportent exactement comme avant.
- `assets/cinematics/introduction.json` contient une modification de Franck : ne pas y toucher, ne pas la commiter.
- Tests reseau sur `127.0.0.1` et un port libre (`port=0`), jamais 50505. Suite complete en groupes simultanes.

## Review Focus

1. Message valide mais de forme inattendue (`{"kind": 3}`, une liste, un nombre a la place d'une touche) : la liaison se
   ferme proprement, le jeu de Kael continue (tache 2).
2. Fenetre de Sora reduite, en pause ou fermee touche enfoncee : Sora ne continue pas a voler seule (tache 3).
3. Niveau change pendant que Sora charge le precedent : elle finit dans le bon niveau (tache 4).
4. Scene dans un autre niveau, puis retour : decor modifie et entites du premier niveau sont justes chez Sora (tache 4).
5. Port deja pris (un ancien jeu encore ouvert) : message dans le journal et retour au menu, pas d'arret brutal (tache 5).

## Fichiers

| Fichier | Role |
|---|---|
| `game_libs/net/protocol.py` | version, port, mise en forme des messages, empreinte des fichiers |
| `game_libs/net/link.py` | une liaison dans son fil ; l'ecoute de l'hebergeur |
| `game_libs/net/keys.py` | les touches de Sora, d'un PC a l'autre |
| `game_libs/net/state.py` | prendre l'etat d'une partie, le poser dans un niveau |
| `game_libs/net/hosted.py` | `HostedSession`, la partie de Kael |
| `game_libs/net/mirror.py` | `MirrorSession`, l'ecran de Sora |
| `game_libs/scenes/duo.py` | `HostedScene`, `JoinedScene` |
| `game.py`, `Duo.bat` | lancement |
| `game_libs/managers/audio.py`, `dialog/runtime.py`, `managers/options.py` | ecouter les sons, copier un dialogue, enregistrer sans abimer |

---

### Task 1: Messages et empreinte

**Files:** Create `game_libs/net/__init__.py`, `game_libs/net/protocol.py`, `tests/test_net_protocol.py`

**Interfaces — Produces:**
- `VERSION: int = 1`, `PORT: int = 50505`, `MAX_SIZE: int = 1 << 20`
- `class ProtocolError(ValueError)`
- `encode(message: dict) -> bytes` : taille sur 4 octets gros-boutiste, puis JSON compact en UTF-8 ; `ProtocolError` si
  trop long
- `class Decoder` : `feed(data: bytes) -> list[dict]` ; `ProtocolError` si la taille depasse `MAX_SIZE` (des la lecture
  de la taille), si le JSON est illisible, ou si ce n'est pas un objet avec `"kind"` de type texte
- `fingerprint(root: str = "assets") -> str` : SHA-256 des noms et contenus, tries, des `.json`, `.dlg` et `.ai` de
  `levels`, `tilemaps`, `tilesets/data`, `blueprints`, `sprites`, `dialogs`, `cinematics`, `ai_scripts` ; CRLF lu comme LF

- [ ] **Step 1: Write the failing tests**

```python
def test_messages_survive_any_cut():
    sent = [{"kind": "state", "x": 1.5}, {"kind": "keys", "text": "\u00e9 « »"}]
    data, decoder, got = b"".join(map(encode, sent)), Decoder(), []
    for i in range(len(data)):
        got += decoder.feed(data[i:i + 1])
    assert got == sent

@pytest.mark.parametrize("data", [struct.pack(">I", MAX_SIZE + 1), _framed(b"{oops"), _framed(b"[1]"),
                                  _framed(b'{"kind": 3}'), _framed(b"\xff\xfe")])
def test_a_bad_message_is_refused(data):
    with pytest.raises(ProtocolError):
        Decoder().feed(data)

def test_fingerprint_sees_content_not_line_ends(tmp_path):
    (tmp_path / "levels").mkdir()
    file = tmp_path / "levels" / "a.json"
    file.write_bytes(b"{\n}"); first = fingerprint(str(tmp_path))
    file.write_bytes(b"{\r\n}"); assert fingerprint(str(tmp_path)) == first
    file.write_bytes(b"{\n1}"); assert fingerprint(str(tmp_path)) != first
```

- [ ] **Step 2:** `.venv/Scripts/python -m pytest tests/test_net_protocol.py -q` → FAIL, module absent.
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** meme commande → PASS.
- [ ] **Step 5: Commit** « Reseau : forme des messages et empreinte des fichiers »

---

### Task 2: La liaison

**Files:** Create `game_libs/net/link.py`, `tests/test_net_link.py`

**Interfaces:**
- Consumes: tache 1.
- Produces:
  - `class Link(sock, delay: float = 0.0)` : `send(message: dict) -> None` (jamais bloquant), `poll() -> list[dict]`,
    `alive: bool`, `reason: str` (pourquoi elle est finie), `close(reason: str = "") -> None` (previent l'autre par
    `{"kind": "bye", "reason": …}`). `delay` retarde l'envoi, pour les tests.
  - `class Listener(port: int = PORT, local: bool = False)` : `port: int`, `accept() -> Link | None` (une liaison
    accueillie, ou rien), `close()`. `OSError` si le port est pris.
  - `connect(address: str, port: int = PORT, delay: float = 0.0) -> Link` : rend tout de suite ; `alive` vaut vrai des
    l'accueil, et `reason` se remplit en cas d'echec. `connecting: bool` entre les deux.
  - `SILENCE: float = 5.0`, `PING: float = 1.0`

- [ ] **Step 1: Write the failing tests** (`pair()` donne `(listener, host_link, guest_link)` ; `soon(test, limit=2)`
  attend une condition)

```python
def test_both_ways_in_order():          # 200 messages de chaque cote, recus dans l'ordre
def test_a_second_player_is_refused():  # reason == "La partie est deja complete", la premiere liaison vit
def test_another_version_is_refused():  # empreinte changee : "Les deux jeux n'ont pas la meme version"
def test_nobody_there():                # reason == "Aucune partie a cette adresse", en moins de 5 s
def test_closing_says_why():            # close("La partie est terminee") -> reason identique en face
def test_a_cut_is_seen():               # prise fermee sans "bye" -> alive faux, reason "La connexion est perdue"
def test_silence_is_a_cut(monkeypatch): # SILENCE = 0.3 et pings coupes -> "La connexion est perdue"
def test_a_quiet_link_lives(monkeypatch):   # SILENCE = 0.3, PING = 0.05, aucun message pendant 1 s -> alive
def test_a_stranger_is_dropped():       # Review Focus 1 : octets au hasard -> prise fermee, accept() marche encore
def test_a_guest_can_come_back():       # apres une coupure, une nouvelle liaison est acceptee
def test_send_never_waits():            # l'autre ne lit pas : 2 000 send() en moins de 0,5 s
```

- [ ] **Step 2:** `.venv/Scripts/python -m pytest tests/test_net_link.py -q` → FAIL.
- [ ] **Step 3: Implement.** Un fil par liaison (`daemon`), qui lit, ecrit une file et envoie un ping ; il ne touche ni
  au jeu ni au rendu. L'accueil : le visiteur envoie `{"kind": "hello", "version", "files"}`, l'hebergeur repond
  `welcome`, ou `bye` avec la raison. Un visiteur qui ne dit rien en 5 secondes est ferme. Au-dela de 4 Mo en attente
  d'envoi, la liaison est perdue.
- [ ] **Step 4:** meme commande, lancee trois fois de suite → PASS a chaque fois.
- [ ] **Step 5: Commit** « Reseau : la liaison entre deux jeux »

---

### Task 3: Les touches de Sora

**Files:** Create `game_libs/net/keys.py`, `tests/test_net_keys.py`

**Interfaces — Produces:**
- `ACTIONS: tuple[str, ...]` = `("UP", "DOWN", "LEFT", "RIGHT", "JUMP", "ACTION", "GRAB", "SPELL", "FUSION", "PAUSE")`
- `pack(states: dict[str, KeyState]) -> dict` : `{"kind": "keys", "held": [...], "pressed": [...]}` ; une touche qui vient
  d'etre appuyee est dans les deux listes
- `class RemoteKeys` : `feed(message: dict) -> None` (`ProtocolError` si la forme est mauvaise), `tick() -> dict[str,
  KeyState]`, `clear() -> None`. Sans message pendant `STALE: int = 10` pas, tout est relache.

- [ ] **Step 1: Write the failing tests**

```python
def test_pressed_then_held_then_released():
def test_a_short_press_between_two_ticks_counts_once():
    keys.feed(pack({"JUMP": PRESSED})); keys.feed(pack({}))
    assert keys.tick()["JUMP"] == PRESSED
    assert not keys.tick().get("JUMP") and not keys.tick().get("JUMP")
def test_two_presses_in_one_tick_count_twice():     # PRESSED, relachee, PRESSED
def test_a_late_message_does_not_press_again():     # un pas sans message : HELD, pas PRESSED
def test_silence_releases_everything():             # Review Focus 2 : apres STALE pas
@pytest.mark.parametrize("message", [{"kind": "keys"}, {"kind": "keys", "held": 3, "pressed": []},
                                     {"kind": "keys", "held": ["HACK"], "pressed": []}])
def test_a_bad_message_is_refused(message):
```

- [ ] **Step 2–4:** FAIL, implementer, PASS (`tests/test_net_keys.py`).
- [ ] **Step 5: Commit** « Reseau : les touches de Sora, sans en perdre »

---

### Task 4: L'etat de la partie

**Files:**
- Create: `game_libs/net/state.py`, `game_libs/net/hosted.py`, `game_libs/net/mirror.py`, `tests/test_net_play.py`
- Modify: `game_libs/managers/audio.py`, `game_libs/dialog/runtime.py`, `game_libs/level_session.py`

**Interfaces:**
- Consumes: taches 1 a 3 ; `partner.take/give_back/directed`, `LevelSession.partner_keys/shared`.
- Produces:
  - `AudioManager.on_effect: Callable[[str, str, float, tuple | None], None] | None` : appele pour chaque SE et ME avec
    `("se" | "me", nom, volume, place)`, meme si le son est introuvable
  - `DialogRuntime.picture() -> dict | None` et `DialogRuntime.mirror(picture: dict | None) -> None` : lignes, nom,
    nombre de lettres, reponses, choix, et si l'on attend une reponse ou une touche ; `render()` donne la meme image
  - `LevelSession.serial: int` : augmente a chaque `_show()` ; `LevelSession.dialog: DialogRuntime | None` : celui a
    l'ecran, de la scene ou du niveau
  - `state.capture(session: LevelSession, effects: list) -> dict`
  - `state.apply(level: Level, picture: dict) -> None`
  - `HostedSession(level_name: str, listener: Listener)`, une `LevelSession` : `joined: bool`, `close()`
  - `MirrorSession(link: Link)` : `load()`, `enter()`, `update(dt)`, `render(gfx)`, `leave()`, `swap() -> bool` (toujours
    faux), `level: Level | None`, `ended: str` (raison de la fin, ou `""`)

**Contenu d'une image (`"kind": "state"`) :** `serial`, `level`, `entities` (numero, x, y, sens, etats, apparence, cachee,
vitesse nulle ou non), `made` (numero et type des entites creees pendant la partie), `tiles` (toutes les cases differentes
du fichier), `camera` (x, y, zoom, tremblement, vague), `black`, `bars`, `skip`, `dialog`, `bgm`, `bgs`, `effects`.

- [ ] **Step 1: Write the failing tests** avec `duo(*entities, delay=0, **options)` : un hebergeur et un miroir relies en
  local sur la prison de `helpers_scene` ; `together(seconds)` fait avancer les deux, un pas chacun

```python
def test_the_same_places_on_both_sides():       # Kael court 1 s : ecart d'au plus un pas pour chaque entite
def test_sora_flies_from_the_other_side():      # touches du miroir -> elle bouge chez l'hebergeur
def test_a_short_press_is_not_lost_with_delay():    # delay=0.1, touche FUSION d'un pas -> vue une fois exactement
def test_nothing_is_computed_by_the_mirror(monkeypatch):    # physics.predict et ai_system jamais appeles pour lui
def test_a_pushed_block_is_at_the_same_place():
def test_the_bars_open_on_both_sides():         # scene "evasion" : meme decor, noir, bandes, camera, musique
def test_the_dialog_is_the_same():              # picture() identique au meme instant, choix et reponse compris
def test_sounds_are_heard_once():
def test_a_scene_elsewhere_and_back():          # Review Focus 4
def test_a_level_changed_twice_quickly():       # Review Focus 3
def test_joining_later_shows_everything():      # barreaux ouverts et Sora creee avant l'arrivee
def test_leaving_gives_sora_back():             # link.close() -> directed() is None, la partie continue
def test_a_bad_message_only_ends_the_link():    # Review Focus 1 : {"kind": "keys", "held": 3}
def test_a_late_screen_catches_up():            # 60 images d'un coup : l'ecran est a jour, sans 60 sons
def test_a_paused_guest_holds_nothing():        # Review Focus 2 : leave() -> touches relachees
def test_the_introduction_from_the_other_side():    # joue entiere, avec saut de la scene ; etats egaux a la fin
```

- [ ] **Step 2:** `.venv/Scripts/python -m pytest tests/test_net_play.py -q` → FAIL.
- [ ] **Step 3: Implement**
  - `HostedSession` : `shared` suit la presence de l'autre joueur. A l'arrivee, `partner.take(self.main)` ; au depart,
    `give_back` et `partner_keys = {}`. Une image part apres chaque pas, et a la meme cadence pendant un fondu. `swap()`
    rend faux.
  - `MirrorSession` : `load_level(nom, Engine(), nav=False)` quand `serial` change, puis une image par pas. Avant d'en
    poser une : `LevelRenderer.update(level)`. Apres : animation des images et des tuiles. L'ecoute des sons suit Sora.
    Envoie `pack(EventManager.get_keys())` a chaque pas ; `leave()` envoie des touches vides.
  - `apply` cree les entites de `made` avec `AssetsRegistry.new_entity`, et passe par `TilemapRenderer.update_tiles` pour
    les cases. Un numero ou un nom inconnu leve `ProtocolError`, qui ferme la liaison.
- [ ] **Step 4:** `tests/test_net_play.py`, puis `test_level_session`, `test_cinematic_play`, `test_dialog_play`,
  `test_audio`, `test_partner` en groupes simultanes → PASS.
- [ ] **Step 5: Commit** « Reseau : la partie de Kael se voit et se joue chez Sora »

---

### Task 5: Lancer une partie a deux

**Files:**
- Create: `game_libs/scenes/duo.py`, `Duo.bat`, `tests/test_duo_launch.py`
- Modify: `game.py`, `game_libs/scenes/__init__.py`, `game_libs/managers/options.py`, `README.md`

**Interfaces:**
- Consumes: tache 4.
- Produces:
  - `HostedScene` (nom `"Hosted"`) : `open(level: str, local: bool = False) -> bool`
  - `JoinedScene` (nom `"Joined"`) : `open(address: str) -> None` ; revient a `MainMenu` quand `ended` se remplit, avec
    la raison dans le journal
  - `game.main(argv: list[str] | None = None)` : `--heberger NIVEAU`, `--rejoindre ADRESSE`, `--local`

- [ ] **Step 1: Write the failing tests**

```python
def test_arguments():                   # les deux ensemble, ou un niveau inconnu : refus avec un message
def test_a_busy_port_goes_to_the_menu():        # Review Focus 5
def test_the_joined_scene_returns_to_the_menu():
def test_options_are_written_whole(tmp_path):   # une erreur pendant l'ecriture laisse l'ancien fichier intact
def test_a_duo_game_does_not_save_options():
def test_both_scenes_run_the_main_loop():       # comme test_scenes_smoke
```

- [ ] **Step 2–4:** FAIL, implementer, PASS. `options.save()` ecrit un fichier a cote puis le met a la place
  (`os.replace`). Avec une option de reseau, le jeu s'ouvre en fenetre, sans enregistrer les reglages ; `--rejoindre` ne
  lance pas `navigation_build.warm_up`.
- [ ] **Step 5:** `Duo.bat`, sur le modele d'`Editeur.bat` : lance `--heberger Tests --local`, puis
  `--rejoindre 127.0.0.1`. Le jeu qui rejoint reessaie pendant 20 secondes, le temps que l'autre demarre.
- [ ] **Step 6: Run the whole suite** en groupes simultanes. Seul l'echec du au barreau de Franck peut rester.
- [ ] **Step 7: Try it for real:** deux vrais processus relies en local, capture des deux ecrans au meme moment, dans
  Tests et dans l'introduction. Mesurer le retard entre une touche de Sora et son mouvement a l'ecran, compare a Kael :
  100 ms de plus au maximum. Fermer brutalement chaque fenetre a son tour.
- [ ] **Step 8: Commit** « Reseau : lancer une partie a deux, et Duo.bat »
