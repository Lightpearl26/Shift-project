# SceneManager - Guide d'utilisation

## 📖 Description

Le **SceneManager** gere l'ensemble des scenes du jeu et leurs transitions. Il permet de passer d'une scene a l'autre (menu, jeu, options, etc.) de maniere fluide avec des effets de transition optionnels.

**Voir aussi :**
- [📖 Tutoriel des scenes](Scenes.md) - Architecture complete et creation
- [🎬 Tutoriel des transitions](Transitions.md) - Effets de transition
- [README.md](README.md) - Plan de navigation generale

## 🎯 Caracteristiques principales

- Gestion centralisee de toutes les scenes
- Systeme de transitions (fade-in, fade-out, particules, video)
- Cycle de vie des scenes (init, enter, exit, update, render)
- Historique des scenes (scene precedente)
- Etats de transition (normal, transition_in, transition_out)

---

## 🏗️ Architecture

**Pour une description complete de l'architecture des scenes, consultez [Scenes.md](Scenes.md).**

Le SceneManager gere le cycle de vie complet des scenes :
- **Initialisation** (`init()`) : Une seule fois au demarrage
- **Entree** (`on_enter()`) : A chaque activation de la scene
- **Mise a jour** (`update(dt)`) : A chaque frame
- **Gestion des evenements** (`handle_events()`) : A chaque frame
- **Rendu** (`render(surface)`) : A chaque frame
- **Sortie** (`on_exit()`) : A chaque desactivation de la scene

**Pour creer une nouvelle scene, consultez [Scenes.md](Scenes.md) section "✨ Creer une nouvelle scene".**

---

## 🚀 Initialisation

### init()

Initialise le SceneManager et toutes les scenes disponibles. **A appeler une seule fois au demarrage.**

```python
from game_libs.managers.scene import SceneManager

# Initialiser le SceneManager
SceneManager.init()
```

**Ce que fait init() :**

1. Decouvre automatiquement toutes les scenes dans `game_libs.scenes`
2. Instancie chaque scene
3. Configure les references aux managers
4. Appelle `init()` sur chaque scene

**Note :** Les scenes doivent etre definies dans le module `game_libs.scenes` et listees dans `__all__`.

---

## 🎬 Etats de transition

Le SceneManager utilise un systeme d'etats pour gerer les transitions :

```python
from game_libs.managers.scene import SceneState

SceneState.NORMAL          # Scene active normale
SceneState.TRANSITION_OUT  # Transition de sortie en cours
SceneState.TRANSITION_IN   # Transition d'entree en cours
```

**Flux de transition :**

1. Etat NORMAL → L'utilisateur change de scene
2. Etat TRANSITION_OUT → Fondu sortant de l'ancienne scene
3. Changement effectif de scene (on_exit → on_enter)
4. Etat TRANSITION_IN → Fondu entrant de la nouvelle scene
5. Etat NORMAL → Scene active

---

## 🔄 Changer de scene

### change_scene()

Change la scene actuelle vers une nouvelle scene, avec transitions optionnelles.

```python
# Changement simple (instantane)
SceneManager.change_scene("game")

# Avec transition de sortie uniquement
from game_libs.transitions import FadeTransition

fade_out = FadeTransition(duration=0.5, fade_in=False)
SceneManager.change_scene("menu", transition_out=fade_out)

# Avec transition de sortie ET d'entree
fade_out = FadeTransition(duration=0.5, fade_in=False)
fade_in = FadeTransition(duration=0.5, fade_in=True)
SceneManager.change_scene(
    name="game",
    transition_out=fade_out,
    transition_in=fade_in
)
```

**Parametres :**

- `name` : Nom de la scene de destination
- `transition_out` : Transition lors de la sortie (optionnel)
- `transition_in` : Transition lors de l'entree (optionnel)

**⚠️ Important :** Si la scene n'existe pas, un message d'erreur est loggue et rien ne se passe.

---

## 📡 Acces aux scenes

### get_scene()

Recupere une scene par son nom.

```python
# Obtenir une scene
menu_scene = SceneManager.get_scene("menu")

if menu_scene:
    print(f"Scene trouvee: {menu_scene.name}")
else:
    print("Scene introuvable")
```

### get_current_scene()

Obtient la scene actuellement active.

```python
current = SceneManager.get_current_scene()

if current:
    print(f"Scene active: {current.name}")
```

### get_previous_scene()

Obtient la scene precedente (avant le dernier changement).

```python
previous = SceneManager.get_previous_scene()

if previous:
    print(f"Scene precedente: {previous.name}")
    
# Utile pour un bouton "Retour"
def go_back():
    if SceneManager.get_previous_scene():
        SceneManager.change_scene(SceneManager.get_previous_scene().name)
```

