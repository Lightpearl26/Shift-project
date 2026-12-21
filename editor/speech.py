# -*- coding: utf-8 -*-

"""
editor.speech
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    A file of dialogs seen as paragraphs. The text of the .dlg file stays the reference.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass, field
from itertools import zip_longest
from typing import Callable

# import game_libs
from game_libs.dialog.parser import (Block, ChoiceBlock, DialogError, GotoBlock, ParagraphBlock,
                                     parse_dialog_blocks)

# import editor
from .blocks import Unreadable, Unwritable


@dataclass
class Speech:
    """
    A dialog: paragraphs, then the dialog that follows. blocks: the whole content of one that
    has more than that, as a choice; it is only shown. speakers: who says each paragraph, or "".
    """
    name: str
    paragraphs: list[str] = field(default_factory=list)
    goto: str | None = None
    blocks: list[Block] | None = None
    speakers: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.speakers = [*self.speakers, *[""] * (len(self.paragraphs) - len(self.speakers))]


# ----- Reading ----- #
def read(text: str) -> list[Speech]:
    """The dialogs of a file. Unreadable when write() would lose something."""
    lines = text.splitlines()
    try:
        content = parse_dialog_blocks(text)
    except DialogError as e:
        line = lines[e.line - 1].strip() if lines else ""
        raise Unreadable(max(1, e.line), f"« {line} » n'est pas à sa place.") from e
    found = [_speech(name, blocks) for name, blocks in content.items()]
    try:
        kept = _words(write(found))
    except Unwritable as e:
        raise Unreadable(1, str(e)) from e
    if kept != _words(text):
        raise Unreadable(1, "une partie de ce fichier n'est pas lue par le jeu.")
    return found


def _speech(name: str, blocks: list[Block]) -> Speech:
    goto = blocks[-1].target if blocks and isinstance(blocks[-1], GotoBlock) else None
    texts = blocks[:-1] if goto is not None else blocks
    if all(isinstance(block, ParagraphBlock) for block in texts):
        return Speech(name, ["\n".join(block.lines) for block in texts], goto,
                      speakers=[block.speaker for block in texts])
    return Speech(name, blocks=blocks)


def _words(text: str) -> list[str]:
    """What a file says, whatever its layout."""
    return ["".join(line.split()) for line in text.splitlines() if line.strip()]


# ----- Writing ----- #
def write(speeches: list[Speech]) -> str:
    """Text of a file. Unwritable when the language cannot say it."""
    texts = []
    for speech in speeches:
        blocks = speech.blocks
        if blocks is None:
            blocks = [ParagraphBlock(text.split("\n"), speaker.strip())
                      for text, speaker in zip_longest(speech.paragraphs, speech.speakers, fillvalue="")]
            if speech.goto is not None:
                blocks.append(GotoBlock(speech.goto))
        texts.append("\n".join([f'<dialog "{_name(speech.name)}">', *_lines(blocks, 1), "</dialog>", ""]))
    return "\n".join(texts)


def _name(name: str) -> str:
    if not name or '"' in name or "\n" in name:
        raise Unwritable('Le nom d\'un dialogue n\'est pas vide et ne contient pas ".')
    return name


def _lines(blocks: list[Block], depth: int) -> list[str]:
    pad, found = "    " * depth, []
    for block in blocks:
        if isinstance(block, ParagraphBlock):
            lines = [line.strip() for line in block.lines]
            if "</paragraph>" in lines:
                raise Unwritable("Une ligne « </paragraph> » terminerait le texte : écrivez-la autrement.")
            if '"' in block.speaker or "\n" in block.speaker:
                raise Unwritable('Le nom de celui qui parle ne contient pas ".')
            speaker = f' "{block.speaker}"' if block.speaker else ""
            found += [f"{pad}<paragraph{speaker}>", *(f"{pad}    {line}".rstrip() for line in lines), f"{pad}</paragraph>"]
        elif isinstance(block, GotoBlock):
            found.append(f'{pad}<goto "{_name(block.target)}" />')
        elif isinstance(block, ChoiceBlock):
            found.append(f"{pad}<choice>")
            found += _lines([block.prompt] if block.prompt else [], depth + 1)
            for option in block.options:
                found += [f'{pad}    <option "{option.name}">', *_lines(option.blocks, depth + 2),
                          f"{pad}    </option>"]
            found.append(f"{pad}</choice>")
    return found


# ----- Looking ----- #
def outline(blocks: list[Block], depth: int = 0) -> list[tuple[int, str]]:
    """(indent, text) of everything a dialog with a choice says."""
    found = []
    for block in blocks:
        if isinstance(block, ParagraphBlock):
            found.append((depth, (f"{block.speaker} : " if block.speaker else "") + "\n".join(block.lines)))
        elif isinstance(block, GotoBlock):
            found.append((depth, f"Puis : {block.target}"))
        else:
            found.append((depth, "\n".join(block.prompt.lines) if block.prompt else "Choix"))
            for option in block.options:
                found += [(depth + 1, option.name), *outline(option.blocks, depth + 2)]
    return found


def gotos(blocks: list[Block]) -> list[str]:
    """Every dialog these blocks lead to."""
    found = []
    for block in blocks:
        if isinstance(block, GotoBlock):
            found.append(block.target)
        elif isinstance(block, ChoiceBlock):
            found += [name for option in block.options for name in gotos(option.blocks)]
    return found


def finder(file: str, speeches: Callable[[str], list[Speech] | None]) -> Callable[[str], Speech | None]:
    """
    Follows dialogs as the game does, one after the other: a name is one of the same file, or the
    one of another file. speeches: gives the dialogs of a file.
    """
    current = file

    def find(name: str) -> Speech | None:
        nonlocal current
        for place in (current, name):
            for speech in speeches(place) or ():
                if speech.name == name:
                    current = place
                    return speech
        return None
    return find


def loops(name: str, find: Callable[[str], Speech | None]) -> bool:
    """A dialog followed by others never ends."""
    seen, speech = {name}, find(name)
    while speech is not None and speech.goto is not None:
        if speech.goto in seen:
            return True
        seen.add(speech.goto)
        speech = find(speech.goto)
    return False
