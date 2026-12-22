# Jeu a deux : reseau et mode solo de test

Statut : valide par Franck le 2026-12-22. Les decisions marquees **[Franck]** ont ete prises par Franck ; celles marquees
**[choix]** sont des choix de conception, valides avec le document.

## Changements du 2026-12-22

Decides par Franck apres validation ; ils l'emportent sur la suite du document.

- **Menus :** « Lancer la partie » donne Kael et un code ; « Rejoindre la partie » demande ce code, etablit la connexion
  puis donne Sora. Ils remplacent « Nouvelle partie » et la saisie d'une adresse. **[Franck]**
- **Code :** le plus court possible, avec l'adresse brouillee dedans. **[Franck]** Alphabet de 32 signes sans 0, O, 1, I.
  6 signes en `192.168.x.x`, 8 dans les autres reseaux prives, 10 par Internet en IPv4, 26 en IPv6. La cle est dans le jeu :
  le code cache l'adresse a qui le lit, pas a qui demonte le jeu. Il ne passe jamais lui-meme sur le reseau.
- **Internet :** l'hebergeur doit etre joignable. **[Franck]** Le jeu demande a la box d'ouvrir un port (UPnP) le temps de
  la partie. Derriere un CGNAT, il passe en IPv6. **[Franck]** Sinon le code ne marche que sur le reseau local, et
  l'ecran le dit. Pas de serveur relais. **[Franck]**
- **UDP** au lieu de TCP. **[Franck]** L'etat du jeu peut se perdre, car le suivant le remplace. Les touches et les sons
  sont repetes jusqu'a l'accuse de reception. Les paquets sont signes avec une cle tiree du code, mais pas chiffres.
- **« Commencer sans attendre »** : Kael joue seul, F2 marche, et Sora peut arriver plus tard avec le meme code, rappele
  dans le menu de pause. **[choix]**

Restent a faire : la pause partagee et l'attente commune pendant les chargements.

## Intention

Shift se joue a deux : Kael (joueur 1) avance dans le jeu, Sora (joueur 2) l'aide. Chacun joue sur son PC. **[Franck]**
Le passif de Sora l'impose : ne pas pouvoir lire ce que Kael lit n'a de sens que si chacun a son ecran.

Ce document couvre la premiere partie : jouer a deux avec les personnages tels qu'ils sont aujourd'hui, pour pouvoir
ensuite essayer chaque nouvelle mecanique dans les vraies conditions. Le but est de pouvoir tester. **[Franck]**

## Objectifs

1. Deux PC du meme reseau local jouent le meme niveau, l'un avec Kael, l'autre avec Sora.
2. Un mode solo reste disponible pour les tests **[Franck]**, avec Kael et Sora jouables tour a tour sur un seul PC.
3. L'introduction se joue a deux du debut a la fin, cinematique comprise.
4. Une mecanique ajoutee plus tard marche en solo et a deux sans etre ecrite deux fois.
5. Lancer une partie a deux sur un seul PC, avec deux fenetres, prend un double-clic.

## Non-objectifs

- Les mecaniques de Kael et de Sora : elles ont leur propre conception, juste apres (voir « La suite »). Ici, Sora
  marche et saute comme l'Acolyte actuel.
- L'ouverture automatique de la box pour jouer par Internet. L'adresse d'un PC distant marche si son port est ouvert ou
  par un reseau prive virtuel, mais rien n'est fait pour aider. **[choix]**
- Plus de deux joueurs, serveur dedie, recherche de parties, discussion ecrite ou vocale, sauvegarde.

## Anti-objectifs

- Deux ecrans qui racontent deux histoires differentes : une porte ouverte chez l'un et fermee chez l'autre.
- Une panne de reseau qui bloque ou ferme le jeu de Kael.
- Un mode solo qui se comporte autrement que le jeu a deux : un test en solo ne prouverait plus rien.

## Approches

### Ordre du travail

| Approche | Avantages | Couts |
|---|---|---|
| A. Les personnages d'abord, puis le reseau | mecaniques essayees tres tot | pas de vrai jeu a deux au debut |
| **B. Le reseau d'abord** (retenue, **[Franck]**) | chaque mecanique est testee dans les vraies conditions | rien de nouveau a jouer pendant cette partie |

### Fonctionnement du reseau

| Approche | Avantages | Couts |
|---|---|---|
| **1. Le PC de Kael fait tourner la partie** (retenue, **[choix]**) | une seule verite ; toute mecanique future est partagee sans travail en plus | Sora voit ses gestes avec un leger retard |
| 2. Les deux PC calculent la meme partie, on n'echange que les touches | tres peu de donnees | le moindre ecart de calcul separe les deux parties pour de bon ; les scripts des personnages devraient etre parfaitement identiques |
| 3. Chacun calcule son personnage | aucun retard sur ses propres gestes | les desaccords (qui a pousse le bloc ?) sont a regler pour chaque mecanique |

