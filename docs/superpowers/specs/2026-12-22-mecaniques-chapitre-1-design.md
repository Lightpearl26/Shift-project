# Chapitre 1 : les mecaniques de Kael et de Sora

Statut : valide par Franck le 2026-12-22. Les decisions marquees **[Franck]** viennent de ses reponses du 2026-12-22 ; celles marquees
**[choix]** sont des choix de conception, a corriger s'ils ne conviennent pas. Toutes les durees et les distances sont
des points de depart, a regler en jouant.

## Intention

Donner a Kael et a Sora de quoi resoudre des enigmes a deux : Kael touche, pousse et lit ; Sora vole, repere et
bouscule. Les passages importants demandent les deux. **[Franck]**

## Objectifs

1. Une enigme se construit entierement dans l'editeur, sans ecrire de code.
2. Chaque mecanique marche en solo (F2) et a deux, sans etre ecrite deux fois.
3. Un niveau d'essai montre chaque mecanique, puis une enigme qui demande les deux joueurs.

## Non-objectifs

- L'energie de Kael et la fusion : chapitre 2.
- Les ennemis, les lance-projectiles et leur destruction par l'impulsion : non retenus pour ce chapitre. **[Franck]**
- Les points de vie, le score, les points de passage. **[Franck]**
- Les vrais niveaux du chapitre 1 et leur histoire : a concevoir avec Franck.
- Un vrai systeme de sauvegarde : seul le carnet est garde d'une partie a l'autre.

## Anti-objectifs

- Un niveau impossible a finir sans que les joueurs puissent le recommencer.
- Un echec que le joueur ne comprend pas : ce qui l'a cause se voit toujours.
- Un indice destine a Sora qui s'affiche chez Kael, ou l'inverse.

## Echouer

**Kael** echoue s'il tombe sous la carte, touche des pics ou est ecrase. Le niveau recommence alors a zero : portes,
blocs, cles et objets d'histoire compris. **[Franck]**

- L'image se fige un court instant sur ce qui l'a touche, puis un fondu rapide : moins de 2 secondes en tout. **[choix]**
- La cinematique de debut n'est pas rejouee. **[choix]**
- « Recommencer le niveau » s'ajoute au menu de pause de Kael, avec une confirmation. **[choix]**
- Comme tout est perdu, les niveaux doivent rester courts : quelques minutes chacun.

**Sora** est assommee si des pics ou un ecrasement la touchent : elle s'eteint 2 secondes, puis reapparait a cote de Kael.
**[Franck]** Pendant ce temps, elle ne bouge pas et n'a pas d'impulsion. Le vide ne lui fait rien, puisqu'elle vole.

## Les dangers

- **Vide :** Kael echoue des qu'il est entierement sous le bas de la carte.
- **Pics :** fixes, poses sur les quatre cotes possibles. Un bloc pose dessus les recouvre, et Kael peut marcher sur le
  bloc. Leur zone dangereuse est un peu plus petite que leur dessin. **[choix]**
- **Ecrasement :** une porte qui se ferme, ou un gros bloc qui tombe ou glisse, coince quelqu'un contre un mur, le sol ou
  un autre objet. Etre seulement pousse n'est pas un ecrasement.

## Les mecanismes

| Mecanisme | Qui | Effet |
|---|---|---|
| Levier | Kael, touche Action | change de position et y reste ; un nouvel appui le remet |
| Levier minute | Kael, touche Action | revient seul apres un delai regle dans l'editeur, 5 secondes au depart |
| Plaque au sol | Kael ou un bloc pese dessus | active tant que quelque chose pese |

- Sora est une lumiere : elle ne pese pas et ne tire pas les leviers. **[choix]** Elle agit en envoyant un bloc sur une
  plaque.
- Un levier minute montre le temps qui reste, avec un tic-tac qui s'accelere. **[choix]**

## Les portes et les cles

- Une porte s'ouvre avec un ou plusieurs mecanismes, ou avec une cle. **[Franck]**
- Avec plusieurs mecanismes, on choisit dans l'editeur : tous a la fois (au depart), ou un seul suffit. **[choix]**
- Une porte a mecanisme se referme des que la condition n'est plus vraie. Un bloc sous la porte la retient ; Kael ou Sora
  dessous sont ecrases. Elle se referme en une demi-seconde environ, pour laisser une chance de passer. **[choix]**
- Une porte a cle s'ouvre avec la touche Action, consomme la cle et reste ouverte.
- Une cle correspond aux portes de la meme couleur. Kael seul la ramasse **[Franck]**, en la touchant. Ses cles
  s'affichent dans un coin de l'image des deux joueurs.
- Une porte fermee arrete aussi Sora. **[choix]**

