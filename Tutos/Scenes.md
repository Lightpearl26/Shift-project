# Systeme de Scenes - Guide complet

## 📖 Description

Une **scene** est une partie importante du jeu (menu, jeu principal, pause, options, etc.). Le systeme de scenes gere leur cycle de vie et leurs transitions.

**Voir aussi :**
- [SceneManager.md](SceneManager.md) - Gestion des changements de scene
- [Transitions.md](Transitions.md) - Effets visuels lors des changements
- [EventManager.md](EventManager.md) - Gestion des entrees utilisateur

---

## 🎯 Caracteristiques principales

- **Cycle de vie complet** : init → enter → exit
- **Mise a jour logique** : `update(dt)` a chaque frame
- **Rendu** : `render(surface)` a chaque frame
- **Gestion d'entrees** : `handle_events()` pour les interactions
- **Acces aux managers** : Audio, Events, Display, Options integres

---

## 🏗️ Architecture

### Classe de base : BaseScene

Toutes les scenes heritent de `BaseScene` :

```python
from game_libs.scenes import BaseScene

class MyScene(BaseScene):
    def __init__(self):
        super().__init__("my_scene")  # Nom unique
    
    # A implementer :
    def init(self): pass
    def on_enter(self): pass
    def on_exit(self): pass
    def handle_events(self): pass
    def update(self, dt): pass
    def render(self, surface): pass
```

### Proprietes communes

```python
scene.name           # Nom unique de la scene (str)
scene.event_manager  # Acces a EventManager
scene.display_manager  # Acces a DisplayManager
scene.audio_manager  # Acces a AudioManager
scene.options_manager  # Acces a OptionsManager
```

---

## 📖 Scenes existantes

### 1. Welcome Scene

**Localisation** : `game_libs/scenes/welcome.py`

**Fonction** : Ecran de demarrage du jeu (logo, studios, etc.)

**Fonctionnalites :**
- Affichage d'un ecran d'accueil
- Transition automatique ou au clic

**Structure** :
```python
from game_libs.scenes import BaseScene

class WelcomeScene(BaseScene):
    def __init__(self):
        super().__init__("welcome")
    
    def init(self):
        # Charger les ressources une seule fois
        pass
    
    def on_enter(self):
        # Appele a chaque entree dans la scene
        pass
    
    def on_exit(self):
        # Nettoyage a la sortie
        pass
    
    def handle_events(self):
        # Verifier les entrees utilisateur
        pass
    
    def update(self, dt):
        # Logique de mise a jour
        self.event_manager.update(dt)  # Important !
    
    def render(self, surface):
        # Dessiner a l'ecran
        pass
```

**Utilisee pour :**
- Afficher un logo ou splash screen
- Verifier les dependances
- Initialiser le jeu

---

### 2. MainMenu Scene

**Localisation** : `game_libs/scenes/main_menu.py`

**Fonction** : Menu principal du jeu

**Fonctionnalites :**
- Affichage du menu avec options
- Navigation entre les choix
- Demarrage du jeu

**Structure** :
```python
from game_libs.scenes import BaseScene
from game_libs.managers.scene import SceneManager
from game_libs.transitions import FadeIn, FadeOut

class MainMenuScene(BaseScene):
    def __init__(self):
        super().__init__("main_menu")
        self.selected_option = 0
        self.options = ["Play", "Options", "Exit"]
    
    def init(self):
        # Charger les ressources du menu
        self.font = pygame.font.Font(None, 36)
    
    def on_enter(self):
        # Demarrer la musique du menu
        self.audio_manager.play_bgm("menu_theme")
    
    def on_exit(self):
        # Arreter la musique
        self.audio_manager.stop_bgm()
    
    def handle_events(self):
        keys = self.event_manager.get_keys()
        
        # Navigation
        if keys.get("UP") == KeyState.PRESSED:
            self.selected_option = (self.selected_option - 1) % len(self.options)
        if keys.get("DOWN") == KeyState.PRESSED:
            self.selected_option = (self.selected_option + 1) % len(self.options)
        
        # Selection
        if keys.get("ACCEPT") == KeyState.PRESSED:
            if self.selected_option == 0:  # Play
                SceneManager.change_scene(
                    "game",
                    transition_out=FadeOut(800),
                    transition_in=FadeIn(800)
                )
            # ... autres options
    
    def update(self, dt):
        self.event_manager.update(dt)
    
    def render(self, surface):
        surface.fill((0, 0, 0))
        
        # Afficher les options
        for i, option in enumerate(self.options):
            color = (255, 255, 0) if i == self.selected_option else (255, 255, 255)
            text = self.font.render(option, True, color)
            surface.blit(text, (100, 100 + i * 50))
```

**Utilisee pour :**
- Point d'acces principal du jeu
- Navigation vers les differentes scenes
- Options et parametres

