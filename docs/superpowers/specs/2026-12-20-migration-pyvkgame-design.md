# Migration de Shift vers pyvkgame et PyAudioGame — design

Date : 2026-12-20 · Statut : valide par Franck le 2026-12-20 ; travail sur la branche `migration-pyvkgame`

## Intention

Remplacer tout le socle pygame (et PyOpenGL) de Shift par les deux bibliotheques maison :

- **pyvkgame** (`A:\PyProjects\PyVkGame`, Vulkan 1.3, C++/nanobind) pour la fenetre, le rendu et les entrees ;
- **PyAudioGame** (`A:\PyProjects\PyAudioGame`, miniaudio) pour le son.

Pourquoi : faire tourner Shift sur le moteur GPU maison (rendu batche, shaders, effets,
lumieres a terme) et n'avoir plus aucune dependance a pygame. La structure du projet
(managers, scenes, ECS, niveaux, transitions, dialogues) reste la meme.

## Objectifs

1. Plus aucun `import pygame` dans le depot ; `pygame` et `PyOpenGL` retires de `requirements.txt`.
2. Le jeu (`game.py`) se lance et se joue comme aujourd'hui : menu principal, options, pause,
   niveaux (Tuto-1, Caves, Tests), dialogues, transitions, sons et musiques, manette.
3. Les managers gardent leur role et leur API publique autant que possible
   (`DisplayManager`, `SceneManager`, `EventManager`, `AudioManager`, `OptionsManager`,
   `AssetsRegistry`, `AssetsCache`).
4. Les scenes gardent leur cycle de vie `init / on_enter / on_exit / update / handle_events / render`.
5. Luminosite, contraste et gamma passent en effet GPU (`renderer.post_effects`).

## Non-objectifs

- L'editeur : `Editor.py` et `pygame_ui.py` sont **supprimes**. Un nouvel editeur sera ecrit
  plus tard sur le nouveau moteur, dans un chantier separe.
- Pas de lumieres ni d'ombres ray-tracees visibles dans ce chantier. Mais **le but du
  changement de moteur est d'avoir DLSS, ray tracing et lumieres prets pour plus tard**
  (decision de Franck) : l'architecture doit les preparer (voir « Preparation DLSS / RT /
  lumieres »), pas seulement ne pas les empecher.
- Pas de refonte de l'ECS ni de la physique.
- Pas de changement des formats de niveaux, tilesets, blueprints, dialogues.

## Anti-objectifs (echec meme si « ca marche »)

- Une fausse `Surface` qui imite pygame (blits CPU vers render targets) : lent et fragile.
- pyvkgame importe dans chaque scene : il ne doit apparaitre que dans les managers,
  la couche de rendu et le chargement d'assets.
- Des touches enregistrees qui se retrouvent fausses sans prevenir apres la migration.

## Contraintes

- Python 3.13 (le `.venv` du projet) ; pyvkgame et PyAudioGame demandent ≥ 3.12 et numpy ≥ 2.
- Les deux libs ne sont pas sur PyPI : installation depuis les dossiers locaux
  (`pip install -e ../PyVkGame`, `pip install -e ../PyAudioGame`), donc compilation CMake + MSVC.
  Branche PyVkGame : `pokemon-baguette-jalon-1` (0.4.1, locale, non poussee) = `v2` + 9 commits.
  Seuls 2 sont propres a la 3D (depth targets, vecteurs de mouvement 3D). Les autres servent
  Shift : calque UI compose apres la mise a l'echelle et DLSS (`set_ui_layer`), correctifs de
  performance du stress test (buffers, sprites), chemins UTF-8 sous Windows, upscaler
  `ScaleMode.UPSCALE`, vecteurs de mouvement par sprite pour DLSS. **Decision : Shift
  s'appuie sur `v2`**, avancee en fast-forward jusqu'a `9f5d171` (0.4.1) le 2026-12-20.
- Un seul `Renderer` par processus (pyvkgame).
- pyvkgame est immediat : on redessine tout a chaque frame, pas de Surface CPU persistante.
- Les codes de touche pyvkgame sont des **positions** (GLFW, disposition US) : `keys.W` est la
  touche qui affiche `Z` en AZERTY. Les codes pygame actuels (`K_z`, `1073741906`…) ne
  se convertissent pas un pour un.
