# Completer les entites : plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**But :** des scripts qui changent l'image, la visibilite, les proprietes et le danger de leur entite, des signaux entre
entites, des entites creees en jeu, des noms de blocs clairs, et un niveau « Essais » qui mene a tous les autres.

**Architecture :** chaque nouveaute est une commande generale de `ecs_core/ai/runtime.py`, avec sa phrase dans
`vocabulary.py`. Ce qu'une commande change est garde par `Engine` (par entite) ou `Level` (signaux, creations). Le PC de
Kael decide de tout ; `net/state.py` envoie le resultat a Sora.

**Outils :** Python, pyvkgame, pytest. **Conception :** `docs/superpowers/specs/2026-12-24-entites-completes-design.md`.

## Contraintes generales

- Aucun accent : code, textes, documents, messages de commit. Un accent tape dans un test s'ecrit `\u00e9`.
- Aucun nouveau composant. Dans `game_libs/config.py`, ne changer que `LEVEL_TEST_NAME`.
- Un niveau existant se joue comme avant, sauf les leviers « retour » et la sortie de « Limites ».
- Une action impossible est signalee par l'editeur, jamais ignoree en silence.
- Travail sur la branche `entites`, un commit par tache. Ne rien pousser ni fusionner sans l'accord de Franck.
- Avant de changer un niveau ou un script : regarder si `game.py` tourne ; dire a Franck de relancer le jeu.
- Tests : `.venv/Scripts/python -m pytest <fichiers> -q`. La suite entiere (2285 tests au depart) dure plus de 6 minutes :
  la lancer en quatre groupes de fichiers en meme temps, a la fin de chaque etape.

## A surveiller

Cas que la conception laisse deviner ; chacun a son test dans la tache indiquee.

1. Kael recommence le niveau alors qu'une entite est disparue, invisible ou creee : rien n'en reste (taches 4, 7, 11).
2. Deux signaux differents recus au meme instant : la situation la plus haute gagne, l'autre signal est perdu (tache 6).
3. Un ancien script, avec `vanish` ou l'etat `HURTED`, s'ouvre et se joue comme avant (taches 5, 7).
4. Sora rejoint la partie alors que des entites ont deja ete creees puis supprimees (tache 11).
5. Un texte trop long ou contenant des retours a la ligne au-dessus d'une entite : il reste lisible (tache 2).

## Fichiers

| Fichier | Role |
|---|---|
| `game_libs/signals.py` (nouveau) | signaux d'un niveau : envoyes, entendus, en cours |
| `game_libs/spawning.py` (nouveau) | entites creees, lancees, supprimees |
| `game_libs/rendering/label_view.py` (nouveau) | texte au-dessus des entites |
| `ecs_core/engine.py` | ce que les scripts changent, par entite |
| `ecs_core/ai/runtime.py`, `vocabulary.py`, `components.py` | commandes, phrases, deroulement des situations |
| `net/state.py`, `net/protocol.py` | ce que voit Sora |
| `editor/validation.py`, `scripts.py`, `block_settings.py`, `block_edits.py`, `entity_settings.py` | saisie et controles |

---

## Etape 1 : noms des blocs et « Essais »

### Tache 1 : un titre par bloc

**Fichiers :** `ecs_core/ai/vocabulary.py`, `editor/sentences.py`, `editor/block_panels.py:57`,
`editor/block_settings.py:83,355` ; tests `test_ai_vocabulary.py`, `test_editor_sentences.py`

**Produit :** `Phrase.title: str = ""` (dernier champ) ; `sentences.menu_text(phrase: Phrase) -> str` : le titre, sinon
`plain(phrase.text)`.

- [ ] Ecrire les tests :

```python
@pytest.mark.parametrize("phrases", [COMMANDS, CONDITIONS])
def test_every_name_in_the_lists_is_clear(phrases):
    names = [menu_text(p) for p in phrases if p.offered]
    assert len(names) == len(set(names))
    assert all(len(re.findall(r"[a-z]{2,}", name)) >= 1 for name in names)
    assert all("… …" not in name and not name.startswith("…") for name in names)

def test_titles_of_the_two_comparisons():
    titles = {p.name: menu_text(p) for p in CONDITIONS if p.offered and not p.fixed}
    assert titles["variable"] == "Comparer une variable retenue"
    assert titles["component_value"] == "Comparer une valeur interne du moteur"
```

