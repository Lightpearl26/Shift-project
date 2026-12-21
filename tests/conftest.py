# -*- coding: utf-8 -*-

"""
tests.conftest
___________________________________________________________________________________________________
Description:
    Shared fixtures: one hidden window and renderer per test session (pyvkgame allows a single
    Renderer per process) and an offline audio session.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest


def _gpu_available() -> bool:
    try:
        import pyvkgame as pv
        return bool(pv.probe_vulkan().devices)
    except Exception:
        return False


GPU = _gpu_available()


def pytest_collection_modifyitems(config, items) -> None:
    """Skip tests marked gpu when no Vulkan device is present."""
    if GPU:
        return
    skip = pytest.mark.skip(reason="no Vulkan GPU")
    for item in items:
        if "gpu" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def window():
    """Hidden 1920x1080 window; a neutral virtual pad hides any real pad in slot 0."""
    import pyvkgame as pv
    win = pv.Window("Shift tests", 1920, 1080, visible=False)
    win.set_virtual_gamepad(0)
    return win


@pytest.fixture(scope="session")
def renderer(window):
    """Renderer drawing a 1920x1080 logical canvas into the hidden window."""
    import pyvkgame as pv
    with pv.Renderer(window, logical_size=(1920, 1080)) as rend:
        yield rend


@pytest.fixture(scope="module")
def dm(window, renderer):
    """DisplayManager drawing in the hidden window, without post effects."""
    from game_libs.managers.display import DisplayManager
    DisplayManager.init(window, renderer)
    renderer.post_effects = []
    return DisplayManager


@pytest.fixture
def audio_session():
    """Offline PyAudioGame session (no device)."""
    import pyaudiogame as pa
    with pa.AudioSession.offline() as session:
        yield session
