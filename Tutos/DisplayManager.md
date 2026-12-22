# DisplayManager - Guide d'utilisation

## 📖 Description

Le **DisplayManager** gere tout ce qui concerne l'affichage et la fenetre du jeu : creation de la fenetre, gestion du mode plein ecran, VSync, FPS, captures d'ecran, et plus encore.

**Voir aussi :**
- [📚 Managers.md](Managers.md) - Vue d'ensemble des managers
- [⚙️ OptionsManager.md](OptionsManager.md) - Parametres d'affichage
- [📖 Scenes.md](Scenes.md) - Utilisation dans les scenes
- [README.md](README.md) - Plan de navigation generale

---

## 🎯 Caracteristiques principales

- Gestion de la fenetre et de sa surface d'affichage
- Support du mode plein ecran
- Gestion du VSync (synchronisation verticale)
- Limitation du framerate (FPS)
- Calcul automatique du delta time
- Captures d'ecran
- Gestion du curseur

---

## 🚀 Initialisation

### init()

Initialise la fenetre de jeu avec les parametres souhaites.

```python
from game_libs.managers.display import DisplayManager

# Initialisation avec parametres par defaut (depuis config)
DisplayManager.init()

# Initialisation personnalisee
DisplayManager.init(
    width=1920,
    height=1080,
    caption="Mon Super Jeu",
    fullscreen=False,
    flags=0  # Flags pygame additionnels
)
```

**Parametres :**

- `width` : Largeur de la fenetre (defaut : valeur dans config)
- `height` : Hauteur de la fenetre (defaut : valeur dans config)
- `caption` : Titre de la fenetre
- `fullscreen` : Demarrer en plein ecran
- `flags` : Flags pygame supplementaires (ex: `pygame.RESIZABLE`)

---

## 🖼️ Acces a la surface d'affichage

### get_surface()

Recupere la surface principale pour effectuer le rendu.

```python
surface = DisplayManager.get_surface()

# Utilisation dans la boucle de rendu
def render():
    surface = DisplayManager.get_surface()
    surface.fill((0, 0, 0))  # Fond noir
    # ... dessiner le jeu ...
    DisplayManager.flip()
```

**⚠️ Important :** Leve une `RuntimeError` si le DisplayManager n'est pas initialise.

---

## 📏 Informations sur la fenetre

### Dimensions

```python
# Obtenir la largeur
width = DisplayManager.get_width()

# Obtenir la hauteur
height = DisplayManager.get_height()

# Obtenir les deux en meme temps
width, height = DisplayManager.get_size()
```

### Etat du plein ecran

```python
# Verifier si en plein ecran
is_fullscreen = DisplayManager.is_fullscreen()

# Basculer entre fenetre et plein ecran
DisplayManager.toggle_fullscreen()
```

**Exemple d'utilisation :**

```python
# Touche F11 pour basculer le plein ecran
def handle_input(event):
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_F11:
            DisplayManager.toggle_fullscreen()
```

---

## ⏱️ Gestion du temps et FPS

### tick()

Gere le timing et calcule le delta time. **A appeler une fois par frame au debut de la boucle.**

```python
# Boucle de jeu basique
running = True
while running:
    DisplayManager.tick()  # Met a jour le delta time et gere le FPS cap
    dt = DisplayManager.get_delta_time()
    
    # Logique de jeu avec dt
    update(dt)
    render()
    DisplayManager.flip()
```

### get_delta_time()

Retourne le temps ecoule depuis la derniere frame en secondes.

```python
dt = DisplayManager.get_delta_time()

# Utilisation pour un mouvement fluide
player_x += player_speed * dt  # pixels par seconde
```

### Gestion du FPS

```python
# Definir une limite de FPS
DisplayManager.set_fps_cap(60)  # Limiter a 60 FPS

# Pas de limite (attention a la consommation CPU/GPU)
DisplayManager.set_fps_cap(0)

# Obtenir la limite actuelle
fps_cap = DisplayManager.get_fps_cap()

# Obtenir le FPS actuel
current_fps = DisplayManager.get_fps()
print(f"FPS: {current_fps:.2f}")
```

**Exemple d'affichage FPS :**

```python
import pygame

def render_fps():
    surface = DisplayManager.get_surface()
    fps = DisplayManager.get_fps()
    font = pygame.font.Font(None, 36)
    fps_text = font.render(f"FPS: {fps:.1f}", True, (255, 255, 255))
    surface.blit(fps_text, (10, 10))
```

---

## 🔄 VSync (Synchronisation verticale)

Le VSync synchronise le framerate avec le taux de rafraichissement de l'ecran pour eviter le tearing.

```python
# Activer le VSync
DisplayManager.set_vsync(True)

# Desactiver le VSync
DisplayManager.set_vsync(False)

# Verifier l'etat
is_enabled = DisplayManager.is_vsync_enabled()
```

**⚠️ Note :** Changer le VSync necessite de recreer la fenetre (peut causer un bref flash).

**Recommandation :**

- VSync ON + FPS cap 0 : Framerate limite par l'ecran (60 Hz = 60 FPS)
- VSync OFF + FPS cap 60 : Framerate constant a 60 FPS sans tearing potentiel

---

## 🖱️ Gestion du curseur

```python
# Afficher le curseur
DisplayManager.show_cursor(True)

# Masquer le curseur
DisplayManager.show_cursor(False)

# Exemple : masquer en jeu, afficher dans les menus
def enter_game():
    DisplayManager.show_cursor(False)

def enter_menu():
    DisplayManager.show_cursor(True)
```

---

## 🎨 Personnalisation de la fenetre

### Changer le titre

