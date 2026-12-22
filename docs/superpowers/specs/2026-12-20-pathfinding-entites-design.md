# Pathfinding des entites : design

Date : 2026-12-20 · Statut : a valider

## Intention

Des entites ennemies doivent poursuivre le joueur (ou rejoindre un point) en respectant
exactement la physique du jeu : gravite, saut a force appliquee pendant `JUMP_DURATION`,
frottement dependant de la masse, controle aerien reduit, collisions avec la tilemap.
La poursuite doit reagir au plus vite a une cible qui bouge : changement de plateforme,
saut du joueur. Dans les scripts `.ai`, tout cela reste une seule commande simple :
`move_to $dest`.

## Objectifs

- `move_to` dans un `.ai` accepte un point (`move_to 552 408`), le joueur
  (`move_to player`) ou un argument (`move_to $dest`). La commande court tant que la cible
  n'est pas atteinte, puis se termine.
- Les trajets utilisent sauts et chutes quand c'est necessaire, avec exactement la physique
  du jeu. Pas de formule approchee : tout trajet planifie doit etre faisable en jeu.
- Reactivite : l'itineraire est recalcule des que la cible change de plateforme, et vise
  l'endroit ou le joueur va atterrir quand il est en l'air.
- Jusqu'a 3 poursuivants simultanes sans baisse de cadence, sur des cartes d'environ
  70×40 tuiles (taille de `tests.json`).
- Un affichage de debug (graphe et chemin courant) activable.

## Non-objectifs (v1)

- Saut mural pour les IA. Les blueprints ennemis n'ont pas `WallSticking` ; l'architecture
  doit permettre de l'ajouter comme un nouveau type d'arete.
- Obstacles mobiles dans le graphe (bloc poussable, autres entites) : on les gere seulement
  par detection de blocage et replanification.
- Cooperation entre poursuivants (encerclement, etc.).
- Entites volantes (`FLOATING`).

## Anti-objectifs

- Une IA qui triche : teleportation, vitesse modifiee, ou trajectoire impossible pour le
  joueur avec le meme profil.
- Un deuxieme modele physique qui divergerait du jeu au fil des reglages.
- Des a-coups visibles : chargement de niveau fige de longues secondes, ou frames lourdes
  pendant les recalculs.

## Contraintes

