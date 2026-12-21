# -*- coding: utf-8 -*-

"""
tests.test_editor_speech
___________________________________________________________________________________________________
Description:
    From the text of a file of dialogs to paragraphs, and back.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from pathlib import Path

# import external modules
import pytest

# import game_libs
from game_libs.dialog.parser import DialogError, parse_dialog_blocks, parse_dialogs

# import editor
from editor.blocks import Unreadable, Unwritable
from editor.speech import Speech, loops, outline, read, write

FILES = sorted(Path("assets/dialogs").glob("*.dlg"))


def dialog(name: str, *lines: str) -> str:
    return f'<dialog "{name}">\n' + "".join(f"{line}\n" for line in lines) + "</dialog>\n"


SAY = ("<paragraph>", "Bonjour.", "", "Encore.", "</paragraph>")
CHOICE = ("<choice>", '<option "Oui">', *SAY, "</option>", '<option "Non">', "</option>", "</choice>")


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_reading_and_writing_keeps_the_meaning(path) -> None:
    text = path.read_text(encoding="utf-8")
    again = write(read(text))
    assert parse_dialog_blocks(again) == parse_dialog_blocks(text)
    assert write(read(again)) == again


def test_content() -> None:
    first, second = read(dialog("a", *SAY, *SAY, '<goto "b" />') + dialog("b"))
    assert first == Speech("a", ["Bonjour.\n\nEncore."] * 2, "b") and second == Speech("b", [], None)


def test_edit_beside_a_dialog_with_a_choice() -> None:
    text = dialog("a", *SAY) + dialog("b", *SAY, *CHOICE)
    found = read(text)
    assert found[0].blocks is None and found[1].blocks is not None
    found[0].paragraphs[0] = "Non !"
    again = write(found)
    assert parse_dialog_blocks(again)["b"] == parse_dialog_blocks(text)["b"]
    assert parse_dialogs(again)["a"].node.lines == ["Non !"]


def test_outline_shows_everything() -> None:
    found, = read(dialog("b", *SAY, *CHOICE, '<goto "c" />'))
    assert outline(found.blocks) == [(0, "Bonjour.\n\nEncore."), (0, "Choix"), (1, "Oui"), (2, "Bonjour.\n\nEncore."),
                                     (1, "Non"), (0, "Puis : c")]


def test_text_after_a_goto_is_not_lost() -> None:
    text = dialog("a", '<goto "b" />', *SAY)
    found, = read(text)
    assert found.blocks is not None and parse_dialog_blocks(write([found])) == parse_dialog_blocks(text)


def test_empty_paragraph() -> None:
    found, = read(dialog("a", "<paragraph>", "</paragraph>"))
    assert found.paragraphs == [""] and parse_dialogs(write([found]))["a"].node.lines == [""]


@pytest.mark.parametrize("text, line", [
    ("bonjour\n", 1), (dialog("a", "bonjour"), 2), (dialog("a", "<paragraph>", "x"), 4),
    (dialog("a", *SAY) + dialog("a", *SAY), 8), (dialog("a", '<goto "b" /> perdu'), 1),
    (dialog("a", "<choice>", "x", "</choice>"), 3)])
def test_unreadable(text, line) -> None:
    with pytest.raises(Unreadable) as error:
        read(text)
    assert error.value.line == line


def test_empty_file() -> None:
    assert read("") == [] and write([]) == ""


@pytest.mark.parametrize("speech", [Speech("a", ["x\n </paragraph>\ny"]), Speech('a"b', []), Speech("", []),
                                    Speech("a", [], 'b"c')])
def test_refused(speech) -> None:
    with pytest.raises(Unwritable):
        write([speech])


def test_same_name_twice_is_an_error() -> None:
    with pytest.raises(DialogError):
        parse_dialogs(dialog("a") + dialog("a"))


@pytest.mark.parametrize("links, start, expected", [
    ({"a": "a"}, "a", True), ({"a": "b", "b": "a"}, "a", True), ({"a": "b", "b": None}, "a", False),
    ({"a": "b", "b": "b"}, "a", True), ({"a": "absent"}, "a", False)])
def test_loops(links, start, expected) -> None:
    def find(name: str) -> Speech | None:
        return Speech(name, [], links[name]) if name in links else None
    assert loops(start, find) == expected


def test_who_speaks() -> None:
    text = '<dialog "a">\n<paragraph "Mia">\nVite !\n</paragraph>\n<paragraph>\nOui.\n</paragraph>\n</dialog>\n'
    found, = read(text)
    assert (found.paragraphs, found.speakers) == (["Vite !", "Oui."], ["Mia", ""])
    assert read(write([found])) == [found] and '<paragraph "Mia">' in write([found])
    assert parse_dialogs(write([found]))["a"].node.speaker == "Mia"
    found.speakers[0] = 'Mia "la rapide"'
    with pytest.raises(Unwritable):
        write([found])
