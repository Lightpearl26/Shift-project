# Pathfinding des entités : design

Date : 2026-12-20 · Statut : à valider

## Intention

Des entités ennemies doivent poursuivre le joueur (ou rejoindre un point) en respectant
exactement la physique du jeu : gravité, saut à force appliquée pendant `JUMP_DURATION`,
frottement dépendant de la masse, contrôle aérien réduit, collisions avec la tilemap.
La poursuite doit réagir au plus vite à une cible qui bouge : changement de plateforme,
saut du joueur. Dans les scripts `.ai`, tout cela reste une seule commande simple :
`move_to $dest`.

## Objectifs

- `move_to` dans un `.ai` accepte un point (`move_to 552 408`), le joueur
  (`move_to player`) ou un argument (`move_to $dest`). La commande court tant que la cible
  n'est pas atteinte, puis se termine.
- Les trajets utilisent sauts et chutes quand c'est nécessaire, avec exactement la physique
  du jeu. Pas de formule approchée : tout trajet planifié doit être faisable en jeu.
- Réactivité : l'itinéraire est recalculé dès que la cible change de plateforme, et vise
  l'endroit où le joueur va atterrir quand il est en l'air.
- Jusqu'à 3 poursuivants simultanés sans baisse de cadence, sur des cartes d'environ
  70×40 tuiles (taille de `tests.json`).
- Un affichage de debug (graphe et chemin courant) activable.

## Non-objectifs (v1)

- Saut mural pour les IA. Les blueprints ennemis n'ont pas `WallSticking` ; l'architecture
  doit permettre de l'ajouter comme un nouveau type d'arête.
- Obstacles mobiles dans le graphe (bloc poussable, autres entités) : on les gère seulement
  par détection de blocage et replanification.
- Coopération entre poursuivants (encerclement, etc.).
- Entités volantes (`FLOATING`).

## Anti-objectifs

- Une IA qui triche : téléportation, vitesse modifiée, ou trajectoire impossible pour le
  joueur avec le même profil.
- Un deuxième modèle physique qui divergerait du jeu au fil des réglages.
- Des à-coups visibles : chargement de niveau figé de longues secondes, ou frames lourdes
  pendant les recalculs.

## Contraintes