## Les deux joueurs dans la partie

- **Kael** est le heros actuel. **Sora** est l'entite de type `Acolyte` du niveau, la premiere s'il y en a plusieurs.
  **[choix]**
- Dans un niveau sans Acolyte, Sora est cree a cote de Kael, a une place libre : a la connexion a deux, a la premiere
  prise en main en solo. Un niveau existant n'a donc pas a etre modifie. **[choix]**
- Tant que personne ne dirige Sora, son script le dirige, comme aujourd'hui. Des qu'un joueur le dirige, son script
  s'arrete. Il reprend si le joueur s'en va.
- Chaque personnage recoit ses propres touches. Les deux joueurs utilisent les memes reglages de touches, chacun les
  siens sur son PC.
- Pour les scripts des autres entites, « le joueur » reste Kael. Les seules interactions actuelles (touche Action)
  restent a Kael. **[choix]**
- Sora et Kael se traversent, comme aujourd'hui.
- La camera suit Kael, chez les deux joueurs. Sora ne peut pas sortir de l'image : le bord l'arrete. Si Kael s'eloigne
  et qu'un mur retient Sora hors de l'image pendant 2 secondes, Sora reapparait a cote de Kael. **[choix]**

## Le mode solo de test

- « Nouvelle partie », « Lancer le test » et « Jouer » dans l'editeur restent en solo.
- **F2** passe de Kael a Sora, et inversement. Le personnage lache ne recoit plus de touches : Kael reste sur place, Sora
  reprend son script. **[choix]**
- La camera suit le personnage dirige : c'est la seule difference voulue avec le jeu a deux, sinon on ne pourrait pas
  essayer Sora seul loin de Kael. La limite du bord de l'image ne s'applique donc pas en solo. **[choix]**
- Un petit texte montre le nom du personnage dirige pendant 2 secondes apres F2.
- F2 ne fait rien pendant une cinematique ni dans une partie a deux.
- Le solo suit le meme chemin que le jeu a deux : seule change la provenance des touches de Sora.

## La partie en reseau

### Qui fait quoi

- **Le PC de Kael** heberge. Il calcule tout : deplacements, scripts, collisions, cinematiques, dialogues, changements de
  niveau.
- **Le PC de Sora** envoie ses touches et affiche ce qu'il recoit. Il charge ses propres fichiers (niveaux, images,
  sons) ; aucun fichier ne passe par le reseau. Il ne lance ni script ni physique.

### Ce qui s'echange

Le jeu calcule 20 fois par seconde. A chaque pas :

- **Sora vers Kael :** l'etat de ses actions (haut, bas, gauche, droite, saut, action, saisir, sort, fusion, pause). Un
  appui bref ne doit jamais se perdre, meme si deux messages arrivent dans le meme pas ; il ne doit pas non plus compter
  deux fois.
- **Kael vers Sora :** position, sens et etat de chaque entite, entites cachees, cases du decor modifiees, camera (zoom
  et tremblement compris), voile noir et bandes de la cinematique, dialogue affiche (texte, celui qui parle, choix,
  avancement), sons joues, musique et ambiance.

Un changement de niveau envoie le nom du niveau. Les deux ecrans restent noirs jusqu'a ce que les deux PC l'aient
charge, 20 secondes au plus ; au-dela, Sora est considere comme deconnecte.

A la connexion, Sora recoit l'etat complet : il peut donc rejoindre une partie deja commencee, ou revenir apres une
coupure.

### Fluidite

Le PC de Sora affiche le mouvement entre les deux derniers etats recus. Sur un reseau local, Sora doit voir ses gestes
avec au plus 100 ms de retard de plus que Kael. Si c'est trop pour le vol, une etape suivante pourra calculer le
mouvement de Sora aussi sur son PC ; rien n'est fait pour cela maintenant. **[choix]**

### Liaison

- TCP, port 50505, sans regroupement des petits messages. **[choix]** Tout arrive, et dans l'ordre : aucune porte ouverte
  ne peut se perdre. Le transport est isole du reste du jeu, pour pouvoir le remplacer si un mauvais Wi-Fi le demande.
