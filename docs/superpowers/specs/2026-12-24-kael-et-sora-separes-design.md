# Kael et Sora, deux mondes dans un meme niveau

Statut : valide par Franck le 2026-12-24. Les decisions marquees **[Franck]** viennent de ses reponses du 2026-12-24 ; celles
marquees **[choix]** sont des choix de conception, a corriger s'ils ne conviennent pas. Les durees et les distances sont
des points de depart, a regler en jouant.

## Intention

Separer totalement ce que le niveau fait a Kael et ce qu'il fait a Sora : dangers, murs, creatures. **[Franck]** Chacun
ouvre la voie a l'autre la ou il ne peut pas aller, et il faut se parler pour y arriver. **[Franck]**

## Objectifs

1. Un danger, un mur ou une creature concerne Kael, Sora ou les deux. **[Franck]**
2. Chacun de ces objets est visible par Kael, par Sora ou par les deux. **[Franck]**
3. Une creature choisit a qui elle s'interesse, et se comporte autrement avec l'un et avec l'autre. **[Franck]**
4. Sora fige une creature avec un nouveau sort ; Kael en neutralise avec la touche Action. **[Franck]**
5. Tout se regle dans l'editeur, sans ecrire de code.

## Non-objectifs

- Un sort pour Kael : Action lui suffit ici. **[Franck]**
- Points de vie, score, creatures que l'on tue.
- Les vraies creatures du jeu, leur histoire et leurs dessins : ce document donne de quoi les faire.
- Des objets a ramasser par Sora : cles et objets d'histoire restent a Kael.

## Anti-objectifs

- Un niveau existant qui se joue autrement qu'avant.
- Un echec que le joueur ne comprend pas.
- Un objet cache que l'ombre, la lumiere ou un signe trahit.
- Un niveau impossible a essayer seul.

## Pour qui, et vu par qui

Trois reglages separes, chacun avec « Kael et Sora », « Kael » ou « Sora » :

| Reglage | Se trouve sur | Effet |
|---|---|---|
| Blesse | ce qui est dangereux | seul celui-la echoue ou est assomme |
| Arrete | ce qui est solide | l'autre passe au travers |
| Visible par | toutes les entites | l'autre ne voit rien a cet endroit |

- Au depart, « Blesse » et « Visible par » valent « Kael et Sora ». « Arrete » a une valeur de plus, « Comme d'habitude » :
  Sora traverse les blocs, les portes et les objets fissures arretent les deux. **[choix]**
- Rien a l'ecran ne dit qui un objet concerne. **[Franck]**
- Les consequences ne changent pas : Kael recommence le niveau, Sora est assommee 2 secondes. **[choix]**
- Un objet n'ecrase que ceux qu'il arrete. **[choix]**
- Un script peut changer les trois reglages en cours de jeu.
- « Devenir invisible » l'emporte sur « Visible par » : plus personne ne voit l'entite.

### Ce qui est cache

- Pour celui qui ne le voit pas, un objet n'a ni image, ni ombre, ni lumiere, ni signe de la touche Action. **[choix]**
- Ses sons s'entendent chez les deux : c'est un indice. **[choix]**
- Un danger cache qui touche quelqu'un se montre a lui : pendant l'instant ou l'image se fige pour Kael, pendant qu'elle est
  assommee pour Sora. **[choix]**
- Seul, F2 change aussi de vue : on voit ce que voit le personnage dirige. **[choix]**
- Le PC de chaque joueur connait les objets caches et ne les dessine pas. Un tricheur pourrait les trouver. **[choix]**

## Les murs

Deux sortes. **[Franck]**

**Cases du decor**, pour les grandes zones. Une case du jeu de cases porte les reglages « Arrete » et « Visible par ». On la
peint comme les autres. Elle ne bouge pas et ne reagit a rien.

**Murs speciaux**, des entites. Ils peuvent coulisser, disparaitre, reagir a un signal et changer de reglage.

| Ce qui avance | Est arrete par |
|---|---|
| Kael, les blocs, les creatures qui marchent | les murs de Kael **[choix]** |
| Sora, son impulsion, son sort, les creatures qui volent | les murs de Sora **[choix]** |

