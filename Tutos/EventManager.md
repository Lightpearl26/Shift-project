# EventManager - Guide d'utilisation

## 📖 Description

Le **EventManager** gere tous les evenements d'entree utilisateur du jeu : clavier, manette (gamepad), et systeme de timers. Il traduit les entrees physiques en actions de jeu et permet de detecter les etats de touches (pressee, maintenue, relachee).

**Voir aussi :**
- [📚 Managers.md](Managers.md) - Vue d'ensemble des managers
- [📖 Scenes.md](Scenes.md) - Utilisation dans les scenes
- [SceneManager.md](SceneManager.md) - Gestion des scenes
- [README.md](README.md) - Plan de navigation generale

---

## 🎯 Caracteristiques principales

- Mapping des touches clavier configurables
- Support des manettes de jeu (gamepads)
- Detection d'etats : PRESSED, HELD, RELEASED (fusion clavier + manette)
- Systeme de timers integre avec pause/reprise
- Validation des mappings (codes >= 0)

---

## 🎮 Etats des touches (KeyState)

Le systeme utilise un enum `KeyState` pour representer l'etat des touches :

```python
from game_libs.managers.event import KeyState

# Etats possibles
KeyState.RELEASED  # Touche relachee (non pressee)
KeyState.PRESSED   # Touche vient d'etre pressee (ce frame)
KeyState.HELD      # Touche maintenue (plusieurs frames)
```

**Difference importante :**

- `PRESSED` : Ne se declenche qu'une seule frame (frame d'appui)
- `HELD` : Se declenche tant que la touche reste enfoncee apres le premier frame
- `RELEASED` : Touche non pressee

---

## ⌨️ Configuration des touches

### Actions disponibles par defaut

Le systeme definit 7 actions standard :

- `UP` : Deplacement vers le haut
- `DOWN` : Deplacement vers le bas
- `LEFT` : Deplacement vers la gauche
- `RIGHT` : Deplacement vers la droite
- `JUMP` : Saut
- `SPRINT` : Course/Sprint
- `PAUSE` : Pause

### Mapping clavier

Les touches sont definies dans le fichier `config.py` avec des scancodes pygame :

```python
# Dans config.py
from pygame import K_UP, K_DOWN, K_LEFT, K_RIGHT, K_z, K_w, K_SPACE, K_LSHIFT, K_ESCAPE

KEYS_UP = {K_UP, K_z}           # Fleche haut ou Z
KEYS_DOWN = {K_DOWN}            # Fleche bas
KEYS_LEFT = {K_LEFT}            # Fleche gauche
KEYS_RIGHT = {K_RIGHT}          # Fleche droite
KEYS_JUMP = {K_SPACE, K_w}      # Espace ou W
KEYS_SPRINT = {K_LSHIFT}        # Shift gauche
KEYS_PAUSE = {K_ESCAPE}         # Echap
```

### Changer le mapping en cours de jeu

```python
from game_libs.managers.event import EventManager

# Definir un nouveau mapping complet
new_mapping = {
    "UP": [273, 119],      # K_UP, K_w
    "DOWN": [274, 115],    # K_DOWN, K_s
    "LEFT": [276, 97],     # K_LEFT, K_a
    "RIGHT": [275, 100],   # K_RIGHT, K_d
    "JUMP": [32],          # K_SPACE
    "SPRINT": [304],       # K_LSHIFT
    "PAUSE": [27]          # K_ESCAPE
}

EventManager.set_key_mapping(new_mapping)
```

---

## 🎮 Configuration manette (Gamepad)

### Mapping des boutons

Par defaut, le gamepad utilise une disposition standard (Xbox/PlayStation) :

```python
# Boutons par defaut
JUMP   = bouton 0   # A / Croix
SPRINT = bouton 10  # LB / L1
PAUSE  = boutons 5 ou 1  # Start / Options / (selon pad)
```

### Directions

Le gamepad gere les directions via :

1. **D-Pad** (prioritaire) : Boutons directionnels
2. **Stick analogique gauche** (fallback) : Avec seuil de detection

### Personnaliser le mapping gamepad

```python
# Changer le mapping des boutons
gamepad_mapping = {
    "JUMP": [0, 2],      # Boutons A et X
    "SPRINT": [10],      # Bouton RB
    "PAUSE": [7]         # Bouton Start
}

EventManager.set_gamepad_mapping(gamepad_mapping)
```

**Note :** Les directions (UP, DOWN, LEFT, RIGHT) sont gerees automatiquement par le D-Pad/stick et ne necessitent pas de configuration.

---

## 🔄 Mise a jour et lecture des entrees

### update()

**⚠️ IMPORTANT :** Appelez cette methode une fois par frame avant de lire les etats (apres avoir pompe les evenements pygame via `pygame.event.get()` ou `pygame.event.pump()`).

