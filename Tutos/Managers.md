# Managers - Vue d'ensemble

## 📖 Description

Les **Managers** sont des systemes centralises qui gerent differents aspects du jeu. Ils fournissent une interface unique pour acceder aux fonctionnalites importantes et facilitent l'integration entre les differentes parties du jeu.

**Voir aussi :**
- [README.md](README.md) - Plan de navigation generale
- [SceneManager.md](SceneManager.md) - Gestion des scenes

---

## 🏗️ Architecture des Managers

```
┌─────────────────────────────────────────────────────────────┐
│              Managers - Systeme centralise                  │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────────────────┐    ┌──────────────────────┐           │
│  │ DisplayManager   │    │  AudioManager        │           │
│  ├──────────────────┤    ├──────────────────────┤           │
│  │ • Fenetre        │    │ • BGM (musique)      │           │
│  │ • Plein ecran    │    │ • BGS (ambiance)     │           │
│  │ • FPS            │    │ • ME (musicaux)      │           │
│  │ • Delta time     │    │ • SE (effets)        │           │
│  │ • Screenshots    │    │ • Volumes            │           │
│  └──────────────────┘    └──────────────────────┘           │
│                                                             │
│  ┌──────────────────┐    ┌──────────────────────┐           │
│  │ EventManager     │    │  OptionsManager      │           │
│  ├──────────────────┤    ├──────────────────────┤           │
│  │ • Clavier        │    │ • Parametres         │           │
│  │ • Manette        │    │ • Volumes            │           │
│  │ • Etats (P/H/R)  │    │ • Affichage          │           │
│  │ • Timers         │    │ • Sauvegarde JSON    │           │
│  │ • Configurations │    │ • Chargement         │           │
│  └──────────────────┘    └──────────────────────┘           │
│                                                             │
│  ┌───────────────────────────────────────────┐              │
│  │    SceneManager + Transitions             │              │
│  ├───────────────────────────────────────────┤              │
│  │ • Gestion des scenes                      │              │
│  │ • Changement de scene                     │              │
│  │ • Transitions visuelles                   │              │
│  │ • Historique                              │              │
│  └───────────────────────────────────────────┘              │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔄 Ordre d'initialisation

**IMPORTANT : Respectez cet ordre !**

```python
import pygame
from game_libs.managers.options import OptionsManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.audio import AudioManager
from game_libs.managers.scene import SceneManager

def main():
    # 1. Initialisation pygame
    pygame.init()
    
    # 2. OptionsManager en premier (charge les parametres sauvegardes)
    OptionsManager.init()
    
    # 3. DisplayManager (cree la fenetre selon les options)
    DisplayManager.init()
    
    # 4. AudioManager (initialise le son)
    AudioManager.init()
    
    # 5. SceneManager (charge les scenes)
    SceneManager.init()
    
    # 6. Demarrer sur la premiere scene
    SceneManager.change_scene("welcome")
    
    # Boucle principale...
```

---

## 📡 DisplayManager

**Responsabilites :**
- Creation et gestion de la fenetre
- Gestion du fullscreen
- Calcul du delta time
- Limitation de FPS
- Gestion de l'affichage

**Acces :**
```python
from game_libs.managers.display import DisplayManager

DisplayManager.width          # Largeur en pixels
DisplayManager.height         # Hauteur en pixels
DisplayManager.get_surface()  # Surface pour dessiner
DisplayManager.flip()         # Mettre a jour l'ecran
DisplayManager.tick()         # Avancer d'une frame
DisplayManager.get_delta_time()  # Temps ecoule (secondes)
```

**Voir aussi :** [DisplayManager.md](DisplayManager.md)

---

## 🔊 AudioManager

**Responsabilites :**
- Gestion de la musique (BGM)
- Gestion des sons d'ambiance (BGS)
- Gestion des effets musicaux (ME)
- Gestion des effets sonores (SE)
- Controle des volumes

**Acces :**
```python
from game_libs.managers.audio import AudioManager

# Jouer de la musique
AudioManager.play_bgm("menu_theme")
AudioManager.stop_bgm()

# Jouer un effet sonore
AudioManager.play_se("explosion")

# Volumes
AudioManager.set_master_volume(0.8)
AudioManager.get_master_volume()
```

**Voir aussi :** [AudioManager.md](AudioManager.md)

---

## 🎮 EventManager

**Responsabilites :**
- Gestion des entrees clavier
- Gestion des manettes
- Detection d'etats (PRESSED, HELD, RELEASED)
- Gestion des timers
- Configuration des controles

**Acces :**
```python
from game_libs.managers.event import EventManager, KeyState

# Obtenir les etats des touches
keys = EventManager.get_keys()

# Verifier une touche
if keys.get("JUMP") == KeyState.PRESSED:  # Une seule fois
    player.jump()

if keys.get("RIGHT") == KeyState.HELD:    # Continu
    player.move_right(dt)

# Timers
EventManager.set_timer("cooldown", 1.0)  # 1 seconde
if EventManager.is_timer_done("cooldown"):
    print("Cooldown termine !")
