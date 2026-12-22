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
from copy import copy
from dataclasses import dataclass, field
from itertools import zip_longest
from typing import Callable, Iterator

# import game_libs
from game_libs.dialog.parser import (Block, ChoiceBlock, DialogError, GotoBlock, OptionBlock,
                                     ParagraphBlock, parse_dialog_blocks)

# import editor
from .blocks import Unreadable, Unwritable


@dataclass
class Answer:
    """What the player can answer, what is said then, and the dialog it leads to."""
    text: str
    paragraphs: list[str] = field(default_factory=list)
    speakers: list[str] = field(default_factory=list)
    goto: str | None = None

    def __post_init__(self) -> None:
        self.speakers = _filled(self.speakers, self.paragraphs)


@dataclass
class Choice:
    """A question and its answers. paragraphs: said after it, whatever the answer."""
    question: str = ""
    speaker: str = ""
    answers: list[Answer] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)
    speakers: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.speakers = _filled(self.speakers, self.paragraphs)


@dataclass
class Speech:
    """
    A dialog: paragraphs, a choice or not, then the dialog that follows. blocks: the whole content
    of one that has more than that; it is only shown. speakers: who says each paragraph, or "".
    """
    name: str
    paragraphs: list[str] = field(default_factory=list)
    goto: str | None = None
    blocks: list[Block] | None = None
    speakers: list[str] = field(default_factory=list)
    choice: Choice | None = None

    def __post_init__(self) -> None:
        self.speakers = _filled(self.speakers, self.paragraphs)


def _filled(speakers: list[str], paragraphs: list[str]) -> list[str]:
    return [*speakers, *[""] * (len(paragraphs) - len(speakers))]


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
    whole = Speech(name, blocks=blocks)
    ranks = [i for i, block in enumerate(blocks) if isinstance(block, ChoiceBlock)]
    if len(ranks) > 1:
        return whole
    before = _texts(blocks[:ranks[0]] if ranks else blocks)
    if before is None or ranks and before[2] is not None:
        return whole
    paragraphs, speakers, goto = before
    if not ranks:
        return Speech(name, paragraphs, goto, speakers=speakers)
    block, after = blocks[ranks[0]], _texts(blocks[ranks[0] + 1:])
    answers = [_texts(option.blocks) for option in block.options]
    if after is None or None in answers:
        return whole
    prompt = block.prompt or ParagraphBlock([])
    choice = Choice("\n".join(prompt.lines), prompt.speaker,
                    [Answer(option.name, *said) for option, said in zip(block.options, answers)], *after[:2])
    found = Speech(name, paragraphs, after[2], speakers=speakers, choice=choice)
    try:
        return found if _words(write([found])) == _words(write([whole])) else whole
    except Unwritable:                          # as two answers with the same text
        return whole


def _texts(blocks: list[Block]) -> tuple[list[str], list[str], str | None] | None:
    """(paragraphs, speakers, dialog that follows), or None when there is something else."""
    goto = blocks[-1].target if blocks and isinstance(blocks[-1], GotoBlock) else None
    texts = blocks[:-1] if goto is not None else blocks
    if not all(isinstance(block, ParagraphBlock) for block in texts):
        return None
    return ["\n".join(block.lines) for block in texts], [block.speaker for block in texts], goto


def _words(text: str) -> list[str]:
    """What a file says, whatever its layout."""
    return ["".join(line.split()) for line in text.splitlines() if line.strip()]


# ----- Writing ----- #
def write(speeches: list[Speech]) -> str:
    """Text of a file. Unwritable when the language cannot say it."""
    texts = []
    for speech in speeches:
        if speech.choice is not None:
            _check_answers([answer.text for answer in speech.choice.answers])
        texts.append("\n".join([f'<dialog "{_name(speech.name)}">', *_lines(blocks_of(speech), 1), "</dialog>", ""]))
    return "\n".join(texts)


def blocks_of(speech: Speech) -> list[Block]:
    """The whole content of a dialog."""
    if speech.blocks is not None:
        return speech.blocks
    found: list[Block] = _said(speech.paragraphs, speech.speakers, None if speech.choice else speech.goto)
    if speech.choice is not None:
        choice = speech.choice
        prompt = ParagraphBlock(choice.question.split("\n"), choice.speaker.strip())
        options = [OptionBlock(answer.text, _said(answer.paragraphs, answer.speakers, answer.goto))
                   for answer in choice.answers]
        found.append(ChoiceBlock(prompt if choice.question or choice.speaker else None, options))
        found += _said(choice.paragraphs, choice.speakers, speech.goto)
    return found