- Messages en JSON, precedes de leur taille, 1 Mo au plus. Un message illisible ou trop long ferme la connexion.
- L'hebergeur n'accepte qu'un joueur. Un deuxieme recoit « La partie est deja complete ».
- La lecture et l'ecriture reseau ne bloquent jamais l'affichage.
- A la connexion, les deux jeux comparent un numero de version du protocole et une empreinte des fichiers qui changent la
  partie (niveaux, decors, types d'entites, dialogues, cinematiques). S'ils different : « Les deux jeux n'ont pas la meme
  version ». Sans cela, on chercherait des bugs qui n'en sont pas.

## Ce que voient les joueurs

### Menu principal

Deux entrees s'ajoutent apres « Nouvelle partie » : « Heberger une partie » et « Rejoindre une partie ».

```
        HEBERGER UNE PARTIE                    REJOINDRE UNE PARTIE

   Niveau : < Introduction >              Adresse : [ 192.168.1.24    ]
   Votre adresse : 192.168.1.24
                                             Se connecter
   En attente de Sora...                     Retour
   Retour                                    (Aucune partie a cette adresse)
```

- **Niveau :** Introduction ou Tests. **[choix]**
- La partie commence des que Sora est connecte.
- La derniere adresse utilisee est gardee.
- Au premier hebergement, Windows demande d'autoriser le jeu sur le reseau : l'ecran d'attente le dit.

### Pause

- Chaque joueur peut mettre en pause ; la partie s'arrete pour les deux. **[choix]**
- L'autre voit « Kael a mis le jeu en pause », ou « Sora ». Seul celui qui a mis en pause reprend.
- « Retour au menu principal » quitte la partie. La connexion reste vivante pendant la pause.

### Cinematiques et dialogues

- Les deux joueurs voient la meme scene au meme moment.
- Kael seul fait avancer les dialogues, choisit les reponses et passe les scenes. **[choix]**
- Quand une scene se termine, les deux joueurs reprennent la main ensemble.

### Coupures

- **Sora s'en va, ou ne repond plus pendant 5 secondes :** Kael continue. Sora est repris par son script, un message le
  dit, et l'hebergeur attend un retour.
- **Kael s'en va, ou ne repond plus pendant 5 secondes :** Sora revient au menu avec « La partie est terminee » ou « La
  connexion est perdue ».
- Pendant un chargement de niveau, le delai est celui du chargement.

## Tester vite

- `game.py --heberger Tests` et `game.py --rejoindre 127.0.0.1` vont droit dans la partie.
- `Duo.bat` ouvre les deux fenetres sur le meme PC. On joue dans celle qui a le clavier ; l'autre continue de tourner,
  sans recevoir de touches.
- Deux jeux ouverts sur le meme PC ne doivent pas se gener : chacun a son journal, et les options ne doivent pas etre
  abimees si les deux les enregistrent.

## Decoupage

1. **Deux joueurs dans une partie.** Sora jouable, F2, limite de l'image. Verifiable en solo, sans reseau.
2. **La liaison.** Etat envoye, etat affiche, touches de Sora, lancement par ligne de commande et `Duo.bat`.
3. **Le parcours complet.** Menus, pause, cinematiques, changements de niveau, coupures et retours.

Chaque etape laisse un jeu qui marche et passe tous les tests existants.

## C'est reussi quand

- En solo, on traverse Tests avec Kael puis avec Sora grace a F2.
- Deux fenetres sur un PC, puis deux PC du meme reseau, jouent l'introduction entiere puis s'echappent de la prison.
- Un bloc pousse par Kael est au meme endroit sur les deux ecrans.
- Un saut bref de Sora n'est jamais perdu, meme avec 100 ms de retard simule.
- Fermer brutalement l'une ou l'autre fenetre donne le comportement de « Coupures », et Sora peut revenir.
- Les tests automatiques couvrent : touches separees, etat envoye puis relu a l'identique, appuis brefs, versions
  differentes, message abime, coupure, retour en cours de partie.

## Laisse au constructeur

Forme exacte des messages, decoupage des modules, maniere de capter les sons a transmettre, apparence precise des
ecrans tant qu'ils reprennent les menus existants.

## La suite (idees de Franck, a concevoir separement)

**Kael.** Passif : interagit avec le decor (livres...) et lit ce qui est ecrit.
Chapitre 1 : deplacements, saut, leviers, portes, objets a collectionner.
Chapitre 2 : donne temporairement son energie a un objet qu'il touche, ou vole celle d'un objet electronique pour le
desactiver et regagner de l'energie. Chapitre 3 : a voir.

**Sora.** Passif : voit des glyphes a la place des textes que Kael lit.
Chapitre 1 : deplacement libre (ZQSD), impulsion energetique autour de lui (Espace) pour casser, deplacer de gros objets
et detruire des projectiles.
Chapitre 2 : fusion temporaire avec Kael quand il est proche, qui lui donne un meilleur saut et plus de vitesse ; Sora ne
joue plus jusqu'a ce qu'il ressorte en rappuyant sur E.
