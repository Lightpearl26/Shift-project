# Éditeur de niveaux et d'entités

Statut : validé par Franck le 2026-12-21. Les décisions marquées **[Franck]** ont été prises par Franck ; celles marquées
**[choix]** sont des choix de conception, validés avec le document.

## Intention

Permettre à quelqu'un qui ne connaît ni la programmation ni le moteur de construire un niveau
complet (décor, entités, comportements, dialogues) et de le tester aussitôt. **[Franck]** :

- l'éditeur tourne sur le moteur du jeu, pour le rendu le plus fidèle possible ;
- il dépend le moins possible de compétences en programmation, notamment pour les scripts IA ;
- le but est de travailler le level design sans devoir comprendre le moteur.

## Objectifs

1. Une personne sans connaissance du code crée un niveau jouable depuis zéro, avec une entité qui
   patrouille et un dialogue, sans ouvrir un fichier ni un terminal.
2. Ce qu'on voit dans l'éditeur est dessiné par `TilemapRenderer` et `EntityRenderer`, pas par une copie.
3. « Jouer » exécute la même simulation que le jeu, sur l'état en cours, même non enregistré.
4. Les niveaux, cartes, blueprints, scripts et dialogues existants s'ouvrent et se réenregistrent
   sans perte de sens.
5. Aucune donnée perdue : annulation, sauvegarde automatique, écriture sûre.

## Non-objectifs

- Choix ou enchaînement des niveaux dans le jeu (menu, sortie de niveau) : autre chantier. Le jeu
  continue de lancer « Tests ».
- Création de tilesets, dessin de sprites, réglage des collisions de tuiles.
- Nouvelles commandes IA, refonte de l'ECS, de la physique ou de la navigation.
- Édition à plusieurs en même temps ; exécutable autonome (PyInstaller).
- Édition des réglages globaux (gravité, touches).

## Chantier suivant : cinématiques et choix

**[Franck]** Les dialogues à choix doivent devenir jouables, et n'existeront que pendant une
« cinématique » : il faut donc un mode cinématique. C'est un système du jeu à part entière, avec
sa propre conception, à faire juste après la validation de ce document. **[choix]** Sa réalisation vient
après l'étape 3 (étape 4 ci-dessous). Ce chantier-ci n'invente rien à son sujet ; il laisse seulement la
place d'ajouter un onglet, un type de document et des blocs sans refonte.

À décider alors : ce qu'une cinématique contrôle, ce qui la déclenche, si on peut la passer, les
touches de choix, et ce qu'une réponse peut changer. Constat utile : `DialogRuntime` arrête le dialogue
quand il rencontre un choix, et un dialogue qui commence par un choix bloquerait les suivants, car
`DialogManager.mark_done` n'est alors jamais appelé.

## Anti-objectifs (échec même si « ça marche »)

- Des noms internes visibles (`Hitbox`, `AIPageLogic`, `wait_timer`) dans le parcours normal.
- Une deuxième version du rendu ou de la simulation, qui divergerait du jeu.
- Un script existant abîmé en silence parce que l'éditeur ne le comprend pas.
- Une erreur de saisie qui ferme l'éditeur.

## Approches

| Approche | Avantages | Coûts |
|---|---|---|
| **1. Tout dans le moteur** (retenue, **[Franck]**) | une fenêtre, glisser-déposer et pointage directs sur la carte, aspect des blocs maîtrisé, aucune dépendance, éléments réutilisables par le jeu | écrire champs, listes et défilement |
| 2. Panneaux Qt à côté de la carte | champs et listes prêts | deux fenêtres, glisser-déposer délicat, grosse dépendance |
| 3. Dear ImGui sur PyVkGame | beaucoup d'éléments prêts | raccord à écrire et maintenir, aspect « outil de programmeur » |

Pour l'IA, **[Franck]** a choisi **blocs + modèles** plutôt que des modèles seulement réglables.

## Ce que voit l'utilisateur

```
┌ Niveau: Tuto-1 * ─ Ouvrir ─ Enregistrer ─ ↶ ↷ ───── ▶ Jouer ┐
│ Décor Entités    │                         │ Garde           │
│ Fonds Dialogues  │     le niveau, avec     │ Vitesse    120  │
│ ─────────────    │     le rendu du jeu     │ Comportement :  │
│ palette ou liste │        A ●─────● B      │ Patrouille      │
│                  │                         │ [Modifier]      │
├──────────────────┴─────────────────────────┴─────────────────┤
│ ⚠ 1 problème : « Garde 2 » n'a pas de destination            │
└──────────────────────────────────────────────────────────────┘
```

