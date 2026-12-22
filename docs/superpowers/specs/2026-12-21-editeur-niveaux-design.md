# Editeur de niveaux et d'entites

Statut : valide par Franck le 2026-12-21. Les decisions marquees **[Franck]** ont ete prises par Franck ; celles marquees
**[choix]** sont des choix de conception, valides avec le document.

## Intention

Permettre a quelqu'un qui ne connait ni la programmation ni le moteur de construire un niveau
complet (decor, entites, comportements, dialogues) et de le tester aussitot. **[Franck]** :

- l'editeur tourne sur le moteur du jeu, pour le rendu le plus fidele possible ;
- il depend le moins possible de competences en programmation, notamment pour les scripts IA ;
- le but est de travailler le level design sans devoir comprendre le moteur.

## Objectifs

1. Une personne sans connaissance du code cree un niveau jouable depuis zero, avec une entite qui
   patrouille et un dialogue, sans ouvrir un fichier ni un terminal.
2. Ce qu'on voit dans l'editeur est dessine par `TilemapRenderer` et `EntityRenderer`, pas par une copie.
3. « Jouer » execute la meme simulation que le jeu, sur l'etat en cours, meme non enregistre.
4. Les niveaux, cartes, blueprints, scripts et dialogues existants s'ouvrent et se reenregistrent
   sans perte de sens.
5. Aucune donnee perdue : annulation, sauvegarde automatique, ecriture sure.

## Non-objectifs

- Choix ou enchainement des niveaux dans le jeu (menu, sortie de niveau) : autre chantier. Le jeu
  continue de lancer « Tests ».
- Creation de tilesets, dessin de sprites, reglage des collisions de tuiles.
- Nouvelles commandes IA, refonte de l'ECS, de la physique ou de la navigation.
- Edition a plusieurs en meme temps ; executable autonome (PyInstaller).
- Edition des reglages globaux (gravite, touches).

## Chantier suivant : cinematiques et choix

**[Franck]** Les dialogues a choix doivent devenir jouables, et n'existeront que pendant une
« cinematique » : il faut donc un mode cinematique. C'est un systeme du jeu a part entiere, avec
sa propre conception, a faire juste apres la validation de ce document. **[choix]** Sa realisation vient
apres l'etape 3 (etape 4 ci-dessous). Ce chantier-ci n'invente rien a son sujet ; il laisse seulement la
place d'ajouter un onglet, un type de document et des blocs sans refonte.

A decider alors : ce qu'une cinematique controle, ce qui la declenche, si on peut la passer, les
touches de choix, et ce qu'une reponse peut changer. Constat utile : `DialogRuntime` arrete le dialogue
quand il rencontre un choix, et un dialogue qui commence par un choix bloquerait les suivants, car
`DialogManager.mark_done` n'est alors jamais appele.

## Anti-objectifs (echec meme si « ca marche »)

- Des noms internes visibles (`Hitbox`, `AIPageLogic`, `wait_timer`) dans le parcours normal.
- Une deuxieme version du rendu ou de la simulation, qui divergerait du jeu.
- Un script existant abime en silence parce que l'editeur ne le comprend pas.
- Une erreur de saisie qui ferme l'editeur.

## Approches

| Approche | Avantages | Couts |
|---|---|---|
| **1. Tout dans le moteur** (retenue, **[Franck]**) | une fenetre, glisser-deposer et pointage directs sur la carte, aspect des blocs maitrise, aucune dependance, elements reutilisables par le jeu | ecrire champs, listes et defilement |
| 2. Panneaux Qt a cote de la carte | champs et listes prets | deux fenetres, glisser-deposer delicat, grosse dependance |
| 3. Dear ImGui sur PyVkGame | beaucoup d'elements prets | raccord a ecrire et maintenir, aspect « outil de programmeur » |

Pour l'IA, **[Franck]** a choisi **blocs + modeles** plutot que des modeles seulement reglables.

## Ce que voit l'utilisateur

```
┌ Niveau: Tuto-1 * ─ Ouvrir ─ Enregistrer ─ ↶ ↷ ───── ▶ Jouer ┐
│ Decor Entites    │                         │ Garde           │
│ Fonds Dialogues  │     le niveau, avec     │ Vitesse    120  │
│ ─────────────    │     le rendu du jeu     │ Comportement :  │
│ palette ou liste │        A ●─────● B      │ Patrouille      │
│                  │                         │ [Modifier]      │
├──────────────────┴─────────────────────────┴─────────────────┤
│ ⚠ 1 probleme : « Garde 2 » n'a pas de destination            │
└──────────────────────────────────────────────────────────────┘
```

