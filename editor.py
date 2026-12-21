# -*- coding: utf-8 -*-

"""
editor
___________________________________________________________________________________________________
Description:
    Starts the level editor (Editeur.bat runs this file).
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import sys

# import editor: the package, which Python finds before this file
from editor.app import main

if __name__ == "__main__":
    sys.exit(main())
