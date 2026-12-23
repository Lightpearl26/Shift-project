# Chapitre 1, etape 3 : les mecanismes

**But :** leviers, leviers minute, plaques, portes et cles, relies dans l'editeur, et une commande de teleportation.
**Conception :** `docs/superpowers/specs/2026-12-22-mecaniques-chapitre-1-design.md`. Realise dans la session, test d'abord.

## Decisions

- Chaque mecanisme est un script de `assets/ai_scripts/templates/` : `levier`, `levier_minute`, `plaque`, `porte`,
  `porte_a_cle`, `cle`. Une premiere version avec un composant par mecanisme a ete remplacee, a la demande de Franck.
- Commandes generales : `set_active`, `countdown`, `show_look`, `vanish`, `give_item`, `take_item`, `slide`, `teleport`.
  Conditions : `is_active`, `device_active`, `devices_active`, `weighed`, `touches_player`, `has_item`.
- Un seul composant, `Slide`. Une porte rentre dans son plafond : son haut ne bouge pas, sa hauteur diminue. Ouverte,
  il en reste 6 pixels.
- Elle s'arrete sur un bloc. Kael ou Sora dessous sont ecrases contre le sol ; celui qui n'est que sous son bord
  (12 pixels) est pousse a cote.
- Une porte est mince : celui qui arrive vite, comme apres l'impulsion de Sora, s'arrete du cote d'ou il vient.
- Une porte retient les noms (`id`) de ses mecanismes dans son reglage `mecanismes`. L'editeur reconnait un mecanisme a
  son script (`set_active`), et ce qui attend des mecanismes a un reglage de type `devices`.
- Reactionner un levier minute relance son delai. Une barre au-dessus montre le temps qui reste.
- Les objets ramasses sont dans `Level.items` : recommencer les remet en place. Quatre couleurs de cles.
- `teleport player here 600 900`, `teleport player Niveau 600 900`, `teleport player Niveau start`. `me` au lieu de
  `player` : l'entite elle-meme, dans ce niveau seulement.
- Protocole reseau : version 4.

## Taches

- [x] 1. Commandes, conditions et scripts des mecanismes (`tests/test_devices.py`)
- [x] 2. Teleportation (`tests/test_teleport.py`)
- [x] 3. Images, sons, objets affiches
- [x] 4. Jeu a deux (`tests/test_net_play.py`)
- [x] 5. Reglages, liens et verifications de l'editeur (`tests/test_editor_devices.py`)
- [x] 6. « Mecaniques » : une porte de chaque sorte, dont une qui demande les deux joueurs
- [x] 7. Suite entiere et essai avec deux jeux relies

## A surveiller

- Une porte qui se ferme sur un bloc, sur Sora assommee, ou pendant une cinematique.
- Sora qui reapparait de l'autre cote d'une porte.
- La meme touche qui fait avancer un dialogue et tire un levier.
- Un mecanisme supprime, copie, ou dont le type change.
- Un jeu deja ouvert garde l'ancien code mais relit les niveaux : le relancer apres une mise a jour.