---

## ✨ Creer une nouvelle scene

### 📋 Checklist complete

- [ ] Creer le fichier Python
- [ ] Definir la classe heritant de `BaseScene`
- [ ] Implementer les 6 methodes requises
- [ ] Enregistrer dans `__init__.py`
- [ ] Tester le changement de scene

### 📝 Protocole etape par etape

#### Etape 1 : Creer le fichier

Creer un nouveau fichier dans `game_libs/scenes/` :

```
game_libs/scenes/my_scene.py
```

#### Etape 2 : Implementer la classe

```python
# -*- coding: utf-8 -*-

"""
game_libs.scenes.my_scene
_________________________________________
Description breve de votre scene
_________________________________________
@copyright: [Votre nom] 2026
"""

from __future__ import annotations
from typing import TYPE_CHECKING

from .base import BaseScene
from .. import logger

if TYPE_CHECKING:
    from pygame import Surface

class MyScene(BaseScene):
    """
    Description detaillee de votre scene.
    """
    def __init__(self) -> None:
        """Initialize the scene."""
        super().__init__("my_scene")  # Nom unique !
        # Variables d'instance
        self.background = None
        logger.info(f"[{self.__class__.__name__}] Scene initialized")
    
    def init(self) -> None:
        """
        Appele UNE SEULE FOIS au demarrage du jeu.
        Charger les ressources lourdes ici.
        """
        logger.info(f"[{self.__class__.__name__}] Resources loaded")
        # Charger images, sons, donnees, etc.
        # self.background = load_image("background.png")
    
    def on_enter(self) -> None:
        """
        Appele A CHAQUE FOIS qu'on entre dans la scene.
        Reinitialiser l'etat, demarrer la musique, etc.
        """
        logger.info(f"[{self.__class__.__name__}] Scene entered")
        # Reinitialiser variables
        # self.audio_manager.play_bgm("scene_music")
    
    def on_exit(self) -> None:
        """
        Appele A CHAQUE FOIS qu'on quitte la scene.
        Nettoyer et preparer la sortie.
        """
        logger.info(f"[{self.__class__.__name__}] Scene exited")
        # Arreter la musique
        # self.audio_manager.stop_bgm()
    
    def handle_events(self) -> None:
        """
        Gerer les evenements et entrees utilisateur.
        Appele avant update().
        """
        keys = self.event_manager.get_keys()
        
        # Exemple : appuyer sur ESC pour quitter
        # if keys.get("CANCEL") == KeyState.PRESSED:
        #     SceneManager.change_scene("menu")
    
    def update(self, dt: float) -> None:
        """
        Mettre a jour la logique (physique, IA, etc.).
        
        Args:
            dt (float): Delta time en secondes
        """
        # IMPORTANT : Mettre a jour l'EventManager
        self.event_manager.update(dt)
        
        # Votre logique ici
        # self.player.update(dt)
        # self.enemies.update(dt)
    
    def render(self, surface: Surface) -> None:
        """
        Dessiner tout sur la surface.
        Appele apres update().
        
        Args:
            surface (Surface): Surface pygame a remplir
        """
        # Effacer l'ecran
        surface.fill((0, 0, 0))
        
        # Dessiner
        # if self.background:
        #     surface.blit(self.background, (0, 0))
        # self.player.draw(surface)
        # self.enemies.draw(surface)
```

#### Etape 3 : Enregistrer la scene

Editer `game_libs/scenes/__init__.py` :

```python
from .base import BaseScene
from .welcome import WelcomeScene
from .main_menu import MainMenuScene
from .my_scene import MyScene  # 👈 Ajouter cette ligne

__all__ = [
    "BaseScene",
    "WelcomeScene",
    "MainMenuScene",
    "MyScene",  # 👈 Ajouter ici aussi
]
```

#### Etape 4 : Tester

```python
from game_libs.managers.scene import SceneManager

# Dans votre code
SceneManager.change_scene("my_scene")
```

---

## 🔗 Integration avec SceneManager

### Changer vers votre scene

```python
from game_libs.managers.scene import SceneManager
from game_libs.transitions import FadeIn, FadeOut

# Changement simple
SceneManager.change_scene("my_scene")

# Avec transitions
SceneManager.change_scene(
    "my_scene",
    transition_out=FadeOut(duration=800),
    transition_in=FadeIn(duration=800)
)
```

### Acceder aux managers

Depuis votre scene, vous pouvez acceder aux managers :

```python
def my_method(self):
    # Audio
    self.audio_manager.play_se("explosion")
    
    # Events
    keys = self.event_manager.get_keys()
    if keys.get("JUMP") == KeyState.PRESSED:
        self.player.jump()
    
    # Display
    screen_width = self.display_manager.width
    screen_height = self.display_manager.height
    
    # Options
    master_volume = self.options_manager.master_volume
```