```python
# Changer le titre de la fenetre
DisplayManager.set_caption("Chapitre 2 : La foret mysterieuse")

# Dynamique selon l'etat du jeu
def update_title(level_name):
    DisplayManager.set_caption(f"Mon Jeu - {level_name}")
```

### Definir l'icone

```python
# Definir l'icone de la fenetre
DisplayManager.set_icon("assets/icon.png")

# L'icone est automatiquement chargee depuis config.ICON_PATH lors de init()
```

---

## 📸 Captures d'ecran

### save_screenshot()

Sauvegarde l'etat actuel de l'ecran en PNG.

```python
# Nom automatique avec timestamp
DisplayManager.save_screenshot()
# Cree : cache/screenshots/screenshot_20260114_153045.png

# Nom personnalise
DisplayManager.save_screenshot("victoire_niveau_1.png")
```

**Configuration :** Le dossier de destination est defini par `config.SCREENSHOTS_FOLDER`.

**Exemple d'utilisation :**

```python
# Touche F12 pour screenshot
def handle_input(event):
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_F12:
            DisplayManager.save_screenshot()
            print("Screenshot sauvegardee !")
```

---

## 🎞️ Rendu et affichage

### flip()

Met a jour l'affichage (swap des buffers). **A appeler apres chaque rendu complet.**

```python
def render():
    surface = DisplayManager.get_surface()
    
    # Dessiner le fond
    surface.fill((20, 20, 40))
    
    # Dessiner les sprites, UI, etc.
    draw_game_objects(surface)
    draw_ui(surface)
    
    # Afficher a l'ecran
    DisplayManager.flip()
```

---

## 🛑 Fermeture

### shutdown()

Ferme proprement le DisplayManager. **A appeler avant de quitter le jeu.**

```python
# A la fin du jeu
def cleanup():
    DisplayManager.shutdown()
    pygame.quit()
```

---

## 📋 Exemple complet

```python
import pygame
from game_libs.managers.display import DisplayManager

# Initialisation de pygame
pygame.init()

# Configuration du DisplayManager
DisplayManager.init(
    width=1280,
    height=720,
    caption="Mon Jeu Genial",
    fullscreen=False
)

# Configuration VSync et FPS
DisplayManager.set_vsync(True)
DisplayManager.set_fps_cap(60)

# Masquer le curseur en jeu
DisplayManager.show_cursor(False)

# Boucle de jeu
running = True
clock_counter = 0

while running:
    # Gestion des evenements
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F11:
                DisplayManager.toggle_fullscreen()
            elif event.key == pygame.K_F12:
                DisplayManager.save_screenshot()
    
    # Mise a jour du timing
    DisplayManager.tick()
    dt = DisplayManager.get_delta_time()
    
    # Logique du jeu
    update_game(dt)
    
    # Rendu
    surface = DisplayManager.get_surface()
    surface.fill((30, 30, 50))
    
    render_game(surface)
    
    # Afficher FPS (toutes les 30 frames)
    clock_counter += 1
    if clock_counter % 30 == 0:
        fps = DisplayManager.get_fps()
        print(f"FPS: {fps:.1f}")
    
    DisplayManager.flip()

# Nettoyage
DisplayManager.shutdown()
pygame.quit()
```

---

## 🔧 Integration avec OptionsManager

Le DisplayManager fonctionne main dans la main avec l'OptionsManager pour gerer les parametres :

```python
from game_libs.managers.options import OptionsManager
from game_libs.managers.display import DisplayManager

# L'OptionsManager synchronise automatiquement les parametres
OptionsManager.init()  # Charge et applique les options sauvegardees

# Changer les options (synchronise automatiquement)
OptionsManager.set_fullscreen(True)
OptionsManager.set_vsync(True)
OptionsManager.set_fps_cap(144)

# Sauvegarder les changements
OptionsManager.save()
```

---

## ⚠️ Notes importantes

1. **Ordre d'initialisation** : Appelez `pygame.init()` avant `DisplayManager.init()`

2. **tick() obligatoire** : Sans appeler `tick()`, le delta time reste a 0 et le FPS n'est pas gere

3. **Recreation de fenetre** : Les operations suivantes recreent la fenetre :
   - `toggle_fullscreen()`
   - `set_vsync()`

   Cela peut causer un bref flash ou perdre le contexte OpenGL si utilise.

4. **Performance** :

   - VSync limite naturellement le FPS au taux de rafraichissement de l'ecran
   - Sans VSync, utilisez `set_fps_cap()` pour limiter la consommation CPU/GPU

5. **Screenshots** : Les screenshots sont en format PNG et incluent tout ce qui est affiche a l'ecran

---

## 🐛 Debogage

Activez les logs pour voir les operations du DisplayManager :

```python
from game_libs import config

config.LOG_DEBUG = True
```

Messages de log typiques :

```text
[DisplayManager] Display initialized: 1920x1080, fullscreen=False
[DisplayManager] VSync enabled
[DisplayManager] FPS cap set to: 60
[DisplayManager] Screenshot saved to: cache/screenshots/screenshot_20260114_153045.png
```

---

## 💡 Conseils d'utilisation

1. **Mode plein ecran** : Proposez toujours un raccourci clavier (ex: F11) pour entrer/sortir du plein ecran

2. **FPS cap** : Pour un jeu 2D, 60 FPS est generalement suffisant et economise de l'energie

3. **Delta time** : Utilisez toujours le delta time pour les mouvements et animations pour assurer une fluidite constante

4. **VSync vs FPS cap** :
   - Jeu competitif : VSync OFF, FPS cap eleve (120-144)
   - Jeu casual : VSync ON, pas de FPS cap
   - Economie d'energie : VSync ON ou FPS cap 60

5. **Debug** : Affichez le FPS pendant le developpement pour detecter les problemes de performance