- Physique à pas fixe : `dt = 1 / config.TPS_MAX` (20 Hz aujourd'hui). Le pathfinding n'est
  garanti qu'à pas fixe ; avec `TPS_MAX = 0`, les trajets peuvent dévier, et la
  replanification rattrape.
- Python pur : le temps d'exécution est le budget principal.
- `move_to x y` doit continuer à marcher pour les scripts existants (`patrol.ai`,
  `example.ai`).

## Approches envisagées

| | Approche | Pour | Contre |
|---|---|---|---|
| **A (retenue)** | Graphe de plateformes précalculé par simulation, A\* replanifié en continu, couche locale pour la fin de poursuite | Recherche ≈ 1 ms, donc replanification très fréquente | Calcul au chargement (mis en cache), obstacles mobiles hors graphe |
| B | Trajectoires types par profil, testées contre la grille pendant la recherche | Pas de précalcul par carte | ≈ 10 ms par recherche, moins réactif |
| C | A\* sur états physiques simulés (type IA de Mario de Baumgarten) | Le plus exact | Des dizaines de ms par recherche en Python |

Choix de l'utilisateur : **A**. On emprunte à B une idée pour accélérer la construction du
graphe (voir « Construction »).

## Design

### 1. Une seule physique : le pas physique pur

On extrait des systèmes ECS une fonction par étape (frottement, gravité, saut, déplacement,
collision carte), qui agit sur **une** entité. Les systèmes deviennent des boucles qui
appellent ces fonctions.

Un module `physics` expose `step(body, keys, tilemap, dt) -> body`. `body` est un petit
état copiable : position, vitesse, flags, timers de saut, direction. Ses constantes
viennent des composants (masse, `Walk`, `Jump`, taille de hitbox). `keys` a la même forme
que `Controlled.key_state`. `step` couvre exactement la chaîne de `SYSTEM_PRIORITY`,
collisions entre entités exclues.

**Test d'or :** une entité pilotée par une suite d'entrées dans l'`Engine` complet et le
même scénario rejoué avec `step` donnent la même trajectoire, frame par frame.

### 2. Les IA jouent avec une manette

Les entités qui se déplacent avec `move_to` reçoivent un composant `Controlled` marqué
`source: "ai"`. Le joueur garde `source: "player"`. `_apply_controls` (game_test.py)
n'écrit plus que dans les `Controlled` du joueur. L'IA écrit `LEFT` / `RIGHT` / `JUMP` avec
les mêmes `KeyState` (PRESSED puis HELD), et `player_control_system` fait le reste.

Conséquences :
- l'IA a exactement les capacités du joueur, avec ses propres constantes ;
- le conflit actuel entre `move_to` (qui écrit la vitesse) et `movement_system` disparaît.

La vitesse de déplacement est `run_speed`, comme pour le joueur.

### 3. Profil physique et cache

Un **profil** regroupe la taille de hitbox, la masse, `Walk`, `Jump`, les constantes de
`config` utilisées et `dt`. Le graphe est construit par couple (carte, profil) au chargement
du niveau, pour chaque profil présent parmi les entités ayant une IA de déplacement. Il est
mis en cache sur disque dans `cache/navgraphs/`, avec un hash de la carte et du profil comme
clé : il n'est reconstruit que si l'un des deux change.

### 4. Le graphe de navigation

**Nœuds = segments de surface.** Ce sont les suites horizontales maximales de cases où
l'entité peut se tenir debout (tuile solide dessous, hauteur de hitbox libre au-dessus). Un
segment a des points d'appui échantillonnés tous les 1 tuile.

**États = point d'appui + classe de vitesse.** La vitesse au sol est découpée en cinq
classes : arrêté, demi-course et pleine course, dans chaque sens. Une classe correspond à une
bande de vitesses : moins de 8 px/s pour l'arrêt, 40 à 60 % de la vitesse de course maximale
pour la demi-course, 90 à 100 % pour la pleine course. Un saut depuis un état en course
s'enchaîne dans la foulée, sans s'arrêter.

**Arêtes**, chacune avec sa durée simulée (le coût) et la séquence d'entrées qui la réalise :
- **marche :** d'un point au point voisin, depuis chaque classe, en tenant gauche, droite ou
  rien. La durée et la classe d'arrivée sont mesurées une fois par profil, sur un sol plat ;
- **freinage :** depuis chaque classe en mouvement, contre-braquer jusqu'à l'arrêt. L'arête
  arrive au point où le corps s'arrête, dans l'état « arrêté » ;
- **chute :** quitter un bord, arrêté, en demi-course ou en pleine course ;
- **saut :** depuis des points d'appui, en combinant :
  - un appui sur JUMP court, moyen ou plein ;
  - une direction gauche, aucune ou droite ;
  - un départ arrêté (avec ou sans élan rejoué depuis l'arrêt) ou un départ en demi-course
    ou pleine course. Un départ en course n'existe que là où le corps peut réellement passer
    à cette vitesse : pas de mur dans le dernier tick de course, ni dans la marge de départ.

Une arête est retenue si la simulation atterrit sur un segment avant un délai maximal
(3 s). Il est inutile de garder deux arêtes qui mènent au même segment depuis le même point.

**Construction.** La physique ne dépend de la carte que par les questions que pose
`map_collide` (`colliderect`, `free_steps`, `touch`). On simule donc chaque trajectoire type une
fois dans un monde de référence vide, en enregistrant ces questions et leurs réponses. On la
balaie ensuite contre la vraie carte, décalée : tant que la carte répond pareil, la trajectoire
est exacte. Dès qu'elle diverge, ce tick est simulé sur la vraie carte, puis une nouvelle
référence prend le relais quand le corps est de nouveau à l'air libre.

Les simulations tournent dans un pool de processus (8 au plus), démarré en arrière-plan au
lancement du jeu. Chaque processus traite un lot de points de départ, vérification de marge
comprise, et le processus principal fusionne les arêtes. Les nœuds de mur s'échangent par
position. Budget : ≤ 2,5 s par graphe pour une carte 70×40 non mise en cache (le premier
chargement d'un niveau reste sous 5 s, masqué au besoin par une transition), ≈ 0 avec le cache.

### 5. Recherche et réactivité

- **A\*** sur les états (point, classe de vitesse), de l'état courant au segment de la cible.
  En pleine course, l'état de départ est le prochain point devant l'entité, pas le plus proche
  (un point déjà dépassé ne peut plus lancer un saut dans la foulée). Heuristique :
  distance / vitesse maximale du profil. Budget : quelques ms.
- **Cible au sol :** son segment. **Cible en l'air :** on simule sa trajectoire avec `step`
  (ses entrées actuelles maintenues) jusqu'à l'atterrissage prévu, 1,5 s au plus ; ce
  segment devient la cible.
- **Replanification** quand :
  - le segment cible (réel ou prévu) change ;
  - l'entité atterrit ailleurs que prévu ;
  - l'entité n'a fait aucun progrès depuis 0,5 s ;
  - et au minimum toutes les 0,5 s.
- **Jamais en plein vol :** un saut lancé est mené à son terme, la physique ne permettant que
  30 % de contrôle en l'air. On replanifie à l'atterrissage.
- **Couche locale :** sur le même segment que la cible, l'IA court directement vers elle.
  Pour une entité (arrivée au contact), elle garde la touche enfoncée sans freiner, tant que
  son point d'arrêt reste sur la plateforme. Pour un point fixe, elle freine pour s'arrêter à
  la tolérance. C'est aussi ce qui suit une cible mobile au sol à chaque frame.
- Les recalculs de plusieurs poursuivants sont étalés : au plus une recherche A\* par frame,
  les autres attendent la frame suivante.

### 6. Exécution d'un chemin (`PathFollower`)

Un `PathFollower` par entité, rangé dans `AI._cmd_state` pour être remis à zéro avec la
page :
1. il court jusqu'au point de départ de l'arête suivante :
   - pour un départ arrêté, il s'arrête dessus (à 4 px près, sous 8 px/s) ;
   - pour un départ en course, il saute au tick le plus proche du point, si sa vitesse est
     dans la classe prévue et qu'il tenait déjà la direction. Sinon il replanifie. Un
     demi-tour d'élan prévu par A\* est suivi tel quel ;
2. il rejoue la séquence d'entrées de l'arête ;
3. à l'atterrissage, il vérifie le segment atteint et passe à l'arête suivante, ou
   replanifie.

### 7. La commande de script

```
move_to player          # poursuit le joueur jusqu'au contact
move_to 552 408         # rejoint un point (compatibilité)
move_to $dest           # $dest = "player" ou un argument de script
```

Signature : `move_to(target, y=None, tolerance=...)`. Si `y` est fourni, `target` est un x ;
sinon c'est `player`. `move_to_player` reste comme alias.

- Pendant la poursuite, la commande renvoie « en cours ».
- Une fois la cible atteinte, elle se termine : contact des hitboxes pour une entité, moins
  de 8 px pour un point.
- Si la cible est inatteignable (aucun chemin, ou 3 blocages successifs), la commande se
  termine et met `move_failed` à True dans les variables du script. Un script peut donc
  écrire `if variable(move_failed==True):`. La variable est remise à False au début de
  chaque `move_to`.

### 8. Debug

`config.DEBUG_NAVGRAPH` dessine les segments, les arêtes et le chemin courant de chaque IA.

## Décisions prises en rédigeant (à vérifier)

- **Masse obligatoire.** Une entité qui utilise `move_to` doit avoir `Mass` et `Jump` : sans
  `Mass`, aucun frottement ne s'applique et la vitesse croît sans limite quand l'IA
  « court ». On ajoute `Mass` au blueprint `TestAI.json`. La patrouille de test changera
  donc un peu d'allure : elle courra à la vitesse que donne la physique, au lieu des
  120 px/s écrits en dur dans l'ancien `move_to`.
- **Cible hors surface** (point en l'air, joueur sur le bloc poussable ou sur une entité) :
  on la projette verticalement sur le premier segment en dessous. Sans segment, on prend
  le plus proche. Sans segment du tout, `move_failed`.
- **Fréquence :** à 20 ticks/s (`TPS_MAX`), « à chaque frame » veut dire 20 fois par
  seconde. C'est aussi ce qui rend la construction du graphe abordable en Python.

## Laissé au développeur

- La forme exacte de `body` et la répartition des fonctions dans `physics`.
- Le format du cache sur disque.
- Les valeurs précises des durées d'appui (court / moyen / plein) et des pas d'échantillonnage,
  à régler pour tenir le budget.
- L'ordre interne du rendu de debug.

## Tests attendus

- Test d'or `step` contre `Engine` (section 1).
- Construction du graphe sur de petites cartes écrites à la main : marche, chute, saut
  atteignable, saut trop haut (pas d'arête), plafond qui coupe un saut.
- A\* : chemin le plus court en temps, aucun chemin quand c'est inatteignable.
- Bout en bout : une IA avec `move_to player` rejoint un joueur immobile sur une autre
  plateforme, puis un joueur qui change de plateforme pendant la poursuite.
- `move_failed` est posé quand la cible est inatteignable.
- `patrol.ai` et `example.ai` se comportent comme avant.