def _said(paragraphs: list[str], speakers: list[str], goto: str | None) -> list[Block]:
    found: list[Block] = [ParagraphBlock(text.split("\n"), speaker.strip())
                          for text, speaker in zip_longest(paragraphs, speakers, fillvalue="")]
    return found if goto is None else [*found, GotoBlock(goto)]


def _check_answers(texts: list[str]) -> None:
    for text in texts:
        if not text.strip() or '"' in text or "\n" in text:
            raise Unwritable('Une réponse tient sur une ligne, n\'est pas vide et ne contient pas ".')
    if len(set(texts)) < len(texts):
        raise Unwritable("Deux réponses d'un choix ont le même texte : la scène ne saurait pas les distinguer.")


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


def paragraphs(blocks: list[Block]) -> list[ParagraphBlock]:
    """Every paragraph of these blocks, questions and answers included."""
    found = []
    for block in blocks:
        if isinstance(block, ParagraphBlock):
            found.append(block)
        elif isinstance(block, ChoiceBlock):
            found += [block.prompt] if block.prompt else []
            found += [one for option in block.options for one in paragraphs(option.blocks)]
    return found


def following(speech: Speech) -> list[str]:
    """Every dialog a dialog leads to."""
    return list(dict.fromkeys(gotos(blocks_of(speech))))


class finder:
    """
    Follows dialogs as the game does, one after the other: called with a name, gives the dialog of
    the same file, or the one of another file. A copy() goes its own way.
    """

    def __init__(self, file: str, speeches: Callable[[str], list[Speech] | None]) -> None:
        """speeches: gives the dialogs of a file."""
        self.file, self._speeches = file, speeches

    def __call__(self, name: str) -> Speech | None:
        for place in (self.file, name):
            for speech in self._speeches(place) or ():
                if speech.name == name:
                    self.file = place
                    return speech
        return None


Find = Callable[[str], Speech | None]


def _walk(name: str, find: Find) -> Iterator[tuple[Speech, Find]]:
    """A dialog and all those it can lead to, each with what finds the ones after it."""
    seen, waiting = set(), [(name, find)]
    while waiting:
        name, find = waiting.pop(0)
        find = copy(find)
        speech = find(name)
        key = name, getattr(find, "file", "")
        if speech is None or key in seen:
            continue
        seen.add(key)
        yield speech, find
        waiting += [(after, find) for after in following(speech)]


def answers_of(name: str, find: Find) -> list[str]:
    """Every answer a dialog, and those that follow it, can ask for."""
    return list(dict.fromkeys(text for speech, _ in _walk(name, find) for text in answers_in(blocks_of(speech))))


def reaches(name: str, find: Find, file: str, target: str) -> bool:
    """A dialog, or one of those that follow it, is the dialog target of a file."""
    return any(speech.name == target and found.file == file for speech, found in _walk(name, find))


def answers_in(blocks: list[Block]) -> list[str]:
    """Answers of the choices of these blocks."""
    return [text for block in blocks if isinstance(block, ChoiceBlock) for option in block.options
            for text in (option.name, *answers_in(option.blocks))]


def unanswered(name: str, find: Find, linked: set[str]) -> list[str]:
    """
    The last answer given on each way through a dialog, and those that follow it, on which no
    answer of linked is given; "" for a way without any answer.
    """
    known: dict[tuple[str, str], list[str]] = {}

    def follow(name: str, find: Find) -> list[str]:
        find = copy(find)
        speech = find(name)
        if speech is None:
            return [""]
        key = name, getattr(find, "file", "")
        if key not in known:
            known[key] = []                     # it goes round: it does not end there
            known[key] = go(blocks_of(speech), find)
        return known[key]

    def go(blocks: list[Block], find: Find) -> list[str]:
        for i, block in enumerate(blocks):
            if isinstance(block, GotoBlock):
                return follow(block.target, find)
            if isinstance(block, ChoiceBlock):
                return list(dict.fromkeys(last or option.name for option in block.options if option.name not in linked
                                          for last in go([*option.blocks, *blocks[i + 1:]], find)))
        return [""]

    return follow(name, find)


def loops(name: str, find: Find) -> bool:
    """Once there, dialogs follow one another for ever, without any choice to leave."""
    for speech, after in _walk(name, find):
        after, seen = copy(after), set()
        while speech is not None and not answers_in(blocks_of(speech)) and following(speech):
            if speech.name in seen:
                return True
            seen.add(speech.name)
            speech = after(following(speech)[0])
    return False