- Kael lance par l'impulsion est arrete par les murs de Kael, pas par ceux de Sora.
- Un mur qui redevient solide attend que ceux qu'il arrete soient sortis.
- Sora qui revient a cote de Kael apparait a une place libre pour elle.
- Pour qui le voit, un mur reserve a l'un des deux arrete la lumiere comme un autre : rien ne le trahit. **[choix]**

## Les creatures

### A qui elles s'interessent

Dans les blocs qui parlent du joueur, on choisit : **Kael** (au depart), **Sora**, ou **le plus proche**.

| Blocs concernes | Restent a Kael |
|---|---|
| distance, je le vois, il me touche, aller vers lui, se tourner vers lui, lancer vers lui | touche Action, objets, lecture, carnet, teleporter |

- Un comportement different pour chacun s'ecrit avec deux situations : « Kael est a moins de 5 cases », « Sora est a moins
  de 5 cases ». La premiere vraie gagne, comme toujours.
- « Le plus proche » est choisi au debut de chaque action et garde jusqu'a sa fin : la creature n'hesite pas entre les
  deux. Sora assommee ou absente ne compte pas. **[choix]**
- « Je le vois » : seuls les murs qui arretent aussi la creature la genent. **[choix]**
- Une creature qui marche vers Sora va le plus pres possible sous elle.
- Une creature s'interesse a quelqu'un meme s'il ne la voit pas.

### Le sort de Sora

| Regle | Valeur |
|---|---|
| Touche | Sort : F au clavier, B a la manette, reglable dans les options **[choix]** |
| Cible | la creature la plus proche, a 2 cases au plus, sans mur de Sora entre elles **[choix]** |
| Duree | 4 secondes **[choix]** |
| Recharge | 8 secondes, a part de celle de l'impulsion **[choix]** |

- La creature figee ne bouge plus, meme en l'air, et son script s'arrete. Il reprend ou il en etait. **[choix]**
- Elle reste dangereuse pour ceux qu'elle blesse. **[Franck]** Kael doit la contourner.
- Une creature mauvaise pour Sora la blesse avant le sort si elle s'approche trop : a elle de garder ses distances.
- Le sort se recharge aussi quand il ne touche rien. Sinon, il dirait a Sora qu'une creature cachee est la. **[choix]**
- Une creature figee se voit : elle prend une teinte de glace, pour ceux qui la voient. Elle tremble pendant la derniere
  seconde. **[choix]**
- Au depart, le sort agit sur ce qui marche ou vole, sauf Kael et Sora. Une case « Peut etre figee » change cela pour un type
  ou une entite. **[choix]**
- Une icone montre la recharge, a cote de celle de l'impulsion.

### Kael et la touche Action

- Kael neutralise une creature avec Action, sans recharge, comme on tire un levier. **[Franck]** Il doit en etre a 1 case.
  **[choix]**
- C'est le script de la creature qui le permet, avec les blocs prevus par « Completer les entites » : quand le joueur appuie
  sur Action, devenir inoffensif, attendre, redevenir dangereux. Aucun nouveau bloc n'est necessaire.
- Le modele livre la calme 4 secondes. Un autre script peut la calmer pour de bon. **[choix]**
- Si la creature n'est visible que par Sora, aucun signe ne s'affiche chez Kael : Sora doit le guider. Action marche quand
  meme. Une entite devenue invisible pour les deux garde son signe, comme prevu par « Completer les entites ». **[choix]**

### Modeles livres

- « Ombre » : cherche Kael, le blesse, ignore Sora. Sora la fige.
- « Mange-lumiere » : vole vers Sora, la blesse, ignore Kael. Kael la calme.
- « Pics de Kael » et « Pics de Sora », « Mur de Kael » et « Mur de Sora », visibles par les deux au depart.

Noms, dessins et sons provisoires. **[choix]**

## Dans l'editeur

- Les trois reglages apparaissent dans le panneau d'une entite et de son type, seulement quand ils ont un sens.
- L'editeur montre tout, avec une petite marque K ou S sur ce qui ne concerne ou ne montre qu'a l'un des deux.
- Un bouton « Vue » passe de tout a Kael, puis a Sora.
- Les verifications signalent : un danger ou un mur reserve a Sora, ou visible par elle seule, dans un niveau ou elle est
  absente ; un type qui peut etre fige sans bouger ni avoir de script.
- L'editeur ne peut pas prouver qu'un niveau est faisable, ni que les joueurs ont de quoi deviner.

