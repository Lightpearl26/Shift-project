# Completer les entites : image, etats, signaux, dangers et creations

Statut : valide par Franck le 2026-12-24. Les decisions marquees **[Franck]** viennent de ses reponses du 2026-12-24 ; celles
marquees **[choix]** sont des choix de conception, a corriger s'ils ne conviennent pas. Les nombres sont des points de
depart, a regler en jouant.

## Intention

Donner aux scripts d'entites de quoi faire des entites vivantes : passages secrets, illusions, pieges, mecanismes qui en
commandent d'autres, projectiles. Tout se fait dans l'editeur, sans ecrire de code. **[choix : lecture de la demande]**

## Objectifs

1. Un script change l'image de son entite, la rend invisible, et change ses etats et ses proprietes. **[Franck]**
2. Une entite agit sur les autres par des signaux. **[Franck]**
3. Une entite disparue peut reapparaitre. **[Franck]**
4. Une entite devient dangereuse ou inoffensive, et peut en creer ou en lancer d'autres. **[Franck]**
5. Les petits plus : se tourner vers le joueur, changer de vitesse, tirer au hasard, partager une variable. **[Franck]**
6. Dans l'editeur, deux blocs differents n'ont jamais le meme nom, et chaque nom dit ce que fait le bloc. **[Franck]**
7. Un niveau d'essai general mene a tous les niveaux d'essai. **[Franck]**

## Non-objectifs

- Points de vie, score. Kael touche recommence le niveau, comme avec les pics.
- La destruction des projectiles par l'impulsion de Sora, et les vrais ennemis du jeu.
- Envoyer un signal a une seule entite, ou depuis une cinematique.
- Changer l'image de Kael ou de Sora.
- Garder une variable partagee d'un niveau a l'autre.

## Anti-objectifs

- Une action qui ne fait rien sans que l'editeur le dise.
- Kael, Sora ou un bloc coinces dans une entite qui redevient solide.
- Un niveau existant qui se joue autrement qu'avant.
- Les deux ecrans du jeu a deux qui montrent autre chose.

## L'image

| Bloc | Effet |
|---|---|
| Prendre l'image {image} | montre une autre image du projet, a partir de son apparence habituelle |
| Ne plus avoir d'image | rien n'est dessine |
| Reprendre l'image du depart | celle que l'entite avait au debut du niveau |

- « Aucune », deja proposee dans l'editeur, ne montre plus rien en jeu. Aujourd'hui, le jeu dessine un rectangle de
  couleur. L'editeur garde un cadre pour pouvoir selectionner l'entite. **[choix]**
- La flaque et la fuite, qui se dessinent elles-memes, ne changent pas.
- Changer d'image ne change pas la taille du corps. **[choix]**
- « Prendre l'apparence » s'applique a l'image du moment.
- Pendant une cinematique qui change l'image, c'est elle qui decide ; ensuite, l'entite reprend celle de son script.

## Invisible, disparue

| | Invisible | Disparue |
|---|---|---|
| Dessinee, eclaire, fait de l'ombre | non | non |
| Solide, dangereuse, pese sur une plaque | comme avant | non |
| Son script | continue | finit la situation en cours, puis n'ecoute que les signaux |
| Bloc pour revenir | Redevenir visible | Reapparaitre |

- Une entite invisible qui repond a Action montre toujours son signe : sinon personne ne la trouverait. **[choix]**
- « Disparaitre, attendre 3 secondes, reapparaitre » marche dans une seule situation : une fois disparue, l'entite va au
  bout de ses actions, meme si la condition n'est plus vraie. Une situation qui attend un signal peut l'interrompre.
  **[choix]**
- Marcher, sauter ou coulisser ne fait rien pendant qu'elle a disparu : l'action est passee. **[choix]**
- Ce que l'impulsion a brise, et ce qu'une cinematique a cache, n'entend pas les signaux. **[choix]**
- Une entite solide attend que la place soit libre pour reapparaitre. Kael, Sora et les blocs comptent. **[choix]**

## Proprietes et etats

| Bloc | Effet |
|---|---|
| Se laisser traverser : {oui, non} | les autres passent au travers, ou non |
| Flotter : {oui, non} | son poids ne la fait plus tomber, et l'air ne la freine plus |

