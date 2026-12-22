# OptionsManager - Guide d'utilisation

## 📖 Description

Le **OptionsManager** gere toutes les options et parametres du jeu, avec sauvegarde et chargement automatiques depuis un fichier JSON. Il synchronise automatiquement les parametres avec les autres managers (AudioManager, DisplayManager, EventManager).

**Voir aussi :**
- [📚 Managers.md](Managers.md) - Vue d'ensemble des managers
- [🔊 AudioManager.md](AudioManager.md) - Gestion des volumes
- [🖥️ DisplayManager.md](DisplayManager.md) - Parametres d'affichage
- [🎮 EventManager.md](EventManager.md) - Configuration des controles
- [README.md](README.md) - Plan de navigation generale

---

## 🎯 Caracteristiques principales

- Gestion centralisee de tous les parametres
- Sauvegarde/chargement automatique en JSON
- Synchronisation avec les autres managers
- Validation des valeurs
- Valeurs par defaut depuis la config

---

## 💾 Fichier de sauvegarde

Les options sont sauvegardees dans : `.cache/settings.json`

Structure du fichier :

```json
{
  "master_volume": 1.0,
  "bgm_volume": 1.0,
  "bgs_volume": 1.0,
  "me_volume": 1.0,
  "se_volume": 1.0,
  "fullscreen": false,
  "vsync": true,
  "fps_cap": 0,
  "key_bindings": {
    "UP": [273, 119],
    "DOWN": [274],
    "LEFT": [276],
    "RIGHT": [275],
    "JUMP": [32, 122],
    "PAUSE": [27],
    "SPRINT": [304]
  }
}
```

---

## 🚀 Initialisation

### init()

Charge les options sauvegardees et les applique aux managers. **A appeler au demarrage du jeu.**

```python
from game_libs.managers.options import OptionsManager

# Initialisation (charge et applique les options)
OptionsManager.init()
```

**Ce que fait init() :**

1. Charge le fichier `settings.json` s'il existe
2. Fusionne avec les valeurs par defaut (pour les nouvelles options)
3. Applique les parametres a AudioManager, DisplayManager et EventManager

---

## 🔊 Gestion des volumes audio

### Getters

```python
# Obtenir les volumes (0.0 a 1.0)
master = OptionsManager.master_volume()
bgm = OptionsManager.bgm_volume()
bgs = OptionsManager.bgs_volume()
me = OptionsManager.me_volume()
se = OptionsManager.se_volume()
```

### Setters

```python
# Definir les volumes
OptionsManager.set_master_volume(0.8)   # 80%
OptionsManager.set_bgm_volume(0.9)      # 90%
OptionsManager.set_bgs_volume(0.7)      # 70%
OptionsManager.set_me_volume(1.0)       # 100%
OptionsManager.set_se_volume(0.85)      # 85%
```

**Note :** Les setters :

- Synchronisent automatiquement avec AudioManager
- Valident les valeurs (clamp entre 0.0 et 1.0)
- Ne sauvegardent pas automatiquement (appelez `save()`)

**Exemple d'interface de reglage :**

```python
def create_volume_slider(label, get_func, set_func):
    current_volume = get_func()
    # ... creer le slider UI ...
    
    def on_slider_change(new_value):
        set_func(new_value)
        OptionsManager.save()  # Sauvegarder immediatement

# Menu options
create_volume_slider("Master", 
                     OptionsManager.master_volume, 
                     OptionsManager.set_master_volume)
create_volume_slider("Musique", 
                     OptionsManager.bgm_volume, 
                     OptionsManager.set_bgm_volume)
```

---

## 🖥️ Parametres d'affichage

### Plein ecran

```python
# Verifier l'etat
is_fullscreen = OptionsManager.is_fullscreen()

# Activer/desactiver
OptionsManager.set_fullscreen(True)   # Plein ecran
OptionsManager.set_fullscreen(False)  # Fenetre
```

**Note :** Synchronise automatiquement avec DisplayManager et bascule le mode si necessaire.

### VSync

```python
# Verifier l'etat
is_vsync_on = OptionsManager.is_vsync_enabled()

# Activer/desactiver
OptionsManager.set_vsync(True)   # VSync active
OptionsManager.set_vsync(False)  # VSync desactive
```

