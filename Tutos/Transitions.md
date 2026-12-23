# Transitions - Guide d'utilisation

## 📖 Description

Le systeme de **transitions** du projet Shift permet de creer des effets visuels elegants lorsqu'on passe d'une scene a une autre. Les transitions gerent des effets comme les fondus, les dissolutions de particules, ou meme la lecture de videos.

**Voir aussi :**
- [📡 SceneManager.md](SceneManager.md) - Integration avec les changements de scene
- [📖 Scenes.md](Scenes.md) - Transitions lors des changements de scene
- [README.md](README.md) - Plan de navigation generale

---

## 🎯 Caracteristiques principales

- **Transitions simples** : FadeIn, FadeOut
- **Transitions visuelles** : Dissolucion par particules (droite, gauche, haut, bas)
- **Transitions video** : Lecture de fichiers video
- **Animations fluides** : Fonctions d'easing pour controler la velocite
- **Gestion du timing** : Controle precis de la duree et du timing

---

## 🏗️ Architecture des transitions

### Hierarchie des classes

```
BaseTransition
    ├── FadeIn / FadeOut
    ├── Particletransition
    │   ├── DisintegrateRight / IntegrateRight
    │   ├── DisintegrateLeft / IntegrateLeft
    │   ├── DisintegrateUp / IntegrateUp
    │   └── DisintegrateDown / IntegrateDown
    └── VideoTransition
```

### Proprietes communes

Toutes les transitions heritent de `BaseTransition` avec les proprietes suivantes :

```python
from game_libs.transitions import BaseTransition

transition = BaseTransition(duration=1000)  # duree en millisecondes

# Proprietes
transition.progress      # float entre 0.0 et 1.0
transition.duration      # duree en millisecondes
transition.is_complete   # bool : transition terminee ?
transition.is_playing    # bool : transition en cours ?

# Methodes
transition.start()       # Demarrer la transition
transition.update(dt)    # Mettre a jour (dt en secondes)
transition.render(surface)  # Dessiner l'effet
```

---

## 🎬 Transitions basiques : Fade

### FadeIn (Fondu entrant)

Une transition qui fond depuis une couleur opaque vers la scene visible.

```python
from game_libs.transitions import FadeIn

# Creer une transition fade in simple
fade_in = FadeIn(duration=1000)  # 1 seconde

# Avec une couleur personnalisee
fade_in = FadeIn(
    duration=800,           # millisecondes
    color=(0, 0, 0),        # noir (RGB)
)

# Avec une fonction d'easing
from game_libs.transitions.easing import ease_in_quad
fade_in = FadeIn(
    duration=1000,
    color=(255, 0, 0),      # rouge
    ease_func=ease_in_quad  # acceleration progressive
)
```

**Flux visuel :**
```
[Couleur opaque] -----> [Scene visible]
```

### FadeOut (Fondu sortant)

L'inverse de FadeIn : la scene disparait progressivement dans une couleur.

```python
from game_libs.transitions import FadeOut

# Fade out simple vers le noir
fade_out = FadeOut(duration=1000)

# Fade out vers le blanc
fade_out = FadeOut(
    duration=1500,
    color=(255, 255, 255),  # blanc
)

# Avec easing
from game_libs.transitions.easing import ease_out_cubic
fade_out = FadeOut(
    duration=800,
    color=(0, 0, 0),
    ease_func=ease_out_cubic
)
```

**Flux visuel :**
```
[Scene visible] -----> [Couleur opaque]
```

---

## Lumiere de Sora : LightOut / LightIn

Un cercle au bord turquoise se referme sur un point de l'ecran, puis se rouvre. C'est la transition des menus.
`light()` donne les deux d'un coup :

```python
from game_libs.transitions import light

SceneManager.change_scene("MainMenu", **light())            # au milieu de l'ecran
SceneManager.change_scene("MainMenu", **light((370, 366)))  # sur un point
```

Dans un `MenuScene`, `**self.light()` se referme sur le bouton choisi.

---

## ✨ Transitions par particules