```

**Voir aussi :** [EventManager.md](EventManager.md)

---

## ⚙️ OptionsManager

**Responsabilites :**
- Gestion des parametres du jeu
- Sauvegarde/chargement (JSON)
- Synchronisation avec les autres managers
- Gestion des volumes
- Gestion des parametres d'affichage

**Acces :**
```python
from game_libs.managers.options import OptionsManager

# Volumes
OptionsManager.set_master_volume(0.8)
OptionsManager.get_master_volume()

# Affichage
OptionsManager.set_fullscreen(True)
OptionsManager.get_fullscreen()

# Sauvegarde
OptionsManager.set_option("custom_setting", "value")
OptionsManager.save()  # Ecrire dans cache/settings.json
```

**Voir aussi :** [OptionsManager.md](OptionsManager.md)

---

## 📡 SceneManager

**Responsabilites :**
- Gestion des scenes
- Changement de scene
- Gestion des transitions
- Cycle de vie des scenes
- Historique des scenes

**Acces :**
```python
from game_libs.managers.scene import SceneManager
from game_libs.transitions import FadeIn, FadeOut

# Changer de scene
SceneManager.change_scene("game")

# Avec transitions
SceneManager.change_scene(
    "game",
    transition_out=FadeOut(800),
    transition_in=FadeIn(800)
)

# Acces aux scenes
current = SceneManager.get_current_scene()
previous = SceneManager.get_previous_scene()
```

**Voir aussi :**
- [SceneManager.md](SceneManager.md)
- [Scenes.md](Scenes.md)
- [Transitions.md](Transitions.md)

---

## 🔗 Acces depuis une scene

Depuis n'importe quelle scene, vous avez acces aux managers :

```python
from game_libs.scenes import BaseScene

class MyScene(BaseScene):
    def my_method(self):
        # Display
        width = self.display_manager.width
        
        # Audio
        self.audio_manager.play_se("click")
        
        # Events
        keys = self.event_manager.get_keys()
        if keys.get("JUMP") == KeyState.PRESSED:
            pass
        
        # Options
        volume = self.options_manager.master_volume
```

---

## 💡 Conseils d'utilisation

### 1. Utiliser les managers des que possible

```python
# ❌ MAUVAIS - Code specialise pour chaque cas
if keyboard.is_pressed("space"):
    player.jump()

# ✅ BON - Utiliser EventManager
keys = self.event_manager.get_keys()
if keys.get("JUMP") == KeyState.PRESSED:
    player.jump()
```

### 2. Respecter l'ordre d'initialisation

```python
# ❌ MAUVAIS - Ordre incorrect
AudioManager.init()  # Pas d'options encore !
OptionsManager.init()

# ✅ CORRECT
OptionsManager.init()
DisplayManager.init()
AudioManager.init()
SceneManager.init()
```

### 3. Appeler les mises a jour

```python
# ❌ MAUVAIS - Oublier les updates
while running:
    SceneManager.render(surface)
    DisplayManager.flip()

# ✅ CORRECT
while running:
    DisplayManager.tick()
    dt = DisplayManager.get_delta_time()
    
    SceneManager.update(dt)  # Important !
    SceneManager.handle_events()
    SceneManager.render(surface)
    DisplayManager.flip()
```

### 4. Sauvegarder les options avant de quitter

```python
# ❌ MAUVAIS - Options perdues
pygame.quit()

# ✅ CORRECT
OptionsManager.save()
pygame.quit()
```

---

## 🐛 Depannage

### "Manager non initialise"

```
AttributeError: NoneType object has no attribute...
```

**Solutions :**
1. Verifier que `Manager.init()` est appele
2. Verifier l'ordre d'initialisation
3. Verifier que les dependances sont initialisees

### Les parametres ne se sauvegardent pas

**Solutions :**
1. Appeler `OptionsManager.save()` apres les modifications
2. Verifier les permissions du dossier `cache`
3. Verifier que les parametres sont correctement definis

### Les entrees ne fonctionnent pas

**Solutions :**
1. Appeler `EventManager.update(dt)` dans `Scene.update()`
2. Verifier que `SceneManager.handle_events()` est appele
3. Verifier la configuration des touches

### Pas de son

**Solutions :**
1. Verifier que `AudioManager.init()` est appele
2. Verifier que les fichiers audio existent
3. Verifier les volumes (Master et categories)
4. Verifier que `AudioManager.cleanup()` est appele dans la boucle

---

## 📚 References completes

| Manager        | Responsabilite         | Fichier                                    |
|----------------|------------------------|--------------------------------------------|
| DisplayManager | Fenetre et affichage   | [DisplayManager.md](DisplayManager.md)     |
| AudioManager   | Son et musique         | [AudioManager.md](AudioManager.md)         |
| EventManager   | Entrees et timers      | [EventManager.md](EventManager.md)         |
| OptionsManager | Parametres             | [OptionsManager.md](OptionsManager.md)     |
| SceneManager   | Scenes et transitions  | [SceneManager.md](SceneManager.md)         |

---

**Version** : 1.0  
**Derniere mise a jour** : 20 janvier 2026  
**Auteur** : Franck Lafiteau
