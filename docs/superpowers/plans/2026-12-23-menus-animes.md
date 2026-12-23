# Menus animes : plan

**Conception :** `docs/superpowers/specs/2026-12-23-menus-animes-design.md`. Realise dans la session.

## Decisions

- `rendering/menu_motion.py` : `MenuMotion` (restart, update, flash, shake, look) ne dessine rien. `draw_entry` recoit
  un `Look` et rend le rectangle dessine.
- `rendering/menu_scene.py` : le decor. Images faites par `scripts/generate_menu_sprites.py`.
- `transitions/light.py` : `LightOut`, `LightIn`, et `light(center)` qui donne les deux a `change_scene`.
- `scenes/studio.py` : `StudioScene`, qui joue la video avec `VideoTransition`.

## A surveiller

- Une liste d'entrees qui change pendant qu'elle est montree (« Recommencer le niveau »).
- Une image tres longue apres le chargement : elle ne doit pas faire sauter la video.
- Une video absente ; une touche des la premiere image.
- Valider pendant l'arrivee des boutons.
- Une touche tenue qui passe la video ne valide pas l'ecran titre.

## Taches

- [x] 1. Decor (`tests/test_menu_style.py`)
- [x] 2. Mouvement des boutons (`tests/test_menu_style.py`)
- [x] 3. Lumiere de Sora, partout (`tests/test_menu_style.py`, `tests/test_scenes_smoke.py`)
- [x] 4. Video du studio (`tests/test_menu_style.py`)
- [x] 5. Images regardees, tous les tests