Ces transitions divisent l'ecran en petites tuiles qui se dispersent dans une direction donnee.

### DisintegrateRight / IntegrateRight

Les tuiles se dispersent vers la droite et disparaissent (Disintegrate), ou se reassemblent depuis la droite (Integrate).

```python
from game_libs.transitions import DisintegrateRight, IntegrateRight
from game_libs.transitions.easing import ease_out_quad

# Les tuiles se dispersent vers la droite
disintegrate_right = DisintegrateRight(
    duration=1500,          # millisecondes
    tile_size=16,           # taille de chaque tuile en pixels
    ease_func=ease_out_quad # fonction d'easing
)

# Les tuiles se reassemblent depuis la droite
integrate_right = IntegrateRight(
    duration=1500,
    tile_size=16
)
```

### DisintegrateLeft / IntegrateLeft

```python
from game_libs.transitions import DisintegrateLeft, IntegrateLeft

disintegrate_left = DisintegrateLeft(duration=1500, tile_size=16)
integrate_left = IntegrateLeft(duration=1500, tile_size=16)
```

### DisintegrateUp / IntegrateUp

```python
from game_libs.transitions import DisintegrateUp, IntegrateUp

disintegrate_up = DisintegrateUp(duration=1500, tile_size=16)
integrate_up = IntegrateUp(duration=1500, tile_size=16)
```

### DisintegrateDown / IntegrateDown

```python
from game_libs.transitions import DisintegrateDown, IntegrateDown

disintegrate_down = DisintegrateDown(duration=1500, tile_size=16)
integrate_down = IntegrateDown(duration=1500, tile_size=16)
```

### Parametres des transitions par particules

```python
Particletransition(
    direction=Direction.RIGHT,   # Direction : RIGHT, LEFT, UP, DOWN
    mode="out",                  # "out" = Disintegrate, "in" = Integrate
    duration=1500,               # millisecondes
    tile_size=10,                # taille des tuiles (pixels)
    easing_func=lambda t: t      # fonction d'easing
)
```

---

## 🎥 Transitions video

Lisez un fichier video comme transition entre deux scenes.

```python
from game_libs.transitions import VideoTransition
from pathlib import Path

# Creer une transition video
video_transition = VideoTransition(
    video_path=Path("assets/video/transition.mp4"),
    loop=False  # Ne pas boucler
)

# Avec boucle activee
video_transition = VideoTransition(
    video_path=Path("assets/video/transition.mp4"),
    loop=True   # Boucler jusqu'a ce que la duree soit atteinte
)
```

**Formats supportes :** .mp4, .avi, .mov, .webm

---

## ✨ Creer une transition personnalisee

### 📋 Protocole de creation

Pour creer votre propre transition, suivez ces etapes :

#### Etape 1 : Heriter de BaseTransition

```python
from game_libs.transitions import BaseTransition
from pygame import Surface

class MyCustomTransition(BaseTransition):
    """Description de votre transition"""
    
    def __init__(self, duration: float = 1000):
        super().__init__(duration)
        # Vos variables d'instance ici
```

#### Etape 2 : Implementer render()

La methode `render()` est appelee a chaque frame. Utilisez `self.progress` (0.0 → 1.0) pour animer votre transition.

```python
    def render(self, surface: Surface) -> None:
        """
        Dessiner l'effet de transition.
        
        Args:
            surface: La surface pygame a modifier
        """
        # self.progress va de 0.0 (debut) a 1.0 (fin)
        # Dessinez votre effet ici
        pass
```

#### Etape 3 : (Optionnel) Surcharger start()

Si vous avez besoin d'initialiser des donnees au demarrage :

```python
    def start(self) -> None:
        """Appele quand la transition demarre"""
        super().start()
        # Votre initialisation ici
```

### 📝 Template complet

