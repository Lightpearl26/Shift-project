# Migration pyvkgame : bilan

## Arbitrages pris en cours de route (avec leur cout s'ils sont faux)

- - T0→T4/T5/T6/T7/T9 : fixture `renderer` (session) ; un seul Renderer par processus → toutes les taches GPU partagent la fixture session ; DisplayManager (T5) doit pouvoir s'initialiser avec un renderer existant pour les tests. Ruling: DisplayManager.init(window=None, renderer=None) accepte des instances injectees — les tests ne peuvent pas creer un 2e Renderer — cout si faux : API d'init un peu plus large.
- - T4→T9 : Gfx.ui() calque UI introduit en T9 ; en T4, ui() dessine dans le canvas sans camera. Ruling: T4 implemente ui() comme passe canvas sans camera, T9 la redirige vers le calque — cout : retouche de Gfx en T9.
- Task 1: Ruling: tests normalize/clip du plan non ecrits — ni normalize ni Rect.clip ne sont utilises dans game_libs (le .clip trouve est numpy) ; le plan dit de n'implementer que l'utilise — cout si faux : AttributeError a l'ajout d'un usage.
- Task 1: Ruling: assets_registry garde pygame.Rect/Vector2 jusqu'a la Task 6 — il construit des Rect pour Surface.subsurface (pygame) — cout : aucun, remplace en Task 6.
- Task 1: Ruling: Step 4 « jouer 30 s » remplace par une simulation headless comparant la trajectoire du joueur avant/apres sur Tests et Tuto-1 (1200 pas, diff vide) — plus strict qu'un essai manuel — cout : ne couvre pas le rendu (inchange ici).
- Task 3: Ruling: executee avant la Task 2 — la compilation des libs tourne en arriere-plan et la Task 3 n'en depend pas — cout : aucun.
- Task 3: Ruling: _sync_with_managers ne pousse pas encore gamepad_bindings a l'EventManager — l'EventManager pygame actuel rejette les noms de boutons ; la Task 5 ajoute l'appel avec le nouvel EventManager — cout : a ne pas oublier en T5.
- Task 3: Ruling: l'entree « Rendering process » de l'ecran Options bascule la vsync au lieu du backend supprime — garder le jeu jouable jusqu'a la refonte (T10) — cout : libelle provisoire.
- Task 3: Ruling: le defaut vsync manquant faisait echouer toute la synchro d'affichage (KeyError attrapee) — bug existant corrige par defaults().
- Task 0: Ruling: installation non editable (pip install A:/PyProjects/PyVkGame et PyAudioGame) au lieu de -e — l'install editable scikit-build recompile a l'import et casse sans environnement MSVC — cout : reinstaller apres une modif des libs.
- Task 0: Ruling: test_streamline_built verifie streamline.info()["compiled"] — l'API du module n'a pas sdk_available — cout : aucun.
- Task 4: Ruling: pas de draw_polygon generique ; Gfx.polygon_texture() rasterise un polygone (remplissage + bordure) une fois dans une texture en cache, dessinee ensuite en sprite — le seul usage (transitions hexagonales, ~500 hexagones/frame) serait des milliers de draw calls en triangles, alors qu'en sprites tout est batche — cout : un polygone qui change de forme a chaque frame creerait une texture par forme.
- Task 4: Ruling: Gfx convertit toujours les couleurs 0-255 en flottants — pyvkgame lit (1, 0, 0) comme flottants 0-1 — cout : une petite allocation par appel.
- Task 4: Ruling: le shader color_grade convertit lineaire→sRGB, applique les formules de l'ancien shader OpenGL, puis revient en lineaire — le canvas pyvkgame est sRGB, l'ancien calcul se faisait sur des valeurs sRGB — cout : aucun visuel.
- Task 2: Ruling: AssetsCache.load_sound supprime ; l'AudioManager garde ses sources (chemin puis Sound decode au premier play, BGM en Stream) — il etait le seul appelant ; un cache de plus ne sert a rien — cout : aucun.
- Task 2: Ruling: API reduite a ce qui est utilise + play_bgs/play_me (lecture) et stop(category, name=None, fadeout_ms) generique ; supprimes : getters de volume, load_*, pause/resume_bgm, stop_bgs/me/se, stop_all_* (aucun appelant) — cout : reintroduire si un futur usage en a besoin.
- Task 2: Ruling: register(category, name, source) ajoute pour injecter des sons (tests, et ajout de sons hors dossier) — cout : aucun.
- Task 2: Ruling: ai_play_sound devient lui aussi positionnel (position de l'entite) — coherent avec « vrai positionnel » — cout : un son d'IA voulu global serait attenue.
- Task 5: Ruling: post-traitement (effet color_grade + setters) et plafond FPS implementes des la T5 dans DisplayManager — OptionsManager appelle ces setters a l'init — la T8 n'ajoute que leurs tests et la capture d'ecran — cout : tests T8 ecrits apres le code (non RED).
- Task 5: Ruling: Renderer cree avec streamline=True des la T5 — c'est un argument de construction, impossible a changer ensuite — cout : aucun (repli Vulkan).
- Task 5: Ruling: game.py extrait la boucle dans run_frame() pour la tester ; AudioManager.init passe avant load_all_assets ; shutdown sauve les options avant de fermer audio et rendu.
- Task 5: Ruling: un etat PRESSED vaut aussi pour un appui+relache dans la meme frame (pyvkgame) ; le stick gauche compte pour les 4 directions au-dela de 0.5 — cout : aucun.
- Task 5: Ruling: COLORBLIND_MODES deplace dans display.py (options l'importe) pour eviter un import circulaire.
- Task 6: Ruling: EntityRenderer.render(level, gfx, alpha) sans camera_interp — la camera est posee une fois par LevelRenderer via gfx.set_world_camera — cout : T7 appelle cette signature.
- Task 6: Ruling: une seule camera monde arrondie au pixel pour tuiles et entites (avant : tuiles arrondies, entites int()) — evite le scintillement en NEAREST — cout : ecart possible d'1 px entite/tuile vs l'ancien rendu.
- Task 6: Ruling: le tilemap n'est plus redessine « sale/complet » mais en lot numpy (TileBatch) precalcule par tilemap, uv d'animation choisis par frame — budget 4 ms tenu — cout : TilemapRenderer.clear_cache() a appeler si un tilemap change.
- Task 6: Ruling: AssetsCache.bind(renderer) appele par DisplayManager.init — les assets ont besoin du renderer — cout : aucun.
- Task 6: Ruling: supprime le code mort tilemap.SHAPES (doublon de config.AUTOTILING_SHAPES), TilemapParallaxData.animated et sprite.ANIMATION_STATES.
- Task 7: Ruling: EventManager — PRESSED = enfonce maintenant et pas au dernier update() (plus kb.pressed) — game_test appelle update() a chaque sous-pas logique et pressed() restait vrai toute la frame (saut repete) — cout : un appui+relache dans une meme frame est perdu (comme avec pygame) ; test_gamepad_absent_or_disconnected debranche puis appuie sur deux frames.
- Task 7: Ruling: Options portee en table de lignes (Row) au lieu du code ligne a ligne, sans mode « edition » : dans une section, GAUCHE/DROITE modifient directement la valeur, et un emplacement « + » permet d'ajouter une touche (3 max) ; Echap annule la capture, Suppr retire la touche — base que la T10 etend — cout : petite difference de navigation avec l'ancien ecran.
- Task 7: Ruling: MenuScene commune (base.py) pour MainMenu et PauseMenu (quasi identiques) — cout : aucun.
- Task 7: Ruling: particules a palette fixe inversees : « out » amene les carres jusqu'a couvrir l'ecran, « in » les renvoie pour decouvrir la scene (sinon rien a desintegrer sans lire les pixels) — cout : rendu different de l'ancien effet, a revoir avec la lumiere comme prevu.
- Task 7: Ruling: LeftHexagonTransition (non exportee, ne dessinait rien) reparee et exportee plutot que supprimee — cout : aucun.
- Task 7: Ruling: VideoTransition reparee (ouverture dans start(), _elapsed_time) — cout : aucun.
- Task 7: Ruling: Gfx.draw_image(filter=…) remplace par smooth: bool, Gfx.draw_text(center=…), Gfx.draw_rects/pack_color ajoutes — les transitions ne doivent pas importer pyvkgame.
- Task 8: Ruling: color_grade, setters et plafond FPS etaient deja codes en T5 (voir rulings T5) — trois des quatre tests ont passe sans RED ; seul test_screenshot_written a ete vu echouer — cout : ces trois tests n'ont pas prouve qu'ils detectent une regression ; verifie ensuite par mutation : plafond FPS et mode daltonien neutralises → leurs tests echouent.
- Task 9: Ruling: Reflex → ReflexMode.LOW_LATENCY (le plan disait ON, qui n'existe pas), seulement si reflex_low_latency_available — cout : aucun.
- Task 9: Ruling: le calque UI n'existe qu'en jeu ; hors jeu, ui() dessine sur le canvas 1920x1080 — les post-effets (luminosite, daltonisme) ne s'appliquent qu'au canvas, pas au calque — cout : en jeu, dialogues et transitions ne sont pas corriges par la luminosite/le daltonisme.
- Task 9: Ruling: qualite DLSS = dlss_quality_for_ratio(1/0.67) (QUALITY), canvas = dlss_render_size(qualite) — cout : canvas DLSS suit le ratio de la fenetre, le zoom de compensation se base sur la largeur.
- Task 9: Ruling: test_dlss_reset_on_level_load espionne DisplayManager.reset_history (methode nanobind non patchable) ; reset_history appelle renderer.dlss_reset — cout : aucun.
- Task 9: Ruling: Gfx.ui() reentrant (fill() ouvre ui() lui-meme) — cout : aucun.
- Task 10: Ruling: bouton RIGHT_BUMPER (nom pyvkgame) au lieu de RIGHT_SHOULDER dans le test — cout : aucun.
- Task 10: Ruling: dans l'ecran Options, GRAB (B manette, A clavier AZERTY) fait « retour » comme PAUSE (spec §7 : B = retour dans les menus) — cout : la touche Saisir clavier ramene aussi en arriere dans cet ecran.
- Task 10: Ruling: libelles de l'ecran en francais, etat de l'ecran remis a zero a chaque entree — cout : aucun.
- Task 11: Ruling: test_pyvkgame_confined ignore les imports indentes (sous TYPE_CHECKING, types seuls) — cout : un import indente a l'execution passerait inapercu.
- Task 11: Ruling: valeurs de test_geometry figees depuis game_libs.geometry (qui passait les tests miroirs pygame jusqu'au retrait) plutot que depuis pygame — pygame deja desinstalle — cout : aucun, les deux concordaient.
- Task 11: Ruling: build/ShiftEditor (compilation PyInstaller de l'ancien editeur, 18 Mo) supprime ; dist/ etait vide.
- Final: Ruling: calque UI seulement quand le DLSS tourne — sans DLSS l'UI passe dans le canvas et recoit les post-effets — cout : avec DLSS, l'UI en jeu n'a toujours pas les reglages de luminosite/daltonisme.
- Final: Ruling: « Declined to judge » du relecteur acceptes tels quels (pad ZEROPLUS non verifiable sans materiel, index de manette, pas fixe preexistant, change_scene en transition, video manquante, perte de peripherique audio, polices a 4K, bavure de texels non observee sur les captures, fps_cap conserve, editeur retire) — rien de nouveau introduit par la migration — cout : le pad ZEROPLUS pourrait ne rien envoyer s'il manque dans la base SDL.

## Points mineurs reportes

- play_me("inconnu") laisse la BGM en pause
- SE/BGS decodes au premier jeu (pas de prechargement)
- un colorblind_mode invalide dans settings.json saute le reste de la synchro
- bindings invalides / action manquante dans settings.json font planter
- Reflex sans begin_simulation() avant poll_events
- « B = retour » absent des menus principal et pause
- Level.solid_rects() sans les hitbox d'entites
- texte de dialogue pouvant deborder de ~15 px a droite
- Gfx.world()/layer() sans try/finally
- volumes AudioManager/OptionsManager en blocs repetes ; version de game_test.py ; chemins A:\ dans requirements/README
- LOG_DEBUG=True affiche les logs ECS par tick en console