---

## 💡 Exemples complets

### Exemple 1 : Scene de gameplay simple

```python
from game_libs.scenes import BaseScene
from game_libs.managers.scene import SceneManager
from game_libs.transitions import FadeOut

class GameScene(BaseScene):
    def __init__(self):
        super().__init__("game")
        self.player_x = 0
        self.player_y = 0
        self.player_speed = 200
    
    def init(self):
        # Charger le niveau
        self.level_data = load_level("level1.json")
        # Charger les sprites
        self.player_sprite = load_image("player.png")
    
    def on_enter(self):
        # Reinitialiser la position du joueur
        self.player_x = 100
        self.player_y = 100
        # Demarrer la musique
        self.audio_manager.play_bgm("gameplay_theme")
    
    def on_exit(self):
        self.audio_manager.stop_bgm()
    
    def handle_events(self):
        keys = self.event_manager.get_keys()
        
        # Pause
        if keys.get("PAUSE") == KeyState.PRESSED:
            SceneManager.change_scene("pause", transition_out=FadeOut(300))
    
    def update(self, dt):
        self.event_manager.update(dt)
        
        # Mouvement du joueur
        keys = self.event_manager.get_keys()
        if keys.get("LEFT") == KeyState.HELD:
            self.player_x -= self.player_speed * dt
        if keys.get("RIGHT") == KeyState.HELD:
            self.player_x += self.player_speed * dt
        if keys.get("UP") == KeyState.HELD:
            self.player_y -= self.player_speed * dt
        if keys.get("DOWN") == KeyState.HELD:
            self.player_y += self.player_speed * dt
    
    def render(self, surface):
        surface.fill((50, 50, 50))  # Fond gris
        
        # Dessiner le joueur
        surface.blit(
            self.player_sprite,
            (self.player_x, self.player_y)
        )
```

### Exemple 2 : Scene de pause

```python
from game_libs.scenes import BaseScene
from game_libs.managers.scene import SceneManager
from game_libs.transitions import FadeIn, FadeOut

class PauseScene(BaseScene):
    def __init__(self):
        super().__init__("pause")
        self.options = ["Resume", "Menu"]
        self.selected = 0
        self.background = None
    
    def init(self):
        self.font = pygame.font.Font(None, 48)
    
    def on_enter(self):
        # Capturer la scene precedente pour le rendu
        # (dans un vrai jeu, vous voudriez sauvegarder un screenshot)
        pass
    
    def handle_events(self):
        keys = self.event_manager.get_keys()
        
        if keys.get("UP") == KeyState.PRESSED:
            self.selected = (self.selected - 1) % len(self.options)
        if keys.get("DOWN") == KeyState.PRESSED:
            self.selected = (self.selected + 1) % len(self.options)
        
        if keys.get("ACCEPT") == KeyState.PRESSED:
            if self.selected == 0:  # Resume
                SceneManager.change_scene(
                    "game",
                    transition_in=FadeIn(300)
                )
            else:  # Menu
                SceneManager.change_scene(
                    "main_menu",
                    transition_out=FadeOut(800),
                    transition_in=FadeIn(800)
                )
    
    def update(self, dt):
        self.event_manager.update(dt)
    
    def render(self, surface):
        # Assombrir l'ecran
        overlay = pygame.Surface(surface.get_size())
        overlay.set_alpha(150)
        overlay.fill((0, 0, 0))
        surface.blit(overlay, (0, 0))
        
        # Afficher le texte
        title = self.font.render("PAUSE", True, (255, 255, 255))
        surface.blit(title, (self.display_manager.width//2 - 50, 100))
        
        # Afficher les options
        for i, option in enumerate(self.options):
            color = (255, 255, 0) if i == self.selected else (255, 255, 255)
            text = self.font.render(option, True, color)
            y = 200 + i * 50
            surface.blit(text, (self.display_manager.width//2 - 50, y))
```

### Exemple 3 : Scene avec animations

```python
from game_libs.scenes import BaseScene
import math

class AnimatedScene(BaseScene):
    def __init__(self):
        super().__init__("animated")
        self.elapsed_time = 0
        self.animation_speed = 2  # radians/second
    
    def update(self, dt):
        self.event_manager.update(dt)
        self.elapsed_time += dt
    
    def render(self, surface):
        surface.fill((20, 20, 40))
        
        # Calculer une position animee
        center_x = self.display_manager.width // 2
        center_y = self.display_manager.height // 2
        radius = 100
        
        # Mouvement circulaire
        angle = self.elapsed_time * self.animation_speed
        x = center_x + math.cos(angle) * radius
        y = center_y + math.sin(angle) * radius
        
        # Dessiner un cercle anime
        pygame.draw.circle(surface, (255, 100, 100), (int(x), int(y)), 20)
```

