# -*- coding: utf-8 -*-

"""
tests.test_options
___________________________________________________________________________________________________
Description:
    Settings file migration (v1 pygame codes -> v2) and the new default options.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from pathlib import Path

# import game_libs
from game_libs import config
from game_libs.managers.options import OptionsManager

V1 = json.loads((Path(__file__).parent / "data" / "settings_v1.json").read_text("utf-8"))


def test_migrate_v1_settings() -> None:
    out = OptionsManager.migrate(dict(V1), OptionsManager.defaults())
    assert out["version"] == 2
    assert out["key_bindings"] == config.DEFAULT_KEY_BINDINGS
    assert out["gamepad_bindings"] == config.DEFAULT_GAMEPAD_BINDINGS
    assert out["se_volume"] == 0.2 and out["fps_cap"] == 300
    assert "backend" not in out
    assert out["vsync"] is True and out["dlss"] is False and out["reflex"] is False


def test_migrate_v2_keeps_the_keys_and_adds_the_new_ones() -> None:
    v2 = OptionsManager.migrate(dict(V1), OptionsManager.defaults())
    whole = {**config.DEFAULT_KEY_BINDINGS, "UP": [1]}
    v2["key_bindings"] = {**{key: codes for key, codes in whole.items() if key != "FUSION"}, "GONE": [5]}
    v2["sora_key_bindings"] = {"PULSE": [7]}
    out = OptionsManager.migrate(dict(v2), OptionsManager.defaults())
    assert out["key_bindings"] == whole and out["sora_key_bindings"] == {**config.SORA_KEY_BINDINGS, "PULSE": [7]}


def test_sora_starts_with_the_keys_chosen_before() -> None:
    before = OptionsManager.defaults()
    before["key_bindings"]["UP"], before["gamepad_bindings"]["ACTION"] = [1], ["Y"]
    del before["sora_key_bindings"], before["sora_gamepad_bindings"]
    out = OptionsManager.migrate(before, OptionsManager.defaults())
    assert out["sora_key_bindings"] == {**config.SORA_KEY_BINDINGS, "UP": [1]}
    assert out["sora_gamepad_bindings"]["ACTION"] == ["Y"] and "JUMP" not in out["sora_key_bindings"]
    assert "PULSE" not in out["key_bindings"]


def test_gamepad_defaults() -> None:
    pad = config.DEFAULT_GAMEPAD_BINDINGS
    assert (pad["ACTION"], pad["JUMP"], pad["GRAB"], pad["SPELL"], pad["FUSION"], pad["PAUSE"]) \
        == (["A"], ["A"], ["B"], ["X"], ["Y"], ["START"])