- [ ] Les voir echouer, puis mettre les 16 titres et les 3 phrases changees du tableau « Les noms des blocs » de la
  conception, mot pour mot. Corriger l'attendu de `test_most_precise_phrase` (`ma variable {name} {operator} {value}`).
- [ ] `pytest tests/test_ai_vocabulary.py tests/test_editor_sentences.py tests/test_editor_block_panels.py tests/test_editor_block_settings.py` passe.
- [ ] Commit « Editeur : chaque bloc a un nom clair dans les listes ».

### Tache 2 : afficher un texte au-dessus d'une entite

**Fichiers :** creer `rendering/label_view.py`, `tests/test_labels.py` ; modifier `engine.py`, `runtime.py`,
`vocabulary.py`, `level_renderer.py`, `net/state.py`, `net/protocol.py`

**Produit :**
- `Engine.labels: dict[int, str]`, vide par `reset()`.
- commande `show_text(text)` : retire les blancs, 60 caracteres au plus, retours a la ligne remplaces par une espace ;
  texte vide : enleve. Phrase « Afficher {text} au-dessus de moi », titre « Afficher un texte au-dessus de moi »,
  parametre de sorte `words`, categorie « Lecture ».
- `draw_labels(gfx: Gfx, level: Level, alpha: float) -> None`, appelee dans `gfx.world()` apres `scenery` : la lumiere ne
  l'assombrit pas. Police « Pixel Game.otf », taille 24, blanc sur fond noir a moitie transparent, bas du cadre a 72 px
  au-dessus de l'entite. Rien pour une entite de `engine.absent`.
- `state._entity` ajoute un huitieme element, `extra: list` = `[texte]` ; `[]` s'il n'y a rien. La lecture refuse
  (`ProtocolError`) ce qui n'est pas un texte de 60 caracteres au plus. `VERSION = 7`.

- [ ] Ecrire les tests, avec `open_prison` et `capture` / `apply` :

```python
def test_a_text_is_shown_and_taken_away():      # labels[eid] == "Limites", puis eid not in labels
def test_a_long_text_is_cut_on_one_line():      # "a\nb" -> "a b" ; len(labels[eid]) == 60 pour 200 lettres
def test_sora_sees_the_text():                  # apply(mirror, capture(session)) : mirror.engine.labels identique
def test_a_text_from_the_network_is_checked():  # 61 lettres, ou un nombre : ProtocolError
def test_starting_again_forgets_the_text():     # session._again() : labels == {} avant le premier pas
```

- [ ] Les voir echouer, ecrire le code, les voir passer avec `test_net_play.py`, `test_net_protocol.py`, `test_level_render.py`.
- [ ] Commit « Une entite peut afficher un texte au-dessus d'elle ».

### Tache 3 : le niveau « Essais »

**Fichiers :** creer `assets/ai_scripts/templates/levier_niveau.ai`, `assets/blueprints/Levier_niveau.json`,
`assets/levels/Essais.json`, `assets/Tilemaps/Essais.json`, `tests/test_trials_level.py` ; modifier les niveaux `Limites`,
`Mecaniques`, `Lumiere`, `config.py:29`, `Duo.bat` (niveau par defaut)

Le modele :

```
# Levier qui mene a un niveau

args:
    niveau: level  # Niveau
    nom: words  # Nom affiche

page:
    condition: action_pressed(72)
    commands:
        if True:
            play_sound Lever_Pull
            teleport player $niveau start

page:
    condition: True
    commands:
        show_text $nom
```

- Le type « Levier vers un niveau » : comme `Levier.json`, avec ce script.
- La carte : 1920 x 1080 px au plus (40 x 22 cases de 48), jeu de tuiles « Prison », sol plat, torches comme « Limites ».
  Kael a gauche ; leviers « Introduction », « Limites », « Mecaniques », « Lumiere » tous les 6 cases, une place vide pour
  « Entites », la sortie a droite. Pas d'affiche ni de numero.
