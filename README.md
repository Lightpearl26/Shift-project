# Shift project

---

**Project name** : Shift project  
**Authors**      : Lafiteau Franck | Castaing Guillaume  
**version**      : a0.1  

---

This project is a fanmade game where two players are playing a platformer game. One of the player is
controlling the main character trying to pass the game and the other plays his sidekick that is here
to help him during his journey

---

(c) Copyrights *Lafiteau Franck* | *Castaing Guillaume*

---

## Installation Guide

Install python version 3.13.2 or later, a Vulkan 1.3 GPU driver, and get the two local
libraries the game runs on: PyVkGame (graphics, input) and PyAudioGame (sound). The NVIDIA
Streamline SDK is optional: with it, DLSS and Reflex are available on RTX cards.

Then on terminal use:

```powershell
python -m venv .venv

.\.venv\Scripts\activate

pip install -r requirements.txt

$env:PYVKGAME_STREAMLINE_SDK = "A:\AppData\Streamline\2.14.16"   # optional, for DLSS / Reflex

pip install A:\PyProjects\PyVkGame A:\PyProjects\PyAudioGame

python game.py
```

Tests: `python -m pytest` (GPU tests are skipped without a Vulkan device).