```python
# -*- coding: utf-8 -*-

"""
my_transition.py
Description de votre transition
"""

from __future__ import annotations
from typing import TYPE_CHECKING

from game_libs.transitions import BaseTransition
from pygame import Surface, SRCALPHA
import pygame

if TYPE_CHECKING:
    pass

class MyCustomTransition(BaseTransition):
    """
    Ma transition personnalisee.
    """
    
    def __init__(self, duration: float = 1000, **kwargs):
        """
        Initialiser la transition.
        
        Args:
            duration: Duree en millisecondes
            **kwargs: Parametres additionnels
        """
        super().__init__(duration)
        # Vos variables
        self.my_param = kwargs.get('my_param', 'default')
    
    def start(self) -> None:
        """Demarrage de la transition"""
        super().start()
        # Initialisation
    
    def render(self, surface: Surface) -> None:
        """
        Rendu de la transition.
        
        Args:
            surface: Surface pygame a modifier
        """
        # Utiliser self.progress (0.0 → 1.0)
        # Dessiner votre effet
        pass
```

### 💡 Exemples de transitions personnalisees

#### Exemple 1 : Transition en cercle

```python
from game_libs.transitions import BaseTransition
from pygame import Surface, SRCALPHA
import pygame

class CircleTransition(BaseTransition):
    """Transition avec un cercle qui s'agrandit depuis le centre"""
    
    def __init__(self, duration: float = 1000, color: tuple = (0, 0, 0)):
        super().__init__(duration)
        self.color = color
    
    def render(self, surface: Surface) -> None:
        width, height = surface.get_size()
        max_dist = ((width/2)**2 + (height/2)**2) ** 0.5
        radius = int(self.progress * max_dist)
        
        overlay = Surface(surface.get_size(), SRCALPHA)
        overlay.fill((0, 0, 0, 0))
        
        center = (width // 2, height // 2)
        pygame.draw.circle(overlay, (*self.color, 200), center, radius)
        
        surface.blit(overlay, (0, 0))

# Utilisation
transition = CircleTransition(duration=1500, color=(255, 0, 0))
SceneManager.change_scene("game", transition_out=transition)
```

#### Exemple 2 : Transition en bandes horizontales

```python
from game_libs.transitions import BaseTransition
from pygame import Surface, Rect

class BandsTransition(BaseTransition):
    """Transition avec des bandes horizontales"""
    
    def __init__(self, duration: float = 1000, num_bands: int = 10):
        super().__init__(duration)
        self.num_bands = num_bands
    
    def render(self, surface: Surface) -> None:
        width, height = surface.get_size()
        band_height = height // self.num_bands
        
        for i in range(self.num_bands):
            # Bandes alternees
            offset = int(width * self.progress) if i % 2 == 0 else -int(width * self.progress)
            y = i * band_height
            
            # Dessiner un rectangle noir
            rect = Rect(offset, y, width, band_height)
            pygame.draw.rect(surface, (0, 0, 0), rect)

# Utilisation
transition = BandsTransition(duration=800, num_bands=8)
```

#### Exemple 3 : Transition par pixelisation

```python
from game_libs.transitions import BaseTransition
from pygame import Surface, transform

class PixelateTransition(BaseTransition):
    """Transition par pixelisation progressive"""
    
    def __init__(self, duration: float = 1000):
        super().__init__(duration)
        self.original_surface = None
    
    def start(self) -> None:
        super().start()
        self.original_surface = None
    
    def render(self, surface: Surface) -> None:
        if self.original_surface is None:
            self.original_surface = surface.copy()
        
        # Calculer le niveau de pixelisation
        pixel_size = max(1, int(1 + self.progress * 50))
        
        # Reduire puis agrandir pour pixeliser
        width, height = surface.get_size()
        small_size = (max(1, width // pixel_size), max(1, height // pixel_size))
        
        small = transform.scale(self.original_surface, small_size)
        pixelated = transform.scale(small, (width, height))
        
        surface.blit(pixelated, (0, 0))
```

### ⚠️ Bonnes pratiques

