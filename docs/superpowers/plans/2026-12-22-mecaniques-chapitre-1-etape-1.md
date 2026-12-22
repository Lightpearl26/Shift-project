# Chapitre 1, etape 1 : echouer, recommencer, sortir

**But :** vide, pics, Sora assommee, « Recommencer le niveau », sortie. **Conception :**
`docs/superpowers/specs/2026-12-22-mecaniques-chapitre-1-design.md`. Realise dans la session, test d'abord.

## Decisions

- Deux composants : `Danger` (marges de la zone dangereuse) et `Exit` (niveau suivant). Quatre types de pics, un par cote,
  et un type « Sortie ». Ils ne bloquent personne (`PHASABLE`).
- `game_libs/perils.py` dit qui touche quoi ; `LevelSession` decide de la suite, apres les deplacements et jamais pendant
  une scene.
- **Depart** (`game_libs/departure.py`) : etat du niveau juste apres sa scene de debut (places, cases, cachees, musique).
  Recommencer relit le fichier puis remet cet etat : sans lui, Kael resterait derriere les barreaux de l'introduction.
- Une scene lancee par un script pendant le niveau peut se rejouer : ce qu'elle a change est annule aussi.
- Sora assommee : `engine.held` (rien ne la bouge) et l'etat `FREEZED`, deja envoye a l'autre PC. Une scene la reveille.
- Sora ne reapparait pas dans des pics : `beside_hero()` les evite.
- L'attente avant le noir se fait dans `Travel(pause=)`.
- Une sortie sans niveau suivant termine la partie : `LevelSession.finished`, lu par la scene et par l'editeur.

## Taches

- [x] 1. `Danger`, `Exit`, `perils`, `departure`, echec et sortie dans `LevelSession` (`tests/test_perils.py`)
- [x] 2. Menu de pause avec confirmation, fin de partie, jeu a deux (`tests/test_duo_menus.py`, `tests/test_net_play.py`)
- [x] 3. Editeur : niveau suivant d'une sortie, verification (`tests/test_editor_perils.py`)
- [x] 4. Dessins provisoires et niveau d'essai « Mecaniques »
- [x] 5. Suite entiere et essai avec deux jeux relies

## A surveiller

- Sora qui reapparait en boucle dans des pics a cote de Kael.
- Un echec pendant que Sora est assommee, ou au moment ou Sora se connecte.
- Une sortie vers un niveau absent : dite une fois, le jeu continue.
- Recommencer depuis la pause pendant la scene de debut : elle reprend a son debut.
