# Cinématiques et dialogues à choix

Statut : validé par Franck le 2026-12-21 ; étapes 1 à 3 faites le 2026-12-22. Les décisions marquées **[Franck]** ont été prises par Franck ; celles marquées
**[choix]** sont des choix de conception, validés avec le document. Suite de
`2026-12-21-editeur-niveaux-design.md` (étape 4).

## Intention

Raconter l'histoire de Shift avec des scènes créées dans l'éditeur, sans programmer. Scène de référence **[Franck]** :

> Le joueur est enfermé derrière des barreaux. Le joueur 2 vient l'aider et le délivre après un court dialogue, puis
> ils entrent en jeu pour s'échapper de la prison.

## Objectifs

1. Cette scène se crée entièrement dans l'éditeur et se joue dans le jeu.
2. Tout élément du jeu se contrôle sur une ligne de temps, avec des points clés, caméra comprise. **[Franck]**
3. Pendant une cinématique, le joueur ne fait qu'une chose : le dialogue. **[Franck]**
4. Les dialogues à choix deviennent jouables, pendant une cinématique seulement. **[Franck]**
5. Ce que montre l'éditeur à un instant est ce que le jeu montrera à cet instant, pour tout ce qui a une piste.

## Non-objectifs

- **Joueur 2 jouable :** viendra avec le multijoueur. **[Franck]** D'ici là, l'acolyte est une entité dirigée par son
  script. « Rendre la main » la rend à tout ce qui est jouable, donc à lui aussi le jour venu.
- **Sauvegarde de partie :** une réponse ne change que la suite du dialogue et de la scène. **[choix]**
- Voix enregistrées avec mouvement des lèvres, vidéos, plusieurs langues.

## Anti-objectifs

- Une scène qui laisse le joueur bloqué : commandes jamais rendues, héros dans un mur, écran resté noir.
- Une deuxième version du rendu ou des dialogues dans l'éditeur.
- Une scène qui change de sens parce qu'on a déplacé, ajouté ou supprimé une entité du niveau.

## Approches

| Approche | Avantages | Coûts |
|---|---|---|
| A. Une liste d'actions pour la scène | réutilise les blocs, attend naturellement les dialogues | peu précise, pas de vue du temps |
| B. Un script par personnage, avec des signaux | presque rien à écrire | scène éparpillée, difficile à relire |
| **C. Ligne de temps à points clés** (retenue, **[Franck]**) | précise, visuelle, tout se contrôle de la même façon, on peut s'y promener dans les deux sens | un nouvel écran d'édition ; durée des dialogues inconnue d'avance |

La durée inconnue se règle ainsi : un dialogue arrête le curseur jusqu'à sa fin.

## Ce qu'est une cinématique

Un fichier `assets/cinematics/<nom>.json`. Elle contient :

- **un décor :** le niveau où elle se passe ;
- **des passages :** chacun a sa ligne de temps. Le premier est joué au lancement ;
- **« peut se rejouer » :** non par défaut. « Une seule fois » vaut jusqu'à ce qu'on relance le niveau. **[choix]**

### Passages **[choix, change ce qui avait été discuté]**

Il était question qu'une réponse mène à un *repère* sur la ligne de temps. Elle mène plutôt à un *passage*, qui a sa
propre ligne de temps. Avec des repères, les points clés de la réponse « Oui » agiraient aussi sur la réponse « Non »
placée plus loin sur la même ligne. Avec des passages, chaque réponse a sa suite, et rien ne se mélange.

- Un passage commence dans l'état où le précédent a laissé la scène.
- À sa fin, il mène à un autre passage, à une autre cinématique, ou à la fin de la scène.
- Une réponse sans passage laisse simplement la ligne de temps continuer après le dialogue.
- Une scène sans choix n'a qu'un passage, et l'éditeur n'en parle pas.

### Pistes

| Piste | Points clés | Étape |
|---|---|---|
| Caméra | position ; suivre un personnage | 1 |
| | zoom, tremblement | 3 |
| Personnage ou objet (héros compris) | position, regard, animation, visible ou non, apparence | 1 |
| Décor | un groupe de tuiles et ce qui les remplace | 1 |
| Dialogue | lequel | 1 |
| Sons | effet ; musique et ambiance : lancer, arrêter | 1 |
| Image | noir de 0 à 100 %, bandes noires | 1 |
| Réponses | passage de chaque réponse | 2 |

Entre deux points clés, une valeur chiffrée glisse de l'une à l'autre : droit, adouci, ou d'un coup à la fin. Pour une
position s'ajoute « en sautant », qui suit un arc. Avant son premier point clé, un élément garde la valeur qu'il avait
au début du passage. **[choix]**