1. **Performance** : Evitez les calculs lourds dans `render()`, appelez-les dans `start()` si possible
2. **Progress** : Utilisez toujours `self.progress` pour l'animation
3. **Easing** : Acceptez un parametre `ease_func` pour la flexibilite
4. **Documentation** : Documentez bien vos parametres
5. **Compatibilite** : Testez avec differentes resolutions

### 🔧 Integration dans le projet

Pour integrer votre transition dans le projet :

1. Creer le fichier dans `game_libs/transitions/my_transition.py`
2. Importer dans `game_libs/transitions/__init__.py` :

```python
from .my_transition import MyCustomTransition

__all__ = [
    # ... autres transitions
    "MyCustomTransition",
]
```

3. Utiliser comme les autres transitions :

```python
from game_libs.transitions import MyCustomTransition

transition = MyCustomTransition(duration=1000)
SceneManager.change_scene("game", transition_out=transition)
```

---

## ⏱️ Fonctions d'easing

Les fonctions d'easing controlent comment la transition progresse dans le temps.

```python
from game_libs.transitions.easing import (
    linear,
    ease_in_quad, ease_out_quad, ease_in_out_quad,
    ease_in_cubic, ease_out_cubic, ease_in_out_cubic,
    ease_in_quart, ease_out_quart, ease_in_out_quart,
    ease_in_quint, ease_out_quint, ease_in_out_quint,
    ease_in_sine, ease_out_sine, ease_in_out_sine,
    ease_in_expo, ease_out_expo, ease_in_out_expo,
    ease_in_circ, ease_out_circ, ease_in_out_circ,
    ease_in_elastic, ease_out_elastic, ease_in_out_elastic,
    ease_out_bounce, ease_in_bounce, ease_in_out_bounce
)
```

### Exemples d'utilisation

```python
from game_libs.transitions import FadeOut
from game_libs.transitions.easing import ease_out_quad

# Fade out avec acceleration progressive
fade_out = FadeOut(
    duration=1000,
    ease_func=ease_out_quad
)

# Custom easing : acceleration rapide
fade_in = FadeIn(
    duration=1000,
    ease_func=lambda t: t ** 3  # fonction personnalisee
)
```

---

## 🎮 Utiliser les transitions avec SceneManager

### Changer de scene avec une transition

```python
from game_libs.managers.scene import SceneManager
from game_libs.transitions import FadeOut, FadeIn

# Creer les transitions
fade_out = FadeOut(duration=800, color=(0, 0, 0))
fade_in = FadeIn(duration=800, color=(0, 0, 0))

# Changer de scene avec transitions
SceneManager.change_scene(
    "menu",                 # Nom de la scene destination
    transition_out=fade_out,  # Transition de sortie (optionnel)
    transition_in=fade_in     # Transition d'entree (optionnel)
)
```

### Transition simple (sortie uniquement)

```python
from game_libs.transitions import FadeOut

fade_out = FadeOut(duration=1000)
SceneManager.change_scene("game", transition_out=fade_out)
```

### Transition simple (entree uniquement)

```python
from game_libs.transitions import FadeIn

fade_in = FadeIn(duration=1000)
SceneManager.change_scene("game", transition_in=fade_in)
```

### Sans transition (changement instantane)

```python
SceneManager.change_scene("game")
```

---

## 🔄 Cycle de vie des transitions

### Etats du SceneManager

```python
from game_libs.managers.scene import SceneState

SceneState.NORMAL          # Pas de transition
SceneState.TRANSITION_OUT  # Transition de sortie en cours
SceneState.TRANSITION_IN   # Transition d'entree en cours
```

### Sequence d'une transition

```
[Scene A - NORMAL]
         ↓
[Transition OUT demarre]
         ↓
[Etat : TRANSITION_OUT]
         ↓
[Transition OUT terminee]
         ↓
[Scene A appelee : on_exit()]
[Scene B appelee : on_enter()]
         ↓
[Transition IN demarre (optionnel)]
         ↓
[Etat : TRANSITION_IN]
         ↓
[Transition IN terminee]
         ↓
[Scene B - NORMAL]
```

---

## 💡 Exemples complets

