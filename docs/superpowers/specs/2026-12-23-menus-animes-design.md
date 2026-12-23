# Menus animes, lumiere de Sora, decor et video du studio

Demande de Franck (2026-12-23) : des menus et des transitions plus beaux, des boutons qui bougent un peu et davantage
quand ils sont choisis ; puis un meilleur fond pour l'ecran titre et le menu principal, et la video du studio au tout
debut. Approuve le meme jour, avec la voie « Lumiere de Sora ».

## Choix

- Boutons, une seule fois pour tous les menus : au repos ils respirent, en vague. Le choisi glisse a droite (ou grandit
  sur place dans un menu centre), se remplit de gauche a droite, un halo bat autour et des etincelles s'en echappent.
  Valider fait un eclair ; un bouton grise tremble. En arrivant, titre et boutons entrent l'un apres l'autre, sans
  bloquer les touches.
- Transition : un cercle au bord turquoise se referme sur le bouton choisi, puis se rouvre : 0,8 s en tout. Elle
  remplace les fondus et les carres entre les ecrans, vers le jeu compris.
- Decor du titre et du menu principal : la salle d'une prison, ouverte sur la nuit. Barreaux brises, grande lune
  derriere Kael et Sora, tours au loin, brume, torches du jeu. Le menu cadre la salle plus a gauche, pour que les
  boutons soient sur le mur. Un pixel du decor vaut un pixel des personnages (6 de l'ecran).
- Les autres menus gardent leur fond sombre, qui aide a lire ; ils recoivent la poussiere de lumiere.
- Lancement : video du studio, ecran titre, menu principal. Toute touche ou bouton passe la video. Une video absente ou
  abimee est passee. `--heberger` et `--rejoindre` n'ont ni video ni titre.

## Voies ecartees

- Garder les carres violets, plus vite : sans lien avec l'histoire.
- Laisser les transitions : ouvrir les options depuis la pause prenait 3 secondes.

## Hors sujet

Ni les touches, ni les sons, ni l'ordre des menus ne changent.
