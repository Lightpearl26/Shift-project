# Chapitre 1, etape 4 : lire

**But :** textes, glyphes, indices pour Sora, objets d'histoire et carnet.
**Conception :** `docs/superpowers/specs/2026-12-22-mecaniques-chapitre-1-design.md`. Realise dans la session, test d'abord.

## Decisions

- Aucun nouveau composant : deux modeles de script, `texte` et `objet_histoire`, et deux commandes generales, `read` et
  `collect`. Un reglage de type `words` contient un texte de plusieurs lignes, ecrit pour chaque entite.
- Kael tourne les pages, puis ferme, avec Action ou Saut. Un echec ou une cinematique ferme le texte.
- Quand Kael ouvre un texte, Sora voit ses glyphes. Seule, elle ouvre et ferme avec Action ; s'eloigner ferme aussi.
- Les glyphes sont tires d'une empreinte du texte. Le PC de Sora ne recoit que ce nombre, le nombre de mots (60 au plus)
  et l'indice (200 caracteres au plus).
- Le carnet est `cache/notebook.json`, sur le PC de Kael. Il est ecrit quand Kael prend une sortie ou part vers un autre
  niveau. Un fichier abime est mis de cote. Un essai dans l'editeur n'y ecrit rien.
- Un objet trouve porte le nom de son niveau et son titre : deux objets du meme niveau n'ont pas le meme titre.
- Le carnet montre aussi ce qui vient d'etre trouve, en disant que recommencer le perd. Celui de Sora est en glyphes,
  titres compris.
- « Mecaniques » finit par une salle : un livre et une gravure avec indice, une affiche de deux pages, une lettre au sol,
  et un medaillon que Kael n'atteint qu'avec l'impulsion.
- Protocole reseau : version 5.

## Taches

- [x] 1. Lire, regarder, ramasser (`tests/test_reading.py`)
- [x] 2. Glyphes et indice sur l'autre PC, texte absent des messages (`tests/test_reading.py`)
- [x] 3. Ecran « Carnet » (`tests/test_notebook_scene.py`)
- [x] 4. Editeur : reglages et verifications (`tests/test_editor_reading.py`)
- [x] 5. « Mecaniques » (`tests/test_pulse.py`)