### Exemple 1 : Transition fade simple

```python
from game_libs.managers.scene import SceneManager
from game_libs.transitions import FadeOut, FadeIn

class MenuScene(BaseScene):
    def handle_events(self):
        # Au clic sur "Play"
        SceneManager.change_scene(
            "game",
            transition_out=FadeOut(duration=600, color=(0, 0, 0)),
            transition_in=FadeIn(duration=600, color=(0, 0, 0))
        )
```

### Exemple 2 : Transition avec particules

```python
from game_libs.transitions import DisintegrateRight, IntegrateLeft
from game_libs.transitions.easing import ease_out_cubic

# Transition de sortie : particules se dispersent a droite
# Transition d'entree : particules se reassemblent depuis la gauche
SceneManager.change_scene(
    "boss_level",
    transition_out=DisintegrateRight(
        duration=800,
        tile_size=20,
        ease_func=ease_out_cubic
    ),
    transition_in=IntegrateLeft(
        duration=800,
        tile_size=20,
        ease_func=ease_out_cubic
    )
)
```

### Exemple 3 : Transition personnalisee

```python
from game_libs.transitions import FadeOut

class CinematicFadeOut(FadeOut):
    """Fade out personnalise pour cinematiques"""
    def __init__(self):
        super().__init__(
            duration=2000,  # 2 secondes
            color=(10, 10, 10),  # Tres legerement grise
            ease_func=lambda t: t ** 0.5  # Easing personnalise
        )

# Utilisation
SceneManager.change_scene(
    "ending",
    transition_out=CinematicFadeOut()
)
```

---

## 🐛 Depannage

### La transition ne s'affiche pas

1. **Verifier que `SceneManager.update()` et `SceneManager.render()` sont appeles dans la boucle principale**

```python
# Dans la boucle de jeu
dt = clock.tick(60) / 1000.0  # Delta time en secondes
SceneManager.update(dt)       # Mettre a jour les transitions
SceneManager.render(surface)  # Dessiner les transitions
```

2. **Verifier que la transition est creee correctement**

```python
# ❌ Mauvais
transition = FadeOut()  # Pas de duree
transition = FadeIn(duration=0)  # Duree nulle

# ✅ Correct
transition = FadeOut(duration=1000)
transition = FadeIn(duration=1000)
```

### La transition est trop rapide/lente

Ajuster le parametre `duration` en millisecondes :

```python
# Trop rapide (100ms)
transition = FadeOut(duration=100)

# Plus lent (3 secondes)
transition = FadeOut(duration=3000)

# Tempo rapide (500ms)
transition = FadeOut(duration=500)
```

### L'easing ne fonctionne pas

Verifier que la fonction d'easing prend un float entre 0.0 et 1.0 et retourne un float :

```python
# ❌ Mauvais
ease_func = lambda: t  # Pas d'argument

# ✅ Correct
ease_func = lambda t: t ** 2
```

---

## 📚 References

- **BaseTransition** : Classe de base pour toutes les transitions
- **FadeIn / FadeOut** : Transitions par fondu
- **Particletransition** : Transitions par particules
- **VideoTransition** : Transitions video
- **easing** : Fonctions d'animation fluide

---

## 📝 Notes importantes

- Les transitions ne bloquent pas l'execution du jeu (non-blocking)
- Plusieurs transitions peuvent etre en cours simultanement
- Les transitions sont gerees automatiquement par le `SceneManager`
- Toujours appeler `transition.start()` avant de l'utiliser
- Le `progress` de la transition est entre 0.0 (debut) et 1.0 (fin)

---

## 🎨 Conseils de design

1. **Duree** : 300-800ms pour des transitions rapides, 1000-2000ms pour cinematiques
2. **Couleurs** : Utiliser des couleurs coherentes avec l'ambiance du jeu
3. **Easing** : `ease_out_*` pour des transitions naturelles
4. **Particules** : Tile size petit (10-16px) pour plus de fluidite
5. **Video** : Utiliser des videos courtes et compressees pour les transitions