Interface en francais. Molette : zoom sous le curseur. Bouton du milieu ou Espace + glisser :
deplacement. Un cadre facultatif montre ce que la camera du jeu verra (1920x1080 pixels du monde).
Raccourcis usuels : Ctrl+S, Ctrl+Z, Ctrl+Y, Ctrl+C/V, Suppr, F5 pour jouer. Ils sont lus d'apres
le caractere du clavier de l'utilisateur, car les codes de `pyvkgame` sont des positions US
(sinon Ctrl+Z tomberait sur W en AZERTY). Chaque bouton a une infobulle.

### Niveau

- **Nouveau :** nom, taille en tuiles, tileset. Le nom suit les regles de fichier Windows et refuse
  un nom deja pris, sans tenir compte de la casse. Cree un niveau et sa propre carte du meme nom,
  avec `systems = config.SYSTEM_PRIORITY`.
- **Ouvrir, enregistrer, enregistrer sous, dupliquer.** « Enregistrer sous » et « Dupliquer »
  copient aussi la carte ; les scripts, dialogues et types d'entites restent partages.
- **Carte partagee :** plusieurs niveaux peuvent utiliser la meme carte (`Caves` et `temp`
  utilisent tous deux `temp`). A l'ouverture, l'editeur le signale et propose « en faire une
  copie pour ce niveau ».
- **Reglages :** taille avec choix du cote ou l'on ajoute ou retire des tuiles, tileset, musique,
  ambiance sonore (voir « Sons »), cadrage de depart. Ajouter a gauche ou en haut decale du meme nombre de pixels
  le joueur, les entites, la camera et les reglages de type position des entites. Les coordonnees
  ecrites en dur dans un script partage ne sont pas modifiees ; l'editeur les signale.
- Changer de tileset quand la carte contient des tuiles absentes du nouveau : l'editeur dit
  combien, et demande de confirmer leur effacement.

### Decor

Pinceau, rectangle, remplissage, gomme, pipette, selection rectangulaire (deplacer, copier, coller).
La palette montre chaque tuile et marque celles qui sont solides. Les raccords sont ceux du
moteur. Un trait de pinceau compte pour une seule annulation. Option d'affichage des collisions.

### Fonds

Liste ordonnee d'arriere-plans : une image ou une autre carte. Ajouter, retirer, reordonner.
L'image est choisie sur le disque puis copiee dans `assets/parallax/` ; le chemin enregistre est
relatif au projet. Une carte de fond s'ouvre et s'edite comme un decor, sans entites.
Le premier de la liste est le plus proche, comme dans `TilemapRenderer`.

La position d'un fond depend de la taille de la vue. Au zoom 100 %, l'editeur calcule les fonds
pour une vue de jeu (1920x1080) centree sur la vue courante. Aux autres zooms c'est une
approximation, et « Jouer » fait foi.

### Sons

Musiques, ambiances et effets sont choisis dans une liste, avec un bouton d'ecoute. « Importer »
copie un fichier audio du disque dans `assets/audio/<bgm|bgs|se>/` et le rend disponible aussitot.
Aujourd'hui seul `JUMP` existe : sans import, ces listes seraient vides. **[choix]**

### Entites

- La liste montre l'image et le nom de chaque type. On glisse un type sur la carte. Alignement sur
  la grille par defaut, desactivable avec Alt. Selection, selection multiple, deplacement,
  duplication, suppression.
- Le joueur est toujours present, deplacable, ni duplicable ni supprimable.
- Le panneau de droite montre des reglages en langage clair, avec unite, bornes et retour a la
  valeur du type. Une entite ne stocke que ce qui differe de son type. Exception : la fusion des
  reglages ne descend que d'un niveau dans le moteur, donc des qu'un reglage de comportement
  differe, l'entite stocke tous les `args`.
- **Vitesse :** un seul champ, en pixels par seconde reels au sol. `walk_speed` n'a aucun effet
  aujourd'hui (rien n'active l'etat `WALKING`) et n'est pas montre. `run_speed` est une acceleration :
  la vitesse au sol vaut `run_speed / (10 * DRAG_BASE * masse)`, soit 80 px/s pour 240 et une masse
  de 60. L'editeur convertit dans les deux sens, en tenant compte de la borne du frottement pour les
  tres grandes masses. Changer le poids garde la vitesse affichee et recalcule `run_speed`. **[choix]**
