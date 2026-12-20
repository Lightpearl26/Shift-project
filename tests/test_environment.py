# -*- coding: utf-8 -*-

"""
tests.test_environment
___________________________________________________________________________________________________
Description:
    Checks that the graphics and audio libraries are installed as the migration expects.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest


def test_pyvkgame_version() -> None:
    import pyvkgame as pv
    assert tuple(map(int, pv.__version__.split(".")[:3])) >= (0, 4, 1)


@pytest.mark.gpu
def test_streamline_built() -> None:
    from pyvkgame import streamline
    assert streamline.info()["compiled"]


def test_audio_offline_renders(audio_session) -> None:
    assert audio_session.render(480).shape == (480, 2)
