# Chapitre 1, etape 2 : l'impulsion de Sora

**But :** Sora envoie une impulsion : Kael est propulse, les blocs glissent, les objets fissures se brisent ; recharge de
8 secondes et icone ; un gros bloc peut ecraser. **Conception :**
`docs/superpowers/specs/2026-12-22-mecaniques-chapitre-1-design.md`. Realise dans la session, test d'abord.

## Decisions

- Action `PULSE` (« Impulsion ») : Espace, X a la manette. Demande de Franck : Kael et Sora ont chacun leurs touches,
  gardees toutes les deux ; Sora part de celles deja choisies. Les menus prennent celles de Kael.
- Demandes de Franck : une onde de choc (`assets/shaders/shockwave.frag`) deforme le decor, pas l'interface ; la touche
  est ecrite a cote de l'icone.
- `game_libs/pulse.py` : qui est a portee, ce que chacun subit. Portee mesuree du centre de Sora au point le plus proche ;
  une case pleine sur le trajet arrete l'impulsion.
- `Level.recharge` (secondes restantes par capacite) et `Level.ring` (l'anneau) : un niveau relu les remet a zero, et ils
  partent vers l'autre PC avec le reste.
- Composant `Pulsed(distance)` : l'entite glisse d'autant, seulement au sol, et tombe dans le premier trou assez large.
  Composant `Cracked` : arrete tout le monde, Sora comprise, puis disparait (`engine.absent`, deja envoye).
- Composant `Crusher` : en bougeant, l'entite pousse Kael et Sora devant elle ; sans place derriere eux, ils sont ecrases.
  Decide avant que les places changent. Servira aux portes.
- Un bloc n'est plus pousse que par ce qui marche.

## Taches

- [x] 1. Action, recharge, portee, Kael propulse (`tests/test_pulse.py`, `tests/test_options.py`)
- [x] 2. Blocs, gros blocs, objets fissures, ecrasement (`tests/test_pulse.py`)
- [x] 3. Anneau, icone, jeu a deux (`tests/test_net_play.py`), types dans l'editeur
- [x] 4. « Mecaniques » : un passage impossible sans Sora
- [x] 5. Suite entiere et essai avec deux jeux relies

## A surveiller

- Un corps rapide qui traverse une entite entre deux instants.
- L'espace qui termine un dialogue et lance l'impulsion.
- Une impulsion pendant que Sora est assommee, cachee, ou dirigee par son script.
- Sora deja dans un gros bloc quand il part.