- **Image :** choisie parmi les images existantes, ou importee depuis le disque et copiee dans
  `assets/sprites/`. L'import demande si c'est une image fixe ou une planche (taille d'une case, nombre
  d'images, duree), puis cree la fiche JSON. L'image est dessinee a sa taille reelle depuis le coin haut
  gauche : l'editeur propose d'aligner la taille de l'entite dessus. **[choix]**
- **Nouveau type :** dupliquer un type existant, puis changer nom, image, taille, poids, vitesses et
  capacites. Modifier un type previent du nombre d'entites touchees, tous niveaux confondus. Un
  type utilise ne peut pas etre supprime.
- **Capacites** proposees, chacune ajoutant ou retirant les composants necessaires :

| Capacite | Composants |
|---|---|
| (toujours presents) | Hitbox, Velocity, NextPosition, State, Properties, XDirection, Mass, MapCollision, EntityCollision |
| Peut marcher | Walk |
| Peut sauter | Jump |
| S'accroche aux murs | WallSticking |
| A un comportement | AI |
| Peut etre pousse | EntityAction `push_block` |

  Retirer une capacite utilisee par le comportement affiche un probleme. `player` garde en plus ses
  composants propres, non modifiables. Les composants ou valeurs inconnus de l'editeur sont conserves
  et listes dans une section « Avance », repliee, en lecture seule.
- **Comportement d'une entite dont le type n'en a pas** (un bloc, par exemple) : le panneau propose
  « creer un nouveau type avec un comportement », car le moteur ignore les composants absents du
  type. Le type d'origine n'est pas modifie. **[choix]**
- Un type sans image s'affiche avec le rectangle du moteur.

### Comportements

On choisit un **modele**, puis on regle ses valeurs. « Modifier » ouvre l'editeur de blocs.

Modeles livres **[choix]** : Immobile, Patrouille entre deux points, Poursuit le joueur, Garde
(patrouille, poursuit si le joueur approche), Parle quand le joueur approche, Saute sur place.

```
┌ Garde ───────────────────────────────────────────┐
│ Quand  [le joueur est a moins de] [200] px        │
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

- Une **page** du langage devient une « situation ». La premiere dont la condition est vraie
  s'applique : l'ordre est visible et modifiable. Arrivees au bout, ses actions recommencent.
- Les blocs se glissent, se reordonnent, s'imbriquent dans « Si / Sinon », se dupliquent.
- Chaque valeur a un champ adapte : nombre avec unite, liste de sons, de dialogues, position a
  pointer sur la carte (⌖), choix d'une variable existante.
- Une valeur peut devenir un **reglage** (`args`), avec nom, description et valeur par defaut. Elle
  apparait alors dans le panneau de chaque entite.
- Un point est affiche et deplacable sur la carte quand l'entite est selectionnee.
- **Script partage :** « Modifier » demande « pour toutes les entites qui l'utilisent (N) » ou « pour
  celle-ci seulement », ce qui cree une copie. Un modele livre n'est jamais modifie : il est
  toujours copie.

**Vocabulaire.** Une table relie chaque commande et condition des registres IA a une phrase
francaise, a une categorie et au type de chaque parametre. Elle est rangee a cote des registres
**[choix]**, afin qu'ajouter une commande et son texte se fasse au meme endroit. Une commande sans
entree reste utilisable sous un bloc generique (nom brut, champs libres) ; un test echoue tant
qu'une commande enregistree n'a pas de texte. Les commandes avancees (`component_value`,
`has_component`, `change_state`, `has_flag`, `jump_to`) sont dans une categorie « Avance ».

**Aller-retour avec `.ai`.** Le fichier `.ai` reste la seule source ; les blocs en sont une vue.

- Relire un fichier ecrit par l'editeur donne exactement la meme structure qu'avant ecriture.
- Les commentaires en tete de fichier et ceux places au-dessus d'une ligne sont conserves, attaches au
  bloc qui suit ; les commentaires de fin de ligne deviennent des commentaires au-dessus. Ceux des
  `args` restent leur description.
- `jump_to N` devient « Reprendre a l'action … » : la cible suit son bloc quand l'ordre change.
- Un fichier illisible, ou que l'editeur ne peut pas reecrire a l'identique de sens, s'ouvre en texte,
  en lecture seule, avec la ligne et la raison. Il n'est jamais reecrit.
- L'editeur refuse les valeurs que le langage ne sait pas ecrire (espaces dans un nom, `#`…).

### Dialogues

Liste des dialogues, un fichier par dialogue cree dans l'editeur. Un dialogue est une suite de
paragraphes, avec un renvoi facultatif vers un autre dialogue a la fin. Jusqu'a l'etape 4, un dialogue
contenant un choix s'affiche en entier mais en lecture seule, et n'est pas propose dans les
comportements ; un script qui en lance un recoit un avertissement. Apercu dans la vraie
boite de dialogue du jeu. Un texte qui deborde est signale. Les fichiers contenant plusieurs dialogues
(`Main.dlg`) s'ouvrent et gardent leur organisation.

### Jouer

F5 ou le bouton lance la partie dans la meme fenetre ; Maj+F5 demarre a la position du curseur.
Echap revient a l'edition, vue et selection intactes. La partie travaille sur une copie : rien de ce
qui s'y passe ne modifie le niveau. Elle utilise l'etat en memoire, scripts et dialogues compris.
Le graphe de navigation peut demander quelques secondes a la premiere partie apres un changement de
decor (mesure : 0,75 s pour 70x40, 3,1 s pour 280x80, par gabarit d'entite) : un message l'indique. Une exception pendant la partie ramene a l'edition avec un
message en francais, le detail allant dans le journal.

### Problemes

Verification en continu, affichee en bas ; cliquer sur un probleme y mene.

- **Bloquants pour Jouer :** carte vide de sens (taille nulle, tuile inexistante), type, script,
  dialogue ou image introuvable, script invalide, reglage sans valeur, comportement demandant une
  capacite absente (sauter sans « Peut sauter », se deplacer sans « Peut marcher »).
- **Avertissements :** joueur ou entite dans un mur ou hors carte, destination dans un mur,
  situation jamais atteinte (placee apres
  « toujours »), son introuvable.

On peut toujours enregistrer, meme avec des problemes.

## Changements cote jeu

Limites a ce qui evite une copie du moteur dans l'editeur.

1. **Charger depuis la memoire.** `AssetsRegistry` sait construire un `Level`, un tilemap, un
   blueprint, un script et un dialogue a partir de donnees deja lues ; les `load_*` lisent le fichier
   puis appellent ce chemin. La construction du graphe de navigation devient facultative (inutile
   en edition). On peut invalider un element precis du cache, spritesheets comprises.
2. **Partager la partie.** La boucle a pas fixe, les dialogues et le rendu de `GameTestScene`
   passent dans une classe commune, utilisee par cette scene et par « Jouer ». Le comportement du
   jeu ne change pas.
3. **Musique.** Aucun code ne joue aujourd'hui `bgm` et `bgs` d'une carte. La classe commune les
   lance au debut du niveau et les arrete a la fin. **[choix]** Sans effet sur les cartes actuelles,
   dont ces champs sont vides.
4. **Image par defaut d'un type.** Un blueprint accepte deux cles facultatives : `sprite` (utilisee
   quand l'entite n'en precise pas) et `label` (nom affiche). C'est le seul ajout aux formats ; les
   fichiers actuels restent valides tels quels. **[choix]**
5. **Peinture fluide.** `TileBatch` se reconstruit en entier : 28 ms pour 70x40, 616 ms pour 300x100
   (mesure le 2026-12-21). Il doit pouvoir mettre a jour seulement les tuiles modifiees et
   leurs voisines.
6. **Rendu avec zoom** dans une zone de la fenetre, sans changer l'image produite par le jeu.
7. **Fenetre.** `DisplayManager.init` accepte deja une fenetre fournie ; il faut pouvoir garder le
   curseur visible. L'editeur utilise une correction de couleur neutre, sans DLSS, et n'ecrit pas les
   reglages du joueur.

8. **Erreurs d'IA isolees.** `ai_system` attrape l'erreur d'une entite, l'ecrit une fois dans le
   journal et arrete le comportement de cette entite seule. Aujourd'hui, elle arrete aussi toutes les
   suivantes, ou ferme la partie. « Jouer » affiche ces erreurs dans la liste des problemes. **[choix]**
9. **Images fixes.** Une planche qui n'a pas la ligne demandee par l'etat de l'entite utilise la
   premiere ligne, au lieu de lire hors de l'image. **[choix]**

## Organisation

- `game_libs/ui/` : boite a outils (bouton, texte, champ texte et nombre, liste, defilement, menu,
  fenetre de dialogue, infobulle, glisser-deposer), sans rien connaitre de l'editeur. **[choix]**
- `editor/` : l'editeur, en modules separes : documents et annulation, lecture-ecriture, validation,
  blocs IA, panneaux, partie de test. Documents, ecriture, validation et blocs ne dependent ni de la
  fenetre ni du GPU, pour etre testables seuls.
- `editor.py` : point d'entree. `Editeur.bat` : lancement par double-clic avec le `.venv`. **[choix]**
- `assets/ai_scripts/templates/` : modeles livres.

La fenetre est redimensionnable, minimum 1280x720 ; les panneaux gardent leur taille et la carte
prend le reste. « Jouer » repasse au canvas 1920x1080 du jeu, ajuste a la fenetre.

## Donnees et securite

- **Annulation** illimitee pendant la session, commune a tout ce qui est ouvert, enregistrement compris
  (annuler apres avoir enregistre est possible). Un geste vaut une annulation.
- **Enregistrer** ecrit tous les documents modifies. Chaque fichier passe par un fichier temporaire puis
  un remplacement ; un echec d'ecriture laisse l'original intact et le document marque modifie.
- **Recuperation :** toutes les 60 s, les documents modifies sont copies dans `cache/editor/`,
  jamais dans `assets/`. Apres un arret brutal, l'editeur propose de les reprendre.
- **Fichier change ailleurs** (git, editeur de texte) : detecte avant d'ecrire, avec le choix
  recharger, ecraser ou annuler.
- Les JSON gardent une ligne de tuiles par ligne de texte, pour des diffs git lisibles. Les cles
  inconnues sont conservees. Un document non modifie n'est pas reecrit.
- Fermer avec des changements non enregistres demande confirmation.

## Etapes de livraison

Chaque etape est utilisable et a son propre plan.

1. **Decor + Jouer :** changements cote jeu 1 a 3 et 5 a 7, boite a outils, documents et annulation,
   niveaux, decor, fonds, import de sons, deplacement du joueur, partie de test, enregistrement et recuperation.
   Les entites existantes sont visibles et conservees, non modifiables.
2. **Entites :** changements 4, 8 et 9, placement, reglages, types et capacites, choix d'un script existant et de
   ses reglages, points sur la carte.
3. **Comportements et dialogues :** modeles, blocs, reglages de script, editeur de dialogues sans choix.
4. **Cinematiques et choix :** hors de ce document, voir « Chantier suivant ».

La liste des problemes grandit avec chaque etape.

## Criteres de reussite

- Ouvrir puis enregistrer chaque fichier d'`assets/` apres une modification annulee donne les memes
  donnees. Pour les `.ai` et `.dlg`, la structure relue est identique.
- Pour une meme vue a 100 %, la zone carte de l'editeur est identique, pixel pour pixel, au rendu du jeu
  (hors reperes de l'editeur).
- La meme suite d'entrees donne la meme trajectoire dans le jeu et dans « Jouer ».
- Peindre sur une carte 300x100 reste sous 16 ms par image.
- Le scenario de l'objectif 1 est realise sans aide par une personne qui n'a pas vu le code
  (a faire par vous, en fin d'etape 3).
- Toute la suite de tests actuelle passe.

## Contraintes

- Python 3.13, PyVkGame, PyAudioGame, sans nouvelle dependance. Windows.
- `tests/test_no_pygame.py` : pas d'import de pygame, et `pyvkgame` reste hors de `scenes`,
  `transitions`, `dialog`, `ecs_core` et `level`.
- Un seul `Renderer` par processus : la partie de test partage celui de l'editeur.
- `Hitbox.x/y` est le **centre** de l'entite, en pixels du monde.
- `Engine.update` attrape seulement `AttributeError`, `TypeError`, `ZeroDivisionError` et `ValueError` ;
  le reste ferme la partie. La validation doit donc preceder la partie, en plus du changement 8.
- Conventions du projet : docstrings et commentaires de code en anglais, code court.

## Laisse au constructeur

Aspect precis de la boite a outils, couleurs, icones (celles d'`assets/Editor/` sont disponibles),
disposition fine, structure interne des classes, police (elle doit couvrir les accents francais),
technique de decoupe des zones, ordre des taches dans chaque etape.
