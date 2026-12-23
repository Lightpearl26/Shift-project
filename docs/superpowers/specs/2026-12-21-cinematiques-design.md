# Cinematiques et dialogues a choix

Statut : valide par Franck le 2026-12-21 ; etapes 1 a 3 faites le 2026-12-22. Les decisions marquees **[Franck]** ont ete prises par Franck ; celles marquees
**[choix]** sont des choix de conception, valides avec le document. Suite de
`2026-12-21-editeur-niveaux-design.md` (etape 4).

## Intention

Raconter l'histoire de Shift avec des scenes creees dans l'editeur, sans programmer. Scene de reference **[Franck]** :

> Le joueur est enferme derriere des barreaux. Le joueur 2 vient l'aider et le delivre apres un court dialogue, puis
> ils entrent en jeu pour s'echapper de la prison.

## Objectifs

1. Cette scene se cree entierement dans l'editeur et se joue dans le jeu.
2. Tout element du jeu se controle sur une ligne de temps, avec des points cles, camera comprise. **[Franck]**
3. Pendant une cinematique, le joueur ne fait qu'une chose : le dialogue. **[Franck]**
4. Les dialogues a choix deviennent jouables, pendant une cinematique seulement. **[Franck]**
5. Ce que montre l'editeur a un instant est ce que le jeu montrera a cet instant, pour tout ce qui a une piste.

## Non-objectifs

- **Joueur 2 jouable :** viendra avec le multijoueur. **[Franck]** D'ici la, l'acolyte est une entite dirigee par son
  script. « Rendre la main » la rend a tout ce qui est jouable, donc a lui aussi le jour venu.
- **Sauvegarde de partie :** une reponse ne change que la suite du dialogue et de la scene. **[choix]**
- Voix enregistrees avec mouvement des levres, videos, plusieurs langues.

## Anti-objectifs

- Une scene qui laisse le joueur bloque : commandes jamais rendues, heros dans un mur, ecran reste noir.
- Une deuxieme version du rendu ou des dialogues dans l'editeur.
- Une scene qui change de sens parce qu'on a deplace, ajoute ou supprime une entite du niveau.

## Approches

| Approche | Avantages | Couts |
|---|---|---|
| A. Une liste d'actions pour la scene | reutilise les blocs, attend naturellement les dialogues | peu precise, pas de vue du temps |
| B. Un script par personnage, avec des signaux | presque rien a ecrire | scene eparpillee, difficile a relire |
| **C. Ligne de temps a points cles** (retenue, **[Franck]**) | precise, visuelle, tout se controle de la meme facon, on peut s'y promener dans les deux sens | un nouvel ecran d'edition ; duree des dialogues inconnue d'avance |

La duree inconnue se regle ainsi : un dialogue arrete le curseur jusqu'a sa fin.

## Ce qu'est une cinematique

Un fichier `assets/cinematics/<nom>.json`. Elle contient :

- **un decor :** le niveau ou elle se passe ;
- **des passages :** chacun a sa ligne de temps. Le premier est joue au lancement ;
- **« peut se rejouer » :** non par defaut. « Une seule fois » vaut jusqu'a ce qu'on relance le niveau. **[choix]**

### Passages **[choix, change ce qui avait ete discute]**

Il etait question qu'une reponse mene a un *repere* sur la ligne de temps. Elle mene plutot a un *passage*, qui a sa
propre ligne de temps. Avec des reperes, les points cles de la reponse « Oui » agiraient aussi sur la reponse « Non »
placee plus loin sur la meme ligne. Avec des passages, chaque reponse a sa suite, et rien ne se melange.

- Un passage commence dans l'etat ou le precedent a laisse la scene.
- A sa fin, il mene a un autre passage, a une autre cinematique, ou a la fin de la scene.
- Une reponse sans passage laisse simplement la ligne de temps continuer apres le dialogue.
- Une scene sans choix n'a qu'un passage, et l'editeur n'en parle pas.

### Pistes

| Piste | Points cles | Etape |
|---|---|---|
| Camera | position ; suivre un personnage | 1 |
| | zoom, tremblement | 3 |
| Personnage ou objet (heros compris) | position, regard, animation, visible ou non, apparence | 1 |
| Decor | un groupe de tuiles et ce qui les remplace | 1 |
| Dialogue | lequel | 1 |
| Sons | effet ; musique et ambiance : lancer, arreter | 1 |
| Image | noir de 0 a 100 %, bandes noires | 1 |
| Reponses | passage de chaque reponse | 2 |

Entre deux points cles, une valeur chiffree glisse de l'une a l'autre : droit, adouci, ou d'un coup a la fin. Pour une
position s'ajoute « en sautant », qui suit un arc. Avant son premier point cle, un element garde la valeur qu'il avait
au debut du passage. **[choix]**

