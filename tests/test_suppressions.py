"""What a project turns off in its tools (upstream #295): diagnostics its configuration disables (kind, scope, whether
a comment says why) and in-code suppressions, counted per file and tool."""

from __future__ import annotations

import unittest
from collections.abc import Mapping

from project_validator.facts.suppressions import (
    BLANKET,
    FILE,
    GLOBAL,
    KEY,
    STYLISTIC,
    Disabled,
    Suppressions,
    diagnostics,
)
from tests.support import github_job, project_facts


def _disabled(files: Mapping[str, str]) -> list[tuple[str, str, str, str, bool]]:
    found = project_facts(files).of(Disabled)
    return [(fact.tool, fact.diagnostic, fact.kind, fact.scope, fact.justified) for fact in found]


def _suppressions(files: Mapping[str, str]) -> dict[tuple[str, str], tuple[int, int, bool]]:
    found = project_facts(files).of(Suppressions)
    return {(fact.origin.path, fact.tool): (fact.count, fact.justified, fact.blanket) for fact in found}


class DisabledTests(unittest.TestCase):
    def test_clang_tidy_checks_turned_off(self) -> None:
        files = {
            "main.cpp": "int main() {}\n",
            ".clang-tidy": "Checks: '-*,bugprone-*,-bugprone-easily-swappable-parameters,-readability-magic-numbers'\n",
        }
        self.assertEqual(
            _disabled(files),
            [
                ("clang-tidy", "bugprone-easily-swappable-parameters", KEY, GLOBAL, False),
                ("clang-tidy", "readability-magic-numbers", STYLISTIC, GLOBAL, False),
            ],
        )
        memory = "-cppcoreguidelines-pro-bounds-pointer-arithmetic,-cppcoreguidelines-pro-type-reinterpret-cast"
        memory += ",-cppcoreguidelines-pro-type-union-access,-hicpp-no-array-decay,-hicpp-signed-bitwise"
        memory += ",-cppcoreguidelines-pro-type-vararg"
        self.assertEqual(
            [(found[1], found[2]) for found in _disabled({**files, ".clang-tidy": f"Checks: '*,{memory}'\n"})],
            [
                ("cppcoreguidelines-pro-bounds-pointer-arithmetic", KEY),  # the checks against memory bugs
                ("cppcoreguidelines-pro-type-reinterpret-cast", KEY),
                ("cppcoreguidelines-pro-type-union-access", KEY),
                ("hicpp-no-array-decay", KEY),
                ("hicpp-signed-bitwise", KEY),
                ("cppcoreguidelines-pro-type-vararg", STYLISTIC),
            ],
        )
        everything = {**files, ".clang-tidy": "Checks: 'bugprone-*,-*'\n"}
        self.assertEqual(_disabled(everything), [("clang-tidy", "*", BLANKET, GLOBAL, False)])

    def test_clang_tidys_checks_against_undefined_behaviour_say_what_they_guard_against(self) -> None:
        checks = (
            *("cppcoreguidelines-pro-bounds-pointer-arithmetic", "cppcoreguidelines-pro-type-reinterpret-cast"),
            *("cppcoreguidelines-pro-type-union-access", "hicpp-no-array-decay", "hicpp-signed-bitwise"),
        )
        listed = ",".join(f"-{check}" for check in (*checks, "bugprone-use-after-move", "readability-magic-numbers"))
        files = {"main.cpp": "int main() {}\n", ".clang-tidy": f"Checks: '*,{listed}'\n"}
        found = {fact.diagnostic: fact.why for fact in project_facts(files).of(Disabled)}
        guards = "it guards against undefined behaviour: "
        self.assertEqual(
            found,
            {
                checks[0]: guards + "reads and writes out of bounds",
                checks[1]: guards + "accesses that break the strict aliasing rule",
                checks[2]: guards + "reads of a union's inactive member",
                checks[3]: guards
                + "arrays decayed to pointers, which lose their length and invite out-of-bounds access",
                checks[4]: guards + "shifts of negative numbers or into the sign bit (undefined before C++20)",
                "bugprone-use-after-move": "",
                "readability-magic-numbers": "",
            },
        )

    def test_a_comment_naming_a_glob_justifies_each_check_it_covers(self) -> None:
        # A comment block above the checks says why (nlohmann/json's .clang-tidy).
        files = {
            "main.cpp": "int main() {}\n",
            ".clang-tidy": (
                "# Constructs the library needs on purpose:\n"
                "#   cppcoreguidelines-pro-bounds-* (parsers, serializers)\n"
                "\n"
                "Checks: '*,-cppcoreguidelines-pro-bounds-pointer-arithmetic,-cppcoreguidelines-pro-type-vararg'\n"
            ),
        }
        self.assertEqual(
            [(found[1], found[4]) for found in _disabled(files)],
            [("cppcoreguidelines-pro-bounds-pointer-arithmetic", True), ("cppcoreguidelines-pro-type-vararg", False)],
        )

    def test_ruff_ignores_globally_and_per_file_and_a_comment_justifies_one(self) -> None:
        pyproject = (
            "[project]\nname = 'app'\n[tool.ruff.lint]\n"
            'ignore = [\n  "E501",  # long URLs in docstrings\n  "B008",\n]\n'
            '[tool.ruff.lint.per-file-ignores]\n"tests/*" = ["S101"]\n'
        )
        found = _disabled({"pyproject.toml": pyproject, "app.py": ""})
        self.assertEqual(
            found,
            [
                ("ruff check", "E501", STYLISTIC, GLOBAL, True),
                ("ruff check", "B008", KEY, GLOBAL, False),
                ("ruff check", "S101", KEY, FILE, False),
            ],
        )
        self.assertIn(("ruff check", "ALL", BLANKET, GLOBAL, False), _disabled({"ruff.toml": 'ignore = ["ALL"]\n'}))

    def test_a_per_file_entry_keeps_its_glob(self) -> None:
        files = {
            "app.py": "",
            "ruff.toml": '[lint.per-file-ignores]\n"tests/*.py" = ["S101"]\n',
            ".flake8": "[flake8]\nper-file-ignores =\n    test_*.py: S101\n",
        }
        found = {(fact.tool, fact.glob) for fact in project_facts(files).of(Disabled)}
        self.assertEqual(found, {("ruff check", "tests/*.py"), ("flake8", "test_*.py")})

    def test_flake8_pylint_and_mypy(self) -> None:
        files = {
            "app.py": "",
            ".flake8": "[flake8]\nextend-ignore = E203, W503\nper-file-ignores =\n    tests/*: S101\n",
            "mypy.ini": "[mypy]\ndisable_error_code = import-untyped\nignore_errors = True\n",
            ".pylintrc": "[MESSAGES CONTROL]\ndisable = all\n",
        }
        found = _disabled(files)
        for expected in (
            ("flake8", "E203", STYLISTIC, GLOBAL, False),
            ("flake8", "S101", KEY, FILE, False),
            ("mypy", "import-untyped", KEY, GLOBAL, False),
            ("mypy", "ignore_errors", BLANKET, GLOBAL, False),
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, found)

    def test_typescripts_strict_flags_turned_off(self) -> None:
        files = {
            "package.json": '{"name": "a", "main": "index.ts"}',
            "index.ts": "",
            "tsconfig.json": '{"compilerOptions": {"strict": true, "strictNullChecks": false, "noImplicitAny": true}}',
        }
        self.assertEqual(_disabled(files), [("tsc", "strictNullChecks", KEY, GLOBAL, False)])

    def test_clippy_lints_allowed(self) -> None:
        files = {
            "Cargo.toml": '[package]\nname = "a"\n[lints.clippy]\nunwrap_used = "allow"\nmodule_name_repetitions = '
            '{ level = "allow", priority = 1 }\npedantic = "warn"\n',
            "src/lib.rs": "",
        }
        found = _disabled(files)
        self.assertIn(("clippy", "unwrap_used", KEY, GLOBAL, False), found)
        self.assertIn(("clippy", "module_name_repetitions", STYLISTIC, GLOBAL, False), found)
        self.assertNotIn("pedantic", [fact[1] for fact in found])

    def test_what_cargo_mutants_keeps_from_mutation(self) -> None:
        mutants = (
            '# Debug output is not behaviour.\nexclude_re = ["impl Debug"]\nexclude_globs = ["src/generated/*.rs"]\n'
        )
        files = {"Cargo.toml": '[package]\nname = "a"\n', "src/lib.rs": "", ".cargo/mutants.toml": mutants}
        self.assertEqual(
            _disabled(files),
            [
                ("cargo-mutants", "impl Debug", KEY, FILE, True),
                ("cargo-mutants", "src/generated/*.rs", KEY, FILE, False),
            ],
        )

    def test_what_pit_keeps_from_mutation(self) -> None:
        pom = (
            "<project><build><plugins><plugin><artifactId>pitest-maven</artifactId><configuration>\n"
            "<excludedMethods>\n<param>hashCode</param> <!-- equal objects, equal hashes either way -->\n"
            "</excludedMethods>\n<excludedClasses><param>com.x.Generated*</param></excludedClasses>\n"
            "</configuration></plugin></plugins></build></project>\n"
        )
        gradle = "pitest {\n    excludedMethods = ['toString']\n}\n"
        for name, text, expected in (
            ("pom.xml", pom, [("PIT", "hashCode", KEY, FILE, True), ("PIT", "com.x.Generated*", KEY, FILE, False)]),
            ("build.gradle", gradle, [("PIT", "toString", KEY, FILE, False)]),
        ):
            with self.subTest(name):
                found = [fact for fact in _disabled({name: text, "src/main/java/A.java": ""}) if fact[0] == "PIT"]
                self.assertEqual(found, expected)

    def test_workspace_clippy_lints_apply_in_the_crates_that_opt_in(self) -> None:
        """An allow in `[workspace.lints.clippy]` turns the lint off only in crates that inherit it (#589)."""
        workspace = '[workspace]\nmembers = ["a"]\n[workspace.lints.clippy]\nunwrap_used = "allow"\n'
        crate = '[package]\nname = "a"\n'
        for manifest, found in ((crate, []), (f"{crate}[lints]\nworkspace = true\n", ["unwrap_used"])):
            with self.subTest(manifest=manifest):
                files = {"Cargo.toml": workspace, "a/Cargo.toml": manifest, "a/src/lib.rs": ""}
                self.assertEqual([fact[1] for fact in _disabled(files) if fact[0] == "clippy"], found)

    def test_only_the_codes_of_bug_finding_plugins_are_key(self) -> None:
        """Bug-finding plugins' codes (S101, F401, B008) are key; others (SIM102, FLY002, BLE001) are not."""
        ruff = {"ruff.toml": 'ignore = ["S101", "SIM102", "F401", "FLY002", "B008", "BLE001", "B"]\n', "app.py": ""}
        kinds = {diagnostic: kind for _, diagnostic, kind, _, _ in _disabled(ruff)}
        self.assertEqual(
            kinds,
            {
                "S101": KEY,
                "SIM102": STYLISTIC,
                "F401": KEY,
                "FLY002": STYLISTIC,
                "B008": KEY,
                "BLE001": STYLISTIC,
                "B": KEY,
            },
        )

    def test_only_clippys_correctness_lints_are_key(self) -> None:
        files = {
            "Cargo.toml": '[package]\nname = "a"\n[lints.clippy]\nmap_unwrap_or = "allow"\n'
            'missing_panics_doc = "allow"\ncast_possible_truncation = "allow"\ncorrectness = "allow"\n'
            'unwrap_used = "allow"\n',
            "src/lib.rs": "",
        }
        kinds = {diagnostic: kind for _, diagnostic, kind, _, _ in _disabled(files)}
        self.assertEqual(
            kinds,
            {
                "map_unwrap_or": STYLISTIC,
                "missing_panics_doc": STYLISTIC,
                "cast_possible_truncation": STYLISTIC,
                "correctness": KEY,
                "unwrap_used": KEY,
            },
        )

    def test_a_w_is_a_compilers_only_on_a_compilers_command_line(self) -> None:
        files = {"main.go": "", **github_job("ubuntu-latest", 'go build -ldflags "-s -w" .', "grep -w main main.go")}
        self.assertEqual(_disabled(files), [])

    def test_compiler_warnings_turned_off_on_a_command_line(self) -> None:
        files = {
            "main.c": "",
            **github_job("ubuntu-latest", "gcc -Wall -Wno-conversion -Wno-unused-parameter -w main.c"),
        }
        self.assertEqual(
            _disabled(files),
            [
                ("compiler", "-Wno-conversion", KEY, GLOBAL, False),
                ("compiler", "-Wno-unused-parameter", STYLISTIC, GLOBAL, False),
                ("compiler", "-w", BLANKET, GLOBAL, False),
            ],
        )