- Conditions : « on peut me traverser », « je flotte ».
- Avec « non », la premiere action attend que personne ne soit dans l'entite. **[choix]**
- Une porte qui se laisse traverser laisse aussi passer Sora, l'impulsion et la lumiere.
- Dans le panneau d'une entite et d'un type, deux cases : « Se laisse traverser » et « Flotte ».
- La liste des etats ne propose plus `SLOWED`, `SHIELDED`, `HURTED` ni `INVISIBLE`, qui n'ont aucun effet. Un script qui
  les utilise reste lisible, et l'editeur le signale. **[choix]**
- L'editeur signale un etat demande a une entite qui n'en a pas : leviers, portes, cles, pics. **[choix]**

## Les signaux

- « Envoyer le signal {nom} » s'adresse a toutes les entites du niveau, sauf celle qui l'envoie. **[choix]**
- « je recois le signal {nom} » est une condition de situation. Elle devient vraie a la reception et le reste jusqu'a la
  fin des actions de la situation, comme la touche Action.
- Tous l'entendent au meme instant, au pas de jeu suivant, quel que soit l'ordre des entites. **[choix]**
- La premiere situation vraie gagne toujours. Un signal recu pendant qu'une situation placee plus haut est en cours est
  perdu. Le meme signal, recu pendant ses propres actions, ne les recommence pas. **[choix]**
- Une entite tenue par une cinematique entend les signaux quand la cinematique la rend. **[choix]**
- Dans un « Si », la condition est toujours fausse, comme celle de la touche Action : l'editeur ne l'y propose pas.
- Le nom est un mot sans espace. Il peut etre un reglage : deux leviers du meme modele envoient alors deux signaux.
- L'editeur propose les noms deja utilises dans le niveau. Il signale un signal que personne n'attend, un signal attendu
  que personne n'envoie, et une situation qui attend un signal sous une situation « toujours ».

Exemple, un passage secret :

```
Levier            Quand le joueur appuie sur Action pres de moi
                      Envoyer le signal ouvre
Mur secret        Quand je recois le signal ouvre
                      Devenir invisible
                      Se laisser traverser : oui
```

## Dangers

- « Devenir dangereux » et « Devenir inoffensif ». Meme regle que les pics : Kael recommence, Sora est assommee.
- Une entite dangereuse et solide blesse des qu'on la touche, meme sur le dessus : personne ne peut entrer dedans.
  Une entite qui se laisse traverser blesse quand on entre dedans. **[choix]**
- Les pics gardent leur zone, un peu plus petite que leur dessin.
- Une entite invisible qui fait echouer Kael se montre pendant l'instant ou l'image se fige. **[choix]**

## Creer et lancer

| Bloc | Effet |
|---|---|
| Creer {type} en {endroit} | l'entite apparait a cet endroit, ou au plus pres s'il est pris |
| Creer {type} a ma place | elle apparait au centre de celle qui la cree |
| Lancer {type} vers {direction} a {vitesse} | elle part du bord de celle qui la lance |

- Directions : gauche, droite, haut, bas, devant moi, le joueur (en ligne droite, la ou il est a cet instant).
- Le type est l'un de ceux du projet, sauf Kael et Sora. L'entite creee a l'image et le comportement de son type, avec les
  valeurs de depart de ses reglages. Elle recoit les signaux, mais n'a pas de nom : ni porte ni cinematique ne la designe.
- Une entite lancee qui flotte va tout droit a la meme vitesse ; sinon, elle retombe.
- Lancer contre un mur ne cree rien.
- 32 entites creees au plus, en meme temps, dans un niveau. Au-dela, rien n'est cree et le journal le dit. **[choix]**
- Une entite creee est supprimee quand elle disparait et que sa situation est finie, ou quand elle sort de la carte.
  **[choix]**
- Nouvelle condition, « quelque chose m'arrete » : un mur, une porte, un bloc ou une autre entite solide.
- Un type « Projectile » est livre pret a poser : il flotte, blesse, et disparait des que quelque chose l'arrete. Un
  modele de comportement « Lanceur » tire a intervalle regulier. Dessins et sons provisoires. **[choix]**

## Petits plus

| Bloc | Effet |
|---|---|
| Se tourner vers le joueur | l'entite, et son image, regardent vers lui |
| Aller a {pourcentage} de ma vitesse | marche ou vol, de 10 a 300 % de la vitesse du type ; 100 % pour la reprendre |
| Retenir {nom} = un nombre au hasard de {a} a {b} | nombre entier, les deux bouts compris |
| Partager {nom} = {valeur} | comme « Retenir », mais toutes les entites du niveau la lisent |