- Physique a pas fixe : `dt = 1 / config.TPS_MAX` (20 Hz aujourd'hui). Le pathfinding n'est
  garanti qu'a pas fixe ; avec `TPS_MAX = 0`, les trajets peuvent devier, et la
  replanification rattrape.
- Python pur : le temps d'execution est le budget principal.
- `move_to x y` doit continuer a marcher pour les scripts existants (`patrol.ai`,
  `example.ai`).

## Approches envisagees

| | Approche | Pour | Contre |
|---|---|---|---|
| **A (retenue)** | Graphe de plateformes precalcule par simulation, A\* replanifie en continu, couche locale pour la fin de poursuite | Recherche ≈ 1 ms, donc replanification tres frequente | Calcul au chargement (mis en cache), obstacles mobiles hors graphe |
| B | Trajectoires types par profil, testees contre la grille pendant la recherche | Pas de precalcul par carte | ≈ 10 ms par recherche, moins reactif |
| C | A\* sur etats physiques simules (type IA de Mario de Baumgarten) | Le plus exact | Des dizaines de ms par recherche en Python |

Choix de l'utilisateur : **A**. On emprunte a B une idee pour accelerer la construction du
graphe (voir « Construction »).

## Design

### 1. Une seule physique : le pas physique pur

On extrait des systemes ECS une fonction par etape (frottement, gravite, saut, deplacement,
collision carte), qui agit sur **une** entite. Les systemes deviennent des boucles qui
appellent ces fonctions.

Un module `physics` expose `step(body, keys, tilemap, dt) -> body`. `body` est un petit
etat copiable : position, vitesse, flags, timers de saut, direction. Ses constantes
viennent des composants (masse, `Walk`, `Jump`, taille de hitbox). `keys` a la meme forme
que `Controlled.key_state`. `step` couvre exactement la chaine de `SYSTEM_PRIORITY`,
collisions entre entites exclues.

**Test d'or :** une entite pilotee par une suite d'entrees dans l'`Engine` complet et le
meme scenario rejoue avec `step` donnent la meme trajectoire, frame par frame.

### 2. Les IA jouent avec une manette

Les entites qui se deplacent avec `move_to` recoivent un composant `Controlled` marque
`source: "ai"`. Le joueur garde `source: "player"`. `_apply_controls` (game_test.py)
n'ecrit plus que dans les `Controlled` du joueur. L'IA ecrit `LEFT` / `RIGHT` / `JUMP` avec
les memes `KeyState` (PRESSED puis HELD), et `player_control_system` fait le reste.

Consequences :
- l'IA a exactement les capacites du joueur, avec ses propres constantes ;
- le conflit actuel entre `move_to` (qui ecrit la vitesse) et `movement_system` disparait.

La vitesse de deplacement est `run_speed`, comme pour le joueur.

### 3. Profil physique et cache

Un **profil** regroupe la taille de hitbox, la masse, `Walk`, `Jump`, les constantes de
`config` utilisees et `dt`. Le graphe est construit par couple (carte, profil) au chargement
du niveau, pour chaque profil present parmi les entites ayant une IA de deplacement. Il est
mis en cache sur disque dans `cache/navgraphs/`, avec un hash de la carte et du profil comme
cle : il n'est reconstruit que si l'un des deux change.

### 4. Le graphe de navigation

**Noeuds = segments de surface.** Ce sont les suites horizontales maximales de cases ou
l'entite peut se tenir debout (tuile solide dessous, hauteur de hitbox libre au-dessus). Un
segment a des points d'appui echantillonnes tous les 1 tuile.

**Etats = point d'appui + classe de vitesse.** La vitesse au sol est decoupee en cinq
classes : arrete, demi-course et pleine course, dans chaque sens. Une classe correspond a une
bande de vitesses : moins de 8 px/s pour l'arret, 40 a 60 % de la vitesse de course maximale
pour la demi-course, 90 a 100 % pour la pleine course. Un saut depuis un etat en course
s'enchaine dans la foulee, sans s'arreter.

**Aretes**, chacune avec sa duree simulee (le cout) et la sequence d'entrees qui la realise :
- **marche :** d'un point au point voisin, depuis chaque classe, en tenant gauche, droite ou
  rien. La duree et la classe d'arrivee sont mesurees une fois par profil, sur un sol plat ;
- **freinage :** depuis chaque classe en mouvement, contre-braquer jusqu'a l'arret. L'arete
  arrive au point ou le corps s'arrete, dans l'etat « arrete » ;
- **chute :** quitter un bord, arrete, en demi-course ou en pleine course ;
- **saut :** depuis des points d'appui, en combinant :
  - un appui sur JUMP court, moyen ou plein ;
  - une direction gauche, aucune ou droite ;
  - un depart arrete (avec ou sans elan rejoue depuis l'arret) ou un depart en demi-course
    ou pleine course. Un depart en course n'existe que la ou le corps peut reellement passer
    a cette vitesse : pas de mur dans le dernier tick de course, ni dans la marge de depart.

Une arete est retenue si la simulation atterrit sur un segment avant un delai maximal
(3 s). Il est inutile de garder deux aretes qui menent au meme segment depuis le meme point.

**Construction.** La physique ne depend de la carte que par les questions que pose
`map_collide` (`colliderect`, `free_steps`, `touch`). On simule donc chaque trajectoire type une
fois dans un monde de reference vide, en enregistrant ces questions et leurs reponses. On la
balaie ensuite contre la vraie carte, decalee : tant que la carte repond pareil, la trajectoire
est exacte. Des qu'elle diverge, ce tick est simule sur la vraie carte, puis une nouvelle
reference prend le relais quand le corps est de nouveau a l'air libre.

Les simulations tournent dans un pool de processus (8 au plus), demarre en arriere-plan au
lancement du jeu. Chaque processus traite un lot de points de depart, verification de marge
comprise, et le processus principal fusionne les aretes. Les noeuds de mur s'echangent par
position. Budget : ≤ 2,5 s par graphe pour une carte 70×40 non mise en cache (le premier
chargement d'un niveau reste sous 5 s, masque au besoin par une transition), ≈ 0 avec le cache.

### 5. Recherche et reactivite

- **A\*** sur les etats (point, classe de vitesse), de l'etat courant au segment de la cible.
  En pleine course, l'etat de depart est le prochain point devant l'entite, pas le plus proche
  (un point deja depasse ne peut plus lancer un saut dans la foulee). Heuristique :
  distance / vitesse maximale du profil. Budget : quelques ms.
- **Cible au sol :** son segment. **Cible en l'air :** on simule sa trajectoire avec `step`
  (ses entrees actuelles maintenues) jusqu'a l'atterrissage prevu, 1,5 s au plus ; ce
  segment devient la cible.
- **Replanification** quand :
  - le segment cible (reel ou prevu) change ;
  - l'entite atterrit ailleurs que prevu ;
  - l'entite n'a fait aucun progres depuis 0,5 s ;
  - et au minimum toutes les 0,5 s.
- **Jamais en plein vol :** un saut lance est mene a son terme, la physique ne permettant que
  30 % de controle en l'air. On replanifie a l'atterrissage.
- **Couche locale :** sur le meme segment que la cible, l'IA court directement vers elle.
  Pour une entite (arrivee au contact), elle garde la touche enfoncee sans freiner, tant que
  son point d'arret reste sur la plateforme. Pour un point fixe, elle freine pour s'arreter a
  la tolerance. C'est aussi ce qui suit une cible mobile au sol a chaque frame.
- Les recalculs de plusieurs poursuivants sont etales : au plus une recherche A\* par frame,
  les autres attendent la frame suivante.

### 6. Execution d'un chemin (`PathFollower`)

Un `PathFollower` par entite, range dans `AI._cmd_state` pour etre remis a zero avec la
page :
1. il court jusqu'au point de depart de l'arete suivante :
   - pour un depart arrete, il s'arrete dessus (a 4 px pres, sous 8 px/s) ;
   - pour un depart en course, il saute au tick le plus proche du point, si sa vitesse est
     dans la classe prevue et qu'il tenait deja la direction. Sinon il replanifie. Un
     demi-tour d'elan prevu par A\* est suivi tel quel ;
2. il rejoue la sequence d'entrees de l'arete ;
3. a l'atterrissage, il verifie le segment atteint et passe a l'arete suivante, ou
   replanifie.

### 7. La commande de script

```
move_to player          # poursuit le joueur jusqu'au contact
move_to 552 408         # rejoint un point (compatibilite)
move_to $dest           # $dest = "player" ou un argument de script
```

Signature : `move_to(target, y=None, tolerance=...)`. Si `y` est fourni, `target` est un x ;
sinon c'est `player`. `move_to_player` reste comme alias.

- Pendant la poursuite, la commande renvoie « en cours ».
- Une fois la cible atteinte, elle se termine : contact des hitboxes pour une entite, moins
  de 8 px pour un point.
- Si la cible est inatteignable (aucun chemin, ou 3 blocages successifs), la commande se
  termine et met `move_failed` a True dans les variables du script. Un script peut donc
  ecrire `if variable(move_failed==True):`. La variable est remise a False au debut de
  chaque `move_to`.

### 8. Debug

`config.DEBUG_NAVGRAPH` dessine les segments, les aretes et le chemin courant de chaque IA.

## Decisions prises en redigeant (a verifier)

- **Masse obligatoire.** Une entite qui utilise `move_to` doit avoir `Mass` et `Jump` : sans
  `Mass`, aucun frottement ne s'applique et la vitesse croit sans limite quand l'IA
  « court ». On ajoute `Mass` au blueprint `TestAI.json`. La patrouille de test changera
  donc un peu d'allure : elle courra a la vitesse que donne la physique, au lieu des
  120 px/s ecrits en dur dans l'ancien `move_to`.
- **Cible hors surface** (point en l'air, joueur sur le bloc poussable ou sur une entite) :
  on la projette verticalement sur le premier segment en dessous. Sans segment, on prend
  le plus proche. Sans segment du tout, `move_failed`.
- **Frequence :** a 20 ticks/s (`TPS_MAX`), « a chaque frame » veut dire 20 fois par
  seconde. C'est aussi ce qui rend la construction du graphe abordable en Python.

## Laisse au developpeur

- La forme exacte de `body` et la repartition des fonctions dans `physics`.
- Le format du cache sur disque.
- Les valeurs precises des durees d'appui (court / moyen / plein) et des pas d'echantillonnage,
  a regler pour tenir le budget.
- L'ordre interne du rendu de debug.

## Tests attendus

- Test d'or `step` contre `Engine` (section 1).
- Construction du graphe sur de petites cartes ecrites a la main : marche, chute, saut
  atteignable, saut trop haut (pas d'arete), plafond qui coupe un saut.
- A\* : chemin le plus court en temps, aucun chemin quand c'est inatteignable.
- Bout en bout : une IA avec `move_to player` rejoint un joueur immobile sur une autre
  plateforme, puis un joueur qui change de plateforme pendant la poursuite.
- `move_failed` est pose quand la cible est inatteignable.
- `patrol.ai` et `example.ai` se comportent comme avant.