---

## 🔄 Cycle de vie detaille

```
┌──────────────────────────────────────────────────────────┐
│                 Demarrage du jeu                         │
│           pygame.init() → OptionsManager...              │
│               SceneManager.init()                        │
└────────────────────────┬─────────────────────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │   Pour chaque scene :             │
         │   scene.init() appele UNE FOIS    │
         └────────────────┬──────────────────┘
                          │
                ▼─────────┴─────────▼
    ┌──────────────────┐     ┌─────────────────┐
    │ Scene courante   │     │ Autres scenes   │
    │ on_enter()       │     │ (en attente)    │
    └─────────┬────────┘     └─────────────────┘
              │
    ┌─────────▼────────────────────────┐
    │   Boucle principale              │
    │  ┌────────────────────────────┐  │
    │  │ 1. update(dt)              │  │
    │  │ 2. handle_events()         │  │
    │  │ 3. render(surface)         │  │
    │  │ (repete a 60 FPS)          │  │
    │  └────────────────────────────┘  │
    │   Jusqu'a change_scene()         │
    └─────────┬────────────────────────┘
              │
    ┌─────────▼────────────────────────┐
    │   Changement de scene            │
    │   current.on_exit()              │
    │   next.on_enter()                │
    │   (transitions optionnelles)     │
    └─────────┬────────────────────────┘
              │
              ▼
    ┌─────────────────────────────────┐
    │   Reprise de la boucle avec     │
    │   la nouvelle scene             │
    └─────────────────────────────────┘
```

---

## ⚠️ Erreurs courantes

### 1. Oublier `self.event_manager.update(dt)`

```python
# ❌ MAUVAIS
def update(self, dt):
    # Les entrees ne fonctionnent pas !
    pass

# ✅ CORRECT
def update(self, dt):
    self.event_manager.update(dt)  # IMPORTANT !
    # ... votre code
```

### 2. Ne pas enregistrer la scene

```python
# Si vous oubliez dans __init__.py :
# AttributeError: Scene 'my_scene' not found!
```

### 3. Utiliser le meme nom pour deux scenes

```python
# ❌ MAUVAIS - deux scenes "menu"
class MenuScene(BaseScene):
    def __init__(self):
        super().__init__("menu")  # Deja utilise !

# ✅ CORRECT - noms uniques
class MainMenuScene(BaseScene):
    def __init__(self):
        super().__init__("main_menu")

class OptionsMenuScene(BaseScene):
    def __init__(self):
        super().__init__("options_menu")
```

### 4. Charger des ressources lourdes dans on_enter()

```python
# ❌ MAUVAIS - ralentit le changement de scene
def on_enter(self):
    self.map_sprite = load_huge_image("map.png")

# ✅ CORRECT - charger dans init()
def init(self):
    self.map_sprite = load_huge_image("map.png")

def on_enter(self):
    self.position.reset()
```

---

## 🐛 Depannage

### La scene n'est pas trouvee

```
AttributeError: Scene 'my_scene' not found!
```

**Solutions :**
1. Verifier que la scene est enregistree dans `__init__.py`
2. Verifier que le nom passe a `super().__init__()` est correct
3. Verifier l'orthographe du nom dans `change_scene()`

### Les entrees ne fonctionnent pas

**Solutions :**
1. Verifier que `self.event_manager.update(dt)` est appele dans `update()`
2. Verifier que `handle_events()` est appele par SceneManager
3. Verifier la configuration de EventManager

### L'ecran reste noir

**Solutions :**
1. Verifier que `render()` appelle `surface.fill()` ou dessine quelque chose
2. Verifier que `DisplayManager.flip()` est appele
3. Verifier que la scene est correctement activee

### Musique ne s'arrete pas en quittant

**Solutions :**
1. Implementer `on_exit()` et appeler `self.audio_manager.stop_bgm()`
2. Verifier que `on_exit()` est appele

---

## 📚 References

- [SceneManager.md](SceneManager.md) - Gestion des changements
- [Transitions.md](Transitions.md) - Effets de transition
- [EventManager.md](EventManager.md) - Entrees utilisateur
- [AudioManager.md](AudioManager.md) - Gestion du son

---

## 💡 Conseils de design

1. **Une scene = une partie coherente du jeu**
2. **Charger les ressources lourdes dans `init()`, pas dans `on_enter()`**
3. **Toujours appeler `event_manager.update(dt)` dans `update()`**
4. **Utiliser des noms explicites pour les scenes**
5. **Utiliser `on_exit()` pour nettoyer (musique, timers, etc.)**

---

**Version** : 1.0  
**Derniere mise a jour** : 20 janvier 2026  
**Auteur** : Franck Lafiteau