- Dans `Limites`, `Mecaniques` et `Lumiere` : un levier vers « Essais », nom « Retour aux essais », a 3 cases au plus du
  depart, hors du chemin de Kael ; un panneau `Numero` « retour » n'est pas necessaire, le texte suffit.
- `Exit.level` de `Limites` : « Essais ». `LEVEL_TEST_NAME = "Essais"`.

- [ ] Ecrire les tests :

```python
@pytest.mark.parametrize("name", ["Introduction", "Limites", "Mecaniques", "Lumiere"])
def test_its_lever_leads_to_the_level(hands, name):     # Kael mis devant, Action : session.level.name == name
@pytest.mark.parametrize("name", ["Limites", "Mecaniques", "Lumiere"])
def test_the_way_back(hands, name):                     # levier « retour » : session.level.name == "Essais"
def test_names_do_not_overlap():                        # cadres de draw_labels des leviers disjoints, dans l'image
def test_the_sign_of_action_leaves_the_name_readable(): # le signe est sous le bas du cadre du texte
def test_failing_in_a_trial_starts_that_trial_again():  # chute dans « Limites » : on reste dans « Limites »
def test_every_level_is_there():                        # chaque niveau de assets/levels, sauf Essais, a son levier
```

- [ ] Les voir echouer, construire le niveau, les voir passer avec `test_limits_level.py`, `test_pulse.py`, `test_perils.py`,
  `test_introduction.py`, `test_scenery.py`.
- [ ] Regarder une image du niveau, puis lancer la suite entiere.
- [ ] Commit « Niveau « Essais » : un levier par niveau, son nom ecrit au-dessus ».

---

## Etape 2 : images, etats, signaux

### Tache 4 : image et invisible

**Fichiers :** `engine.py`, `level/entity.py`, `assets_registry.py`, `runtime.py`, `vocabulary.py`, `entity_renderer.py`,
`scenery.py`, `net/state.py` ; test `tests/test_entity_image.py`

**Produit :**
- `EntityData.first_sprite: SpriteSheet | None`, mis par `new_entity`. `Engine.hidden: set[int]`.
- commandes `show_image(image)`, `clear_image()`, `reset_image()` : les trois oublient `engine.looks[eid]` ;
  `set_hidden(value)`, phrases « Devenir invisible » et « Redevenir visible » (`fixed` `True` / `False`).
- condition `is_hidden()`, « je suis invisible ». Nouvelle sorte de parametre et de reglage : `image`.
- `scenery.lights(level, eid) -> bool` : ni absente ni invisible ; sert aux lumieres et aux ombres.
- `extra` (reseau) devient `[texte, invisible]`.
- `AssetsRegistry.prepare(level)` : charge les images nommees par les scripts ; appelee par `load_level`, sur les deux PC.

- [ ] Ecrire les tests :

```python
def test_an_entity_takes_another_image_and_its_first_one_again():
def test_the_look_is_forgotten_with_the_image():        # looks == {} apres show_image
def test_without_image_nothing_is_drawn():              # memes pixels qu'un niveau sans l'entite
def test_a_puddle_without_image_is_still_drawn():
def test_hidden_neither_drawn_nor_lit_nor_shading_but_solid():  # Kael est toujours arrete ; bodies() et shining() vides
def test_hidden_still_shows_the_sign_of_action():       # action.near == eid
def test_sora_sees_the_image_and_the_hiding():
def test_starting_again_shows_the_first_image():        # et hidden == set()
def test_a_scene_wins_while_it_lasts():                 # piste « sprite », puis l'image du script a la fin
```