- Condition : « la variable partagee {nom} {comparaison} {valeur} ». Fausse tant que personne n'a donne de valeur.
- Il n'y a pas de condition « une chance sur » : relue a chaque instant, elle changerait sans cesse. **[choix]**

## Recommencer et changer de niveau

Tout ce qui precede revient a son etat du depart : image, visibilite, proprietes, danger, vitesse, variables partagees,
signaux en attente. Les entites creees sont oubliees.

## Les noms des blocs

La liste de l'editeur montre une phrase dont les valeurs sont remplacees par « … ». Deux conditions s'y lisent donc
« … … … » : une variable retenue, et une valeur interne du moteur. Chaque bloc recoit un **titre** pour les listes, en
plus de sa phrase, qui reste affichee une fois le bloc pose et rempli. **[choix]** Sans titre, la phrase sert encore.

| Aujourd'hui dans la liste | Titre | Phrase une fois rempli |
|---|---|---|
| … … … (Memoire) | Comparer une variable retenue | ma variable {nom} {comparaison} {valeur} |
| … … … (Avance) | Comparer une valeur interne du moteur | la valeur interne {chemin} {comparaison} {valeur} |
| … ces mecanismes actifs : … | Plusieurs mecanismes sont actifs | inchangee |
| je touche … | Je touche un mur, le sol ou le plafond | inchangee |
| possede … | J'ai un composant du moteur | j'ai le composant {nom} |
| l'etat … est actif | Je suis dans un etat | inchangee |
| Devenir … | Devenir actif ou inactif | inchangee |
| … l'etat … | Ajouter ou retirer un etat | inchangee |
| Retenir … = … | Retenir une variable | inchangee |
| Coulisser pour … | S'ouvrir ou se refermer en coulissant | inchangee |
| Donner au joueur l'objet … … | Donner un objet au joueur | inchangee |
| Reprendre au joueur l'objet … … | Reprendre un objet au joueur | inchangee |
| le joueur a l'objet … … | Le joueur a un objet | inchangee |
| Mettre dans le carnet … : … | Ajouter une page au carnet | inchangee |
| Teleporter … dans …, en … | Teleporter le joueur ou moi | inchangee |
| Reprendre a l'action … | Revenir a une autre action | inchangee |

Un test refuse deux titres identiques dans une meme liste, et un titre qui ne contient que des valeurs. Les fichiers des
scripts ne changent pas : seuls les noms affiches changent.

## Le niveau d'essai general

Un niveau « Essais », une seule salle qui tient dans l'image. Chaque niveau y a un levier, et son nom ecrit dans le
decor au-dessus : on choisit sans rien ouvrir. **[Franck]**

```
  Introduction   Limites   Mecaniques   Lumiere   Entites
     levier      levier      levier      levier    levier     Sortie (menu)
```

- Les noms se lisent d'un coup d'oeil, chez Kael comme chez Sora. Le signe de la touche Action ne les cache pas.
- Ils viennent d'une commande generale, « Afficher {texte} au-dessus de moi », utile a toute entite. Un texte vide
  l'enleve. Le texte reste lisible dans le noir. **[choix]**
- Tirer un levier envoie Kael, et Sora avec lui, au depart du niveau.
- Chaque niveau d'essai recoit pres de son depart un levier dont le texte dit « Retour aux essais ».
  C'est le seul ajout aux niveaux existants. **[choix]**
- La sortie de « Limites » et celle de « Entites » ramenent a « Essais ». Celle de « Mecaniques » ne change pas : on y
  arrive aussi depuis l'introduction, et elle termine le jeu. **[choix]**
- « Lancer le test » ouvre « Essais » au lieu de « Limites » : `LEVEL_TEST_NAME`, un reglage de Franck. **[choix]**
- Un echec recommence l'essai en cours, sans repasser par « Essais ».
- Le levier est un nouveau modele de comportement, « Levier qui mene a un niveau », dont les
  reglages sont le niveau et le nom affiche. Pour brancher un futur essai : poser un levier et choisir le niveau, dans
  l'editeur.
- « Introduction » a son levier **[choix]**, mais ne recoit pas de levier « retour » : elle mene a « Mecaniques », qui en
  a un.
- « Entites » n'est branche qu'a l'etape 2, quand il existe.

## Approches