- Le jeu dessine en 1920×1080 logiques (`config.WINDOW_SIZE`).

## Approches envisagees

| | Approche | Pour | Contre |
|---|---|---|---|
| **A (retenue)** | Une couche de rendu maison `gfx` au vocabulaire de Shift, qui appelle pyvkgame ; `render(surface)` devient `render(gfx)` | pyvkgame confine a un endroit, tous les gains GPU, structure intacte | reecrire ~75 appels de dessin |
| B | Appels pyvkgame directs partout | un peu moins de code | pyvkgame partout, tout changement de rendu touche tous les fichiers |
| C | Imiter `Surface` au-dessus de pyvkgame | quasi aucun changement dans les scenes | `subsurface`, `copy`, `surfarray`, `SRCALPHA` se traduisent mal ; lent, fragile |

Choix : **A**, proposee et non contestee par Franck.

## Design

### 1. Demarrage et boucle (`game.py`)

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
    if DisplayManager.begin_frame():           # False si fenetre reduite
        SceneManager.render(DisplayManager.gfx)
        DisplayManager.end_frame()
DisplayManager.shutdown(); OptionsManager.save(); AudioManager.shutdown()
```

`pygame.event.peek(QUIT)` devient `window.should_close`.

### 2. `DisplayManager`

- Cree `pv.Window` (titre `config.WINDOW_CAPTION`, `decorated=False` pour remplacer `NOFRAME`)
  et `pv.Renderer(window, logical_size=config.WINDOW_SIZE, scale_mode=FIT,
  scale_filter=LINEAR)`. *(Choix de Claude)* : les sprites et tuiles sont dessines en
  `Filter.NEAREST` par defaut dans `gfx` (rendu net comme les blits pygame) ; la mise a
  l'echelle finale du canvas reste `LINEAR`, en `FIT`.
- Icone de fenetre : `pv.Window` n'a pas d'API d'icone ; `DisplayManager.set_icon` est
  retire (fonction perdue jusqu'a ce que pyvkgame la propose). L'icone reste celle de l'exe.
- Plein ecran : `window.mode = WindowMode.BORDERLESS` (ou `FULLSCREEN`) / `WINDOWED`.
- Curseur : `window.cursor_mode = HIDDEN` si `config.SHOW_CURSOR` est faux.
- Temps : `tick()` appelle `window.poll_events()` et mesure `dt` avec `time.perf_counter()`
  (pyvkgame n'a pas d'horloge a la `pygame.Clock`). *(Choix de Claude)* : l'option `vsync`
  existante pilote `renderer.vsync` (activee par defaut) ; le plafond `fps_cap` ne s'applique
  que quand la vsync est coupee (sommeil + attente active courte).
- Post-traitement : tout le code OpenGL disparait, ainsi que l'option « backend cpu/opengl ».
  Un shader de fragment `assets/shaders/color_grade.frag` (luminosite, contraste, gamma, et
  les trois modes daltoniens protanopie / deuteranopie / tritanopie, deja implementes en GLSL
  et en CPU dans `display.py` et a porter tels quels) est charge avec `load_effect` et place
  dans `renderer.post_effects`. `set_luminosity/contrast/gamma` modifient ses parametres.
- Capture d'ecran (`SCREENSHOTS_FOLDER`) : `end_frame(capture=True)` renvoie un tableau RGBA,
  enregistre en PNG (via `cv2.imwrite`, deja dependance du projet).
- Expose `gfx` (la couche de rendu), `window`, `renderer`.

### 3. La couche de rendu `game_libs/rendering/gfx.py`

Un objet unique, cree par `DisplayManager`, qui enveloppe le `Renderer`. Vocabulaire propose
(le constructeur ajuste a l'usage reel) :

- `draw_image(image, x, y, *, size=None, src=None, flip_x=False, alpha=1.0, tint=None)`
  ou `image` est une `Texture` ou une `Region` d'atlas ;
- `draw_rect(rect, color, thickness=0)`, `draw_line`, `draw_circle`, `draw_polygon(points, color)` ;
- `draw_text(font, text, x, y, color, max_width=0, align=...)`, `measure_text(...)` ;
- `fill(color)` (rectangle plein ecran sur la cible courante) ;
- `camera(...)` / `push_camera` / `pop_camera` pour le decalage du niveau ;
- `layer(target)` : contexte qui dessine dans une render target puis revient au canvas ;
- `size` (1920×1080 logiques).

`draw_polygon` n'existe pas dans pyvkgame : il est fait en triangles (pipeline simple ou
decoupage en `draw_line` remplis), au choix du constructeur. Les couleurs pygame `(r,g,b)` /
`(r,g,b,a)` sont acceptees telles quelles.

### 4. Types de remplacement de pygame : `game_libs/geometry.py`

`Rect` et `Vector2` sont utilises comme types de calcul dans l'ECS, la physique, l'IA et les
niveaux (pas pour dessiner). On ecrit un module maison qui couvre **exactement les methodes
utilisees** dans le depot (a recenser : `colliderect`, `move`, `inflate`, `center`, `topleft`,
`x/y/w/h`, arithmetique de vecteurs, `length`, `normalize`, etc.), en Python pur. Les tests
unitaires comparent son comportement a celui de pygame avant de retirer pygame.

### 5. Assets

- `AssetsCache.load_image` renvoie une `pv.Texture` (`renderer.load_texture`).
  `load_font` renvoie une `pv.Font`. `load_sound` renvoie un `pyaudiogame.Sound`.
- Tilesets : les `subsurface` deviennent des `Region` d'atlas (`pv.Atlas(texture, {...})`).
  L'autotiling, qui composait 4 quarts de tuile dans une Surface en cache, dessine
  directement 4 sprites avec `src` a chaque frame (le GPU batche, le cache disparait).
- `TilemapRenderer` : plus de Surface « derniere image + redessin sale » ; on dessine les
  tuiles visibles chaque frame sous la camera. Si c'est trop lent en Python, on passe aux
  `draw_sprites` (tableau numpy `SPRITE_DTYPE`) construits une fois par carte et mis a jour
  pour les tuiles animees. Les parallaxes « tilemap » peuvent etre pre-rendues une fois dans
  une render target.
- `SpriteSheet.image` devient une `Texture` ; `get_frame` renvoie une `Region` ou un rectangle
  `src`. `EntityRenderer` remplace `transform.flip` par `flip_x`.
- `scripts/generate_player_test_sprite.py` passe sur numpy + `cv2.imwrite`.

### 6. Scenes, transitions, dialogue

- `render(self, surface: Surface)` → `render(self, gfx: Gfx)` dans `BaseScene`, toutes les
  scenes, `SceneManager` et `BaseTransition`.
- Fondu (`fade.py`) : rectangle plein ecran avec alpha. Polygone (`polygon.py`) :
  `gfx.draw_polygon`. Particules (`particles.py`) : elles lisaient les pixels de la
  Surface pour se colorer ; elles prennent desormais leurs couleurs dans une **palette fixe**
  par type de transition (decision de Franck ; a revoir plus tard avec la lumiere) et
  dessinent des rectangles / cercles. Video (`video.py`) : cv2 decode, la frame met a jour une
  `Texture` (`texture.update(rgba)`) dessinee plein ecran.
- Dialogue (`dialog/runtime.py`) : boite en `draw_rect`, texte en `draw_text` avec `max_width`.
- Menus (main, options, pause, welcome) : idem. Les noms de touches et la capture d'une
  touche pour le remappage (aujourd'hui des evenements `KEYDOWN` pygame dans `options.py`)
  passent par l'`EventManager` (`EventManager.key_label(code)`, `EventManager.last_key_pressed()`),
  pour que les scenes n'importent pas pyvkgame.

### 7. Entrees : `EventManager`

- Clavier : `window.keyboard.down/pressed/released` au lieu de `pygame.key.get_pressed()`.
  `KeyMapping` garde son role (action → touches → `KeyState`).
- Manette : `window.gamepad(0)` (mapping standard SDL) au lieu de `pygame.joystick` ; les
  indices de boutons bruts deviennent des `GamepadButton`, le stick gauche `pad.left_stick`
  avec la dead zone de pyvkgame.
- `config.KEYS_*` : codes `pv.keys` par **position** (ZQSD AZERTY = `keys.W/A/S/D`).
- Manette : disposition standard SDL (`pv.GamepadButton`) au lieu des numeros bruts ecrits en
  dur pour la ZEROPLUS Pro5. Par defaut : Action et Saut = `A`, Grab = `B`, Sort = `X`,
  Fusion = `Y`, Pause = `START`, directions sur la croix puis le stick gauche. L2/R2 restent
  lisibles, sans action. *(Choix de Claude)* : B ne met plus en pause ; dans les menus il
  sert de « retour ».
- **Remappage de la manette (decision de Franck)** : les boutons sont enregistres dans les
  options (`gamepad_bindings`, noms `GamepadButton`) et remappables comme le clavier.
  L'ecran Options est revu en consequence (onglets ou sections Clavier / Manette, invite
  « appuyez sur un bouton » via `EventManager.last_button_pressed()`, libelles des boutons
  par `EventManager.button_label`).
- Le texte tape (s'il y en a) passe par `keyboard.text`.
- Libelles de touches : `pv.key_name` renvoie `""` pour les touches qui n'impriment rien
  (fleches, Echap, Maj, Espace, Entree, F1…). `EventManager.key_label` utilise une table de
  noms de secours (en francais) pour ces touches, puis `pv.key_name` pour les autres.
- On garde la logique d'`EventManager` (timers, etats) ; on n'adopte pas `pv.ActionMap`
  pour ne pas changer la structure (le constructeur peut s'en servir en interne s'il simplifie).

### 8. Options et migration des sauvegardes

`cache/settings.json` contient des codes pygame. On ajoute `"version": 2` au fichier. A la
lecture d'un fichier sans version : les `key_bindings` sont remplaces par les nouvelles
valeurs par defaut, un message de log l'indique, les autres options sont conservees. L'option
`backend` disparait. Nouvelles options : `vsync`, `dlss`, `reflex`, `gamepad_bindings`. Pas de table de conversion pygame → GLFW (codes de symbole contre codes
de position : non fiable).

### 8 bis. Preparation DLSS / ray tracing / lumieres

Sans les activer visuellement, la migration met en place :

- **Deux passes separees dans `gfx`** : le monde (niveau, entites, parallaxes) dessine dans le
  canvas sous une `pv.Camera` (la camera de Shift convertie), et l'interface (HUD, dialogues,
  menus, transitions plein ecran) dessinee dans le calque UI (`set_ui_layer`), qui ne passe
  ni par l'upscaler ni par DLSS.
- **Camera de mouvement** : `renderer.motion_camera` = la camera du monde, et
  `dlss_reset()` a chaque changement de niveau ou teleportation (via `SceneManager` / le
  chargement de niveau).
- **Renderer cree avec `streamline=True`** (retombe sur Vulkan normal si indisponible) ;
  options `dlss` et `reflex` dans `OptionsManager`, inactives par defaut, sans ecran pour
  l'instant (a confirmer). Pour DLSS, pyvkgame doit etre compile avec
  `PYVKGAME_STREAMLINE_SDK` pointant vers le SDK Streamline (sinon module factice) ; sur la
  machine de Franck : `A:\AppData\Streamline\2.14.16` (deja defini dans l'environnement).
- **Upscaler seulement en jeu (decision de Franck).** DLSS (ou `ScaleMode.UPSCALE` sans RTX)
  ne s'applique qu'aux scenes de jeu. `DisplayManager.enter_gameplay()` /
  `leave_gameplay()`, appeles par la scene de jeu dans `on_enter` / `on_exit`, passent le
  renderer en `ScaleMode.DLSS` (ou `UPSCALE`) avec un canvas plus petit
  (`dlss_render_size`), puis reviennent en `FIT` 1920×1080 pour les menus. Le monde reste en
  unites 1920×1080 : `gfx` compense par le zoom de la camera, et le HUD reste dans le calque
  UI en pleine resolution. `dlss_reset()` a chaque entree en jeu.
- **Transitions** : dessinees dans le calque UI quand elles doivent couvrir tout l'ecran
  (HUD compris, hors upscaler) ; une transition peut aussi etre dessinee dans le monde si
  besoin. `gfx` laisse choisir la passe.
- **Donnees pour les ombres** : un point d'acces dans le niveau qui fournit les rectangles
  solides de la tilemap (hitbox des tuiles) et des entites, pret a alimenter un `RayScene`.
  Pas de `RayScene` construit dans ce chantier.

### 9. Audio : `AudioManager` sur PyAudioGame

- Une `AudioSession(name="Shift", icon="icon.ico")`.
- Canaux nommes `bgm`, `bgs`, `me`, `se` ; leurs volumes × `master_volume`.
- BGM : `Stream` sur le canal `bgm` ; `fadein_ms` / `fadeout_ms` → `fade_in` / `fade_out`
  en secondes ; `crossfade_to` si on enchaine deux musiques.
- ME qui met la BGM en pause : `bgm.pause()` puis `resume()` a la fin du ME (`on_end`), pour
  garder le comportement actuel.
- SE / BGS : `Sound` precharges, joues sur leur canal.
- **Son spatial (decision de Franck : vrai positionnel).** Le calcul actuel dans
  `ecs_core/ai/runtime.py` (volume lineaire jusqu'a 0 a 1000 px, sans panoramique, passe en
  `play_se(..., volume_modifier=)`) est supprime. `play_se` gagne un parametre
  `position: tuple[float, float] | None` qui devient `location=` de PyAudioGame ; l'IA passe
  la position de l'entite. `AudioManager.set_listener(x, y)` est appele a chaque frame par la
  scene de jeu avec la position du joueur. Reglages de depart : `set_spatial(model="linear",
  min_distance=48, max_distance=1000)` pour rester proche de l'audibilite actuelle (silence a
  1000 px), avec panoramique. `volume_modifier` reste pour les usages non spatiaux.
- `pause_all / resume_all / stop_all` → `session.pause/resume/stop`.
- `AudioManager.update()` appelle `session.update()`.

### 10. Nettoyage

- Supprimer `Editor.py` et `pygame_ui.py`. (`build/` et `dist/` sont ignores par git et ne
  contiennent que l'ancien build de l'editeur : on peut les vider, sans effet sur le depot.)
- `requirements.txt` : retirer `pygame`, `PyOpenGL` ; ajouter les deux libs locales
  (documenter la commande d'installation) ; garder `numpy`, `opencv-python`, `miniupnpc`.
- Le fichier `requirements.txt` est actuellement en UTF-16 : le reecrire en UTF-8.

## Ordre de migration propose

1. Installer pyvkgame et PyAudioGame dans le `.venv`, verifier `python -m pyvkgame.info`.
2. `geometry.py` + tests contre pygame ; basculer l'ECS dessus (le jeu tourne encore sous pygame).
3. `AudioManager` sur PyAudioGame (independant du rendu ; le jeu tourne encore).
4. Bascule fenetre/rendu/entrees : `DisplayManager`, `gfx`, `EventManager`, assets, scenes,
   transitions, dialogue, options — un seul gros pas, car une seule bibliotheque peut
   posseder la fenetre.
5. Effet de post-traitement, capture d'ecran, plafond FPS.
6. Suppression de l'editeur, de pygame et de PyOpenGL ; `grep pygame` vide.

## Ce qui est laisse au constructeur

- Le detail de l'API de `gfx` (noms exacts, parametres), tant qu'elle reste au vocabulaire de
  Shift et qu'elle est le seul point de contact avec pyvkgame pour le dessin.
- Rendu des tilemaps : sprites individuels ou `draw_sprites` numpy, selon les mesures.
- Comment dessiner les polygones.
- Le jeu de tests : au minimum `geometry.py`, la migration des options, le mapping audio
  (avec une `AudioSession.offline()`), et un lancement du jeu en fenetre cachee sur quelques
  frames pour chaque scene.
