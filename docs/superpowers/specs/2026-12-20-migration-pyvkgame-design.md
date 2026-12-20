# Migration de Shift vers pyvkgame et PyAudioGame — design

Date : 2026-12-20 · Statut : validé par Franck le 2026-12-20 ; travail sur la branche `migration-pyvkgame`

## Intention

Remplacer tout le socle pygame (et PyOpenGL) de Shift par les deux bibliothèques maison :

- **pyvkgame** (`A:\PyProjects\PyVkGame`, Vulkan 1.3, C++/nanobind) pour la fenêtre, le rendu et les entrées ;
- **PyAudioGame** (`A:\PyProjects\PyAudioGame`, miniaudio) pour le son.

Pourquoi : faire tourner Shift sur le moteur GPU maison (rendu batché, shaders, effets,
lumières à terme) et n'avoir plus aucune dépendance à pygame. La structure du projet
(managers, scènes, ECS, niveaux, transitions, dialogues) reste la même.

## Objectifs

1. Plus aucun `import pygame` dans le dépôt ; `pygame` et `PyOpenGL` retirés de `requirements.txt`.
2. Le jeu (`game.py`) se lance et se joue comme aujourd'hui : menu principal, options, pause,
   niveaux (Tuto-1, Caves, Tests), dialogues, transitions, sons et musiques, manette.
3. Les managers gardent leur rôle et leur API publique autant que possible
   (`DisplayManager`, `SceneManager`, `EventManager`, `AudioManager`, `OptionsManager`,
   `AssetsRegistry`, `AssetsCache`).
4. Les scènes gardent leur cycle de vie `init / on_enter / on_exit / update / handle_events / render`.
5. Luminosité, contraste et gamma passent en effet GPU (`renderer.post_effects`).

## Non-objectifs

- L'éditeur : `Editor.py` et `pygame_ui.py` sont **supprimés**. Un nouvel éditeur sera écrit
  plus tard sur le nouveau moteur, dans un chantier séparé.
- Pas de lumières ni d'ombres ray-tracées visibles dans ce chantier. Mais **le but du
  changement de moteur est d'avoir DLSS, ray tracing et lumières prêts pour plus tard**
  (décision de Franck) : l'architecture doit les préparer (voir « Préparation DLSS / RT /
  lumières »), pas seulement ne pas les empêcher.
- Pas de refonte de l'ECS ni de la physique.
- Pas de changement des formats de niveaux, tilesets, blueprints, dialogues.

## Anti-objectifs (échec même si « ça marche »)

- Une fausse `Surface` qui imite pygame (blits CPU vers render targets) : lent et fragile.
- pyvkgame importé dans chaque scène : il ne doit apparaître que dans les managers,
  la couche de rendu et le chargement d'assets.
- Des touches enregistrées qui se retrouvent fausses sans prévenir après la migration.

## Contraintes

- Python 3.13 (le `.venv` du projet) ; pyvkgame et PyAudioGame demandent ≥ 3.12 et numpy ≥ 2.
- Les deux libs ne sont pas sur PyPI : installation depuis les dossiers locaux
  (`pip install -e ../PyVkGame`, `pip install -e ../PyAudioGame`), donc compilation CMake + MSVC.
  Branche PyVkGame : `pokemon-baguette-jalon-1` (0.4.1, locale, non poussée) = `v2` + 9 commits.
  Seuls 2 sont propres à la 3D (depth targets, vecteurs de mouvement 3D). Les autres servent
  Shift : calque UI composé après la mise à l'échelle et DLSS (`set_ui_layer`), correctifs de
  performance du stress test (buffers, sprites), chemins UTF-8 sous Windows, upscaler
  `ScaleMode.UPSCALE`, vecteurs de mouvement par sprite pour DLSS. **Décision : Shift
  s'appuie sur `v2`**, avancée en fast-forward jusqu'à `9f5d171` (0.4.1) le 2026-12-20.
- Un seul `Renderer` par processus (pyvkgame).
- pyvkgame est immédiat : on redessine tout à chaque frame, pas de Surface CPU persistante.
- Les codes de touche pyvkgame sont des **positions** (GLFW, disposition US) : `keys.W` est la
  touche qui affiche `Z` en AZERTY. Les codes pygame actuels (`K_z`, `1073741906`…) ne
  se convertissent pas un pour un.
