# -*- coding: utf-8 -*-

"""
tests.test_editor_speech_panels
___________________________________________________________________________________________________
Description:
    The tab of the dialogs: list, paragraphs, preview.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import numpy as np
import pytest
from pyvkgame import keys

# import game_libs
from game_libs.dialog.runtime import DialogRuntime
from game_libs.managers.display import DisplayManager
from game_libs.ui import theme

# import editor
from editor.speech import Speech, read, write

from .test_editor_entity_panels import _click, _name, _pick

pytestmark = pytest.mark.gpu


@pytest.fixture
def talk(app):
    """talk(*speeches): the file "essai" opened in the tab; its first dialog is "essai"."""
    app.open_level("Tests")
    app.dialog = None

    def run(*speeches):
        app.model.create_text("dialog", "essai", write([Speech("essai", *speeches[0]), *speeches[1:]]))
        app.refresh_files()
        app.open_speech("essai")
        app.drive.frame(2)
        return app
    return run


def said(app, name: str = "essai") -> Speech:
    return next(s for s in read(app.model.text("dialog", "essai")) if s.name == name)


def area(i: int, name: str = "essai") -> str:
    return f"speech:essai:{name}:{i}"


# ----- List ----- #
def test_list(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    app.open_tab("dialogs")
    app.drive.frame(2)
    assert app.speech.rows == [("Lorem", "Lorem"), ("Main", "Main"), ("Main", "YesPath"), ("Main", "MaybePath")]
    app.drive.click_on("speeches:2")
    app.drive.frame()
    assert (app.speech.file, app.speech.name) == ("Main", "YesPath")
    assert app.speech.speech.paragraphs == ["You said yes.", "This path ends here."]


def test_new_dialog(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    app.open_tab("dialogs")
    app.drive.frame()
    _click(app, "new_dialog")
    _name(app, "La fin")
    assert "espace" in app.dialog.error
    app.drive.click_on("name")
    _name(app, "la_fin")
    assert app.dialog is None and app.speech.file == app.speech.name == "la_fin"
    app.drive.frame()
    app.drive.type("Au revoir.")
    app.drive.key(keys.TAB)
    assert read(app.model.text("dialog", "la_fin")) == [Speech("la_fin", ["Au revoir."])]
    assert "la_fin" in app.dialogs


# ----- Paragraphs ----- #
def test_edit_paragraphs(talk) -> None:
    app = talk((["un", "deux"], None))
    app.drive.click_on(area(0))
    app.drive.type(" !")
    app.drive.click_on("speech:add")
    app.drive.frame()
    assert said(app).paragraphs == ["un !", "deux", ""]
    app.drive.type("trois")                                 # the new one takes the keyboard
    app.drive.click_on(f"{area(2)}:up")
    app.drive.frame()
    assert said(app).paragraphs == ["un !", "trois", "deux"]
    _click(app, f"{area(0)}:down")
    assert said(app).paragraphs == ["trois", "un !", "deux"]
    _click(app, f"{area(1)}:remove")
    assert said(app).paragraphs == ["trois", "deux"]
    for expected in (["trois", "un !", "deux"], ["un !", "trois", "deux"], ["un !", "deux", "trois"],
                     ["un !", "deux", ""], ["un !", "deux"], ["un", "deux"]):
        app.drive.ctrl("z")
        assert said(app).paragraphs == expected


def test_refused_text(talk) -> None:
    app = talk((["un"], None))
    app.drive.click_on(area(0))
    app.drive.ctrl("a")
    app.drive.type("</paragraph>")
    app.drive.key(keys.TAB)
    assert app.message_error and said(app).paragraphs == ["un"]


def test_goto(talk) -> None:
    app = talk((["un"], None), Speech("suite", ["deux"]))
    _pick(app, "speech:goto", 1)
    assert said(app).goto == "Lorem"
    _pick(app, "speech:goto", 3)
    assert said(app).goto == "suite"
    _pick(app, "speech:goto", 0)
    assert said(app).goto is None


def test_dialog_with_a_choice_in_an_answer_is_read_only(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    choice = '<choice>\n<option "Oui">\n{}</option>\n</choice>\n'
    app.model.create_text("dialog", "double", f'<dialog "double">\n{choice.format(choice.format(""))}</dialog>\n')
    app.refresh_files()
    app.open_speech("double")
    app.drive.frame(2)
    assert app.speech.speech.blocks is not None
    assert not {id for id in app.drive.rects if id.startswith(("speech:double", "speech:add", "speech:goto"))}


def test_unreadable_file(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    app.model.create_text("dialog", "abime", "bonjour\n")
    app.refresh_files()
    app.open_speech("abime")
    app.drive.frame(2)
    assert app.speech.problem.line == 1 and app.speech.speech is None
    assert ("abime", "abime") in app.speech.rows


def test_undo_while_typing(talk) -> None:
    app = talk((["un"], None))
    app.drive.click_on(area(0))
    app.drive.type(" deux")
    app.drive.click_on("undo")
    assert said(app).paragraphs == ["un"]
    app.drive.ctrl("y")
    assert said(app).paragraphs == ["un deux"]


def test_save_while_typing(talk) -> None:
    app = talk((["un"], None))
    app.drive.click_on(area(0))
    app.drive.type(" deux")
    app.drive.ctrl("s")
    app.drive.frame()
    assert "un deux" in app.model.storage.path("dialog", "essai").read_text(encoding="utf-8")


# ----- Preview ----- #
def test_overflow_is_shown(talk) -> None:
    app = talk((["1\n2\n3\n4", "1\n2\n3\n4\n5"], None))
    assert [app.speech.overflows(text) for text in app.speech.speech.paragraphs] == [False, True]
    assert f"{area(1)}:overflow" in app.drive.rects and f"{area(0)}:overflow" not in app.drive.rects


def test_preview_is_the_box_of_the_game(talk) -> None:
    lines = ["Bonjour a tous,", "", "comment allez-vous ?"]
    app = talk((["\n".join(lines)], None))
    place = app.drive.rects["speech:preview"]
    shown = app.drive.image()[place.y:place.bottom, place.x:place.right]
    runtime = DialogRuntime.for_game()
    runtime.show(lines)
    assert DisplayManager.begin_frame()
    gfx = DisplayManager.gfx
    gfx.draw_rect((0, 0, *gfx.size), theme.IMAGE)
    runtime.render(gfx, app.speech.SCREEN)
    gfx.end()
    x, y, w, h = (round(n) for n in runtime.panel(app.speech.SCREEN))
    game = DisplayManager.renderer.end_frame(capture=True)[y:y + h, x:x + w, :3]
    dy, dx = (shown.shape[0] - h) // 2, (shown.shape[1] - w) // 2
    inside = shown[dy:dy + len(game), dx:dx + w]       # the hidden window may be less high than the game
    assert len(game) > 150
    assert (np.abs(inside.astype(int) - game).max(axis=2) > 12).mean() < 0.002
    assert (game > 200).any()


def test_preview_plays(talk) -> None:
    app = talk((["un deux trois", "quatre"], "Lorem"))
    _click(app, "speech:play")
    runtime = app.speech.runtime
    assert app.speech.playing and runtime._char_index < 13
    seen = []
    for _ in range(400):
        app.speech.update(0.05)
        if not app.speech.playing:
            break
        seen.append(runtime._lines[0])
    assert list(dict.fromkeys(seen))[:3] == ["un deux trois", "quatre", "la j'ecrit juste du texte pour voir"]
    assert not app.speech.playing


def test_playing_stops_with_the_dialog(talk) -> None:
    app = talk((["un"], "essai"))                           # never ends by itself
    _click(app, "speech:play")
    _click(app, "speech:play")
    assert not app.speech.playing
    _click(app, "speech:play")
    app.open_speech("Lorem")
    assert not app.speech.playing


# ----- Right panel ----- #
def test_dialog_in_use_cannot_be_deleted(talk) -> None:
    app = talk((["un"], None))
    app.model.create_text("ai_script", "parle", "page:\n    condition: True\n    commands:\n        dialog essai\n")
    app.open_speech("essai")
    app.drive.frame(2)
    assert app.speech.uses == ["le comportement « parle »"]
    _click(app, "speech:delete")
    assert app.dialog is None
    app.model.delete_text("ai_script", "parle")
    app.open_speech("essai")
    app.drive.frame(2)
    _click(app, "speech:delete")
    _click(app, "dialog:0")
    assert "essai" not in app.dialogs and app.speech.file is None


def test_delete_one_of_several(talk) -> None:
    app = talk((["un"], "suite"), Speech("suite", ["deux"]), Speech("seul", ["trois"]))
    app.open_speech("essai", "suite")
    app.drive.frame(2)
    _click(app, "speech:delete")
    assert app.dialog is None and app.speech.uses           # "essai" leads to it
    app.open_speech("essai", "seul")
    app.drive.frame(2)
    _click(app, "speech:delete")
    assert [name for _, name in app.speech.rows if _ == "essai"] == ["essai", "suite"]
    app.undo()
    assert said(app, "seul").paragraphs == ["trois"]


def test_duplicate(talk) -> None:
    app = talk((["un"], "essai"))
    _click(app, "speech:duplicate")
    _name(app, "copie")
    assert read(app.model.text("dialog", "copie")) == [Speech("copie", ["un"], "copie")]
    assert app.speech.file == "copie"


# ----- Around ----- #
def test_map_is_left_alone(talk) -> None:
    app = talk((["un"], None))
    before = app.model.text("dialog", "essai"), repr(app.model.map.data["tiles"])
    x, y = app.viewport.rect.center
    app.drive.click(x, app.viewport.rect.bottom - 220)
    app.drive.key("b")
    app.drive.key(keys.DELETE)
    assert app.tab == "dialogs"
    assert before == (app.model.text("dialog", "essai"), repr(app.model.map.data["tiles"]))
    app.open_tab("scenery")
    app.drive.frame(2)
    assert app.map_shown and "speech:preview" not in app.drive.rects


def test_tabs_fit(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    app.drive.frame(2)
    rects = [app.drive.rects[f"tab:{tab}"] for tab in ("scenery", "backgrounds", "entities", "dialogs")]
    for place, text in zip(rects, ("Decor", "Fonds", "Entites", "Dialogues")):
        assert place.w >= theme.text_font().measure(text)[0] + 8
    assert rects[-1].right <= 300


def test_new_dialog_from_a_block(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    app.open_tab("entities")
    app.model.create_text("ai_script", "essai", "page:\n    condition: True\n    commands:\n        dialog\n")
    app.refresh_files()
    app.open_script("essai")
    app.blocks.path = (0, 0)
    app.drive.frame(2)
    _pick(app, "block:0.0:name", len(app.dialogs))
    _name(app, "accueil")
    assert "dialog accueil" in app.model.text("ai_script", "essai")
    assert app.blocks.shown and "accueil" in app.dialogs
    app.drive.frame()
    _click(app, "block:0.0:name:open")
    assert app.tab == "dialogs" and app.speech.file == "accueil" and app.blocks.name is None


def test_problem_opens_the_dialog_or_the_block(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    app.model.create_text("dialog", "vide", '<dialog "vide">\n</dialog>\n')
    app.model.create_text("ai_script", "essai", "page:\n    condition: True\n    commands:\n"
                          "        dialog vide\n        play_sound\n")
    app.refresh_files()
    app.model.set_behaviour(2, "essai")
    app.check_in = 0.0
    app.drive.frame(2)
    app.show_problem(next(p for p in app.problems if p.dialog))
    app.drive.frame(2)
    assert app.tab == "dialogs" and app.speech.file == "vide"
    app.show_problem(next(p for p in app.problems if p.script))
    app.drive.frame(2)
    assert app.blocks.shown and app.blocks.path == (0, 1) and app.tools.entities.chosen == [2]


def test_dialog_changed_outside(talk) -> None:
    app = talk((["un"], None))
    path = app.model.storage.path("dialog", "essai")
    path.write_text(write([Speech("essai", ["un", "ailleurs"])]), encoding="utf-8")
    app.speech.set_paragraph(0, "ici")
    assert app.message_error and "en dehors de l'editeur" in app.message
    assert app.speech.speech.paragraphs == ["un", "ailleurs"]
    path.unlink()
    app.speech.set_paragraph(0, "ici")
    assert app.speech.file is None and "introuvable" in app.message


def test_closing_while_typing_asks(talk, window) -> None:
    app = talk((["un"], None))
    app.drive.click_on(area(0))
    app.drive.type(" deux")
    window.close()
    app.drive.frame(2)
    assert not app.should_close() and app.dialog is not None and said(app).paragraphs == ["un deux"]
    app.drive.click_on("dialog:0")
    assert app.should_close()
    assert "un deux" in app.model.storage.path("dialog", "essai").read_text(encoding="utf-8")


# ----- Who speaks ----- #
def test_who_speaks(talk) -> None:
    app = talk((["un", "deux"], None))
    before = app.drive.rects["speech:preview"]
    app.drive.click_on(f"{area(0)}:speaker")
    app.drive.type("Mia")
    app.drive.key(keys.ENTER)
    app.drive.frame(2)
    assert said(app).speakers == ["Mia", ""] and app.speech.runtime._speaker == "Mia"
    assert app.drive.rects["speech:preview"].h > before.h
    _click(app, f"{area(0)}:down")
    assert said(app).speakers == ["", "Mia"]
    _click(app, "speech:add")
    assert said(app).speakers == ["", "Mia", ""]
    _click(app, f"{area(0)}:remove")
    assert said(app).speakers == ["Mia", ""]
    app.drive.click_on(f"{area(0)}:speaker")
    app.drive.type('Mia "x"')
    app.drive.key(keys.ENTER)
    app.drive.frame()
    assert app.message_error and said(app).speakers == ["Mia", ""]