## L'impulsion de Sora

Espace, tout de suite et tout autour de Sora, puis 8 secondes de recharge. **[Franck]**

| A portee | Effet |
|---|---|
| Kael | propulse a l'oppose de Sora, au sol comme en l'air **[Franck]** |
| Bloc normal ou gros bloc | glisse a l'oppose de Sora **[Franck]** : 4 cases environ, 2 pour un gros |
| Objet fissure | se brise pour de bon |

- **Portee :** 3 cases. Un mur ou une porte fermee arrete l'impulsion. **[choix]**
- **Force :** la meme partout dans la portee, pour que le resultat se devine. **[choix]** Sora sous Kael le lance environ
  deux fois plus haut que son saut. Kael garde un peu de controle en l'air.
- **Blocs :** ils partent a l'oppose de Sora, comme Kael **[Franck, 2026-12-23]**. A peu pres a la meme hauteur, ils
  glissent au sol et tombent au bord d'un vide. De plus bas, ils decollent. De plus haut, le sol les retient : ils
  glissent moins loin, et pas du tout si elle est juste au-dessus. En pleine chute, ils sont devies.
- **Dessin :** un anneau de lumiere montre exactement la portee.
- Une impulsion dans le vide se recharge aussi. Recommencer le niveau la rend prete.
- La recharge ne court pas pendant une cinematique ni une pause.

## Les blocs

- **Normal** (1 case) : Kael le pousse, comme aujourd'hui.
- **Gros** (2 cases de cote) : seule l'impulsion le bouge. Kael peut monter dessus.
- **Fissure** (mur ou caisse) : arrete tout le monde tant qu'il n'est pas brise.

## Les recharges

- Chaque capacite a la sienne. **[Franck]** Elles existent pour les deux personnages, meme si Kael n'en a aucune au
  chapitre 1.
- Une icone par capacite, dans un coin, se remplit pendant la recharge et brille quand elle est prete. **[Franck]**
- Chaque joueur voit les icones de son personnage ; en solo, celles du personnage dirige. **[choix]**

## Lire

- **Kael** appuie sur Action devant un livre, une affiche ou une gravure : le texte s'ouvre. Il ne bouge pas tant qu'il
  lit. Le reste du niveau continue. **[choix]**
- **Sora** voit au meme moment des glyphes a la place du texte, dans un petit panneau qui ne l'empeche pas de voler.
  Certains textes ont un indice, ecrit dans l'editeur, qui apparait parmi les glyphes pour elle seule. **[Franck]**
- Sora peut aussi regarder un texte seule avec Action : elle voit les glyphes et l'indice, jamais le texte. **[choix]**
- Le PC de Sora ne recoit que les glyphes et l'indice : le texte de Kael ne lui est pas envoye. L'indice ne s'affiche pas
  chez Kael.
- Un meme texte donne toujours les memes glyphes, mais ils ne se dechiffrent pas. **[choix]**
- En solo, F2 permet de verifier les deux versions.

## Le carnet

- Les objets a collectionner racontent l'histoire. **[Franck]** Kael seul les ramasse **[Franck]** ; chacun a un titre et
  un texte.
- Ils sont gardes pour de bon quand le niveau est termine ; avant cela, un echec les fait perdre. **[choix]**
- « Carnet » s'ajoute au menu de pause et montre les textes trouves et le nombre de ceux qui manquent. Le carnet de
  Sora montre des glyphes. **[choix]**
- Le carnet est garde sur le PC de Kael.

## Finir un niveau

Rien ne termine un niveau aujourd'hui. Une **sortie** s'ajoute : Kael l'atteint, et le niveau suivant, choisi dans
l'editeur, commence pour les deux. Sora n'a pas besoin d'etre a cote. **[choix]** Sans niveau suivant, la partie revient au
menu principal.

## Dans l'editeur

- De nouvelles entites a poser : levier, levier minute, plaque, porte, cle, pics, gros bloc, objet fissure, texte, objet
  d'histoire, sortie.
- Leurs reglages sont en francais, dans le panneau des entites : delai, couleur, texte, indice, niveau suivant.
- Pour relier une porte, on la choisit puis on clique ses mecanismes. Un trait les relie quand l'un d'eux est choisi.
- Les verifications signalent : une porte que rien n'ouvre, un mecanisme relie a rien, une porte a cle sans cle de sa
  couleur, un texte vide, une sortie vers un niveau absent.
- L'editeur ne peut pas prouver qu'une enigme a une solution, ni qu'elle demande les deux joueurs.

## Approches

### Construire les mecanismes

