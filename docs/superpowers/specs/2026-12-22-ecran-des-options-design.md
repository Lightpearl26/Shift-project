# Ecran des options

Demande de Franck (2026-12-22) : moins d'etapes, plus joli, une manette dessinee dont les boutons sont relies aux
actions, des sons, des touches propres aux menus, trois pages.

## Choix

- Trois pages : General (Son, Image, Clavier des menus, Manette des menus), Kael et Sora (Clavier, Manette).
- On est toujours dans les reglages : haut et bas choisissent, gauche et droite changent, et repetent tant qu'on
  appuie. Les onglets sont au-dessus de la premiere ligne. Une page de personnage s'ouvre sur l'appareil utilise.
- Trois jeux de touches gardes a part : Kael, Sora, menus. Dans les menus une touche ne sert qu'a une action : celle
  qui l'avait recoit l'ancienne. Une action garde toujours au moins une touche.
- Sons du projet : Cursor (deplacement), Decision (validation), Cancel (retour), Buzzer (impossible). Ils ne sont pas
  envoyes a l'autre joueur. Le menu principal et la pause les ont aussi ; Retour y marche.

## Autres voies ecartees

- Kael et Sora cote a cote sur une seule page : plus de place pour la manette.
- Une seule longue page : trop de lignes a parcourir.

## Images

`scripts/generate_options_sprites.py` dessine `manette.png`. `fond_options.png` est une vue de « Mecaniques »
assombrie, prise a la main.

## Pas fait

Les gachettes ne sont pas des boutons pour le jeu.

## Les autres menus

Accueil, menu principal, pause, « Lancer » et « Rejoindre la partie » ont le meme habillage
(`game_libs/rendering/menu_view.py`). Une entree dont l'ecran n'existe pas encore est grisee.