L'animation d'un personnage est celle de son mouvement (marche, saut, chute, repos), sauf si un point clé en impose une.

## Pendant la scène

- **Personnage avec une piste de position :** suit exactement ses points clés. Ni sa physique ni son script n'agissent.
- **Personnage sans piste de position :** vit selon son script, comme en jeu. **[Franck]** Sa position n'est donc pas
  garantie d'une fois à l'autre.
- **Héros :** ne reçoit plus les commandes, qu'il ait une piste ou non.
- **Début :** si le héros est en l'air, la scène attend qu'il se pose, 2 s au plus, sauf au début d'un niveau.
- **Dialogue :** le curseur s'arrête, donc les pistes aussi. Animations, musique et personnages sans piste continuent.
- **Pause :** le menu pause reste accessible et arrête tout.

### Dialogue

- Le nom de celui qui parle s'affiche au-dessus du texte. Le format `.dlg` accepte `<paragraph "Acolyte">` ; les
  fichiers actuels restent valides, sans nom affiché.
- La touche **Action** ou **Saut** montre le texte entier s'il s'écrit encore, sinon passe au suivant. Rien n'avance seul.
- **Choix :** les réponses s'affichent au-dessus de la boîte, 4 au plus. Haut et Bas choisissent, Action valide. Les touches
  sont ignorées 0,3 s à l'apparition du choix, pour ne pas répondre par accident.
- Si un dialogue contient plusieurs choix, la dernière réponse liée à un passage l'emporte.
- **Hors d'une cinématique, rien ne change :** les textes avancent seuls et un choix arrête le dialogue.

### Passer la scène

Maintenir Action 1,5 s, avec un cercle qui se remplit. On arrive à la fin de la scène, dans l'état exact où elle aurait
laissé le jeu : barreaux ouverts, chacun à sa place, bonne musique. S'il reste un choix sur le chemin, on s'y arrête : le
joueur doit répondre. **[choix]**

### Fin

- La caméra revient au héros en glissant, en 0,5 s, sauf si la scène finit au noir. Le noir et les bandes s'effacent.
- Les personnages reprennent leur script au début, depuis leur dernière place. Les tuiles changées le restent.
- **Suite :** rendre la main, ou aller à un autre niveau.
- **En cas d'erreur** (fichier abîmé, dialogue absent) : la scène s'arrête, est écrite dans le journal, et la main est
  rendue. Un personnage qui finirait dans un mur est posé à la place libre la plus proche.

## Déclenchement

| Déclencheur **[Franck]** | Dans l'éditeur | Étape |
|---|---|---|
| Arrivée dans le niveau | « Cinématique de début » dans les réglages du niveau | 1 |
| Script d'une entité | bloc « Lancer la cinématique … », avec toutes les conditions existantes | 1 |
| Touche Action sur une entité | condition « le joueur appuie sur Action près de moi » | 3 |
| Scène à part (flashback) | une cinématique dont le décor est un autre niveau | 3 |

- **Pas de zone à dessiner sur la carte.** **[choix]** La condition « le joueur est à moins de … » d'une entité joue ce rôle.
- **Une seule à la fois :** une cinématique demandée pendant une autre attend son tour.
- **Touche Action :** un petit symbole s'affiche au-dessus de l'entité quand le joueur est assez près ; s'il y en a
  plusieurs, seule la plus proche répond. À la manette, Action et Saut partagent le bouton A : tant que le symbole est
  affiché, A ne fait pas sauter. La condition reste vraie jusqu'à la fin des actions de sa situation.
- **Scène à part :** fondu au noir, chargement de l'autre décor, scène, fondu, puis retour. Le niveau quitté est
  suspendu et reprend tel qu'il était. Le héros d'un flashback est celui du niveau servant de décor ; la piste
  « apparence » permet de lui donner une autre image.

## Dans l'éditeur

```
┌ Décor Fonds Entités ─┬──────────────────────────────┬────────────────┐
│ Dialogues Cinématiq. │ « evasion » — vous modifiez  │ Acolyte        │
│ ──────────────────── │  la scène, pas le niveau     │ à 1,0 s        │
│ + Nouvelle…          │                              │ Position 480 … │
│ evasion              │   la scène à 1,0 s, dessinée │ Regard  droite │
│ souvenir             │   par le jeu                 │ Vers le suivant│
│                      │                              │  [adouci ▾]    │
├──────────────────────┴──────────────────────────────┴────────────────┤
│ ▶ ■  1,0 s   0 ────── 1 ────── 2 ─▐evasion▌─ 3 ────── 4  [+ Piste]   │
│ Caméra       ◆─────────────────◆             ◆────────◆              │
│ Acolyte      ◆────────◆                                              │
│ Barreaux                                     ◆                       │
└──────────────────────────────────────────────────────────────────────┘
```