Interface en français. Molette : zoom sous le curseur. Bouton du milieu ou Espace + glisser :
déplacement. Un cadre facultatif montre ce que la caméra du jeu verra (1920x1080 pixels du monde).
Raccourcis usuels : Ctrl+S, Ctrl+Z, Ctrl+Y, Ctrl+C/V, Suppr, F5 pour jouer. Ils sont lus d'après
le caractère du clavier de l'utilisateur, car les codes de `pyvkgame` sont des positions US
(sinon Ctrl+Z tomberait sur W en AZERTY). Chaque bouton a une infobulle.

### Niveau

- **Nouveau :** nom, taille en tuiles, tileset. Le nom suit les règles de fichier Windows et refuse
  un nom déjà pris, sans tenir compte de la casse. Crée un niveau et sa propre carte du même nom,
  avec `systems = config.SYSTEM_PRIORITY`.
- **Ouvrir, enregistrer, enregistrer sous, dupliquer.** « Enregistrer sous » et « Dupliquer »
  copient aussi la carte ; les scripts, dialogues et types d'entités restent partagés.
- **Carte partagée :** plusieurs niveaux peuvent utiliser la même carte (`Caves` et `temp`
  utilisent tous deux `temp`). À l'ouverture, l'éditeur le signale et propose « en faire une
  copie pour ce niveau ».
- **Réglages :** taille avec choix du côté où l'on ajoute ou retire des tuiles, tileset, musique,
  ambiance sonore (voir « Sons »), cadrage de départ. Ajouter à gauche ou en haut décale du même nombre de pixels
  le joueur, les entités, la caméra et les réglages de type position des entités. Les coordonnées
  écrites en dur dans un script partagé ne sont pas modifiées ; l'éditeur les signale.
- Changer de tileset quand la carte contient des tuiles absentes du nouveau : l'éditeur dit
  combien, et demande de confirmer leur effacement.

### Décor

Pinceau, rectangle, remplissage, gomme, pipette, sélection rectangulaire (déplacer, copier, coller).
La palette montre chaque tuile et marque celles qui sont solides. Les raccords sont ceux du
moteur. Un trait de pinceau compte pour une seule annulation. Option d'affichage des collisions.

### Fonds

Liste ordonnée d'arrière-plans : une image ou une autre carte. Ajouter, retirer, réordonner.
L'image est choisie sur le disque puis copiée dans `assets/parallax/` ; le chemin enregistré est
relatif au projet. Une carte de fond s'ouvre et s'édite comme un décor, sans entités.
Le premier de la liste est le plus proche, comme dans `TilemapRenderer`.

La position d'un fond dépend de la taille de la vue. Au zoom 100 %, l'éditeur calcule les fonds
pour une vue de jeu (1920x1080) centrée sur la vue courante. Aux autres zooms c'est une
approximation, et « Jouer » fait foi.

### Sons

Musiques, ambiances et effets sont choisis dans une liste, avec un bouton d'écoute. « Importer »
copie un fichier audio du disque dans `assets/audio/<bgm|bgs|se>/` et le rend disponible aussitôt.
Aujourd'hui seul `JUMP` existe : sans import, ces listes seraient vides. **[choix]**

### Entités

- La liste montre l'image et le nom de chaque type. On glisse un type sur la carte. Alignement sur
  la grille par défaut, désactivable avec Alt. Sélection, sélection multiple, déplacement,
  duplication, suppression.
- Le joueur est toujours présent, déplaçable, ni duplicable ni supprimable.
- Le panneau de droite montre des réglages en langage clair, avec unité, bornes et retour à la
  valeur du type. Une entité ne stocke que ce qui diffère de son type. Exception : la fusion des
  réglages ne descend que d'un niveau dans le moteur, donc dès qu'un réglage de comportement
  diffère, l'entité stocke tous les `args`.
- **Vitesse :** un seul champ, en pixels par seconde réels au sol. `walk_speed` n'a aucun effet
  aujourd'hui (rien n'active l'état `WALKING`) et n'est pas montré. `run_speed` est une accélération :
  la vitesse au sol vaut `run_speed / (10 * DRAG_BASE * masse)`, soit 80 px/s pour 240 et une masse
  de 60. L'éditeur convertit dans les deux sens, en tenant compte de la borne du frottement pour les
  très grandes masses. Changer le poids garde la vitesse affichée et recalcule `run_speed`. **[choix]**