### Agir sur une autre entite

| Approche | Avantages | Couts |
|---|---|---|
| **Signaux** (retenue, **[Franck]**) | un signal touche plusieurs entites ; chacune decide de sa reaction | un script des deux cotes ; une entite disparue doit rester a l'ecoute |
| Un bloc « Avec {entite} » | un seul bloc, un seul script | les actions qui durent y sont interdites |
| « Qui ? » dans chaque action | chaque phrase se lit seule | a ajouter partout, et a repeter |

### Invisible

| Approche | Avantages | Couts |
|---|---|---|
| **A part de l'image et des etats** (retenue, **[choix]**) | marche pour toutes les entites ; l'image et l'apparence restent | une donnee de plus par entite |
| L'etat `INVISIBLE` | existe deja | leviers, portes et cles n'ont pas d'etats |

## Ce que le constructeur doit savoir

- `game_libs/config.py` contient des reglages de Franck : n'y changer que `LEVEL_TEST_NAME`.
- Preferer les commandes generales ; aucun nouveau composant n'est necessaire. `Danger` existe deja.
- Aucun accent dans le projet. Un jeu deja ouvert garde l'ancien code : regarder si `game.py` tourne, et le dire.
- `engine.absent` sert a la fois a `vanish`, a l'impulsion et aux cinematiques : il faut savoir qui a disparu par son script.
- `ai_system` parcourt les entites en direct : une entite creee par un script n'est ajoutee qu'apres ce parcours.
- `perils.in_danger` teste des corps qui se chevauchent : une entite solide n'en chevauche jamais un autre.
- `perils.shut`, `pulse._clear` et `scenery.bodies` regardent les portes sans demander si on peut les traverser.
- `physics.fly` impose sa vitesse a ce qui vole : lancer un tel type n'a pas de sens, l'editeur le signale.
- Un projectile a une masse sans etre un bloc : il ne doit pas peser sur une plaque.
- Les graphes de deplacement dependent de la vitesse de marche. Preparer au chargement ceux des vitesses ecrites dans les
  scripts et ceux des types qu'ils peuvent creer. Faire de meme pour les images, sur les deux PC.
- `net/state.py` associe les entites par leur rang et n'accepte que `Acolyte` parmi celles creees. Il faut y ajouter les
  autres types, les suppressions et l'invisibilite, garder les limites et les controles sur ce qui arrive, et changer
  `VERSION`. Les deux PC doivent avoir la meme version du jeu.
- Une valeur venue d'un reglage (`$nom`) est verifiee par l'editeur avec la valeur de chaque entite. Il faut un type de
  reglage pour une image, un signal et un type d'entite.
- L'editeur signale aussi une image ou un type introuvable, une apparence absente des images que le script peut prendre, et
  une action que l'entite ne peut pas faire : se tourner sans direction, changer de vitesse sans marcher ni voler.

## Decoupage

1. **Noms des blocs et niveau « Essais »**, avec les quatre niveaux qui existent. Utile tout de suite.
2. **Image, invisible, proprietes, etats, signaux, reapparaitre, petits plus.**
3. **Dangers, creer, lancer**, avec « Projectile » et « Lanceur ».

Chaque etape marche en solo et a deux, et passe tous les tests. Le niveau d'essai « Entites » recoit une salle par
nouveaute, aux etapes 2 et 3.

## C'est reussi quand

- Franck fait un passage secret ouvert par un levier, sans quitter l'editeur.
- Un signal fait reagir trois entites au meme instant, dont une disparue qui reapparait.
- Une entite ne redevient solide qu'une fois Kael sorti.
- Un lanceur tire, le projectile s'arrete sur un mur, une porte et un bloc, fait echouer Kael et assomme Sora.
- Apres dix minutes de tir, le nombre d'entites et la vitesse du jeu n'ont pas bouge.
- Les deux ecrans montrent la meme image, la meme invisibilite et les memes projectiles.
- Recommencer le niveau remet tout comme au depart.
- Depuis « Essais », on va dans chaque essai et on en revient, seul et a deux, sans passer par le menu.
- Aucun bloc de l'editeur ne s'appelle « … … … ».
- Les tests existants passent, et chaque regle ci-dessus a le sien.

## Laisse au constructeur

Noms des commandes dans les fichiers, decoupage des modules, forme des messages, categories de la liste, dessins et sons
provisoires, cadence et vitesse de depart du lanceur.
