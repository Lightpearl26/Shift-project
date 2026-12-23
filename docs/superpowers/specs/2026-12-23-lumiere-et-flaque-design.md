# Lumiere des torches et flaque d'eau

Demande de Franck (2026-12-23) : la lueur des lanternes etait peinte dans les tuiles de la prison, un shader ferait
mieux ; avec des rayons, donc des ombres ; et, juste pour essayer, une flaque avec une fuite qui goutte.

## Choix

- Une tuile eclaire quand son tileset le dit : `"light": {"x", "y", "reach", "color", "power"}`, la flamme dans la
  tuile. `"see_through": true` laisse passer la lumiere a travers une tuile solide (les barreaux).
- Les rayons sont suivis dans un shader, en 2D, sur une petite carte de ce qui arrete la lumiere (une case pour 4 px).
  Ils marchent sur toute carte graphique ; le raytracing materiel n'apporterait rien de visible ici.
- Un mur, une porte ou un objet fissure arrete la lumiere. Kael et les blocs laissent une ombre, jamais noire. Celui
  qui passe devant la flamme ne fait pas d'ombre, sinon toute la salle s'eteindrait.
- L'ombre de Kael suit une boite fine, une par pose, dans `assets/sprites/player.json` (`light_boxes`). Elle ne sert
  qu'a la lumiere : sa hitbox de jeu ne change pas.
- La lumiere eclaircit ce qui est sombre et touche peu ce qui est deja clair, pour garder les couleurs des personnages.
  Elle ne fait que s'ajouter : un niveau sans torche a la meme image qu'avant.
- Sora eclaire en bleu-vert, partout ou elle passe, et presque plus rien quand elle est assommee (`light` dans
  `assets/sprites/acolyte.json`). Elle n'arrete pas la lumiere des torches : elle la colore, donc son ombre est
  bleu-vert. Son halo n'est plus peint dans son image : un shader le dessine (`halo`, en px).
- La flaque montre a l'envers ce qui est au-dessus d'elle. Les gouttes y font des ronds, la ou elles tombent.
- « Flaque » et « Fuite » sont des objets de l'editeur, seulement vus : ils ne changent rien au jeu.
- Niveau d'essai : « Lumiere ». Aucun autre niveau n'y mene.

Le code est dans `game_libs/rendering/scenery.py`, les reglages en tete du fichier.