- **Image :** choisie parmi les images existantes, ou importée depuis le disque et copiée dans
  `assets/sprites/`. L'import demande si c'est une image fixe ou une planche (taille d'une case, nombre
  d'images, durée), puis crée la fiche JSON. L'image est dessinée à sa taille réelle depuis le coin haut
  gauche : l'éditeur propose d'aligner la taille de l'entité dessus. **[choix]**
- **Nouveau type :** dupliquer un type existant, puis changer nom, image, taille, poids, vitesses et
  capacités. Modifier un type prévient du nombre d'entités touchées, tous niveaux confondus. Un
  type utilisé ne peut pas être supprimé.
- **Capacités** proposées, chacune ajoutant ou retirant les composants nécessaires :

| Capacité | Composants |
|---|---|
| (toujours présents) | Hitbox, Velocity, NextPosition, State, Properties, XDirection, Mass, MapCollision, EntityCollision |
| Peut marcher | Walk |
| Peut sauter | Jump |
| S'accroche aux murs | WallSticking |
| A un comportement | AI |
| Peut être poussé | EntityAction `push_block` |

  Retirer une capacité utilisée par le comportement affiche un problème. `player` garde en plus ses
  composants propres, non modifiables. Les composants ou valeurs inconnus de l'éditeur sont conservés
  et listés dans une section « Avancé », repliée, en lecture seule.
- **Comportement d'une entité dont le type n'en a pas** (un bloc, par exemple) : le panneau propose
  « créer un nouveau type avec un comportement », car le moteur ignore les composants absents du
  type. Le type d'origine n'est pas modifié. **[choix]**
- Un type sans image s'affiche avec le rectangle du moteur.

### Comportements

On choisit un **modèle**, puis on règle ses valeurs. « Modifier » ouvre l'éditeur de blocs.

Modèles livrés **[choix]** : Immobile, Patrouille entre deux points, Poursuit le joueur, Garde
(patrouille, poursuit si le joueur approche), Parle quand le joueur approche, Saute sur place.

```
┌ Garde ───────────────────────────────────────────┐
│ Quand  [le joueur est à moins de] [200] px        │
│   1. Aller vers  [le joueur]                      │
│ Sinon, toujours                                   │
│   1. Aller vers  [Point A ⌖]                      │
│   2. Attendre    [1,0] s                          │
│   3. Si [je vois le joueur]                       │
│        Jouer le son [JUMP]                        │
│      Sinon                                        │
│        Ne rien faire                              │
│   + Ajouter une action                            │
└───────────────────────────────────────────────────┘
```

- Une **page** du langage devient une « situation ». La première dont la condition est vraie
  s'applique : l'ordre est visible et modifiable. Arrivées au bout, ses actions recommencent.
- Les blocs se glissent, se réordonnent, s'imbriquent dans « Si / Sinon », se dupliquent.
- Chaque valeur a un champ adapté : nombre avec unité, liste de sons, de dialogues, position à
  pointer sur la carte (⌖), choix d'une variable existante.
- Une valeur peut devenir un **réglage** (`args`), avec nom, description et valeur par défaut. Elle
  apparaît alors dans le panneau de chaque entité.
- Un point est affiché et déplaçable sur la carte quand l'entité est sélectionnée.
- **Script partagé :** « Modifier » demande « pour toutes les entités qui l'utilisent (N) » ou « pour
  celle-ci seulement », ce qui crée une copie. Un modèle livré n'est jamais modifié : il est
  toujours copié.

**Vocabulaire.** Une table relie chaque commande et condition des registres IA à une phrase
française, à une catégorie et au type de chaque paramètre. Elle est rangée à côté des registres
**[choix]**, afin qu'ajouter une commande et son texte se fasse au même endroit. Une commande sans
entrée reste utilisable sous un bloc générique (nom brut, champs libres) ; un test échoue tant
qu'une commande enregistrée n'a pas de texte. Les commandes avancées (`component_value`,
`has_component`, `change_state`, `has_flag`, `jump_to`) sont dans une catégorie « Avancé ».

**Aller-retour avec `.ai`.** Le fichier `.ai` reste la seule source ; les blocs en sont une vue.

- Relire un fichier écrit par l'éditeur donne exactement la même structure qu'avant écriture.
- Les commentaires en tête de fichier et ceux placés au-dessus d'une ligne sont conservés, attachés au
  bloc qui suit ; les commentaires de fin de ligne deviennent des commentaires au-dessus. Ceux des
  `args` restent leur description.
- `jump_to N` devient « Reprendre à l'action … » : la cible suit son bloc quand l'ordre change.
- Un fichier illisible, ou que l'éditeur ne peut pas réécrire à l'identique de sens, s'ouvre en texte,
  en lecture seule, avec la ligne et la raison. Il n'est jamais réécrit.
- L'éditeur refuse les valeurs que le langage ne sait pas écrire (espaces dans un nom, `#`…).

### Dialogues

Liste des dialogues, un fichier par dialogue créé dans l'éditeur. Un dialogue est une suite de
paragraphes, avec un renvoi facultatif vers un autre dialogue à la fin. Jusqu'à l'étape 4, un dialogue
contenant un choix s'affiche en entier mais en lecture seule, et n'est pas proposé dans les
comportements ; un script qui en lance un reçoit un avertissement. Aperçu dans la vraie
boîte de dialogue du jeu. Un texte qui déborde est signalé. Les fichiers contenant plusieurs dialogues
(`Main.dlg`) s'ouvrent et gardent leur organisation.

### Jouer

F5 ou le bouton lance la partie dans la même fenêtre ; Maj+F5 démarre à la position du curseur.
Échap revient à l'édition, vue et sélection intactes. La partie travaille sur une copie : rien de ce
qui s'y passe ne modifie le niveau. Elle utilise l'état en mémoire, scripts et dialogues compris.
Le graphe de navigation peut demander quelques secondes à la première partie après un changement de
décor (mesuré : 0,75 s pour 70x40, 3,1 s pour 280x80, par gabarit d'entité) : un message l'indique. Une exception pendant la partie ramène à l'édition avec un
message en français, le détail allant dans le journal.

### Problèmes

Vérification en continu, affichée en bas ; cliquer sur un problème y mène.

- **Bloquants pour Jouer :** carte vide de sens (taille nulle, tuile inexistante), type, script,
  dialogue ou image introuvable, script invalide, réglage sans valeur, comportement demandant une
  capacité absente (sauter sans « Peut sauter », se déplacer sans « Peut marcher »).
- **Avertissements :** joueur ou entité dans un mur ou hors carte, destination dans un mur,
  situation jamais atteinte (placée après
  « toujours »), son introuvable.

On peut toujours enregistrer, même avec des problèmes.

## Changements côté jeu

Limités à ce qui évite une copie du moteur dans l'éditeur.

1. **Charger depuis la mémoire.** `AssetsRegistry` sait construire un `Level`, un tilemap, un
   blueprint, un script et un dialogue à partir de données déjà lues ; les `load_*` lisent le fichier
   puis appellent ce chemin. La construction du graphe de navigation devient facultative (inutile
   en édition). On peut invalider un élément précis du cache, spritesheets comprises.
2. **Partager la partie.** La boucle à pas fixe, les dialogues et le rendu de `GameTestScene`
   passent dans une classe commune, utilisée par cette scène et par « Jouer ». Le comportement du
   jeu ne change pas.
3. **Musique.** Aucun code ne joue aujourd'hui `bgm` et `bgs` d'une carte. La classe commune les
   lance au début du niveau et les arrête à la fin. **[choix]** Sans effet sur les cartes actuelles,
   dont ces champs sont vides.
4. **Image par défaut d'un type.** Un blueprint accepte deux clés facultatives : `sprite` (utilisée
   quand l'entité n'en précise pas) et `label` (nom affiché). C'est le seul ajout aux formats ; les
   fichiers actuels restent valides tels quels. **[choix]**
5. **Peinture fluide.** `TileBatch` se reconstruit en entier : 28 ms pour 70x40, 616 ms pour 300x100
   (mesuré le 2026-12-21). Il doit pouvoir mettre à jour seulement les tuiles modifiées et
   leurs voisines.
6. **Rendu avec zoom** dans une zone de la fenêtre, sans changer l'image produite par le jeu.
7. **Fenêtre.** `DisplayManager.init` accepte déjà une fenêtre fournie ; il faut pouvoir garder le
   curseur visible. L'éditeur utilise une correction de couleur neutre, sans DLSS, et n'écrit pas les
   réglages du joueur.

8. **Erreurs d'IA isolées.** `ai_system` attrape l'erreur d'une entité, l'écrit une fois dans le
   journal et arrête le comportement de cette entité seule. Aujourd'hui, elle arrête aussi toutes les
   suivantes, ou ferme la partie. « Jouer » affiche ces erreurs dans la liste des problèmes. **[choix]**
9. **Images fixes.** Une planche qui n'a pas la ligne demandée par l'état de l'entité utilise la
   première ligne, au lieu de lire hors de l'image. **[choix]**

## Organisation

- `game_libs/ui/` : boîte à outils (bouton, texte, champ texte et nombre, liste, défilement, menu,
  fenêtre de dialogue, infobulle, glisser-déposer), sans rien connaître de l'éditeur. **[choix]**
- `editor/` : l'éditeur, en modules séparés : documents et annulation, lecture-écriture, validation,
  blocs IA, panneaux, partie de test. Documents, écriture, validation et blocs ne dépendent ni de la
  fenêtre ni du GPU, pour être testables seuls.
- `editor.py` : point d'entrée. `Editeur.bat` : lancement par double-clic avec le `.venv`. **[choix]**
- `assets/ai_scripts/templates/` : modèles livrés.

La fenêtre est redimensionnable, minimum 1280x720 ; les panneaux gardent leur taille et la carte
prend le reste. « Jouer » repasse au canvas 1920x1080 du jeu, ajusté à la fenêtre.

## Données et sécurité

- **Annulation** illimitée pendant la session, commune à tout ce qui est ouvert, enregistrement compris
  (annuler après avoir enregistré est possible). Un geste vaut une annulation.
- **Enregistrer** écrit tous les documents modifiés. Chaque fichier passe par un fichier temporaire puis
  un remplacement ; un échec d'écriture laisse l'original intact et le document marqué modifié.
- **Récupération :** toutes les 60 s, les documents modifiés sont copiés dans `cache/editor/`,
  jamais dans `assets/`. Après un arrêt brutal, l'éditeur propose de les reprendre.
- **Fichier changé ailleurs** (git, éditeur de texte) : détecté avant d'écrire, avec le choix
  recharger, écraser ou annuler.
- Les JSON gardent une ligne de tuiles par ligne de texte, pour des diffs git lisibles. Les clés
  inconnues sont conservées. Un document non modifié n'est pas réécrit.
- Fermer avec des changements non enregistrés demande confirmation.

## Étapes de livraison

Chaque étape est utilisable et a son propre plan.

1. **Décor + Jouer :** changements côté jeu 1 à 3 et 5 à 7, boîte à outils, documents et annulation,
   niveaux, décor, fonds, import de sons, déplacement du joueur, partie de test, enregistrement et récupération.
   Les entités existantes sont visibles et conservées, non modifiables.
2. **Entités :** changements 4, 8 et 9, placement, réglages, types et capacités, choix d'un script existant et de
   ses réglages, points sur la carte.
3. **Comportements et dialogues :** modèles, blocs, réglages de script, éditeur de dialogues sans choix.
4. **Cinématiques et choix :** hors de ce document, voir « Chantier suivant ».

La liste des problèmes grandit avec chaque étape.

## Critères de réussite

- Ouvrir puis enregistrer chaque fichier d'`assets/` après une modification annulée donne les mêmes
  données. Pour les `.ai` et `.dlg`, la structure relue est identique.
- Pour une même vue à 100 %, la zone carte de l'éditeur est identique, pixel pour pixel, au rendu du jeu
  (hors repères de l'éditeur).
- La même suite d'entrées donne la même trajectoire dans le jeu et dans « Jouer ».
- Peindre sur une carte 300x100 reste sous 16 ms par image.
- Le scénario de l'objectif 1 est réalisé sans aide par une personne qui n'a pas vu le code
  (à faire par vous, en fin d'étape 3).
- Toute la suite de tests actuelle passe.

## Contraintes

- Python 3.13, PyVkGame, PyAudioGame, sans nouvelle dépendance. Windows.
- `tests/test_no_pygame.py` : pas d'import de pygame, et `pyvkgame` reste hors de `scenes`,
  `transitions`, `dialog`, `ecs_core` et `level`.
- Un seul `Renderer` par processus : la partie de test partage celui de l'éditeur.
- `Hitbox.x/y` est le **centre** de l'entité, en pixels du monde.
- `Engine.update` attrape seulement `AttributeError`, `TypeError`, `ZeroDivisionError` et `ValueError` ;
  le reste ferme la partie. La validation doit donc précéder la partie, en plus du changement 8.
- Conventions du projet : docstrings et commentaires de code en anglais, code court.

## Laissé au constructeur

Aspect précis de la boîte à outils, couleurs, icônes (celles d'`assets/Editor/` sont disponibles),
disposition fine, structure interne des classes, police (elle doit couvrir les accents français),
technique de découpe des zones, ordre des tâches dans chaque étape.
