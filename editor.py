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

if __name__ == "__main__":
    # the package, which Python finds before this file; imported here because the pathfinding
    # workers run this file again under another name
    from editor.app import main
    sys.exit(main())
