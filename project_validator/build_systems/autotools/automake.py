"""Reading a `Makefile.am` without running Automake: its variables (`AM_CFLAGS = -Wall`, `AM_CFLAGS += -Wextra`), each
word in the builds it holds in, through Automake's conditionals (`if DEBUG` ... `else` ... `endif`), which hold where
configure.ac's `AM_CONDITIONAL` says; the programs and libraries it builds; and the tests `make check` runs (`TESTS`,
`check_PROGRAMS`).

A variable configure.ac substitutes starts as its value there, as Automake writes `NAME = @NAME@`; a reference to a
variable (`$(WARN_CFLAGS)`, `@WARN_CFLAGS@`) is the variable's words, the makefile's own or else configure.ac's, as
make expands it where it is used. Rules and their recipes are not read.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field

from project_validator import policy_tables
from project_validator.build_systems.autotools.configure import Configure
from project_validator.build_systems.cmake.evaluation import Scope
from project_validator.build_systems.cmake.values import Item
from project_validator.build_systems.make_syntax import ASSIGNMENT
from project_validator.facts import Origin
from project_validator.facts.conditions import ALWAYS, Condition, both, negated, requiring
from project_validator.parsing import Problem, Span, continued

_IF = re.compile(r"^if\s+(?P<negated>!?)\s*(?P<name>\w+)\s*$")
_ELSE = re.compile(r"^else(?:\s+.*)?$")
_ENDIF = re.compile(r"^endif(?:\s+.*)?$")
_REFERENCE = re.compile(r"^(?:\$\((?P<parenthesised>[\w.-]+)\)|\$\{(?P<braced>[\w.-]+)\}|@(?P<substituted>\w+)@)$")
# The primaries whose values are what the makefile builds: programs and libraries.
_BUILT = re.compile(r"_(?:PROGRAMS|LIBRARIES|LTLIBRARIES)$")
# How deep a reference to a variable is followed through the references in its value.
_MOST_REFERENCES: int = policy_tables.load("limits")["automake"]["most_references"]
# The variables configure always substitutes, AC_SUBST or not.
_ALWAYS_SUBSTITUTED = frozenset({"CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS"})


@dataclass(slots=True)
class Automake:
    """What a Makefile.am sets, the canonical names of what it builds (`libjq_la` of `libjq.la`), and what it could
    not read."""

    path: str
    configure: Configure
    variables: Scope = field(default_factory=Scope)
    built: list[str] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)

    def values(self, name: str) -> list[Item]:
        """The words of the variable `name`, its references expanded, each in the builds it holds in."""
        return list(_expanded(self, self.variables.get(name) or (), 0))

    def tests(self) -> tuple[str, ...]:
        """The tests `make check` runs: the words of `TESTS` and `check_PROGRAMS`, as written."""
        return tuple(item.text for name in ("TESTS", "check_PROGRAMS") for item in self.variables.get(name) or ())


def read(path: str, text: str, configure: Configure) -> Automake:
    """The Makefile.am at `path`, whose text is `text`, with the configure.ac that configures it."""
    found = Automake(path, configure)
    for name in configure.substituted | _ALWAYS_SUBSTITUTED:
        found.variables.variables[name] = (Item(f"@{name}@"),)
    lines = text.splitlines()
    conditions: list[tuple[Condition, Condition]] = []
    index = 0
    while index < len(lines):
        pieces, after = continued(lines, index)
        if not lines[index].startswith("\t"):  # a recipe's lines are not read
            _line(found, _uncommented(" ".join(piece.strip() for piece in pieces)), Span(index + 1), conditions)
        index = after
    if conditions:
        found.problems.append(Problem(f"{len(conditions)} conditional(s) never closed with endif", Span(len(lines))))
    return found


def _line(found: Automake, line: str, span: Span, conditions: list[tuple[Condition, Condition]]) -> None:
    """A logical line: an Automake conditional, or an assignment in the builds the conditionals around it hold in;
    rules and recipes are passed over."""
    when = conditions[-1][0] if conditions else ALWAYS
    if match := _IF.match(line):
        held = found.configure.conditionals.get(match["name"]) or requiring(match["name"])
        held = negated(held) if match["negated"] else held
        conditions.append((both(when, held), both(when, negated(held))))
    elif _ELSE.match(line) and conditions:
        conditions[-1] = (conditions[-1][1], conditions[-1][0])
    elif _ENDIF.match(line) and conditions:
        conditions.pop()
    elif match := ASSIGNMENT.match(line):
        origin = Origin(path=found.path, span=span)
        items = [Item(word, ALWAYS, origin) for word in match["value"].split()]
        found.variables.assign(match["name"], items, when, append=match["how"] == "+=")
        if _BUILT.search(match["name"]):
            found.built += [re.sub(r"[^A-Za-z0-9_@]", "_", item.text) for item in items]


def _uncommented(line: str) -> str:
    """A line without its comment (`#` not escaped)."""
    match = re.search(r"(?<!\\)#", line)
    return (line[: match.start()] if match else line).rstrip()


def _expanded(found: Automake, items: tuple[Item, ...] | list[Item], depth: int) -> Iterator[Item]:
    for item in items:
        reference = _REFERENCE.match(item.text)
        if reference is None or depth >= _MOST_REFERENCES:
            yield item
            continue
        name = reference["parenthesised"] or reference["braced"] or reference["substituted"]
        own = found.variables.get(name) if reference["substituted"] is None else None
        value = own if own is not None else _configured(found.configure, name)
        if value is None:
            yield item
            continue
        for word in _expanded(found, value, depth + 1):
            if held := both(item.when, word.when):
                yield Item(word.text, held, word.origin)


def _configured(configure: Configure, name: str) -> tuple[Item, ...] | None:
    """The value configure.ac substitutes for `name`, if it does."""
    if name not in configure.substituted and name not in _ALWAYS_SUBSTITUTED:
        return None
    return configure.variables.get(name) or ()


def flag_variables(found: Automake) -> Mapping[str, tuple[str | None, frozenset[str]]]:
    """The makefile's variables that hold compiler flags, with the target each is set on (None: every target) and the
    languages it compiles: `AM_CFLAGS`, `AM_CXXFLAGS` and `AM_CPPFLAGS`, and each built target's own."""
    languages = {"CFLAGS": frozenset({"C"}), "CXXFLAGS": frozenset({"C++"}), "CPPFLAGS": frozenset({"C", "C++"})}
    found_names: dict[str, tuple[str | None, frozenset[str]]] = {}
    for suffix, compiled in languages.items():
        found_names[f"AM_{suffix}"] = (None, compiled)
        for target in found.built:
            found_names[f"{target}_{suffix}"] = (target, compiled)
    return found_names


__all__ = ["Automake", "flag_variables", "read"]