```python
# Dans la boucle de jeu
while running:
    # Pomper les evenements pygame pour mettre a jour l'etat des entrees
    pygame.event.pump()

    dt = DisplayManager.get_delta_time()
    
    # Mettre a jour les entrees (fusion clavier + manette)
    EventManager.update(dt)
    
    # Lire les etats
    keys = EventManager.get_keys()
    
    # Logique du jeu...
```

### get_keys()

Retourne un dictionnaire avec les etats de toutes les actions.

```python
keys = EventManager.get_keys()

# Acces aux etats
if keys["JUMP"] == KeyState.PRESSED:
    player_jump()  # Saut une seule fois

# Deplacements continus : PRESSED ou HELD
if keys["RIGHT"] & (KeyState.PRESSED | KeyState.HELD):
    player_move_right()

if keys["LEFT"] & (KeyState.PRESSED | KeyState.HELD):
    player_start_moving_left()
```

---

## 🎯 Utilisation pratique

### Deplacement du joueur

```python
def update_player_movement(dt):
    keys = EventManager.get_keys()
    
    # Deplacement horizontal (maintenu)
    if keys["RIGHT"] & (KeyState.PRESSED | KeyState.HELD):
        player.move_right(dt)
    elif keys["LEFT"] & (KeyState.PRESSED | KeyState.HELD):
        player.move_left(dt)
    else:
        player.stop_moving()
    
    # Sprint (combinaison)
    if keys["SPRINT"] & (KeyState.PRESSED | KeyState.HELD):
        player.set_sprinting(True)
    else:
        player.set_sprinting(False)
```

### Actions ponctuelles

```python
def handle_actions():
    keys = EventManager.get_keys()
    
    # Saut : une seule fois a l'appui
    if keys["JUMP"] == KeyState.PRESSED:
        if player.is_on_ground():
            player.jump()
    
    # Pause : ouvrir le menu
    if keys["PAUSE"] == KeyState.PRESSED:
        toggle_pause_menu()
```

### Interactions contextuelles

```python
def update_game():
    keys = EventManager.get_keys()
    
    # Interaction avec un objet
    if keys["UP"] == KeyState.PRESSED:
        if player.is_near_door():
            open_door()
        elif player.is_near_npc():
            start_dialogue()
        elif player.is_near_chest():
            open_chest()
```

---

## ⏲️ Systeme de Timers

Le EventManager inclut un systeme de timers tres pratique pour gerer des evenements temporises.

### Ajouter un timer

```python
# Timer simple (une fois)
EventManager.add_timer(
    name="explosion_delay",
    duration=3.0,        # 3 secondes
    repeat=False         # Ne se repete pas
)

# Timer repetitif
EventManager.add_timer(
    name="spawn_enemy",
    duration=5.0,        # Toutes les 5 secondes
    repeat=True          # Se repete indefiniment
)
```

### Verifier si un timer est declenche

```python
# Dans la boucle de jeu
def update():
    # Les timers sont mis a jour automatiquement dans EventManager.update(dt)
    
    # Verifier si le timer s'est declenche ce frame
    if EventManager.get_timer("explosion_delay"):
        create_explosion()
    
    if EventManager.get_timer("spawn_enemy"):
        spawn_random_enemy()
```

### Gerer les timers

```python
# Verifier si un timer existe
if EventManager.has_timer("my_timer"):
    print("Timer existe")

# Obtenir le temps restant
remaining = EventManager.get_timer_remaining("my_timer")
print(f"Temps restant: {remaining:.2f}s")

# Supprimer un timer
EventManager.kill_timer("my_timer")
```

### Pause des timers

```python
# Mettre en pause tous les timers
EventManager.pause_timers()

# Reprendre tous les timers
EventManager.resume_timers()

# Pause d'un timer specifique
EventManager.pause_timer("spawn_enemy")

# Reprendre un timer specifique
EventManager.resume_timer("spawn_enemy")
```

### Exemples d'utilisation des timers

**Cooldown de competence :**

```python
def use_special_attack():
    if not EventManager.has_timer("special_attack_cooldown"):
        # Effectuer l'attaque
        perform_special_attack()
        
        # Demarrer le cooldown
        EventManager.add_timer("special_attack_cooldown", duration=2.0)
    else:
        # Afficher le temps restant
        remaining = EventManager.get_timer_remaining("special_attack_cooldown")
        show_message(f"Cooldown: {remaining:.1f}s")
```

**Spawn d'ennemis periodique :**

```python
def init_wave_system():
    # Spawn toutes les 10 secondes
    EventManager.add_timer("enemy_spawn", duration=10.0, repeat=True)

def update_wave_system():
    if EventManager.get_timer("enemy_spawn"):
        spawn_enemy_wave()
        wave_number += 1
```

**Effet temporaire :**

```python
def activate_power_up():
    player.speed *= 2
    EventManager.add_timer("power_up_duration", duration=5.0)

def update_power_ups():
    if EventManager.get_timer("power_up_duration"):
        # Fin du power-up
        player.speed /= 2
        show_message("Power-up termine!")
```

