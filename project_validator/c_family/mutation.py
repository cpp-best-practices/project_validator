"""C and C++ mutation testing: Mull (`mull-runner`, `mull-cxx`) and dextool mutate.

Mull's compiler plugin only embeds mutants; a build with it is not a run."""

from __future__ import annotations

from project_validator.ecosystems.model import C_FAMILY
from project_validator.facts.mutation import mutated, mutation_tool
from project_validator.facts.settings import file_reader
from project_validator.facts.tools import defined_by, starts, when

MULL_SETTINGS = file_reader("Mull", ("mull.yml",))
DEXTOOL_SETTINGS = file_reader("dextool mutate", (".dextool_mutate.toml",))

MULL = mutation_tool(
    name="Mull",
    languages=C_FAMILY,
    how="mull-runner",
    runs=when(starts(("mull-runner",), ("mull-cxx",)), mutated),
    defined=defined_by(files=(MULL_SETTINGS.name,)),
)
DEXTOOL = mutation_tool(
    name="dextool mutate",
    languages=C_FAMILY,
    how="dextool mutate",
    runs=when(starts(("dextool", "mutate")), mutated),
    defined=defined_by(files=(DEXTOOL_SETTINGS.name,)),
)