---

## 🔁 Boucle de jeu

### handle_events()

Transmet les evenements a la scene active (seulement en etat NORMAL).

```python
# Dans la boucle de jeu
while running:
    DisplayManager.tick()
    dt = DisplayManager.get_delta_time()

    # Gerer les evenements pygame
    if pygame.event.peek(pygame.QUIT)
        running = False
    
    # Mettre a jour le SceneManager AVANT de gerer les evenements de la scene
    SceneManager.update(dt)
    
    # Transmettre a la scene active
    SceneManager.handle_events()
```

### update()

Met a jour la scene active et les transitions.

```python
# Dans la boucle de jeu
while running:
    DisplayManager.tick()
    dt = DisplayManager.get_delta_time()
    
    # Mettre a jour la scene et transitions
    SceneManager.update(dt)
```

**Ce que fait update(dt) :**

- Met a jour la transition de sortie si en cours
- Change effectivement de scene quand la transition de sortie est terminee
- Met a jour la transition d'entree si en cours
- Met a jour la scene active

### render()

Rend la scene active avec les transitions eventuelles.

```python
# Dans la boucle de jeu
def render():
    surface = DisplayManager.get_surface()
    
    # Rendre la scene avec transitions
    SceneManager.render(surface)
    
    DisplayManager.flip()
```

**Ce que fait render() :**

- Rend la scene active
- Applique la transition de sortie par-dessus (si active)
- Applique la transition d'entree par-dessus (si active)

---

## 📋 Exemples

**Pour des exemples complets de scenes, consultez [Scenes.md](Scenes.md) section "💡 Exemples complets".**

**Pour la boucle principale du jeu, consultez [README.md](README.md) section "🚀 Initialisation rapide".**

### Exemple rapide : Changer de scene

```python
from game_libs.managers.scene import SceneManager
from game_libs.managers.event import KeyState
from game_libs.transitions import FadeOut, FadeIn

class MyScene(BaseScene):
    def handle_events(self):
        keys = self.event_manager.get_keys()
        
        if keys.get("ACCEPT") == KeyState.PRESSED:
            SceneManager.change_scene(
                "game",
                transition_out=FadeOut(duration=500),
                transition_in=FadeIn(duration=500)
            )
```

---

## 🎨 Utilisation avec des transitions

**Pour creer des transitions personnalisees, consultez [Transitions.md](Transitions.md) section "✨ Creer une transition personnalisee".**

### Exemples d'utilisation

```python
from game_libs.managers.scene import SceneManager
from game_libs.transitions import FadeIn, FadeOut, DisintegrateRight

# Transition simple
fade_out = FadeOut(duration=800)
SceneManager.change_scene("menu", transition_out=fade_out)

# Transition entree + sortie
fade_out = FadeOut(duration=800)
fade_in = FadeIn(duration=800)
SceneManager.change_scene("game", transition_out=fade_out, transition_in=fade_in)

# Transition avec particules
disintegrate = DisintegrateRight(duration=1500, tile_size=16)
SceneManager.change_scene("next_level", transition_out=disintegrate)
```

**Pour tous les types de transitions disponibles, consultez [Transitions.md](Transitions.md).**

---

## ⚠️ Notes importantes

1. **init() vs on_enter()** :
   - `init()` : Appele une seule fois au demarrage, charger les ressources lourdes
   - `on_enter()` : Appele a chaque entree dans la scene, reinitialiser l'etat

2. **Transitions bloquantes** : Pendant une transition, `handle_events()` n'est pas appele sur la scene

3. **References circulaires** : Les scenes ont acces a `self.scene_manager` et `self.event_manager` automatiquement

4. **Nom unique** : Chaque scene doit avoir un `name` unique pour etre accessible

5. **Module \_\_all\_\_** : N'oubliez pas d'ajouter vos nouvelles scenes dans `game_libs/scenes/__init__.py`

---

## 🐛 Debogage

Activez les logs :

```python
from game_libs import config

config.LOG_DEBUG = True
```

Messages typiques :

```text
[SceneManager] Available scene: MenuScene
[SceneManager] Initialized scene: menu
[SceneManager] Unloaded scene: menu
[SceneManager] Loaded scene: game
```

---

## 💡 Conseils d'utilisation

1. **Scenes legeres** : Chargez les ressources dans `init()`, pas dans `__init__()`

2. **Nettoyage** : Liberez les ressources dans `on_exit()` si necessaire

3. **Transitions** : Utilisez des transitions courtes (0.3-0.5s) pour une meilleure reactivite

4. **Etat partage** : Pour partager des donnees entre scenes, utilisez un singleton ou passez par les managers

5. **Scene de chargement** : Creez une scene dediee pour charger les assets lourds avec une barre de progression
