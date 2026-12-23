# -*- coding: utf-8 -*-

"""
editor.storage
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Reads and writes the files of the project: a failed write never damages the original, and a
    file modified outside the editor is never overwritten silently.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from contextlib import contextmanager
from hashlib import sha256
from json import JSONDecodeError, dumps, loads
from pathlib import Path
from typing import Iterable, Iterator
import os

# import game_libs
from game_libs.assets_registry import ASSET_FILES
from game_libs.managers.audio import EXTENSIONS as SOUNDS

# import editor
from .blocks import Unwritable, literal
from .drafts import Draft, Drafts, replace_file

IMAGES: tuple[str, ...] = (".png", ".jpg", ".jpeg", ".bmp", ".tga")
# category -> folder and accepted extensions
IMPORTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "parallax": ("assets/parallax", IMAGES),
    "sprites": ("assets/sprites", IMAGES),
    "bgm": ("assets/audio/bgm", SOUNDS),
    "bgs": ("assets/audio/bgs", SOUNDS),
    "se": ("assets/audio/se", SOUNDS),
}
KIND_NAMES: dict[str, str] = {
    "level": "Le niveau", "tilemap": "La carte", "tileset": "Le jeu de tuiles",
    "blueprint": "Le type d'entite", "spritesheet": "L'apparence", "ai_script": "Le comportement",
    "dialog": "Le dialogue", "cinematic": "La cinematique",
}
TEMPLATES: str = "templates/"        # behaviours delivered with the editor, in a folder of their own
MAX_NAME: int = 100
FORBIDDEN: str = '<>:"/\\|?*'
RESERVED: frozenset[str] = frozenset(
    ("CON", "PRN", "AUX", "NUL", *(f"{port}{i}" for port in ("COM", "LPT") for i in range(1, 10))))


class StorageError(Exception):
    """A file could not be read or written; the message can be shown as it is."""


class ExternalChange(StorageError):
    """The file on the disk is not the one that was read."""


# ----- Storage class ----- #
class Storage:
    """
    Files of a project, by kind ("level", "tilemap", "tileset"...) and name. Scripts and
    dialogs are read and written as {"text": ...}.

    Attributes:
        - drafts (Drafts | None): Where what is written waits to be published, read before the
          files of the project; None: the project itself is written.
    """

    def __init__(self, root: Path = Path("."), drafts: Path | None = None) -> None:
        self.root: Path = Path(root)
        self.drafts: Drafts | None = Drafts(self.root, self.root / drafts) if drafts is not None else None
        self._seen: dict[Path, str] = {}        # hash of each file as last read or written

    def path(self, kind: str, name: str) -> Path:
        """Path of a file as the editor knows it: its draft if it has one, even removed."""
        if self.drafts is not None and self.drafts.holds(kind, name):
            return self.drafts.path(kind, name)
        folder, ext = ASSET_FILES[kind]
        return self.root / folder / f"{name}{ext}"

    def names(self, kind: str) -> list[str]:
        """Names of the files of a kind."""
        folder, ext = ASSET_FILES[kind]
        found = {p.stem.casefold(): p.stem for p in (self.root / folder).glob(f"*{ext}")}
        if self.drafts is not None:
            kept, removed = self.drafts.names(kind)
            found = {key: name for key, name in found.items() if key not in {n.casefold() for n in removed}}
            found.update((name.casefold(), name) for name in kept if name.casefold() not in found)
        return sorted(found.values(), key=str.casefold)

    def templates(self) -> list[str]:
        """Names of the behaviours delivered with the editor, as the game loads them."""
        folder = self.path("ai_script", TEMPLATES + "x").parent
        return sorted((TEMPLATES + p.stem for p in folder.glob("*.ai")), key=str.casefold)

    def exists(self, kind: str, name: str) -> bool:
        """A file has this name (Windows ignores the case)."""
        return name.casefold() in (n.casefold() for n in self.names(kind))

    def free_name(self, kind: str, name: str) -> str:
        """A name close to this one that no file of this kind has (nor map, for a level)."""
        number = 1
        candidate = name
        while self.exists(kind, candidate) or (kind == "level" and self.exists("tilemap", candidate)):
            number += 1
            candidate = f"{name} {number}"
        return candidate

    def read(self, kind: str, name: str) -> dict:
        """Content of a file."""
        path = self.path(kind, name)
        what = f"{KIND_NAMES[kind]} « {name} »"
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            raise StorageError(f"{what} : fichier introuvable.") from None
        except OSError as e:
            raise StorageError(f"{what} : lecture impossible ({e.strerror}).") from e
        try:
            text = raw.decode("utf-8").replace("\r\n", "\n")
            data = loads(text) if path.suffix == ".json" else {"text": text}
        except UnicodeDecodeError:
            raise StorageError(f"{what} : fichier abime, ce n'est pas du texte.") from None
        except JSONDecodeError as e:
            raise StorageError(f"{what} : fichier abime a la ligne {e.lineno}.") from None
        if not isinstance(data, dict):
            raise StorageError(f"{what} : fichier abime, contenu inattendu.")
        self._seen[_key(path)] = _hash(raw)
        return data

    def peek(self, kind: str, name: str) -> dict | None:
        """Content of a file only looked at, None when it cannot be read."""
        seen = dict(self._seen)
        try:
            return self.read(kind, name)
        except StorageError:
            return None
        finally:
            self._seen = seen

    def write(self, kind: str, name: str, data: dict, *, force: bool = False) -> None:
        """
        Write a file, whole or not at all. ExternalChange when it is not as it was last read or
        written here, unless force.
        """
        reason = check_name(name)
        if reason:
            raise StorageError(reason)
        path = self.path(kind, name)
        what = f"{KIND_NAMES[kind]} « {name} »"
        try:
            if not force:
                self.check_outside([(kind, name)])
            raw = dump(kind, data).replace("\n", os.linesep).encode("utf-8")
            if self.drafts is not None:
                self.drafts.write(kind, name, raw)
                path = self.path(kind, name)
                raw = path.read_bytes()         # that of the game may end its lines another way
            else:
                replace_file(path, raw)
        except OSError as e:
            raise StorageError(f"{what} : enregistrement impossible ({e.strerror}). "
                               "Le fichier d'origine est intact.") from e
        self._seen[_key(path)] = _hash(raw)

    def delete(self, kind: str, name: str) -> None:
        """Remove a file."""
        path = self.path(kind, name)
        try:
            if self.drafts is not None:
                self.drafts.remove(kind, name)
            else:
                path.unlink()
        except OSError as e:
            raise StorageError(f"{KIND_NAMES[kind]} « {name} » : suppression impossible "
                               f"({e.strerror}).") from e
        self._seen.pop(_key(path), None)

    def discard(self, kind: str, name: str) -> None:
        """Remove a file just made by write(), when what goes with it could not be written."""
        path = self.path(kind, name)
        self._seen.pop(_key(path), None)
        try:
            if self.drafts is not None:
                self.drafts.remove(kind, name)
            else:
                path.unlink(missing_ok=True)
        except OSError:
            pass

    # ----- Drafts ----- #
    def waiting(self) -> list[Draft]:
        """What is not published yet."""
        return self.drafts.all() if self.drafts is not None else []

    def publish(self, drafts: list[Draft]) -> None:
        """Put drafts in the game, all or none."""
        known = {(draft.kind, draft.name): self.seen(draft.kind, draft.name) for draft in drafts}
        try:
            self.drafts.publish(drafts)
        except OSError as e:
            raise StorageError(f"Publication impossible ({e.strerror}). Le jeu n'a pas change, et vos brouillons "
                               "sont intacts.") from e
        for (kind, name), seen in known.items():
            self.remember(kind, name, seen)

    def abandon(self, drafts: list[Draft]) -> None:
        """Go back to the files of the game."""
        try:
            for draft in drafts:
                self.drafts.forget(draft.kind, draft.name)
        except OSError as e:
            raise StorageError(f"Un brouillon n'a pas pu etre supprime ({e.strerror}).") from e

    @contextmanager
    def reading(self) -> Iterator[None]:
        """Files read inside count as known only when everything inside succeeds."""
        seen = dict(self._seen)
        try:
            yield
        except BaseException:
            self._seen = seen
            raise

    def check_outside(self, files: Iterable[tuple[str, str]]) -> None:
        """ExternalChange naming every one of these files modified outside the editor."""
        changed = []
        for kind, name in files:
            path = self.path(kind, name)
            try:
                if path.exists() and _hash(path.read_bytes()) != self._seen.get(_key(path)):
                    changed.append(f"{KIND_NAMES[kind]} « {name} »")
            except OSError as e:
                raise StorageError(f"{KIND_NAMES[kind]} « {name} » : lecture impossible "
                                   f"({e.strerror}).") from e
        if changed:
            raise ExternalChange(f"{', '.join(changed)} : modifie en dehors de l'editeur.")

    def seen(self, kind: str, name: str) -> str | None:
        """Hash of a file as it was last read or written here."""
        return self._seen.get(_key(self.path(kind, name)))

    def remember(self, kind: str, name: str, seen: str | None) -> None:
        """Take over what another editor knew of a file (see seen())."""
        if seen is not None:
            self._seen[_key(self.path(kind, name))] = seen

    def levels_showing(self, tilemap: str) -> list[str]:
        """Names of the levels showing a map: played on it, or with it as a background."""
        shown = []
        for name in self.names("level"):
            try:
                own = str(loads(self.path("level", name).read_text(encoding="utf-8"))["tilemap"])
                maps = [own]
                if own.casefold() != tilemap.casefold():
                    data = loads(self.path("tilemap", own).read_text(encoding="utf-8"))
                    maps += [str(layer.get("name")) for layer in data.get("parallax") or ()
                             if layer.get("type") == "tilemap"]
                if tilemap.casefold() in (other.casefold() for other in maps):
                    shown.append(name)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue            # a damaged level is reported when it is opened
        return shown

    def levels_using(self, tilemap: str) -> list[str]:
        """Names of the levels played on a map."""
        used = []
        for name in self.names("level"):
            try:
                data = loads(self.path("level", name).read_text(encoding="utf-8"))
                if str(data["tilemap"]).casefold() == tilemap.casefold():
                    used.append(name)
            except (OSError, ValueError, KeyError, TypeError):
                continue            # a damaged level is reported when it is opened
        return used

    def type_uses(self, name: str) -> dict[str, int]:
        """Level -> how many of its entities are of a type."""
        uses = {}
        for level in self.names("level"):
            try:
                data = loads(self.path("level", level).read_text(encoding="utf-8"))
                number = sum(str(entity.get("name")).casefold() == name.casefold()
                             for entity in data.get("entities") or ())
            except (OSError, ValueError, TypeError, AttributeError):
                continue            # a damaged level is reported when it is opened
            if number:
                uses[level] = number
        return uses

    def files(self, category: str) -> list[str]:
        """Files of a category of imports, as project-relative paths with "/"."""
        folder, extensions = IMPORTS[category]
        return sorted((f"{folder}/{p.name}" for p in (self.root / folder).glob("*")
                       if p.suffix.lower() in extensions), key=str.casefold)

    def import_sprite(self, source: Path, sheet: dict) -> str:
        """
        Copy an image of entity into the project, with the sheet saying how it is cut. Returns its
        name, always a new one: the same image may be cut in several ways.
        """
        folder, extensions = IMPORTS["sprites"]
        source, folder = Path(source), self.root / folder
        if source.suffix.lower() not in extensions:
            raise StorageError(f"« {source.name} » n'est pas dans un format accepte "
                               f"({', '.join(extensions)}).")
        taken = {p.stem.casefold() for p in (folder.iterdir() if folder.is_dir() else ())}
        name, number = source.stem, 1
        while name.casefold() in taken:
            number += 1
            name = f"{source.stem}-{number}"
        reason = check_name(name)
        if reason:
            raise StorageError(reason)
        image = folder / f"{name}{source.suffix}"
        try:
            replace_file(image, source.read_bytes())
        except OSError as e:
            raise StorageError(f"« {source.name} » n'a pas pu etre importe : {e.strerror}.") from e
        try:
            self.write("spritesheet", name, {"name": name, "image": image.name, **sheet})
        except BaseException:
            image.unlink(missing_ok=True)       # copied just above
            raise
        return name

    def import_file(self, source: Path, category: str) -> str:
        """
        Copy a file of the disk into the project ("parallax", "bgm", "bgs" or "se"). Returns its
        path in the project, with "/". The same file is copied once; another one with the same
        name gets a new name.
        """
        folder, extensions = IMPORTS[category]
        source = Path(source)
        if source.suffix.lower() not in extensions:
            raise StorageError(f"« {source.name} » n'est pas dans un format accepte "
                               f"({', '.join(extensions)}).")
        try:
            raw = source.read_bytes()
            target_folder = self.root / folder
            # the game knows a sound by its name without extension
            taken = {p.stem.casefold() if category != "parallax" else p.name.casefold(): p
                     for p in (target_folder.iterdir() if target_folder.is_dir() else ())}
            number = 1
            while True:
                stem = source.stem if number == 1 else f"{source.stem}-{number}"
                name = f"{stem}{source.suffix}"
                other = taken.get((name if category == "parallax" else stem).casefold())
                if other is None:
                    replace_file(target_folder / name, raw)
                    return f"{folder}/{name}"
                if other.read_bytes() == raw:
                    return f"{folder}/{other.name}"
                number += 1
        except OSError as e:
            raise StorageError(f"« {source.name} » n'a pas pu etre importe : {e.strerror}.") from e


# ----- Helpers ----- #
def sheet_problem(width: int, height: int, sheet: dict) -> str | None:
    """Why an image of this size cannot be cut that way, or None."""
    w, h, count = sheet["frame_width"], sheet["frame_height"], sheet["animation_nb_frames"]
    if w < 1 or h < 1 or count < 1:
        return "La taille et le nombre d'images doivent etre superieurs a zero."
    if w > width or h > height:
        return f"Une image de {w} x {h} ne tient pas dans le fichier, qui fait {width} x {height} pixels."
    if w * count > width:
        return (f"{count} images de {w} pixels de large ne tiennent pas dans le fichier, qui en fait "
                f"{width} : {width // w} au plus.")
    return None


def check_name(name: str) -> str | None:
    """Why this name cannot be the name of a file on Windows, or None."""
    if not name.strip():
        return "Donnez un nom."
    if len(name) > MAX_NAME:
        return f"Le nom est trop long ({MAX_NAME} caracteres au plus)."
    if any(c in FORBIDDEN or not c.isprintable() for c in name):
        return f"Le nom ne peut pas contenir {' '.join(FORBIDDEN)}"
    if name != name.strip() or name.endswith("."):
        return "Le nom ne peut ni commencer ni finir par une espace, ni finir par un point."
    if name.split(".")[0].strip().upper() in RESERVED:
        return f"« {name} » est reserve par Windows."
    return None


def dump(kind: str, data: dict) -> str:
    """Text of a file, laid out as the existing ones (a map keeps one line per row of tiles,
    a type one line per component)."""
    if kind in ("ai_script", "dialog"):
        return data["text"]
    if kind == "blueprint":
        lines = []
        for key, value in data.items():
            text = dumps(value, ensure_ascii=False)
            if key == "components" and value:
                text = "[\n" + ",\n".join(f"        {dumps(name)}" for name in value) + "\n    ]"
            elif key == "overrides" and value:
                text = "{\n" + ",\n".join(f"        {dumps(name)}: {dumps(values, ensure_ascii=False)}"
                                         for name, values in value.items()) + "\n    }"
            lines.append(f"    {dumps(key)}: {text}")
        return "{\n" + ",\n".join(lines) + "\n}"
    if kind == "cinematic":
        return _expanded(data, ("passages", "tracks", "keys"))
    if kind != "tilemap":
        return dumps(data, indent=4, ensure_ascii=False)
    lines = []
    for key, value in data.items():
        if key == "tiles" and value:
            rows = (f"\t\t[{', '.join(f'{tile:>2}' for tile in row)}]" for row in value)
            text = "[\n" + ",\n".join(rows) + "\n\t]"
        elif key == "parallax" and value:
            text = "[\n" + ",\n".join(f"\t\t{dumps(p, ensure_ascii=False)}" for p in value) + "\n\t]"
        else:
            text = dumps(value, ensure_ascii=False)
        lines.append(f"\t{dumps(key, ensure_ascii=False)}: {text}")
    return "{\n" + ",\n".join(lines) + "\n}"


def _expanded(data: dict, lists: tuple[str, ...], depth: int = 0) -> str:
    """Text of an object, with the list called lists[0] one element per line, and so on inside."""
    if not lists or not isinstance(data, dict):
        return dumps(data, ensure_ascii=False)
    pad, lines = "    " * (depth + 1), []
    for key, value in data.items():
        text = dumps(value, ensure_ascii=False)
        if key == lists[0] and isinstance(value, list) and value:
            rows = (f"{pad}    {_expanded(item, lists[1:], depth + 2)}" for item in value)
            text = "[\n" + ",\n".join(rows) + f"\n{pad}]"
        lines.append(f"{pad}{dumps(key, ensure_ascii=False)}: {text}")
    return "{\n" + ",\n".join(lines) + f"\n{'    ' * depth}" + "}"


def check_word(name: str) -> str | None:
    """Why the language of the scripts could not write this name, or None."""
    if '"' in name or name.startswith("$"):
        return 'Le nom ne peut ni contenir " ni commencer par $'
    try:
        literal(name)
    except Unwritable as e:
        return str(e)
    return None


def _hash(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def _key(path: Path) -> Path:
    """The same file whatever the case of its name."""
    return path.with_name(path.name.casefold())
