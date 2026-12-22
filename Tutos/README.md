# 📚 Tutoriels Shift Project

Bienvenue dans la documentation complete du **Shift Project** ! Ce dossier contient des guides detailles pour tous les systemes du jeu.

## 🗺️ Plan de navigation

```
Shift Project
├── 🔧 Systeme de Scenes & Transitions
│   ├── 📡 SceneManager (gestion des scenes)
│   ├── 📖 Scenes (architecture et creation)
│   └── 🎬 Transitions (effets et creation)
├── 🔊 Managers specialises
│   ├── 📚 Managers (vue d'ensemble)
│   ├── 🔊 AudioManager
│   ├── 🖥️  DisplayManager
│   ├── 🎮 EventManager
│   └── ⚙️  OptionsManager
```

---

## 📚 Tutoriels - Systeme de scenes & transitions

### [SceneManager.md](SceneManager.md) - 📡 Gestionnaire de scenes

Gestion centralisee de toutes les scenes et transitions du jeu.

**Quand l'utiliser :**
- Changer de scene (menu → jeu → options)
- Ajouter des transitions visuelles
- Acceder a la scene actuelle
- Revenir a la scene precedente

**Liens connexes :**
- [📖 Tutoriel des scenes](Scenes.md) - Architecture et creation
- [🎬 Tutoriel des transitions](Transitions.md) - Effets et creation

---

### [Scenes.md](Scenes.md) - 📖 Systeme de scenes

Guide complet sur le systeme de scenes : architecture, scenes existantes, et comment creer une nouvelle scene.

**Sections :**
- 📖 **Scenes existantes** : Welcome, MainMenu
- ✨ **Creer une nouvelle scene** : protocole et checklist complete
- 🔗 **Integration** : comment enregistrer votre scene
- 💡 **Exemples complets** de scenes personnalisees

**Liens connexes :**
- [SceneManager.md](SceneManager.md) - Gestion des changements de scene
- [Transitions.md](Transitions.md) - Transitions lors des changements
- [EventManager.md](EventManager.md) - Gestion des entrees utilisateur

---

### [Transitions.md](Transitions.md) - 🎬 Systeme de transitions

Guide complet sur les effets de transition : types existants, fonctions d'easing, et comment creer une transition personnalisee.

**Sections :**
- 🎬 **Transitions existantes** : Fade, Particules, Video
- ✨ **Creer une transition personnalisee** : protocole et templates
- ⏱️ **Fonctions d'easing** : liste complete et exemples
- 💡 **Exemples complets** de transitions personnalisees

**Liens connexes :**
- [SceneManager.md](SceneManager.md) - Integration avec les changements de scene
- [Scenes.md](Scenes.md) - Transitions entre scenes

---

## 📚 Tutoriels - Managers specialises

### � [Managers.md](Managers.md)

Vue d'ensemble du systeme de managers et guide rapide d'utilisation.

**Contient :**
- Architecture generale des managers
- Ordre d'initialisation
- Vue generale de chaque manager
- Conseils d'utilisation
- Depannage des managers

**Liens connexes :**
- [AudioManager.md](AudioManager.md) - Details sur la gestion audio
- [DisplayManager.md](DisplayManager.md) - Details sur l'affichage
- [EventManager.md](EventManager.md) - Details sur les entrees
- [OptionsManager.md](OptionsManager.md) - Details sur les parametres

---

### �🔊 [AudioManager](AudioManager.md)

Gestion complete du systeme audio du jeu.

**Fonctionnalites :**
- 4 types de sons : BGM, BGS, ME, SE
- Gestion hierarchique des volumes
- Support fade-in/fade-out
- Gestion multi-canaux
- Chargement automatique des assets

---

### 🖥️ [DisplayManager](DisplayManager.md)

Gestion de la fenetre et de l'affichage du jeu.

**Fonctionnalites :**
- Creation et gestion de la fenetre
- Mode plein ecran
- VSync et limitation de FPS
- Calcul du delta time
- Captures d'ecran

---

### 🎮 [EventManager](EventManager.md)

Gestion des entrees utilisateur et du systeme de timers.

**Fonctionnalites :**
- Mapping configurable des touches
- Support des manettes
- Detection d'etats (PRESSED, HELD, RELEASED)
- Systeme de timers
- Support multi-plateforme

---

### ⚙️ [OptionsManager](OptionsManager.md)

Gestion centralisee des parametres et options du jeu.

**Fonctionnalites :**
- Sauvegarde/chargement (JSON)
- Gestion des volumes
- Parametres d'affichage
- Configuration des touches
- Synchronisation avec les autres managers

---

## 🎯 Guides rapides

### Je veux...

**...comprendre l'architecture generale des managers**
→ Allez a [Managers.md](Managers.md) section *"🏗️ Architecture des Managers"*

**...creer une nouvelle scene**
→ Allez a [Scenes.md](Scenes.md) section *"✨ Creer une nouvelle scene"*

**...creer un effet de transition personnalise**
→ Allez a [Transitions.md](Transitions.md) section *"✨ Creer une transition personnalisee"*

**...changer de scene avec une transition**
→ Allez a [SceneManager.md](SceneManager.md) section *"🔄 Changer de scene"*