---

## 🔄 Reset

### reset()

Reinitialise completement l'EventManager (utile lors des changements de scene).

```python
# Au changement de niveau
def load_new_level():
    EventManager.reset()  # Efface tous les timers et etats
    # ... charger le niveau ...
```

---

## 📋 Exemple complet

```python
import pygame
from game_libs.managers.display import DisplayManager
from game_libs.managers.event import EventManager, KeyState

# Initialisation
pygame.init()
DisplayManager.init(width=1280, height=720)

# Classe joueur simplifiee
class Player:
    def __init__(self):
        self.x = 640
        self.y = 360
        self.speed = 200
        self.can_dash = True
    
    def update(self, dt):
        keys = EventManager.get_keys()
        
        # Deplacement de base
        dx = 0
        dy = 0
        
        if keys["RIGHT"] & (KeyState.PRESSED | KeyState.HELD):
            dx += self.speed * dt
        if keys["LEFT"] & (KeyState.PRESSED | KeyState.HELD):
            dx -= self.speed * dt
        if keys["DOWN"] & (KeyState.PRESSED | KeyState.HELD):
            dy += self.speed * dt
        if keys["UP"] & (KeyState.PRESSED | KeyState.HELD):
            dy -= self.speed * dt
        
        # Sprint
        if keys["SPRINT"] & (KeyState.PRESSED | KeyState.HELD):
            dx *= 2
            dy *= 2
        
        # Dash avec cooldown
        if keys["JUMP"] == KeyState.PRESSED and self.can_dash:
            self.dash(dx, dy)
            self.can_dash = False
            EventManager.add_timer("dash_cooldown", duration=1.0)
        
        # Verifier le cooldown
        if EventManager.get_timer("dash_cooldown"):
            self.can_dash = True
        
        self.x += dx
        self.y += dy
    
    def dash(self, dx, dy):
        # Dash rapide
        self.x += dx * 3
        self.y += dy * 3

# Boucle de jeu
player = Player()
running = True

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
    
    # Mise a jour
    DisplayManager.tick()
    dt = DisplayManager.get_delta_time()
    
    EventManager.update(dt)  # ⚠️ IMPORTANT : Appeler avant de lire les touches
    
    # Pause
    keys = EventManager.get_keys()
    if keys["PAUSE"] == KeyState.PRESSED:
        print("Jeu en pause")
    
    player.update(dt)
    
    # Rendu
    surface = DisplayManager.get_surface()
    surface.fill((20, 20, 40))
    
    # Dessiner le joueur
    pygame.draw.circle(surface, (255, 100, 100), (int(player.x), int(player.y)), 20)
    
    DisplayManager.flip()

# Nettoyage
DisplayManager.shutdown()
pygame.quit()
```

---

## 🔧 Integration avec OptionsManager

Les mappings de touches peuvent etre sauvegardes et charges via l'OptionsManager :

```python
from game_libs.managers.options import OptionsManager

# Charger les mappings sauvegardes
OptionsManager.init()  # Charge et applique automatiquement les mappings

# Changer un mapping
OptionsManager.set_action_keys("JUMP", [32, 119])  # Space + W

# Sauvegarder
OptionsManager.save()
```

---

## ⚠️ Notes importantes

1. **update() obligatoire** : Appelez `EventManager.update(dt)` une fois par frame, apres avoir pompe les evenements pygame.

2. **Fusion clavier/manette** : Precedence `PRESSED` > `HELD` > `RELEASED` pour chaque action.

3. **Manette** : La detection du premier gamepad est automatique lors du premier `update()`.

4. **Timers** : Les timers stockent `time_left`, `duration`, `repeat`, `paused`. Ils respectent les pauses globales ou ciblees.

5. **Scancodes** : Utilisez les constantes pygame (`pygame.K_*`). Les mappings acceptent tout code entier >= 0.

---

## 🐛 Debogage

Activez les logs pour voir les evenements :

```python
from game_libs import config

config.LOG_DEBUG = True
```

Messages typiques :

```text
[EventManager] Key mapping updated
[GamepadMapping] Gamepad detected: Xbox Controller
[EventManager] Timer 'explosion_delay' added: duration 3.0s, repeat=False
[EventManager] Timer 'explosion_delay' triggered
[EventManager] Updated key states and timers with dt=0.016s
```

---

## 💡 Conseils d'utilisation

1. **PRESSED vs HELD** : Utilisez `PRESSED` pour les actions ponctuelles (saut, tir) et `PRESSED | HELD` pour les actions continues (deplacement)

2. **Combinaisons** : Testez plusieurs touches ensemble pour des combos (ex: SPRINT + JUMP)

3. **Feedback utilisateur** : Affichez les cooldowns et etats des timers pour informer le joueur

4. **Configuration** : Permettez aux joueurs de reconfigurer les touches via un menu d'options

5. **Timers** : Preferez les timers du EventManager plutot que de gerer le temps manuellement avec `dt`