**⚠️ Important :** Changer le VSync recree la fenetre (peut causer un bref flash).

### Limitation FPS

```python
# Obtenir la limite actuelle
fps_cap = OptionsManager.get_fps_cap()  # 0 = illimite

# Definir une limite
OptionsManager.set_fps_cap(60)   # Limiter a 60 FPS
OptionsManager.set_fps_cap(144)  # Limiter a 144 FPS
OptionsManager.set_fps_cap(0)    # Illimite
```

**Valeurs recommandees :**

- `60` : Standard pour la plupart des jeux
- `144` : Pour les ecrans haute frequence
- `0` : Illimite (avec VSync pour eviter le tearing)

---

## ⌨️ Configuration des touches

### Obtenir les mappings

```python
# Tous les mappings
all_bindings = OptionsManager.get_key_bindings()
# Retourne: {"UP": [273, 119], "DOWN": [274], ...}

# Mapping d'une action specifique
jump_keys = OptionsManager.get_action_keys("JUMP")
# Retourne: [32, 122]  (Space, Z)
```

### Modifier les mappings

```python
# Changer les touches d'une action
OptionsManager.set_action_keys("JUMP", [32, 119])  # Space + W

# Exemple : permettre au joueur de reconfigurer les touches
def rebind_key(action_name):
    print(f"Pressez une touche pour {action_name}...")
    new_key = wait_for_key_press()
    
    # Definir le nouveau mapping (remplace l'ancien)
    OptionsManager.set_action_keys(action_name, [new_key])
    
    # Sauvegarder
    OptionsManager.save()
```

**Actions disponibles :**

- `"UP"`, `"DOWN"`, `"LEFT"`, `"RIGHT"`
- `"JUMP"`, `"SPRINT"`, `"PAUSE"`

---

## 💾 Sauvegarde et chargement

### save()

Sauvegarde toutes les options actuelles dans le fichier JSON.

```python
# Sauvegarder les options
OptionsManager.save()
```

**Quand sauvegarder :**

- Apres chaque modification d'option par l'utilisateur
- A la fermeture du jeu
- Apres validation d'un menu d'options

### load()

Charge les options depuis le fichier (appele automatiquement par `init()`).

```python
# Recharger les options (rare, generalement fait par init())
OptionsManager.load()
```

---

## 🔍 Acces global aux options

### get_options()

Retourne toutes les options sous forme de dictionnaire.

```python
all_options = OptionsManager.get_options()
print(all_options)
# {
#   "master_volume": 0.8,
#   "bgm_volume": 0.9,
#   ...
# }
```

Utile pour :

- Afficher toutes les options dans un menu
- Exporter les parametres
- Debugging

---

## 📋 Exemple complet : Menu d'options