| Approche | Avantages | Couts |
|---|---|---|
| **Scripts d'entites et commandes generales** (retenue, **[Franck]**) | chaque mecanisme se lit et se change dans l'editeur ; les commandes servent a d'autres entites | quelques commandes et conditions de plus dans le langage |
| Entites toutes faites, un composant par mecanisme | on pose, on relie, ca marche ; l'editeur peut verifier | de nouveaux composants et de nouveaux ecrans dans l'editeur |
| Cinematiques qui changent des cases | existe deja pour les barreaux | arrete le jeu a chaque porte ; ne sait pas refermer |

Un composant n'est cree que s'il est necessaire et plus pertinent qu'un script **[Franck]**. Il n'y en a qu'un ici,
`Slide` : ce qui coulisse change de taille a chaque instant et peut ecraser. Leviers, plaques, portes et cles sont des
modeles de scripts, regles par leurs reglages : on les pose et on les relie sans ecrire d'actions.

### Teleporter

Une commande generale met le joueur, ou l'entite elle-meme, a un endroit du niveau. Le joueur peut aussi aller dans un
autre niveau, a un endroit choisi ou a son depart. **[Franck]**

- Si la place est prise, c'est la plus proche qui est libre. Sora suit Kael, et l'image ne glisse pas d'un endroit a
  l'autre. **[choix]**
- Recommencer ramene a l'endroit d'arrivee, sans la cinematique d'ouverture. **[choix]**
- L'editeur signale un niveau absent. **[choix]**

### Portes

Une porte est une entite qui bloque, pas des cases du decor : elle glisse, peut ecraser et garde son nom. En contrepartie,
les chemins des entites dirigees par script ne la connaissent pas : elles butent contre une porte fermee, comme elles
butent deja contre un bloc.

## Ce que le constructeur doit savoir

- L'action `push_block` remet a zero la vitesse d'un bloc que personne ne touche : elle arreterait net un bloc envoye par
  l'impulsion. De plus, tout ce qui touche un bloc le pousse, pas seulement Kael.
- Sora traverse les entites aujourd'hui (`PHASABLE`) : les portes et les objets fissures doivent l'arreter quand meme.
- Les collisions entre entites poussent vers le cote le plus proche : l'ecrasement se decide avant cette correction.
- `JUMP` est la touche Espace de Sora ; elle comprend aussi « haut » au clavier, qui la fait monter. L'impulsion doit donc
  avoir sa propre action, reglable dans les options : Espace au clavier, X a la manette, car A y sert deja a Action.
- La pause n'est pas encore partagee a deux (etape 3 du jeu a deux). « Recommencer » et « Carnet » marchent sans elle,
  mais le jeu ne s'arrete pas pour l'autre joueur tant qu'elle n'est pas faite.
- L'etat envoye a Sora doit gagner : mecanismes et portes, objets ramasses ou brises, cles, recharge, Sora assommee,
  anneau de l'impulsion, glyphes. La version du protocole change.
- Le PC de Kael decide de tout, comme aujourd'hui. L'anneau apparait donc chez Sora avec son retard habituel, d'environ
  0,1 seconde.

## Decoupage

1. **Echouer et recommencer.** Vide, pics, Sora assommee, menu de pause, sortie.
2. **L'impulsion.** Recharge et icone, Kael propulse, blocs, gros blocs, objets fissures, ecrasement par un bloc.
3. **Les mecanismes.** Leviers, plaques, portes, cles, liens dans l'editeur, ecrasement par une porte.
4. **Lire.** Textes, glyphes, indices, objets d'histoire, carnet.

Chaque etape ajoute sa partie au niveau d'essai « Mecaniques », marche en solo et a deux, et passe tous les tests. Les
dessins et les sons sont provisoires, comme ceux de l'introduction.

## C'est reussi quand

- Dans « Mecaniques », Kael atteint la sortie avec l'aide de Sora, et n'y arrive pas sans elle.
- Les deux ecrans montrent la meme porte, le meme bloc et le meme levier apres chaque action.
- Un echec ramene les deux joueurs au depart en moins de 2 secondes, sans rejouer la cinematique.
- L'indice d'un texte se voit chez Sora et jamais chez Kael.
- Franck construit une enigme avec une plaque, une porte et un gros bloc sans quitter l'editeur.
- Les tests automatiques couvrent : chaque facon d'echouer, la portee et la recharge de l'impulsion, les murs qui
  l'arretent, chaque mecanisme, les portes a plusieurs mecanismes, un bloc qui retient une porte, le texte absent des
  messages envoyes a Sora, le carnet garde seulement a la fin du niveau.

## Laisse au constructeur

Noms des composants, decoupage des modules, forme des messages, dessin des icones et des glyphes, reglages fins des
forces et des durees.