class SuppressionTests(unittest.TestCase):
    def test_inline_suppressions_are_counted_per_file_and_tool_with_those_that_say_why(self) -> None:
        files = {
            "app.py": (
                "import os  # noqa: F401\n"
                "x = 1  # noqa: E501 - a long URL\n"
                "y = f()  # type: ignore[no-untyped-call]\n"
                "z = 2  # pylint: disable=invalid-name\n"
            ),
            "lib.cpp": "int f(); // NOLINT(bugprone-x): the API takes ownership\nint g(); // NOLINT\n",
            "src/lib.rs": "#![allow(warnings)]\n#[allow(clippy::unwrap_used)] // checked above\nfn f() {}\n",
            "index.ts": "// @ts-ignore\nconst a = 1; // eslint-disable-line no-console -- logging is the point\n",
            "package.json": '{"name": "a", "main": "index.ts"}',
            "Cargo.toml": '[package]\nname = "a"\n',
        }
        found = _suppressions(files)
        self.assertEqual(found[("app.py", "ruff check")], (2, 1, False))
        self.assertEqual(found[("app.py", "flake8")], (2, 1, False))
        self.assertEqual(found[("app.py", "mypy")], (1, 0, False))
        self.assertEqual(found[("app.py", "pylint")], (1, 0, False))
        self.assertEqual(found[("lib.cpp", "clang-tidy")], (2, 1, False))
        self.assertEqual(found[("src/lib.rs", "clippy")], (2, 1, True))
        self.assertEqual(found[("index.ts", "tsc")], (1, 0, False))
        self.assertEqual(found[("index.ts", "eslint")], (1, 1, False))

    def test_each_suppression_names_its_rules_and_whether_they_find_bugs(self) -> None:
        files = {
            "app.py": "import os  # noqa: F401\nx = 1  # noqa: E501\ny = 2  # noqa\nz = 3  # noqa: E501, B008\n",
            "lib.cpp": (
                '#pragma GCC diagnostic ignored "-Wconversion"\n'
                '#pragma GCC diagnostic ignored "-Wunused-parameter"\n'
                "int f(); // NOLINT(readability-magic-numbers, bugprone-x)\n"
                "int g(); // NOLINTNEXTLINE(readability-identifier-naming)\n"
            ),
            "src/lib.rs": "#[allow(clippy::unwrap_used)]\n#[allow(clippy::doc_markdown)]\nfn f() {}\n",
            "Cargo.toml": '[package]\nname = "a"\n',
        }
        found = {(fact.origin.path, fact.tool): fact.found for fact in project_facts(files).of(Suppressions)}

        def said(path: str, tool: str) -> list[tuple[tuple[str, ...], str]]:
            return [(each.rules, each.kind) for each in found[path, tool]]

        self.assertEqual(
            said("app.py", "ruff check"),
            [(("F401",), KEY), (("E501",), STYLISTIC), ((), KEY), (("E501", "B008"), KEY)],
        )
        self.assertEqual(said("lib.cpp", "compiler"), [(("conversion",), KEY), (("unused-parameter",), STYLISTIC)])
        self.assertEqual(
            said("lib.cpp", "clang-tidy"),
            [(("readability-magic-numbers", "bugprone-x"), KEY), (("readability-identifier-naming",), STYLISTIC)],
        )
        self.assertEqual(said("src/lib.rs", "clippy"), [(("unwrap_used",), KEY), (("doc_markdown",), STYLISTIC)])

    def test_msvc_pragmas_name_their_warnings(self) -> None:
        """EnergyPlus: `#pragma warning(disable : 4244)` names warning 4244, with or without a reason."""
        files = {"lib.cpp": "#pragma warning(disable : 4723)\n#pragma warning(disable: 4244 4267) // narrowing ok\n"}
        found = {(fact.origin.path, fact.tool): fact.found for fact in project_facts(files).of(Suppressions)}
        said = [(each.rules, each.justified) for each in found["lib.cpp", "compiler"]]
        self.assertEqual(said, [(("4723",), False), (("4244", "4267"), True)])

    def test_a_tool_the_policy_does_not_classify_finds_bugs_with_every_rule(self) -> None:
        files = {"src/A.java": '@SuppressWarnings("unused")\nclass A {}\n', "pom.xml": "<project/>\n"}
        found = [fact for fact in project_facts(files).of(Suppressions) if fact.tool == "Error Prone"]
        self.assertEqual([(each.rules, each.kind) for fact in found for each in fact.found], [(("unused",), KEY)])

    def test_which_rules_of_eslint_golangci_lint_and_rubocop_find_bugs(self) -> None:
        for tool, key, lint in (
            (
                "eslint",
                ("no-undef", "@typescript-eslint/no-floating-promises", "react-hooks/rules-of-hooks"),
                ("no-console", "max-len"),
            ),
            ("golangci-lint", ("errcheck", "gosec", "staticcheck"), ("lll", "funlen", "gofmt")),
            ("RuboCop", ("Lint/UselessAssignment", "Security/Eval"), ("Style/StringLiterals", "Metrics/MethodLength")),
        ):
            with self.subTest(tool=tool):
                self.assertEqual({diagnostics(tool).kind(rule) for rule in key}, {KEY})
                self.assertEqual({diagnostics(tool).kind(rule) for rule in lint}, {STYLISTIC})

    def test_only_the_products_code_counts(self) -> None:
        self.assertEqual(_suppressions({"app.py": "", "tests/test_app.py": "import os  # noqa: F401\n"}), {})

    def test_a_file_turned_off_whole(self) -> None:
        found = _suppressions({"app.py": "# mypy: ignore-errors\nx = 1\n", "index.ts": "/* eslint-disable */\n"})
        self.assertEqual(found[("app.py", "mypy")], (0, 0, True))


