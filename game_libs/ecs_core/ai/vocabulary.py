# -*- coding: utf-8 -*-

"""ecs_core.ai.vocabulary
___________________________________________________________________________________________________
French sentences for the AI commands and conditions, shown by the level editor. A new command or
condition needs its sentence here (a test says so).
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from dataclasses import dataclass, field

KINDS: frozenset[str] = frozenset((
    "number",       # with decimals
    "whole",
    "point",        # x, and y in the parameter named "y"
    "sound", "dialog", "cinematic",
    "variable",     # name of something remembered by the entity
    "signal",       # name of a signal
    "device", "devices",    # name of an entity that becomes active, or several
    "image",        # name of an image of the project
    "look",         # row of an image
    "type",         # name of a type of entity
    "level",        # name of a level, "here" for this one
    "operator", "choice",
    "direction",    # one of DIRECTIONS, that a setting may hold
    "text",         # one word
    "words",        # a text to read, which only a setting can hold
    "value",        # a number, yes, no or a word
    "action",       # target of jump_to
))
OPERATORS: tuple[tuple[str, str], ...] = (
    ("==", "est egal a"), ("!=", "est different de"), ("<", "est plus petit que"), ("<=", "est au plus"),
    (">", "est plus grand que"), (">=", "est au moins"))
DIRECTIONS: tuple[tuple[str, str], ...] = (
    ("ahead", "devant moi"), ("player", "le joueur"), ("left", "la gauche"), ("right", "la droite"),
    ("up", "le haut"), ("down", "le bas"))
ADVANCED: str = "Avance"


@dataclass(frozen=True)
class Param:
    """A value of a sentence."""
    label: str
    kind: str
    default: object = None                              # of a new block; None: to fill in
    unit: str = ""
    lo: float = 0
    hi: float = 100000
    choices: tuple[tuple[object, str], ...] = ()        # (value, text)


@dataclass(frozen=True)
class Phrase:
    """A command or a condition as the user reads it."""
    name: str
    text: str                                           # "Attendre {duration}"
    category: str
    params: dict[str, Param] = field(default_factory=dict)
    fixed: dict[str, object] = field(default_factory=dict)     # tells it from others of the same name
    offered: bool = True                                # False: understood, but not proposed
    title: str = ""                                     # in the lists, when the sentence without its values is not clear


def phrase_of(name: str, params: dict, phrases: tuple[Phrase, ...]) -> Phrase | None:
    """The most precise sentence for a command or a condition, None when it is unknown."""
    def suits(phrase: Phrase) -> bool:
        return all(key in params and type(params[key]) is type(value) and params[key] == value
                   for key, value in phrase.fixed.items())

    return max((p for p in phrases if p.name == name and suits(p)), key=lambda p: len(p.fixed), default=None)


# ----- Values ----- #
_DISTANCE = Param("Distance", "number", 200, "px")
_STEP = Param("Distance", "number", 48, "px", lo=1)
_OPERATOR = Param("Comparaison", "operator", "==", choices=OPERATORS)
_TYPE = Param("Type", "type", "Projectile")
_ITEM = Param("Image de l'objet", "text", "cle")
_LOOK = Param("Apparence", "look", "rouge")
_VARIABLE = Param("Nom", "variable", "memoire")
_SHARED = Param("Nom", "text", "memoire")
_FLAG = Param("Etat", "choice", "ON_GROUND", choices=tuple((name, name) for name in (
    "ON_GROUND", "WALL_STICKING", "CROUCHING", "HANGING", "WALKING", "RUNNING", "JUMPING", "DASHING",
    "CLIMBING", "FALLING", "WALL_SLIDING", "FREEZED", "CAN_JUMP", "CAN_MOVE")))
_YES = Param("Oui ou non", "choice", True, choices=((True, "oui"), (False, "non")))
_SIDE = Param("Cote", "choice", "left", choices=(
    ("left", "un mur a gauche"), ("right", "un mur a droite"), ("top", "le plafond"), ("bottom", "le sol")))

IDLE_STATES: tuple[str, ...] = ("SLOWED", "SHIELDED", "HURTED", "INVISIBLE")     # old scripts may use them: no effect

# ----- Commands ----- #
COMMANDS: tuple[Phrase, ...] = (
    Phrase("move_to", "Aller vers le joueur", "Deplacement", fixed={"target": "player"}),
    Phrase("move_to", "Aller a {target}", "Deplacement", {"target": Param("Endroit", "point")}),
    Phrase("move_to_player", "Aller vers le joueur", "Deplacement", offered=False),
    Phrase("move_left", "Avancer de {distance} vers la gauche", "Deplacement", {"distance": _STEP}),
    Phrase("move_right", "Avancer de {distance} vers la droite", "Deplacement", {"distance": _STEP}),
    Phrase("jump", "Sauter et attendre l'atterrissage", "Deplacement"),
    Phrase("initiate_jump", "Sauter sans attendre", "Deplacement"),
    Phrase("wait", "Attendre {duration}", "Temps", {"duration": Param("Duree", "number", 1.0, "s", hi=3600)}),
    Phrase("idle", "Ne rien faire", "Temps"),
    Phrase("dialog", "Dire {name} et attendre la fin", "Paroles et sons", {"name": Param("Dialogue", "dialog")}),
    Phrase("cinematic", "Lancer la cinematique {name} et attendre la fin", "Paroles et sons",
           {"name": Param("Cinematique", "cinematic")}),
    Phrase("play_sound", "Jouer le son {name}", "Paroles et sons", {"name": Param("Son", "sound")}),
    Phrase("set_variable", "Retenir {name} = {value}", "Memoire",
           {"name": _VARIABLE, "value": Param("Valeur", "value", True)},
           title="Retenir une variable"),
    Phrase("set_random", "Retenir {name} = un nombre au hasard de {lo} a {hi}", "Memoire",
           {"name": _VARIABLE, "lo": Param("De", "whole", 1, lo=-100000), "hi": Param("A", "whole", 6, lo=-100000)},
           title="Retenir un nombre au hasard"),
    Phrase("share", "Partager {name} = {value}", "Memoire", {"name": _SHARED, "value": Param("Valeur", "value", True)},
           title="Partager une variable"),
    Phrase("send_signal", "Envoyer le signal {name}", "Signaux", {"name": Param("Signal", "signal", "ouvre")}),
    Phrase("set_active", "Devenir {value}", "Mecanismes", {
        "value": Param("Etat", "choice", True, choices=((True, "actif"), (False, "inactif")))},
           title="Devenir actif ou inactif"),
    Phrase("countdown", "Compter {duration} en montrant le temps qui reste", "Mecanismes",
           {"duration": Param("Duree", "number", 5.0, "s", hi=3600)}),
    Phrase("slide", "Coulisser pour {open}", "Mecanismes", {
        "open": Param("Sens", "choice", True, choices=((True, "s'ouvrir"), (False, "se refermer")))},
           title="S'ouvrir ou se refermer en coulissant"),
    Phrase("give_item", "Donner au joueur l'objet {item} {look}", "Objets", {"item": _ITEM, "look": _LOOK},
           title="Donner un objet au joueur"),
    Phrase("take_item", "Reprendre au joueur l'objet {item} {look}", "Objets", {"item": _ITEM, "look": _LOOK},
           title="Reprendre un objet au joueur"),
    Phrase("show_image", "Prendre l'image {image}", "Apparence", {"image": Param("Image", "image")}),
    Phrase("clear_image", "Ne plus avoir d'image", "Apparence"),
    Phrase("reset_image", "Reprendre l'image du depart", "Apparence"),
    Phrase("show_look", "Prendre l'apparence {look}", "Apparence", {"look": _LOOK}),
    Phrase("set_hidden", "Devenir invisible", "Apparence", fixed={"value": True}),
    Phrase("set_hidden", "Redevenir visible", "Apparence", fixed={"value": False}),
    Phrase("vanish", "Disparaitre", "Objets"),
    Phrase("set_danger", "Devenir dangereux", "Creation", fixed={"value": True}),
    Phrase("set_danger", "Devenir inoffensif", "Creation", fixed={"value": False}),
    Phrase("create", "Creer {kind} en {x}", "Creation", {"kind": _TYPE, "x": Param("Endroit", "point")}),
    Phrase("create_here", "Creer {kind} a ma place", "Creation", {"kind": _TYPE}),
    Phrase("launch", "Lancer {kind} vers {direction} a {speed}", "Creation", {
        "kind": _TYPE, "direction": Param("Direction", "direction", "ahead", choices=DIRECTIONS),
        "speed": Param("Vitesse", "number", 300, "px/s", lo=10, hi=1200)}),
    Phrase("reappear", "Reapparaitre", "Objets"),
    Phrase("read", "Faire lire {text}, avec pour Sora l'indice {hint}", "Lecture",
           {"text": Param("Texte", "words"), "hint": Param("Indice pour Sora", "words")}),
    Phrase("collect", "Mettre dans le carnet {title} : {text}", "Lecture",
           {"title": Param("Titre", "words"), "text": Param("Texte", "words")},
           title="Ajouter une page au carnet"),
    Phrase("show_text", "Afficher {text} au-dessus de moi", "Lecture", {"text": Param("Texte", "words")},
           title="Afficher un texte au-dessus de moi"),
    Phrase("teleport", "Teleporter {who} dans {to}, en {x}", "Deplacement", {
        "who": Param("Qui", "choice", "player", choices=(("player", "le joueur"), ("me", "moi"))),
        "to": Param("Niveau", "level", "here"), "x": Param("Endroit", "point")},
           title="Teleporter le joueur ou moi"),
    Phrase("teleport", "Envoyer le joueur au depart de {to}", "Deplacement", {"to": Param("Niveau", "level", "here")},
           {"who": "player", "x": "start"}),
    Phrase("set_property", "Se laisser traverser : {value}", "Apparence", {"value": _YES}, {"property": "PHASABLE"},
           title="Se laisser traverser, ou non"),
    Phrase("face_player", "Se tourner vers le joueur", "Deplacement"),
    Phrase("set_pace", "Aller a {percent} de ma vitesse", "Deplacement",
           {"percent": Param("Vitesse", "number", 50, "%", lo=10, hi=300)}, title="Changer de vitesse"),
    Phrase("set_property", "Flotter : {value}", "Deplacement", {"value": _YES}, {"property": "FLOATING"},
           title="Flotter, ou non"),
    Phrase("change_state", "{value} l'etat {flag}", ADVANCED, {
        "value": Param("Action", "choice", "add", choices=(("add", "Ajouter"), ("remove", "Retirer"))),
        "flag": _FLAG},
           title="Ajouter ou retirer un etat"),
    Phrase("jump_to", "Reprendre a l'action {commandline}", ADVANCED,
           {"commandline": Param("Action", "action", 0)},
           title="Revenir a une autre action"),
)

# ----- Conditions ----- #
CONDITIONS: tuple[Phrase, ...] = (
    Phrase("True", "toujours", "General"),
    Phrase("False", "jamais", "General"),
    Phrase("not", "non :", "General"),
    Phrase("and", "toutes a la fois :", "General"),
    Phrase("or", "au moins une :", "General"),
    Phrase("distance_to_player", "le joueur est a moins de {distance}", "Joueur", {"distance": _DISTANCE},
           {"operator": "<"}),
    Phrase("distance_to_player", "le joueur est a plus de {distance}", "Joueur", {"distance": _DISTANCE},
           {"operator": ">"}),
    Phrase("distance_to_player", "la distance du joueur {operator} {distance}", "Joueur",
           {"operator": _OPERATOR, "distance": _DISTANCE}, offered=False),
    Phrase("line_of_sight", "je vois le joueur", "Joueur"),
    Phrase("action_pressed", "le joueur appuie sur Action pres de moi, a moins de {distance}", "Joueur",
           {"distance": Param("Distance", "number", 96, "px")}),
    Phrase("signal", "je recois le signal {name}", "Signaux", {"name": Param("Signal", "signal", "ouvre")}),
    Phrase("device_active", "le mecanisme {device} est actif", "Decor", {"device": Param("Mecanisme", "device")}),
    Phrase("devices_active", "{any} ces mecanismes actifs : {devices}", "Decor", {
        "any": Param("Combien", "choice", False, choices=((False, "tous"), (True, "un seul de"))),
        "devices": Param("Mecanismes", "devices")},
           title="Plusieurs mecanismes sont actifs"),
    Phrase("is_active", "je suis actif", "Decor"),
    Phrase("is_hidden", "je suis invisible", "Decor"),
    Phrase("has_property", "on peut me traverser", "Decor", fixed={"property": "PHASABLE"}),
    Phrase("has_property", "je flotte", "Decor", fixed={"property": "FLOATING"}),
    Phrase("blocked", "quelque chose m'arrete", "Decor"),
    Phrase("weighed", "le joueur ou un bloc pese sur moi", "Decor"),
    Phrase("touches_player", "le joueur me touche", "Joueur"),
    Phrase("has_item", "le joueur a l'objet {item} {look}", "Joueur", {"item": _ITEM, "look": _LOOK},
           title="Le joueur a un objet"),
    Phrase("collision_at", "je touche {direction}", "Decor", {"direction": _SIDE},
           title="Je touche un mur, le sol ou le plafond"),
    Phrase("variable", "je n'ai pas pu arriver", "Deplacement",
           fixed={"name": "move_failed", "operator": "==", "value": True}),
    Phrase("variable", "ma variable {name} {operator} {value}", "Memoire",
           {"name": _VARIABLE, "operator": _OPERATOR, "value": Param("Valeur", "value", True)},
           title="Comparer une variable retenue"),
    Phrase("shared", "la variable partagee {name} {operator} {value}", "Memoire",
           {"name": _SHARED, "operator": _OPERATOR, "value": Param("Valeur", "value", True)},
           title="Comparer une variable partagee"),
    Phrase("has_flag", "l'etat {flag} est actif", ADVANCED, {"flag": _FLAG},
           title="Je suis dans un etat"),
    Phrase("has_component", "j'ai le composant {component_name}", ADVANCED,
           {"component_name": Param("Composant", "text", "Jump")},
           title="J'ai un composant du moteur"),
    Phrase("component_value", "la valeur interne {component_path} {operator} {expected_value}", ADVANCED, {
        "component_path": Param("Valeur du moteur", "text", "Velocity.value.y"), "operator": _OPERATOR,
        "expected_value": Param("Comparee a", "value", 0)},
           title="Comparer une valeur interne du moteur"),
)