## Approches

### Separer Kael et Sora

| Approche | Avantages | Couts |
|---|---|---|
| **Un reglage « pour qui » sur chaque objet** (retenue, **[Franck]**) | vaut pour les pics, les murs et les creatures ; un script peut le changer | plus de reglages dans l'editeur |
| Deux versions de chaque objet | tres simple a poser | la liste double ; rien de souple pour les creatures |

Les modeles livres gardent la simplicite de la seconde.

### Qui voit

| Approche | Avantages | Couts |
|---|---|---|
| **Un reglage par objet** (retenue, **[Franck]**) | chaque enigme choisit | a penser pour chaque niveau |
| Une couleur par personnage | toujours clair | plus besoin de se parler |

## Ce que le constructeur doit savoir

- Ce travail vient **apres** les trois etapes de « Completer les entites » : il reprend ses dangers, ses signaux, « Se
  laisser traverser », « Devenir invisible » et ses titres de blocs. Il touche aux memes fichiers.
- Il revient sur deux points du chapitre 1 : les creatures n'y etaient pas retenues, et tout ce qui est solide y arretait
  les deux de la meme facon.
- Aucun nouveau composant n'est a prevoir : `Danger` peut dire qui il blesse, et `Properties` le reste.
- `perils.in_danger` et `perils.shut` ne savent pas pour qui on demande. `partner.beside_hero` et `teleport` s'en servent.
- `Tilemap.colliderect`, `free_steps`, `touch` et `line_is_clear` ne savent pas qui avance. Les appels de `physics`,
  `pushes`, `pulse`, `navigation`, `cinematic.stage` et `scenery` doivent le dire.
- Les graphes de deplacement dependent des murs : ceux des creatures qui marchent suivent les murs de Kael.
- Sora est `PHASABLE` : seuls `Slide` et `Cracked` l'arretent. Le reglage « Arrete » doit s'ajouter a cette regle, sans
  changer les entites qui ne l'ont pas choisi.
- `pushes.follow` et `pushes.solid_at` regardent aussi ce qui est solide : penser a Kael qui pousse un bloc vers un mur de
  Sora. Le bloc et lui passent.
- `scenery.bodies` et la carte de la lumiere trahiraient un objet cache. Le reflet des flaques se fait apres : il suit.
- `SPELL` existe deja dans les touches et les messages, mais pas dans celles de Sora. `B` a la manette y est libre : le
  verifier dans les options.
- `engine.held` sert deja aux cinematiques et a Sora assommee : une creature figee ne doit pas etre rendue par l'une d'elles.
- Le PC de Kael decide de tout. Il faut envoyer a Sora : reglages changes en jeu, creatures figees et leur temps, recharge du
  sort, danger a montrer. `VERSION` change ; les deux PC doivent avoir la meme version du jeu.
- `game_libs/config.py` contient des reglages de Franck : y ajouter les nouvelles valeurs, ne rien changer d'autre.
- Aucun accent dans le projet.

## Decoupage

1. **Pour qui, et vu par qui**, pour les entites : dangers, murs speciaux, visibilite, F2, reseau, editeur.
2. **Les cases du decor** reservees a l'un des deux.
3. **Les creatures** : a qui elles s'interessent, le sort de Sora, Action, les modeles.

Chaque etape marche en solo et a deux, et passe tous les tests. Un niveau d'essai « Deux mondes », branche dans « Essais »,
recoit une salle par nouveaute.

## C'est reussi quand

- Des pics de Kael, visibles par Sora seule, font echouer Kael et laissent passer Sora ; l'echec les montre a Kael.
- Un meme couloir a un mur que seul Kael traverse et un autre que seule Sora traverse.
- L'image de Kael est la meme, au pixel pres, avec et sans un objet qu'il ne voit pas.
- Une creature poursuit Kael et fuit Sora, sans quitter l'editeur pour l'ecrire.
- Sora fige l'Ombre, Kael la contourne ; Kael calme le Mange-lumiere, Sora passe.
- Seul, avec F2, on finit « Deux mondes ».
- Les niveaux existants se jouent comme avant, et leurs tests passent sans changement.

## Laisse au constructeur

Noms dans les fichiers, decoupage des modules, forme des messages, dessin du sort et des marques de l'editeur, vitesses des
modeles.