- Le jeu dessine en 1920×1080 logiques (`config.WINDOW_SIZE`).

## Approches envisagées

| | Approche | Pour | Contre |
|---|---|---|---|
| **A (retenue)** | Une couche de rendu maison `gfx` au vocabulaire de Shift, qui appelle pyvkgame ; `render(surface)` devient `render(gfx)` | pyvkgame confiné à un endroit, tous les gains GPU, structure intacte | réécrire ~75 appels de dessin |
| B | Appels pyvkgame directs partout | un peu moins de code | pyvkgame partout, tout changement de rendu touche tous les fichiers |
| C | Imiter `Surface` au-dessus de pyvkgame | quasi aucun changement dans les scènes | `subsurface`, `copy`, `surfarray`, `SRCALPHA` se traduisent mal ; lent, fragile |

Choix : **A**, proposée et non contestée par Franck.

## Design

### 1. Démarrage et boucle (`game.py`)

La boucle reste dans `game.py`, sans passer par `pv.App` (pour garder la structure des managers) :

```
DisplayManager.init()        # Window + Renderer + effets
AssetsRegistry.load_all_assets()
AudioManager.init()          # AudioSession
SceneManager.init(); OptionsManager.init()
while not DisplayManager.should_close():
    DisplayManager.tick()                      # poll_events + dt + limiteur FPS
    AudioManager.update()                      # session.update()
    SceneManager.update(dt)
    SceneManager.handle_events()
    if DisplayManager.begin_frame():           # False si fenêtre réduite
        SceneManager.render(DisplayManager.gfx)
        DisplayManager.end_frame()
DisplayManager.shutdown(); OptionsManager.save(); AudioManager.shutdown()
```

`pygame.event.peek(QUIT)` devient `window.should_close`.

### 2. `DisplayManager`

- Crée `pv.Window` (titre `config.WINDOW_CAPTION`, `decorated=False` pour remplacer `NOFRAME`)
  et `pv.Renderer(window, logical_size=config.WINDOW_SIZE, scale_mode=FIT,
  scale_filter=LINEAR)`. *(Choix de Claude)* : les sprites et tuiles sont dessinés en
  `Filter.NEAREST` par défaut dans `gfx` (rendu net comme les blits pygame) ; la mise à
  l'échelle finale du canvas reste `LINEAR`, en `FIT`.
