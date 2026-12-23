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

# import built-in modules
from json import loads
from pathlib import Path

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


@pytest.fixture(autouse=True)
def no_real_router(monkeypatch):
    """No test ever talks to the router of the house, which would open a way in."""
    from game_libs.net import doorway, link
    monkeypatch.setattr(doorway, "SSDP", ("127.0.0.1", 9))
    monkeypatch.setattr(doorway, "SSDP6", ("::1", 9))
    monkeypatch.setattr(link, "steady", lambda address: None)


@pytest.fixture(scope="session", autouse=True)
def old_levels():
    """The levels and maps the game no longer has are read from the data of the tests."""
    from game_libs.assets_registry import ASSET_FILES, AssetsRegistry
    project = Path(__file__).parent.parent
    folders = {"level": project / "tests/data/assets/levels", "tilemap": project / "tests/data/assets/tilemaps"}
    exists, read = AssetsRegistry.exists, AssetsRegistry._read

    def kept(kind: str, name: str) -> Path | None:
        """The file of the tests, when only they have it; a test in a folder of its own sees nothing else."""
        if kind not in folders or Path.cwd() != project or exists(kind, name):
            return None
        path = folders[kind] / f"{name}{ASSET_FILES[kind][1]}"
        return path if path.is_file() else None

    def read_kept(cls, kind: str, name: str):
        path = kept(kind, name)
        return read(kind, name) if path is None else loads(path.read_text(encoding="utf-8"))

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(AssetsRegistry, "_read", classmethod(read_kept))
        patch.setattr(AssetsRegistry, "exists", classmethod(
            lambda cls, kind, name: exists(kind, name) or kept(kind, name) is not None))
        yield


@pytest.fixture(scope="session", autouse=True)
def own_settings(tmp_path_factory):
    """No test reads nor writes the options of the player, even while its fixtures end."""
    from game_libs.managers.options import OptionsManager
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(OptionsManager, "_OPTIONS_FILE", tmp_path_factory.mktemp("options") / "settings.json")
        yield


@pytest.fixture(autouse=True)
def stay_home(monkeypatch):
    """No test asks the real router anything, nor listens to other computers."""
    from game_libs.net import doorway, link
    monkeypatch.setattr(doorway, "SSDP", ("127.0.0.1", 9))
    monkeypatch.setattr(doorway, "WAIT", 0.1)
    monkeypatch.setattr(link, "ANYWHERE", ("127.0.0.1", "::1"))
    monkeypatch.setattr(link, "EVERYONE", "127.0.0.1")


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


@pytest.fixture
def app(window, renderer, audio_session, tmp_path, monkeypatch):
    """The level editor in the hidden window, on a copy of the project, with its input driver."""
    from editor.app import EditorApp
    from game_libs.assets_cache import AssetsCache
    from game_libs.assets_registry import AssetsRegistry
    from game_libs.managers.audio import AudioManager
    from game_libs.managers.display import DisplayManager
    from game_libs.rendering.entity_renderer import EntityRenderer
    from game_libs.rendering.tilemap_renderer import TilemapRenderer
    from .helpers_editor import Driver, copy_project

    def forget() -> None:
        AssetsRegistry.clear_memory()
        AssetsRegistry.clear_cache()
        AssetsCache._images.clear()
        TilemapRenderer.clear_cache()
        EntityRenderer._last_pos.clear()

    copy_project(tmp_path)
    monkeypatch.chdir(tmp_path)
    forget()
    window.poll_events()
    editor = EditorApp()
    editor.init(window, renderer, audio_session)
    editor.drive = Driver(editor, window)
    yield editor
    for button in range(3):             # nothing stays pressed for the next test
        window.inject_mouse_button(button, down=False)
    window.poll_events()
    window.cancel_close()
    AudioManager.session = None         # closed by its fixture: the next test opens its own
    forget()
    monkeypatch.undo()
    DisplayManager.init(window, renderer)
    DisplayManager.leave_gameplay()
    DisplayManager.set_canvas((1920, 1080))
    renderer.post_effects = []