- **Créer un point clé :** placer le curseur, puis déplacer l'élément sur la carte ou changer une valeur à droite. S'il y
  a déjà un point à cet instant, il est modifié.
- **Ligne de temps :** glisser un point, en sélectionner plusieurs, copier, coller, supprimer. Pas de 0,1 s, Alt pour
  s'en libérer. Molette pour zoomer.
- **Se promener :** déplacer le curseur montre la scène à cet instant. Les personnages sans piste y restent à leur
  place de départ ; un bandeau le dit.
- **▶ :** joue la scène sur place, dialogues compris. **F5 :** lance le niveau et la scène comme dans le jeu. Une case
  « sans les cinématiques » permet de tester le niveau sans les revoir.
- **Barreaux :** sélectionner des tuiles sur la carte, puis « Changer ces tuiles à cet instant ».
- **Passages (étape 2) :** une rangée d'onglets au-dessus de la ligne de temps. Si plusieurs chemins mènent à un passage, on
  choisit celui dont on voit l'état de départ.
- **Dialogues :** un champ « Qui parle » par texte et, à l'étape 2, « Ajouter un choix ».
- Annulation, enregistrement, récupération, fichiers changés ailleurs : comme les autres documents.

### Problèmes signalés

- **Bloquants, si la scène est utilisée :** personnage, dialogue, passage, niveau ou cinématique introuvable ;
  fichier illisible.
- **Avertissements :** personnage qui traverse un mur ou finit dedans, passage jamais atteint, réponse sans suite alors que
  d'autres en ont une, scènes qui se relancent sans fin, plus de 4 réponses, son introuvable, scène qui finit au noir.

## Changements côté jeu

1. **Identité des entités.** Une entité n'est connue aujourd'hui que par son rang dans la liste du niveau. L'éditeur
   donne un `id` à celle qui reçoit une piste ; la clé est facultative et les niveaux actuels restent valides. Copier une
   entité ne copie pas son `id`. Supprimer une entité qui a une piste prévient d'abord.
2. **Lecteur de cinématique**, dans un paquet `game_libs/cinematic/` : calcul de l'état à un instant (sans fenêtre,
   testable seul) et application au niveau. L'éditeur et le jeu utilisent le même. `LevelSession` le fait avancer.
3. **Entité tenue par la scène :** l'IA, les commandes et la physique l'ignorent, mais elle reste un obstacle pour les autres.
4. **Dialogue mené par le joueur**, nom et réponses, dans le `DialogRuntime` actuel.
5. **Tuiles changées en jeu :** collisions et image suivent aussitôt. Le graphe de navigation, lui, est calculé
   d'avance : sans rien faire, l'acolyte croirait les barreaux toujours fermés et ne suivrait pas le héros. Les graphes des
   décors modifiés par les scènes du niveau sont donc préparés à son chargement, avec le cache existant.
6. **Zoom de la caméra**, dans le rendu du monde (étape 3).
7. **Niveau suspendu** et changement de niveau (étape 3). La fin « aller à un autre niveau » arrive avec lui.

Les changements 2, 5 et 6 touchent, ou côtoient, des fichiers de rendu qui ont en ce moment des modifications non enregistrées d'une autre
session (`gfx.py`, `display.py`, `entity_renderer.py`). Elles sont à enregistrer ou à écarter avant de commencer.

## Étapes de livraison

1. **La scène de la prison.** Ligne de temps, pistes marquées 1, dialogue avec noms, passer la scène, début de niveau et bloc
   de script, identité des entités, navigation après ouverture des barreaux.
2. **Les choix.** Réponses en jeu, passages, choix dans l'éditeur de dialogues.
3. **Action et scènes à part.** Touche Action et son symbole, flashback, changement de niveau, zoom et tremblement.

Chaque étape est utilisable et a son propre plan.

## Critères de réussite

- La scène de la prison se crée à la souris et au clavier, depuis un niveau vide. L'acolyte suit ensuite le héros à
  travers les barreaux ouverts.
- À un même instant, la position de chaque élément ayant une piste est identique dans l'éditeur et dans le jeu.
- Regarder la scène ou la passer, à n'importe quel moment, laisse les éléments à piste, les tuiles et la musique dans le
  même état.
- Aucune scène, même abîmée, n'empêche de reprendre la main.
- Les niveaux et dialogues actuels se comportent comme avant ; toute la suite de tests passe.