L'animation d'un personnage est celle de son mouvement (marche, saut, chute, repos), sauf si un point cle en impose une.

## Pendant la scene

- **Personnage avec une piste de position :** suit exactement ses points cles. Ni sa physique ni son script n'agissent.
- **Personnage sans piste de position :** vit selon son script, comme en jeu. **[Franck]** Sa position n'est donc pas
  garantie d'une fois a l'autre.
- **Heros :** ne recoit plus les commandes, qu'il ait une piste ou non.
- **Debut :** si le heros est en l'air, la scene attend qu'il se pose, 2 s au plus, sauf au debut d'un niveau.
- **Dialogue :** le curseur s'arrete, donc les pistes aussi. Animations, musique et personnages sans piste continuent.
- **Pause :** le menu pause reste accessible et arrete tout.

### Dialogue

- Le nom de celui qui parle s'affiche au-dessus du texte. Le format `.dlg` accepte `<paragraph "Acolyte">` ; les
  fichiers actuels restent valides, sans nom affiche.
- La touche **Action** ou **Saut** montre le texte entier s'il s'ecrit encore, sinon passe au suivant. Rien n'avance seul.
- **Choix :** les reponses s'affichent au-dessus de la boite, 4 au plus. Haut et Bas choisissent, Action valide. Les touches
  sont ignorees 0,3 s a l'apparition du choix, pour ne pas repondre par accident.
- Si un dialogue contient plusieurs choix, la derniere reponse liee a un passage l'emporte.
- **Hors d'une cinematique, rien ne change :** les textes avancent seuls et un choix arrete le dialogue.

### Passer la scene

Maintenir Action 1,5 s, avec un cercle qui se remplit. On arrive a la fin de la scene, dans l'etat exact ou elle aurait
laisse le jeu : barreaux ouverts, chacun a sa place, bonne musique. S'il reste un choix sur le chemin, on s'y arrete : le
joueur doit repondre. **[choix]**

### Fin

- La camera revient au heros en glissant, en 0,5 s, sauf si la scene finit au noir. Le noir et les bandes s'effacent.
- Les personnages reprennent leur script au debut, depuis leur derniere place. Les tuiles changees le restent.
- **Suite :** rendre la main, ou aller a un autre niveau.
- **En cas d'erreur** (fichier abime, dialogue absent) : la scene s'arrete, est ecrite dans le journal, et la main est
  rendue. Un personnage qui finirait dans un mur est pose a la place libre la plus proche.

## Declenchement

| Declencheur **[Franck]** | Dans l'editeur | Etape |
|---|---|---|
| Arrivee dans le niveau | « Cinematique de debut » dans les reglages du niveau | 1 |
| Script d'une entite | bloc « Lancer la cinematique … », avec toutes les conditions existantes | 1 |
| Touche Action sur une entite | condition « le joueur appuie sur Action pres de moi » | 3 |
| Scene a part (flashback) | une cinematique dont le decor est un autre niveau | 3 |

- **Pas de zone a dessiner sur la carte.** **[choix]** La condition « le joueur est a moins de … » d'une entite joue ce role.
- **Une seule a la fois :** une cinematique demandee pendant une autre attend son tour.
- **Touche Action :** un petit symbole s'affiche au-dessus de l'entite quand le joueur est assez pres ; s'il y en a
  plusieurs, seule la plus proche repond. A la manette, Action et Saut partagent le bouton A : tant que le symbole est
  affiche, A ne fait pas sauter. La condition reste vraie jusqu'a la fin des actions de sa situation.
- **Scene a part :** fondu au noir, chargement de l'autre decor, scene, fondu, puis retour. Le niveau quitte est
  suspendu et reprend tel qu'il etait. Le heros d'un flashback est celui du niveau servant de decor ; la piste
  « apparence » permet de lui donner une autre image.

## Dans l'editeur

```
┌ Decor Fonds Entites ─┬──────────────────────────────┬────────────────┐
│ Dialogues Cinematiq. │ « evasion » — vous modifiez  │ Acolyte        │
│ ──────────────────── │  la scene, pas le niveau     │ a 1,0 s        │
│ + Nouvelle…          │                              │ Position 480 … │
│ evasion              │   la scene a 1,0 s, dessinee │ Regard  droite │
│ souvenir             │   par le jeu                 │ Vers le suivant│
│                      │                              │  [adouci ▾]    │
├──────────────────────┴──────────────────────────────┴────────────────┤
│ ▶ ■  1,0 s   0 ────── 1 ────── 2 ─▐evasion▌─ 3 ────── 4  [+ Piste]   │
│ Camera       ◆─────────────────◆             ◆────────◆              │
│ Acolyte      ◆────────◆                                              │
│ Barreaux                                     ◆                       │
└──────────────────────────────────────────────────────────────────────┘
```