**...configurer les controles du joueur**
→ Allez a [EventManager.md](EventManager.md)

**...gerer la musique et les sons**
→ Allez a [AudioManager.md](AudioManager.md)

**...ajuster l'affichage (fenetre, FPS)**
→ Allez a [DisplayManager.md](DisplayManager.md)

**...creer un menu d'options**
→ Allez a [OptionsManager.md](OptionsManager.md)

---

## 📖 Ordre de lecture recommande

### Pour debuter
1. [SceneManager.md](SceneManager.md) - Comprendre le systeme de base
2. [Scenes.md](Scenes.md) - Architecture et scenes existantes
3. [Transitions.md](Transitions.md) - Ajouter des effets visuels

### Pour les managers
4. [EventManager.md](EventManager.md) - Gestion des entrees
5. [DisplayManager.md](DisplayManager.md) - Gestion de l'affichage
6. [AudioManager.md](AudioManager.md) - Gestion du son
7. [OptionsManager.md](OptionsManager.md) - Gestion des parametres

---

## 🔗 References croisees

### Par concept

**Gestion du cycle de vie :**
- [Scenes.md](Scenes.md) - Cycle de vie des scenes (init, enter, exit, update, render)
- [SceneManager.md](SceneManager.md) - Gestion des etats de transition

**Interactions utilisateur :**
- [EventManager.md](EventManager.md) - Capturer les entrees
- [Scenes.md](Scenes.md) - `handle_events()` dans les scenes

**Transitions visuelles :**
- [Transitions.md](Transitions.md) - Tous les types de transitions
- [SceneManager.md](SceneManager.md) - Integration des transitions
- [Scenes.md](Scenes.md) - Transitions lors des changements

**Audio :**
- [AudioManager.md](AudioManager.md) - Gestion du son
- [OptionsManager.md](OptionsManager.md) - Gestion des volumes
- [Scenes.md](Scenes.md) - `on_enter()`/`on_exit()` pour la musique

**Parametres du jeu :**
- [OptionsManager.md](OptionsManager.md) - Sauvegarde/chargement
- [DisplayManager.md](DisplayManager.md) - Parametres d'affichage
- [AudioManager.md](AudioManager.md) - Parametres audio

---

## 🚀 Initialisation rapide

```python
# import built-in modules
import pygame
from game_libs.managers.audio import AudioManager
from game_libs.managers.scene import SceneManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.options import OptionsManager

def main():
    """Main function to run the game."""
    # Initialize pygame
    pygame.init()

    # Initialize managers (dans cet ordre!)
    OptionsManager.init()
    DisplayManager.init()
    AudioManager.init()
    SceneManager.init()

    # Load the first scene
    SceneManager.change_scene("Welcome")

    # Main game loop
    running = True
    while running:
        # Tick and get delta time
        DisplayManager.tick()
        dt = DisplayManager.get_delta_time()

        # Check for QUIT event
        if pygame.event.peek(pygame.QUIT):
            running = False

        # Update managers
        AudioManager.cleanup()
        SceneManager.update(dt)

        # Handle events
        SceneManager.handle_events()

        # Render
        SceneManager.render(DisplayManager.get_surface())

        # Update display
        DisplayManager.flip()

    # Exit
    DisplayManager.shutdown()
    OptionsManager.save()
    pygame.quit()

if __name__ == "__main__":
    main()
```

Pour plus de details, consultez [SceneManager.md](SceneManager.md) section *"🚀 Initialisation"*.

---

## 💡 Conseils

- 📖 Lisez les sections "Description" en premier pour une vue d'ensemble
- 💻 Testez les exemples de code au fur et a mesure
- 🔍 Utilisez les liens pour naviguer entre concepts lies
- ⚠️ Consultez "🐛 Depannage" en cas de probleme

---

## 🐛 Problemes courants

**La scene ne change pas**
→ Voir [SceneManager.md](SceneManager.md#🐛-depannage)

**La transition ne s'affiche pas**
→ Voir [Transitions.md](Transitions.md#🐛-depannage)

**Les touches ne repondent pas**
→ Voir [EventManager.md](EventManager.md#🐛-depannage)

**Pas de son**
→ Voir [AudioManager.md](AudioManager.md#🐛-depannage)

**Fenetre ne s'affiche pas**
→ Voir [DisplayManager.md](DisplayManager.md#🐛-depannage)

---

## 📝 Conventions

- `CamelCase` : Classes, methodes
- `snake_case` : Variables, fonctions
- `UPPERCASE` : Constantes
- `"quoted"` : Noms de scenes, fichiers
- [Lien](file.md) : References vers autres tutoriels

---

## 📞 Support

Pour toute question ou probleme :

1. Consultez d'abord les tutoriels detailles
2. Verifiez les exemples de code fournis
3. Activez les logs en mode DEBUG (voir [SceneManager.md](SceneManager.md#🐛-depannage))

---

## 📄 Licence

© Lafiteau Franck - Shift Project

---

**Version** : 2.0  
**Derniere mise a jour** : 20 janvier 2026  
**Auteur** : Franck Lafiteau

### Bon developpement ! 🚀