```python
import pygame
from game_libs.managers.options import OptionsManager
from game_libs.managers.display import DisplayManager

class OptionsMenu:
    def __init__(self):
        self.font = pygame.font.Font(None, 36)
        self.selected = 0
        self.options = [
            ("Master Volume", "volume", "master"),
            ("Music Volume", "volume", "bgm"),
            ("Sound Effects", "volume", "se"),
            ("Fullscreen", "bool", "fullscreen"),
            ("VSync", "bool", "vsync"),
            ("FPS Cap", "fps", None),
        ]
    
    def render(self, surface):
        y = 100
        for i, (label, opt_type, key) in enumerate(self.options):
            # Obtenir la valeur actuelle
            if opt_type == "volume":
                if key == "master":
                    value = f"{OptionsManager.master_volume() * 100:.0f}%"
                elif key == "bgm":
                    value = f"{OptionsManager.bgm_volume() * 100:.0f}%"
                elif key == "se":
                    value = f"{OptionsManager.se_volume() * 100:.0f}%"
            elif opt_type == "bool":
                if key == "fullscreen":
                    value = "ON" if OptionsManager.is_fullscreen() else "OFF"
                elif key == "vsync":
                    value = "ON" if OptionsManager.is_vsync_enabled() else "OFF"
            elif opt_type == "fps":
                fps_cap = OptionsManager.get_fps_cap()
                value = "Unlimited" if fps_cap == 0 else f"{fps_cap}"
            
            # Afficher
            color = (255, 255, 0) if i == self.selected else (255, 255, 255)
            text = self.font.render(f"{label}: {value}", True, color)
            surface.blit(text, (100, y))
            y += 50
    
    def handle_input(self, keys):
        from game_libs.managers.event import KeyState
        
        # Navigation
        if keys["DOWN"] == KeyState.PRESSED:
            self.selected = (self.selected + 1) % len(self.options)
        elif keys["UP"] == KeyState.PRESSED:
            self.selected = (self.selected - 1) % len(self.options)
        
        # Modification
        label, opt_type, key = self.options[self.selected]
        
        if keys["RIGHT"] == KeyState.PRESSED:
            self.increase_option(opt_type, key)
        elif keys["LEFT"] == KeyState.PRESSED:
            self.decrease_option(opt_type, key)
    
    def increase_option(self, opt_type, key):
        if opt_type == "volume":
            if key == "master":
                vol = min(1.0, OptionsManager.master_volume() + 0.1)
                OptionsManager.set_master_volume(vol)
            elif key == "bgm":
                vol = min(1.0, OptionsManager.bgm_volume() + 0.1)
                OptionsManager.set_bgm_volume(vol)
            elif key == "se":
                vol = min(1.0, OptionsManager.se_volume() + 0.1)
                OptionsManager.set_se_volume(vol)
        elif opt_type == "bool":
            if key == "fullscreen":
                OptionsManager.set_fullscreen(True)
            elif key == "vsync":
                OptionsManager.set_vsync(True)
        elif opt_type == "fps":
            caps = [0, 30, 60, 120, 144, 240]
            current = OptionsManager.get_fps_cap()
            idx = caps.index(current) if current in caps else 0
            next_idx = (idx + 1) % len(caps)
            OptionsManager.set_fps_cap(caps[next_idx])
        
        # Sauvegarder immediatement
        OptionsManager.save()
    
    def decrease_option(self, opt_type, key):
        if opt_type == "volume":
            if key == "master":
                vol = max(0.0, OptionsManager.master_volume() - 0.1)
                OptionsManager.set_master_volume(vol)
            elif key == "bgm":
                vol = max(0.0, OptionsManager.bgm_volume() - 0.1)
                OptionsManager.set_bgm_volume(vol)
            elif key == "se":
                vol = max(0.0, OptionsManager.se_volume() - 0.1)
                OptionsManager.set_se_volume(vol)
        elif opt_type == "bool":
            if key == "fullscreen":
                OptionsManager.set_fullscreen(False)
            elif key == "vsync":
                OptionsManager.set_vsync(False)
        elif opt_type == "fps":
            caps = [0, 30, 60, 120, 144, 240]
            current = OptionsManager.get_fps_cap()
            idx = caps.index(current) if current in caps else 0
            prev_idx = (idx - 1) % len(caps)
            OptionsManager.set_fps_cap(caps[prev_idx])
        
        OptionsManager.save()

# Utilisation
menu = OptionsMenu()
# Dans la boucle : menu.handle_input(keys) et menu.render(surface)
```

---

## 📋 Exemple complet : Initialisation du jeu

```python
import pygame
from game_libs.managers.options import OptionsManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.audio import AudioManager
from game_libs.managers.event import EventManager

def init_game():
    """Initialisation complete du jeu avec gestion des options"""
    
    # 1. Initialiser pygame
    pygame.init()
    
    # 2. Charger les options (AVANT les autres managers)
    OptionsManager.init()
    
    # 3. Initialiser le DisplayManager
    # (il recupere ses parametres via OptionsManager)
    DisplayManager.init(
        width=1280,
        height=720,
        caption="Mon Jeu"
    )
    
    # 4. Initialiser l'AudioManager
    AudioManager.init()
    
    # Les volumes sont deja configures par OptionsManager.init()
    
    # 5. EventManager est pret (les key bindings sont charges)
    
    print("Jeu initialise avec les options sauvegardees")
    print(f"Fullscreen: {OptionsManager.is_fullscreen()}")
    print(f"VSync: {OptionsManager.is_vsync_enabled()}")
    print(f"FPS Cap: {OptionsManager.get_fps_cap()}")
    print(f"Master Volume: {OptionsManager.master_volume()}")

def shutdown_game():
    """Fermeture propre du jeu"""
    
    # Sauvegarder les options actuelles
    OptionsManager.save()
    
    # Fermer les managers
    AudioManager.stop_all()
    DisplayManager.shutdown()
    
    pygame.quit()

# Point d'entree
if __name__ == "__main__":
    init_game()
    
    # ... boucle de jeu ...
    
    shutdown_game()
```

