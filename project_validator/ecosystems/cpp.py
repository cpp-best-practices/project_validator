"""C++, judged on its own C++ flags (`CMAKE_CXX_FLAGS`, `cpp_std`), never C's; shared code is in `c_family`."""

from __future__ import annotations

from project_validator.ecosystems.c import CXX_SOURCES, CXX_TEMPLATES, c_family_ecosystem

CXX = c_family_ecosystem("C++", "https://isocpp.org/", CXX_SOURCES, CXX_TEMPLATES)