class UnsafeRustTests(unittest.TestCase):
    """#661: each `unsafe` is a rustc suppression; its reason is a `// SAFETY:` comment."""

    def _found(self, code: str) -> list[tuple[int, tuple[str, ...], str]]:
        facts = project_facts({"Cargo.toml": "[package]\nname = 'a'\n", "src/lib.rs": code}).of(Suppressions)
        return [(each.line, each.rules, each.reason) for fact in facts if fact.tool == "rustc" for each in fact.found]

    def test_comments_strings_raw_identifiers_and_fn_pointer_types_are_no_uses(self) -> None:
        code = (
            "// unsafe { x }\n/* outer /* unsafe { */ still a comment */\n"
            'const S: &str = "unsafe { \\" }";\nconst R: &str = r#"unsafe { "x" }"#;\n'
            "const Q: char = '\"';\nfn r#unsafe<'a>(x: &'a u8) {}\n"
            'type F = unsafe fn(u8);\ntype G = unsafe extern "C" fn();\nunsafe { f() }\n'
        )
        self.assertEqual(self._found(code), [(9, ("unsafe block",), "")])

    def test_each_kind_of_use_is_named(self) -> None:
        code = 'unsafe fn f() {}\nunsafe impl Send for T {}\nunsafe trait U {}\nunsafe extern "C" {}\nunsafe{}\n'
        self.assertEqual(
            [rules for _, rules, _ in self._found(code)],
            [("unsafe fn",), ("unsafe impl",), ("unsafe trait",), ("unsafe extern block",), ("unsafe block",)],
        )

    def test_the_reason_is_the_safety_comment_above_on_or_inside_it(self) -> None:
        code = (
            "// SAFETY: the pointer is\n// never null\n#[inline]\nunsafe impl Send for T {}\n"
            "let a = unsafe { *p }; // Safety: checked above\n"
            "let b = unsafe {\n    /* SAFETY: aligned */\n    *p\n};\n"
            "// SAFETY:\nunsafe impl Sync for T {}\n"
            "// a comment, but no SAFETY marker\nunsafe impl Sync for U {}\n"
        )
        self.assertEqual(
            [(line, reason) for line, _, reason in self._found(code)],
            [(4, "the pointer is never null"), (5, "checked above"), (6, "aligned"), (11, ""), (13, "")],
        )

    def test_a_safety_comment_above_the_statement_holding_it_counts_as_clippy_s_does(self) -> None:
        """clippy's undocumented_unsafe_blocks walks up through enclosing expressions to the statement."""
        code = (
            "fn f() {\n    // SAFETY: p is valid\n    let x =\n        unsafe { *p };\n"
            "    // SAFETY: the chain keeps p alive\n    let y = foo\n        .bar(1, 2)\n"
            "        .baz(unsafe { *p });\n"
            "    // SAFETY: only for z\n    let z = 1;\n    let w =\n        unsafe { *p };\n}\n"
        )
        self.assertEqual(
            [(line, reason) for line, _, reason in self._found(code)],
            [(4, "p is valid"), (8, "the chain keeps p alive"), (12, "")],
        )

    def test_a_safety_comment_above_a_match_arm_is_that_arm_s_only(self) -> None:
        code = "let v = match k {\n    // SAFETY: a is valid\n    A => unsafe { f() },\n    B => unsafe { g() },\n};\n"
        self.assertEqual([(line, reason) for line, _, reason in self._found(code)], [(3, "a is valid"), (4, "")])

    def test_a_source_cut_short_still_yields_its_uses(self) -> None:
        """An escaped char literal is skipped whole; an unclosed block or comment runs to the end."""
        code = "const C: char = '\\'';\nfn f() {\n    unsafe { g('{') /* SAFETY: g is pure"
        self.assertEqual(self._found(code), [(3, ("unsafe block",), "g is pure")])

    def test_a_doc_comment_s_safety_section_is_the_reason_for_a_fn_or_trait(self) -> None:
        code = "/// Reads it.\n///\n/// # Safety\n///\n/// `p` must be valid.\npub unsafe fn f(p: *const u8) {}\n"
        self.assertEqual(self._found(code), [(6, ("unsafe fn",), "`p` must be valid.")])


if __name__ == "__main__":
    unittest.main()