---

## 🔄 Reinitialisation aux valeurs par defaut

Pour reinitialiser toutes les options aux valeurs par defaut :

```python
def reset_to_defaults():
    """Reinitialiser toutes les options aux valeurs par defaut"""
    
    # Volumes
    OptionsManager.set_master_volume(1.0)
    OptionsManager.set_bgm_volume(1.0)
    OptionsManager.set_bgs_volume(1.0)
    OptionsManager.set_me_volume(1.0)
    OptionsManager.set_se_volume(1.0)
    
    # Affichage
    OptionsManager.set_fullscreen(False)
    OptionsManager.set_vsync(True)
    OptionsManager.set_fps_cap(0)
    
    # Key bindings (depuis config)
    from game_libs import config
    default_bindings = {
        "UP": list(config.KEYS_UP),
        "DOWN": list(config.KEYS_DOWN),
        "LEFT": list(config.KEYS_LEFT),
        "RIGHT": list(config.KEYS_RIGHT),
        "JUMP": list(config.KEYS_JUMP),
        "PAUSE": list(config.KEYS_PAUSE),
        "SPRINT": list(config.KEYS_SPRINT)
    }
    
    for action, keys in default_bindings.items():
        OptionsManager.set_action_keys(action, keys)
    
    # Sauvegarder
    OptionsManager.save()
    
    print("Options reinitialisees aux valeurs par defaut")
```

---

## ⚠️ Notes importantes

1. **Ordre d'initialisation** : Appelez `OptionsManager.init()` AVANT les autres managers pour que les parametres soient appliques correctement

2. **Sauvegarde manuelle** : Les changements d'options ne sont PAS sauvegardes automatiquement. Appelez `save()` apres chaque modification

3. **Synchronisation** : Les setters synchronisent automatiquement avec les managers concernes, pas besoin de le faire manuellement

4. **Validation** : Les volumes sont automatiquement clampes entre 0.0 et 1.0

5. **Fichier manquant** : Si `settings.json` n'existe pas, les valeurs par defaut du config sont utilisees

6. **Fusion des options** : Au chargement, les nouvelles options sont fusionnees avec les anciennes (permet d'ajouter de nouvelles options sans casser les sauvegardes)

---

## 🐛 Debogage

Activez les logs pour suivre les operations :

```python
from game_libs import config

config.LOG_DEBUG = True
```

Messages typiques :

```text
[OptionsManager] Initializing...
[OptionsManager] Options loaded from .cache/settings.json
[OptionsManager] Synchronized audio settings
[OptionsManager] Synchronized display settings
[OptionsManager] Synchronized key bindings
[OptionsManager] Options saved to .cache/settings.json
```

---

## 💡 Conseils d'utilisation

1. **Feedback immediat** : Appliquez les changements immediatement (avant la sauvegarde) pour que l'utilisateur voie l'effet

2. **Bouton "Appliquer"** : Pour les options couteuses (VSync, fullscreen), proposez un bouton "Appliquer" plutot qu'une application immediate

3. **Confirmation** : Pour le plein ecran, proposez une confirmation avec timeout (cas d'ecran noir)

4. **Valeurs limites** : Affichez clairement les valeurs min/max dans votre UI

5. **Son de preview** : Jouez un son test lors du reglage des volumes pour feedback immediat

6. **Sauvegarde sur validation** : Dans un menu d'options, sauvegardez quand l'utilisateur valide ("OK"), pas a chaque changement