- Icône de fenêtre : `pv.Window` n'a pas d'API d'icône ; `DisplayManager.set_icon` est
  retiré (fonction perdue jusqu'à ce que pyvkgame la propose). L'icône reste celle de l'exe.
- Plein écran : `window.mode = WindowMode.BORDERLESS` (ou `FULLSCREEN`) / `WINDOWED`.
- Curseur : `window.cursor_mode = HIDDEN` si `config.SHOW_CURSOR` est faux.
- Temps : `tick()` appelle `window.poll_events()` et mesure `dt` avec `time.perf_counter()`
  (pyvkgame n'a pas d'horloge à la `pygame.Clock`). *(Choix de Claude)* : l'option `vsync`
  existante pilote `renderer.vsync` (activée par défaut) ; le plafond `fps_cap` ne s'applique
  que quand la vsync est coupée (sommeil + attente active courte).
- Post-traitement : tout le code OpenGL disparaît, ainsi que l'option « backend cpu/opengl ».
  Un shader de fragment `assets/shaders/color_grade.frag` (luminosité, contraste, gamma, et
  les trois modes daltoniens protanopie / deutéranopie / tritanopie, déjà implémentés en GLSL
  et en CPU dans `display.py` et à porter tels quels) est chargé avec `load_effect` et placé
  dans `renderer.post_effects`. `set_luminosity/contrast/gamma` modifient ses paramètres.
- Capture d'écran (`SCREENSHOTS_FOLDER`) : `end_frame(capture=True)` renvoie un tableau RGBA,
  enregistré en PNG (via `cv2.imwrite`, déjà dépendance du projet).
- Expose `gfx` (la couche de rendu), `window`, `renderer`.

### 3. La couche de rendu `game_libs/rendering/gfx.py`

Un objet unique, créé par `DisplayManager`, qui enveloppe le `Renderer`. Vocabulaire proposé
(le constructeur ajuste à l'usage réel) :

- `draw_image(image, x, y, *, size=None, src=None, flip_x=False, alpha=1.0, tint=None)`
  où `image` est une `Texture` ou une `Region` d'atlas ;
- `draw_rect(rect, color, thickness=0)`, `draw_line`, `draw_circle`, `draw_polygon(points, color)` ;
- `draw_text(font, text, x, y, color, max_width=0, align=...)`, `measure_text(...)` ;
- `fill(color)` (rectangle plein écran sur la cible courante) ;
- `camera(...)` / `push_camera` / `pop_camera` pour le décalage du niveau ;
- `layer(target)` : contexte qui dessine dans une render target puis revient au canvas ;
- `size` (1920×1080 logiques).

`draw_polygon` n'existe pas dans pyvkgame : il est fait en triangles (pipeline simple ou
découpage en `draw_line` remplis), au choix du constructeur. Les couleurs pygame `(r,g,b)` /
`(r,g,b,a)` sont acceptées telles quelles.

### 4. Types de remplacement de pygame : `game_libs/geometry.py`

`Rect` et `Vector2` sont utilisés comme types de calcul dans l'ECS, la physique, l'IA et les
niveaux (pas pour dessiner). On écrit un module maison qui couvre **exactement les méthodes
utilisées** dans le dépôt (à recenser : `colliderect`, `move`, `inflate`, `center`, `topleft`,
`x/y/w/h`, arithmétique de vecteurs, `length`, `normalize`, etc.), en Python pur. Les tests
unitaires comparent son comportement à celui de pygame avant de retirer pygame.

### 5. Assets

- `AssetsCache.load_image` renvoie une `pv.Texture` (`renderer.load_texture`).
  `load_font` renvoie une `pv.Font`. `load_sound` renvoie un `pyaudiogame.Sound`.
- Tilesets : les `subsurface` deviennent des `Region` d'atlas (`pv.Atlas(texture, {...})`).
  L'autotiling, qui composait 4 quarts de tuile dans une Surface en cache, dessine
  directement 4 sprites avec `src` à chaque frame (le GPU batche, le cache disparaît).
- `TilemapRenderer` : plus de Surface « dernière image + redessin sale » ; on dessine les
  tuiles visibles chaque frame sous la caméra. Si c'est trop lent en Python, on passe aux
  `draw_sprites` (tableau numpy `SPRITE_DTYPE`) construits une fois par carte et mis à jour
  pour les tuiles animées. Les parallaxes « tilemap » peuvent être pré-rendues une fois dans
  une render target.
- `SpriteSheet.image` devient une `Texture` ; `get_frame` renvoie une `Region` ou un rectangle
  `src`. `EntityRenderer` remplace `transform.flip` par `flip_x`.
- `scripts/generate_player_test_sprite.py` passe sur numpy + `cv2.imwrite`.

### 6. Scènes, transitions, dialogue

- `render(self, surface: Surface)` → `render(self, gfx: Gfx)` dans `BaseScene`, toutes les
  scènes, `SceneManager` et `BaseTransition`.
- Fondu (`fade.py`) : rectangle plein écran avec alpha. Polygone (`polygon.py`) :
  `gfx.draw_polygon`. Particules (`particles.py`) : elles lisaient les pixels de la
  Surface pour se colorer ; elles prennent désormais leurs couleurs dans une **palette fixe**
  par type de transition (décision de Franck ; à revoir plus tard avec la lumière) et
  dessinent des rectangles / cercles. Vidéo (`video.py`) : cv2 décode, la frame met à jour une
  `Texture` (`texture.update(rgba)`) dessinée plein écran.
- Dialogue (`dialog/runtime.py`) : boîte en `draw_rect`, texte en `draw_text` avec `max_width`.
- Menus (main, options, pause, welcome) : idem. Les noms de touches et la capture d'une
  touche pour le remappage (aujourd'hui des événements `KEYDOWN` pygame dans `options.py`)
  passent par l'`EventManager` (`EventManager.key_label(code)`, `EventManager.last_key_pressed()`),
  pour que les scènes n'importent pas pyvkgame.

### 7. Entrées : `EventManager`

- Clavier : `window.keyboard.down/pressed/released` au lieu de `pygame.key.get_pressed()`.
  `KeyMapping` garde son rôle (action → touches → `KeyState`).
- Manette : `window.gamepad(0)` (mapping standard SDL) au lieu de `pygame.joystick` ; les
  indices de boutons bruts deviennent des `GamepadButton`, le stick gauche `pad.left_stick`
  avec la dead zone de pyvkgame.
- `config.KEYS_*` : codes `pv.keys` par **position** (ZQSD AZERTY = `keys.W/A/S/D`).
- Manette : disposition standard SDL (`pv.GamepadButton`) au lieu des numéros bruts écrits en
  dur pour la ZEROPLUS Pro5. Par défaut : Action et Saut = `A`, Grab = `B`, Sort = `X`,
  Fusion = `Y`, Pause = `START`, directions sur la croix puis le stick gauche. L2/R2 restent
  lisibles, sans action. *(Choix de Claude)* : B ne met plus en pause ; dans les menus il
  sert de « retour ».
- **Remappage de la manette (décision de Franck)** : les boutons sont enregistrés dans les
  options (`gamepad_bindings`, noms `GamepadButton`) et remappables comme le clavier.
  L'écran Options est revu en conséquence (onglets ou sections Clavier / Manette, invite
  « appuyez sur un bouton » via `EventManager.last_button_pressed()`, libellés des boutons
  par `EventManager.button_label`).
- Le texte tapé (s'il y en a) passe par `keyboard.text`.
- Libellés de touches : `pv.key_name` renvoie `""` pour les touches qui n'impriment rien
  (flèches, Échap, Maj, Espace, Entrée, F1…). `EventManager.key_label` utilise une table de
  noms de secours (en français) pour ces touches, puis `pv.key_name` pour les autres.
- On garde la logique d'`EventManager` (timers, états) ; on n'adopte pas `pv.ActionMap`
  pour ne pas changer la structure (le constructeur peut s'en servir en interne s'il simplifie).

### 8. Options et migration des sauvegardes

`cache/settings.json` contient des codes pygame. On ajoute `"version": 2` au fichier. À la
lecture d'un fichier sans version : les `key_bindings` sont remplacés par les nouvelles
valeurs par défaut, un message de log l'indique, les autres options sont conservées. L'option
`backend` disparaît. Nouvelles options : `vsync`, `dlss`, `reflex`, `gamepad_bindings`. Pas de table de conversion pygame → GLFW (codes de symbole contre codes
de position : non fiable).

### 8 bis. Préparation DLSS / ray tracing / lumières

Sans les activer visuellement, la migration met en place :

- **Deux passes séparées dans `gfx`** : le monde (niveau, entités, parallaxes) dessiné dans le
  canvas sous une `pv.Camera` (la caméra de Shift convertie), et l'interface (HUD, dialogues,
  menus, transitions plein écran) dessinée dans le calque UI (`set_ui_layer`), qui ne passe
  ni par l'upscaler ni par DLSS.
- **Caméra de mouvement** : `renderer.motion_camera` = la caméra du monde, et
  `dlss_reset()` à chaque changement de niveau ou téléportation (via `SceneManager` / le
  chargement de niveau).
- **Renderer créé avec `streamline=True`** (retombe sur Vulkan normal si indisponible) ;
  options `dlss` et `reflex` dans `OptionsManager`, inactives par défaut, sans écran pour
  l'instant (à confirmer). Pour DLSS, pyvkgame doit être compilé avec
  `PYVKGAME_STREAMLINE_SDK` pointant vers le SDK Streamline (sinon module factice) ; sur la
  machine de Franck : `A:\AppData\Streamline\2.14.16` (déjà défini dans l'environnement).
- **Upscaler seulement en jeu (décision de Franck).** DLSS (ou `ScaleMode.UPSCALE` sans RTX)
  ne s'applique qu'aux scènes de jeu. `DisplayManager.enter_gameplay()` /
  `leave_gameplay()`, appelés par la scène de jeu dans `on_enter` / `on_exit`, passent le
  renderer en `ScaleMode.DLSS` (ou `UPSCALE`) avec un canvas plus petit
  (`dlss_render_size`), puis reviennent en `FIT` 1920×1080 pour les menus. Le monde reste en
  unités 1920×1080 : `gfx` compense par le zoom de la caméra, et le HUD reste dans le calque
  UI en pleine résolution. `dlss_reset()` à chaque entrée en jeu.
- **Transitions** : dessinées dans le calque UI quand elles doivent couvrir tout l'écran
  (HUD compris, hors upscaler) ; une transition peut aussi être dessinée dans le monde si
  besoin. `gfx` laisse choisir la passe.
- **Données pour les ombres** : un point d'accès dans le niveau qui fournit les rectangles
  solides de la tilemap (hitbox des tuiles) et des entités, prêt à alimenter un `RayScene`.
  Pas de `RayScene` construit dans ce chantier.

### 9. Audio : `AudioManager` sur PyAudioGame

- Une `AudioSession(name="Shift", icon="icon.ico")`.
- Canaux nommés `bgm`, `bgs`, `me`, `se` ; leurs volumes × `master_volume`.
- BGM : `Stream` sur le canal `bgm` ; `fadein_ms` / `fadeout_ms` → `fade_in` / `fade_out`
  en secondes ; `crossfade_to` si on enchaîne deux musiques.
- ME qui met la BGM en pause : `bgm.pause()` puis `resume()` à la fin du ME (`on_end`), pour
  garder le comportement actuel.
- SE / BGS : `Sound` préchargés, joués sur leur canal.
- **Son spatial (décision de Franck : vrai positionnel).** Le calcul actuel dans
  `ecs_core/ai/runtime.py` (volume linéaire jusqu'à 0 à 1000 px, sans panoramique, passé en
  `play_se(..., volume_modifier=)`) est supprimé. `play_se` gagne un paramètre
  `position: tuple[float, float] | None` qui devient `location=` de PyAudioGame ; l'IA passe
  la position de l'entité. `AudioManager.set_listener(x, y)` est appelé à chaque frame par la
  scène de jeu avec la position du joueur. Réglages de départ : `set_spatial(model="linear",
  min_distance=48, max_distance=1000)` pour rester proche de l'audibilité actuelle (silence à
  1000 px), avec panoramique. `volume_modifier` reste pour les usages non spatiaux.
- `pause_all / resume_all / stop_all` → `session.pause/resume/stop`.
- `AudioManager.update()` appelle `session.update()`.

### 10. Nettoyage

- Supprimer `Editor.py` et `pygame_ui.py`. (`build/` et `dist/` sont ignorés par git et ne
  contiennent que l'ancien build de l'éditeur : on peut les vider, sans effet sur le dépôt.)
- `requirements.txt` : retirer `pygame`, `PyOpenGL` ; ajouter les deux libs locales
  (documenter la commande d'installation) ; garder `numpy`, `opencv-python`, `miniupnpc`.
- Le fichier `requirements.txt` est actuellement en UTF-16 : le réécrire en UTF-8.

## Ordre de migration proposé

1. Installer pyvkgame et PyAudioGame dans le `.venv`, vérifier `python -m pyvkgame.info`.
2. `geometry.py` + tests contre pygame ; basculer l'ECS dessus (le jeu tourne encore sous pygame).
3. `AudioManager` sur PyAudioGame (indépendant du rendu ; le jeu tourne encore).
4. Bascule fenêtre/rendu/entrées : `DisplayManager`, `gfx`, `EventManager`, assets, scènes,
   transitions, dialogue, options — un seul gros pas, car une seule bibliothèque peut
   posséder la fenêtre.
5. Effet de post-traitement, capture d'écran, plafond FPS.
6. Suppression de l'éditeur, de pygame et de PyOpenGL ; `grep pygame` vide.

## Ce qui est laissé au constructeur

- Le détail de l'API de `gfx` (noms exacts, paramètres), tant qu'elle reste au vocabulaire de
  Shift et qu'elle est le seul point de contact avec pyvkgame pour le dessin.
- Rendu des tilemaps : sprites individuels ou `draw_sprites` numpy, selon les mesures.
- Comment dessiner les polygones.
- Le jeu de tests : au minimum `geometry.py`, la migration des options, le mapping audio
  (avec une `AudioSession.offline()`), et un lancement du jeu en fenêtre cachée sur quelques
  frames pour chaque scène.
