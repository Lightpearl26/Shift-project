# Sora : une boule de lumiere qui vole

Statut : valide par Franck le 2026-12-22. Precise `2026-12-22-jeu-a-deux-design.md` : le vol, prevu au chapitre 1, est
fait avant le reseau.

## Intention

L'Acolyte est une entite elfique : une boule lumineuse qui ne subit pas la gravite. **[Franck]**

## Ce qui change

- **Dirigee :** Sora vole dans tous les sens (ZQSD), accelere et freine en douceur, et les murs l'arretent. Espace ne la
  fait pas sauter : la touche est gardee pour l'impulsion.
- **Sans joueur :** elle flotte pres de l'epaule de Kael et le suit en volant droit vers lui. Loin de lui et sans
  s'approcher pendant 2 secondes, elle reapparait a cote de lui.
- **Apparence :** coeur presque blanc, halo bleu-vert pale qui respire, deux ailes de lumiere, etincelles ; une trainee
  en vol. Le halo est dessine dans l'image, il n'eclaire pas le decor.
- **Taille :** 24 px de cote, au centre d'une image de 48 px.
- **Introduction :** meme scene, memes repliques ; elle arrive en volant.
- **Editeur :** une capacite « Peut voler » pour les types d'entites. Un type qui vole n'a pas besoin de « Peut marcher »
  pour suivre un comportement qui se deplace.

## Approches

| Approche | Avantages | Couts |
|---|---|---|
| Propriete `FLOATING` existante | rien a ecrire | ni freinage, ni montee, ni descente |
| **Composant `Fly`** (retenu) | freinage et vitesse reglables, utilisable par d'autres entites | un composant de plus |
| Recherche de chemin en vol | contourne les murs | gros travail, a faire si le retour a cote de Kael ne suffit pas |

## Non-objectifs

Impulsion, eclairage du decor, recherche de chemin en vol.
