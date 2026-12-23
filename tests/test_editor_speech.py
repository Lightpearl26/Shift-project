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
from editor.speech import Answer, Choice, Speech, _words, answers_of, finder, following, loops, outline, read, write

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
    assert found[0].blocks is None and found[1].choice is not None
    found[0].paragraphs[0] = "Non !"
    again = write(found)
    assert parse_dialog_blocks(again)["b"] == parse_dialog_blocks(text)["b"]
    assert parse_dialogs(again)["a"].node.lines == ["Non !"]


def test_outline_shows_everything() -> None:
    found = Speech("b", blocks=parse_dialog_blocks(dialog("b", *SAY, *CHOICE, '<goto "c" />'))["b"])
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


# ----- Choices ----- #
def ask(*answers: str) -> tuple[str, ...]:
    """Lines of a choice; an answer "Non>b" leads to another dialog."""
    lines = []
    for answer in answers:
        name, _, target = answer.partition(">")
        lines += [f'<option "{name}">', *([f'<goto "{target}" />'] if target else []), "</option>"]
    return "<choice>", *SAY, *lines, "</choice>"


NESTED = dialog("a", "<choice>", '<option "Oui">', *ask("Vrai"), "</option>", "</choice>")
TWO_CHOICES = dialog("a", *ask("Oui"), *ask("Non"))
AFTER_GOTO = dialog("a", "<choice>", '<option "Oui">', '<goto "b" />', *SAY, "</option>", "</choice>")
SAME_ANSWERS = dialog("a", *ask("Oui", "Oui"))
A_THEN_B = dialog("a", *ask("Oui", "Non>b")) + dialog("b", *SAY, *ask("Encore>a", "Non"))
ROUND = dialog("rond", *SAY, '<goto "tour" />') + dialog("tour", '<goto "rond" />')
ASKED_AGAIN = dialog("a", *ask("Oui", "Non>a")) + dialog("mene", *ask("Oui>rond")) + ROUND


def find_in(text: str):
    return finder("fichier", {"fichier": read(text)}.get)


def asked(*answers: str) -> Speech:
    return Speech("a", ["Avant"], choice=Choice("Oui ?", "Mia", [Answer(text) for text in answers]))


def test_main_can_be_changed() -> None:
    """The dialog of the project that has a choice."""
    text = Path("assets/dialogs/Main.dlg").read_text(encoding="utf-8")
    main = read(text)[0]
    assert main.blocks is None and main.paragraphs == ["Hello there.\nThis is a test dialog."]
    assert main.choice.question == "Do you want to continue?"
    assert [(a.text, a.paragraphs, a.goto) for a in main.choice.answers] == [
        ("Yes", [], "YesPath"), ("No", ["You chose no."], None), ("Maybe", [], "MaybePath")]
    assert main.choice.paragraphs == ["After the choice, we continue."]
    assert _words(write(read(text))) == _words(text)


@pytest.mark.parametrize("inside", [NESTED, TWO_CHOICES, AFTER_GOTO, SAME_ANSWERS])
def test_other_shapes_are_only_shown(inside) -> None:
    speech = read(inside)[0]
    assert speech.choice is None and speech.blocks is not None and _words(write([speech])) == _words(inside)


@pytest.mark.parametrize("text", ["", "  ", 'dit "oui"', "deux\nlignes"])
def test_an_answer_the_language_cannot_say(text) -> None:
    with pytest.raises(Unwritable):
        write([asked(text)])


def test_two_answers_with_the_same_text() -> None:
    with pytest.raises(Unwritable, match="meme"):
        write([asked("Oui", "Oui")])


def test_answers_of_follows_the_dialogs() -> None:
    assert answers_of("a", find_in(A_THEN_B)) == ["Oui", "Non", "Encore"]
    assert answers_of("rond", find_in(ROUND)) == []


def test_a_question_asked_again_is_not_endless() -> None:
    assert not loops("a", find_in(ASKED_AGAIN)) and loops("rond", find_in(ROUND))
    assert loops("mene", find_in(ASKED_AGAIN))


def test_dialogs_an_answer_leads_to() -> None:
    a, b = read(A_THEN_B)
    assert following(a) == ["b"] and following(b) == ["a"]


def test_a_choice_is_written_as_the_game_reads_it() -> None:
    speech = Speech("a", ["Avant"], "b", speakers=["Mia"], choice=Choice(
        "", "", [Answer("Oui", ["Vite !"], ["Mia"], "c"), Answer("Non")], ["Apres"], [""]))
    text = write([speech])
    assert read(text) == [speech] and "<paragraph>" not in text.split("<choice>")[1].split("<option")[0]


def test_each_branch_looks_for_dialogs_from_its_own_file() -> None:
    """« suite » is in both files: each answer leads to the one of the file it goes through."""
    files = {"un": read(dialog("un", *ask("Oui>deux", "Non>suite")) + dialog("suite", *ask("Ici"))),
             "deux": read(dialog("deux", '<goto "suite" />') + dialog("suite", *ask("La")))}
    assert answers_of("deux", finder("deux", files.get)) == ["La"]
    assert answers_of("un", finder("un", files.get)) == ["Oui", "Non", "Ici", "La"]