- **Creer un point cle :** placer le curseur, puis deplacer l'element sur la carte ou changer une valeur a droite. S'il y
  a deja un point a cet instant, il est modifie.
- **Ligne de temps :** glisser un point, en selectionner plusieurs, copier, coller, supprimer. Pas de 0,1 s, Alt pour
  s'en liberer. Molette pour zoomer.
- **Se promener :** deplacer le curseur montre la scene a cet instant. Les personnages sans piste y restent a leur
  place de depart ; un bandeau le dit.
- **▶ :** joue la scene sur place, dialogues compris. **F5 :** lance le niveau et la scene comme dans le jeu. Une case
  « sans les cinematiques » permet de tester le niveau sans les revoir.
- **Barreaux :** selectionner des tuiles sur la carte, puis « Changer ces tuiles a cet instant ».
- **Passages (etape 2) :** une rangee d'onglets au-dessus de la ligne de temps. Si plusieurs chemins menent a un passage, on
  choisit celui dont on voit l'etat de depart.
- **Dialogues :** un champ « Qui parle » par texte et, a l'etape 2, « Ajouter un choix ».
- Annulation, enregistrement, recuperation, fichiers changes ailleurs : comme les autres documents.

### Problemes signales

- **Bloquants, si la scene est utilisee :** personnage, dialogue, passage, niveau ou cinematique introuvable ;
  fichier illisible.
- **Avertissements :** personnage qui traverse un mur ou finit dedans, passage jamais atteint, reponse sans suite alors que
  d'autres en ont une, scenes qui se relancent sans fin, plus de 4 reponses, son introuvable, scene qui finit au noir.

## Changements cote jeu

1. **Identite des entites.** Une entite n'est connue aujourd'hui que par son rang dans la liste du niveau. L'editeur
   donne un `id` a celle qui recoit une piste ; la cle est facultative et les niveaux actuels restent valides. Copier une
   entite ne copie pas son `id`. Supprimer une entite qui a une piste previent d'abord.
2. **Lecteur de cinematique**, dans un paquet `game_libs/cinematic/` : calcul de l'etat a un instant (sans fenetre,
   testable seul) et application au niveau. L'editeur et le jeu utilisent le meme. `LevelSession` le fait avancer.
3. **Entite tenue par la scene :** l'IA, les commandes et la physique l'ignorent, mais elle reste un obstacle pour les autres.
4. **Dialogue mene par le joueur**, nom et reponses, dans le `DialogRuntime` actuel.
5. **Tuiles changees en jeu :** collisions et image suivent aussitot. Le graphe de navigation, lui, est calcule
   d'avance : sans rien faire, l'acolyte croirait les barreaux toujours fermes et ne suivrait pas le heros. Les graphes des
   decors modifies par les scenes du niveau sont donc prepares a son chargement, avec le cache existant.
6. **Zoom de la camera**, dans le rendu du monde (etape 3).
7. **Niveau suspendu** et changement de niveau (etape 3). La fin « aller a un autre niveau » arrive avec lui.

Les changements 2, 5 et 6 touchent, ou cotoient, des fichiers de rendu qui ont en ce moment des modifications non enregistrees d'une autre
session (`gfx.py`, `display.py`, `entity_renderer.py`). Elles sont a enregistrer ou a ecarter avant de commencer.

## Etapes de livraison

1. **La scene de la prison.** Ligne de temps, pistes marquees 1, dialogue avec noms, passer la scene, debut de niveau et bloc
   de script, identite des entites, navigation apres ouverture des barreaux.
2. **Les choix.** Reponses en jeu, passages, choix dans l'editeur de dialogues.
3. **Action et scenes a part.** Touche Action et son symbole, flashback, changement de niveau, zoom et tremblement.

Chaque etape est utilisable et a son propre plan.

## Criteres de reussite

- La scene de la prison se cree a la souris et au clavier, depuis un niveau vide. L'acolyte suit ensuite le heros a
  travers les barreaux ouverts.
- A un meme instant, la position de chaque element ayant une piste est identique dans l'editeur et dans le jeu.
- Regarder la scene ou la passer, a n'importe quel moment, laisse les elements a piste, les tuiles et la musique dans le
  meme etat.
- Aucune scene, meme abimee, n'empeche de reprendre la main.
- Les niveaux et dialogues actuels se comportent comme avant ; toute la suite de tests passe.