- [ ] Les voir echouer, ecrire le code (dans `Stage`, retenir l'image demandee par le script pendant la scene), les voir
  passer avec `test_cinematic_stage.py`, `test_scenery.py`, `test_level_render.py`.
- [ ] Commit « Un script change l'image de son entite, ou la rend invisible ».

### Tache 5 : proprietes et etats

**Fichiers :** `runtime.py`, `vocabulary.py`, `pushes.py`, `perils.py`, `pulse.py`, `scenery.py`, `editor/entity_rules.py`,
`editor/entity_settings.py`, `editor/validation.py`, `editor/scripts.py` ; tests `tests/test_entity_properties.py`,
`test_editor_entity_rules.py`, `test_editor_validation.py`

**Produit :**
- `set_property(property, value)` et condition `has_property(property)`, `property` valant `PHASABLE` ou `FLOATING`.
  Phrases a `fixed` : « Se laisser traverser : {value} », « Flotter : {value} », « on peut me traverser », « je flotte ».
- `pushes.occupied(level: Level, eid: int) -> bool` : Kael, Sora ou un bloc chevauche le corps de l'entite.
  `set_property PHASABLE False` rend 0 tant que c'est vrai.
- `perils.shut`, `pulse._clear` et `scenery.bodies` ignorent une porte ou un objet fissure qu'on peut traverser.
- Etats : retirer `SLOWED`, `SHIELDED`, `HURTED`, `INVISIBLE` des choix ; `EntityState` garde ses valeurs.
- Editeur : deux cases, « Se laisse traverser » et « Flotte », pour une entite et pour un type (`Properties.flags`).
- Avertissements : « L'etat « {etat} » n'a aucun effet. » ; « {entite} n'a pas d'etats : « {phrase} » n'y fait rien. »

- [ ] Ecrire les tests :

```python
def test_kael_goes_through_then_not():
def test_solid_again_only_once_kael_is_out():   # Kael dedans : PHASABLE reste ; sorti : retire au pas suivant
def test_solid_again_waits_for_sora_and_for_a_block():
def test_a_door_to_go_through_lets_sora_and_the_impulse_pass():
def test_floating_neither_falls_nor_slows_down():
def test_an_old_script_with_hurted_still_runs():        # et l'editeur l'ouvre, avec un avertissement
def test_boxes_change_the_flags():                      # 0 -> 1 -> 3 -> 2, annulable
def test_a_state_asked_of_a_lever_is_told():
```

- [ ] Les voir echouer, ecrire le code, les voir passer avec `test_pulse.py`, `test_perils.py`, `test_devices.py`.
- [ ] Commit « Un script change les proprietes de son entite ; l'editeur signale les etats sans effet ».

### Tache 6 : signaux

**Fichiers :** creer `game_libs/signals.py`, `tests/test_signals.py` ; modifier `level/level.py`, `systems.py` (`ai_system`),
`ai/components.py`, `runtime.py`, `vocabulary.py`

**Produit :**

```python
@dataclass
class Signals:                              # Level.signals
    sent: list[tuple[str, int]]             # nom, qui l'envoie ; entendus au pas suivant
    heard: dict[int, set[str]]              # par entite, jusqu'a ce que son script tourne
    answering: dict[int, set[str]]          # ceux dont la situation est en cours
    muted: bool = False                     # dans un « Si »

    def deliver(self, listeners: Iterable[int]) -> None     # debut de ai_system, entites tenues comprises
    def hears(self, eid: int, name: str) -> bool
```

- commande `send_signal(name)`, « Envoyer le signal {name} » ; condition `signal(name)`, « je recois le signal {name} »,
  categorie « Signaux ». Nouvelle sorte de parametre et de reglage : `signal`.
- `AIPageLogic.listens: list[bool]`, comme `calls`. Une situation choisie grace a un signal retient ses noms dans
  `answering` jusqu'a la fin de ses actions. `heard[eid]` est vide apres chaque passage de son script.
- `ai_if` met `muted` a vrai pendant qu'il evalue sa condition, comme il cache deja `action.asked`.

- [ ] Ecrire les tests :

```python
def test_everybody_hears_at_the_same_tick():            # emetteur avant et apres dans la liste : meme pas
def test_the_sender_does_not_hear_itself():
def test_the_situation_goes_on_to_its_end():            # wait 1.0 puis set_active : actif apres une seconde
def test_the_same_signal_does_not_start_it_again():
def test_a_situation_above_loses_the_signal():
def test_two_signals_at_once_the_highest_wins():        # l'autre n'est pas joue ensuite
def test_held_by_a_scene_it_hears_afterwards():
def test_never_true_in_an_if():
def test_the_name_may_be_a_setting():                   # deux leviers du meme modele, deux signaux
def test_starting_again_forgets_the_signals():
```

- [ ] Les voir echouer, ecrire le code, les voir passer avec `test_ai.py` et `test_action_key.py`.
- [ ] Commit « Des signaux entre les entites ».

### Tache 7 : disparaitre et reapparaitre

**Fichiers :** `engine.py`, `systems.py`, `ai/components.py`, `runtime.py`, `vocabulary.py` ; test `tests/test_reappear.py`

**Produit :**
- `Engine.vanished: dict[int, bool]` : disparues par leur script ; vrai tant que la situation en cours n'est pas finie.
  `vanish` y ajoute l'entite en plus de `absent`. Le reste de `absent` (impulsion, cinematique) n'y est pas.
- `ai_system` fait aussi tourner les scripts de `vanished`. Dans ce cas, `AIPageLogic` ne regarde que les situations de
  `listens` dont le signal est entendu ; sinon, il continue la situation en cours jusqu'au bout, puis s'arrete.
- commande `reappear()`, « Reapparaitre » : rend 0 tant que l'entite est solide et `pushes.occupied`.
- `move_to`, `move_to_player`, `move_left`, `move_right`, `jump`, `initiate_jump` et `slide` rendent 1 aussitot pour une
  entite de `vanished`.
- Une entite montree par une cinematique (`absent` retire) sort de `vanished`.

- [ ] Ecrire les tests :

```python
def test_vanish_wait_and_reappear_in_one_situation():   # condition touches_player : revient apres 3 s
def test_a_signal_brings_it_back():
def test_a_signal_interrupts_what_it_was_finishing():
def test_nothing_else_wakes_it():                       # situation « toujours » : jamais jouee
def test_it_waits_for_a_free_place():
def test_walking_while_gone_does_not_block():
def test_what_the_impulse_broke_hears_nothing():
def test_a_key_is_still_picked_up_once():               # ancien modele cle.ai, inchange
def test_starting_again_brings_it_back():
```

- [ ] Les voir echouer, ecrire le code, les voir passer avec `test_devices.py`, `test_reading.py`, `test_cinematic_stage.py`.
- [ ] Commit « Une entite disparue ecoute les signaux et peut reapparaitre ».

### Tache 8 : petits plus

**Fichiers :** `engine.py`, `runtime.py`, `vocabulary.py`, `assets_registry.py` (`_build_nav`) ; test `tests/test_script_extras.py`

**Produit :**
- `face_player()` ; `set_pace(percent)`, de 10 a 300, par rapport a la vitesse du depart gardee dans
  `Engine.paces: dict[int, tuple[float, ...]]` (`Walk.walk_speed`, `Walk.run_speed` ou `Fly.speed`).
- `set_random(name, lo, hi)` : entier, bouts compris, dans l'ordre meme si `lo > hi`.
- `share(name, value)`, `Engine.shared: dict[str, Any]`, condition `shared(name, operator, value)`, qui reprend la
  comparaison de `variable` par une fonction commune `_compare(left, operator, right) -> bool`.
- Phrases et titres : ceux du tableau « Petits plus » ; titres « Changer de vitesse », « Retenir un nombre au hasard »,
  « Partager une variable », « Comparer une variable partagee ».
- `_build_nav` prepare un graphe par vitesse ecrite dans le script de l'entite.

- [ ] Ecrire les tests :

```python
def test_it_turns_to_the_player():                  # XDirection -1 puis 1
def test_half_speed_then_full_speed_again():        # 50 puis 50 : toujours la moitie ; 100 : la vitesse du depart
def test_random_numbers_reach_both_ends():          # 200 tirages de 1 a 3 : {1, 2, 3}
def test_a_shared_variable_is_read_by_another():    # fausse avant, vraie apres ; oubliee en recommencant
def test_no_graph_is_built_while_playing():         # load_or_build jamais appele apres load_level
```

- [ ] Les voir echouer, ecrire le code, les voir passer avec `test_ai.py` et `test_navigation.py`.
- [ ] Commit « Scripts : se tourner, changer de vitesse, hasard et variables partagees ».

### Tache 9 : l'editeur

**Fichiers :** `editor/block_edits.py` (`TYPES`), `block_settings.py`, `entity_settings.py`, `scripts.py` (`Needs`),
`validation.py`, `viewport.py` ; tests `test_editor_block_settings.py`, `test_editor_entity_panels.py`, `test_editor_validation.py`

**Consomme :** les sortes `image` et `signal`. **Produit :** `Needs.images`, `Needs.sends`, `Needs.waits`
(`frozenset[str]`), calcules avec les reglages de chaque entite.

- [ ] Ecrire les tests :

```python
def test_an_image_is_chosen_in_the_list():              # bloc et reglage
def test_known_signals_are_offered_and_a_new_one_typed():
def test_a_signal_with_a_space_is_refused():
def test_an_entity_without_image_keeps_a_frame():       # visible et cliquable dans l'editeur
def test_warnings():                                    # une par message ci-dessous, et aucune sur Limites et Mecaniques
```

- [ ] Messages : « Personne n'attend le signal « {nom} ». » ; « Personne n'envoie le signal « {nom} ». » ; « Une situation
  « toujours » empeche {entite} de recevoir le signal « {nom} » : placez-la plus bas. » ; « L'image « {nom} » est
  introuvable. » ; « {entite} ne peut pas se tourner. » ; « {entite} ne marche ni ne vole : sa vitesse ne change pas. » ;
  « je recois le signal » dans un « Si » : « Un signal ne se recoit que dans une situation. »
- [ ] Une apparence est cherchee dans l'image de l'entite et dans celles que son script peut prendre.
- [ ] Commit « Editeur : images et signaux, avec leurs verifications ».

### Tache 10 : le niveau « Entites »

**Fichiers :** creer `assets/levels/Entites.json`, `assets/Tilemaps/Entites.json`, `tests/test_entities_level.py` ; modifier
`Essais.json`

Salles en ligne, un texte `show_text` au-dessus de chacune : « Image », « Passage secret » (levier, signal, mur invisible
qu'on traverse), « Disparait et revient », « Un signal, trois reactions », « Hasard et vitesse ». Un levier « Retour aux
essais » au depart ; la sortie mene a « Essais ». Le levier « Entites » est ajoute a « Essais ».

- [ ] Un test par salle joue ce que son texte annonce, puis `test_no_warning_in_the_editor()` : aucun avertissement.
- [ ] Un essai a deux dans `test_net_play.py` : les deux ecrans ont la meme image, invisibilite et place dans chaque salle.
- [ ] Suite entiere, puis commit « Niveau « Entites » : une salle par nouveaute ».

---

## Etape 3 : dangers et creations

### Tache 11 : dangers, creer, lancer

**Fichiers :** creer `game_libs/spawning.py`, `tests/test_spawning.py`, `tests/test_scripted_danger.py` ; modifier
`perils.py`, `level_session.py`, `level/level.py`, `level/entity.py`, `engine.py`, `devices.py`, `runtime.py`,
`vocabulary.py`, `assets_registry.py`, `net/state.py`, `net/protocol.py`

**Produit :**
- `set_danger(value)`, « Devenir dangereux » / « Devenir inoffensif » : ajoute ou retire `Danger`, avec les marges de
  l'entite ou de son type s'il en donne. `perils.in_danger` : un danger solide compte a 1 px de distance.
- `LevelSession._fail` : une entite invisible qui blesse Kael quitte `hidden` pendant l'arret sur image.
- `spawning.MOST = 32`. Commandes `create(kind, x, y)`, `create_here(kind)`,
  `launch(kind, direction, speed)` ; `direction` : `left right up down ahead player`. Nouvelle sorte : `type`.
- `Level.births: list[Birth]` recoit les demandes ; `spawning.tick(level: Level) -> None`, apres `engine.update`, cree,
  puis supprime. `EntityData.made: int` : numero d'une entite creee, 0 pour les autres.
- `Engine.forget(eid)` : `remove_entity`, et l'oublier dans `held`, `absent`, `switched`, `timers`, `looks`, `labels`,
  `hidden`, `vanished`, `paces`. `spawning` l'oublie aussi dans `Level.launched`, `ai_errors`, `signals` et l'affichage.
- `create` prend la place libre la plus proche (`stage.free_place`) ; `launch` part du bord et ne cree rien dans un mur.
- Condition `blocked()`, « quelque chose m'arrete » : gauche, droite, haut, et bas si l'entite flotte ; carte ou entite.
- `devices.weighed` ignore ce qui flotte.
- `capture` envoie `"made": [[numero, type], ...]`. `apply` retire celles qui n'y sont plus et ajoute les nouvelles ; il
  refuse plus de 33 entites, un type absent du projet, « player », un numero en double. `VERSION = 8`.
- `prepare` charge aussi les images et les graphes des types que les scripts peuvent creer, sans boucler.

- [ ] Ecrire les tests :

```python
def test_dangerous_then_harmless():                     # Kael dedans : echoue ; inoffensive : non
def test_a_solid_danger_hurts_from_above():
def test_a_hidden_danger_is_seen_when_it_hurts():
def test_sora_is_stunned_by_it():
def test_made_at_a_place_and_near_it_when_taken():
def test_launched_each_way():                           # vitesse exacte apres 0.5 s, sans frein quand elle flotte
def test_against_a_wall_nothing_is_made():
def test_no_more_than_32():
def test_gone_once_vanished_or_out_of_the_map():        # len(level.entities) revient a level.loaded
def test_making_one_does_not_disturb_the_others():      # tous les scripts tournent au pas de la creation
def test_a_projectile_does_not_weigh_on_a_plate():
def test_starting_again_forgets_them():
def test_sora_joins_after_births_and_deaths():          # memes entites, memes places
def test_what_the_network_says_is_checked():            # 34 entites, « player », type inconnu, doublon : ProtocolError
```

- [ ] Les voir echouer, ecrire le code, les voir passer avec `test_perils.py`, `test_devices.py`, `test_partner.py`,
  `test_net_play.py`, `test_net_together.py`.
- [ ] Commit « Scripts : devenir dangereux, creer et lancer des entites ».

### Tache 12 : projectile, lanceur, editeur et salles

**Fichiers :** creer `assets/blueprints/Projectile.json`, `assets/blueprints/Lanceur.json`,
`assets/ai_scripts/templates/projectile.ai`, `assets/ai_scripts/templates/lanceur.ai`, `assets/sprites/projectile.json`,
`assets/sprites/lanceur.json`, `scripts/generate_projectile_sprites.py` ; modifier l'editeur comme a la tache 9,
`Entites.json` et `tests/test_entities_level.py`

- Projectile : 24 x 24, solide, `FLOATING`, `Danger`, sans `Walk` ni `Pulsed` ; son script disparait quand `blocked()`.
- Lanceur : reglages `type: type = Projectile`, `direction`, `vitesse: int = 300`, `pause: float = 2.0`.
- `Needs.kinds` ; messages « Le type « {nom} » est introuvable. », « {type} vole : il ne peut pas etre lance. »,
  « {type} n'a pas de vitesse : il ne peut pas etre lance. » La liste des types n'offre ni Kael ni Sora.
- Salles ajoutees a « Entites » : « Pics qui rentrent », « Lanceur » (mur, porte et bloc devant), « Pluie de blocs ».

- [ ] Ecrire les tests : un par salle, un par message, et :

```python
def test_ten_minutes_of_shooting():     # 36000 pas de spawning et du moteur, sans dessin : au plus 32 entites creees,
                                        # aucune trace d'eid oublies dans Engine et Level
```

- [ ] Commit « Projectile et lanceur, prets a poser ».

### Tache 13 : tout verifier

- [ ] Relire chaque ligne de « C'est reussi quand » de la conception et noter le test ou l'essai qui la prouve.
- [ ] Suite entiere ; jouer « Essais » et « Entites » seul, puis a deux avec `Duo.bat Essais` ; regarder les images.
- [ ] Ouvrir l'editeur sur « Entites » : listes, cases, avertissements.
- [ ] Mettre a jour le README s'il decrit les scripts ou `Duo.bat` ; cocher ce plan ; commit.
- [ ] Donner a Franck la branche `entites` et la liste de ce qui n'a pas ete essaye.
