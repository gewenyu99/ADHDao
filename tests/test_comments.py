import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/adhdao/scripts/comments.py"
REVIEWS = SCRIPT.parents[1] / "references/reviews.md"


def check(diff):
    return subprocess.run([sys.executable, str(SCRIPT)], input=diff.encode(), capture_output=True)


def git(root, *arguments):
    return subprocess.run(
        ["git", "-c", "core.autocrlf=false", *arguments], cwd=root, check=True, capture_output=True
    ).stdout.decode()


def change(name, before, after, context=1000000):
    with tempfile.TemporaryDirectory() as root:
        git(root, "init", "-q")
        path = Path(root, name)
        if before is not None:
            path.write_text(before)
            git(root, "add", ".")
        path.write_text(after)
        git(root, "add", "-N", ".")
        return git(root, "diff", "--no-ext-diff", "--no-color", f"-U{context}")


def documented(before, after, stage=("add", "."), config=()):
    command = re.search(r"`git (diff [^|`]*)\|", REVIEWS.read_text())[1]
    with tempfile.TemporaryDirectory() as root:
        git(root, "init", "-q")
        for name, text in before.items():
            Path(root, name).write_text(text)
        git(root, "add", ".")
        git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", "--allow-empty")
        for name in before.keys() - after.keys():
            Path(root, name).unlink()
        for name, text in after.items():
            Path(root, name).parent.mkdir(parents=True, exist_ok=True)
            Path(root, name).write_text(text)
        git(root, *stage)
        return check(git(root, *config, *shlex.split(command)))


class CommentTests(unittest.TestCase):
    def flagged(self, name, after, lines, before=None, context=1000000):
        result = check(change(name, before, after, context))
        found = [row.split(": ")[0] for row in result.stdout.decode().splitlines()]
        self.assertEqual(found, [f"{name}:{line}" for line in lines], result.stderr)
        self.assertEqual(result.returncode, 1 if lines else 0)

    def test_added_comments_are_listed(self):
        cases = {
            "a.py": ("x = 1\n# doubles x\ny = x * 2  # twice\n", [2, 3]),
            "a.js": ("let x = 1; // one\n/* first\n * second\n */\n", [1, 2, 3]),
            "a.tsx": ("const a = <p>{/* greeting */}</p>;\nconst b = `${1 /* one */}`;\n", [1, 2]),
            "a.sh": ("ls\n# lists files\necho hi # greets\n", [2, 3]),
            "a.sql": ("SELECT 1; -- one\n/* outer /* inner */ still */\nSELECT 2;\n", [1, 2]),
            "a.swift": ("let x = 1 // one\n/* outer /* inner */ still */\n", [1, 2]),
            "a.css": ("a { color: red; /* warm */ }\n", [1]),
            "a.scss": ("a { color: red; } // warm\n", [1]),
        }
        for name, (text, lines) in cases.items():
            with self.subTest(name):
                self.flagged(name, text, lines)

    def test_markers_in_strings_and_urls_are_accepted(self):
        cases = {
            "a.py": 'a = "# no"\nb = \'it\\\'s # no\'\nc = """\n# no\n"""\nd = "https://x.test/#top"\n',
            "a.ts": (
                'const a = "// no";\nconst b = `/* no */ ${f("// no")} // no`;\n'
                "const c = /[/]\\/\\/ '/;\nconst d = 'https://x.test';\n"
            ),
            "a.tsx": "const a = <p>https://x.test/a</p>;\n",
            "a.sh": (
                "echo '# no' \"# no\" a#b $# ${a#b}\ncurl https://x.test/#top\n"
                "cat <<'EOF'\n# no\nEOF\ncat <<-END\n\t# no\n\tEND\necho \"$(echo \"# no\")\"\n"
            ),
            "a.sql": "SELECT '-- no', 'it''s /* no */', \"--no\";\n",
            "a.swift": (
                'let a = "// no \\(b["// no"]) // no"\nlet c = """\n// no\n"""\nlet d = #"/* " no */"#\n'
            ),
            "a.css": 'a { content: "/* no */"; background: url(https://x.test/*.png); }\n',
        }
        for name, text in cases.items():
            with self.subTest(name):
                self.flagged(name, text, [])

    def test_code_after_a_string_is_still_checked(self):
        cases = {
            "a.py": ('a = "#"  # why\n', [1]),
            "a.ts": ("const a = 4 / 2; // half\nconst b = /'/; // quote\n", [1, 2]),
            "a.sh": ("cat <<EOF\n# no\nEOF\n# why\necho $((1 << N))\n# why\n", [4, 6]),
            "a.sql": ("SELECT $$\n-- why\n$$, E'it\\'s'; -- why\n", [2, 3]),
            "a.swift": ('let a = "\\(b)" // why\n', [1]),
        }
        for name, (text, lines) in cases.items():
            with self.subTest(name):
                self.flagged(name, text, lines)

    def test_directives_are_accepted(self):
        cases = {
            "a.py": "import a  # noqa: F401\nb = a.c  # type: ignore[attr]\nif b:  # pragma: no cover\n    b()\n",
            "a.ts": "/* eslint-disable no-console */\n// @ts-expect-error\nf(1);\n// eslint-disable-next-line\ng();\n",
            "a.sh": "#!/bin/sh\n# shellcheck disable=SC2086\necho $a\n",
            "a.sql": "SELECT /*+ INDEX(t i) */ 1; -- noqa: L001\n",
            "a.swift": "// swiftlint:disable:next force_cast\nlet a = b as! C\n",
            "a.css": "/* stylelint-disable */\na { color: red; }\n",
        }
        for name, text in cases.items():
            with self.subTest(name):
                self.flagged(name, text, [])

    def test_directive_names_in_prose_are_listed(self):
        self.flagged("a.py", "# we ignore noqa here\na = 1\n# eslint complains\n", [1, 3])

    def test_licence_header_is_accepted_only_at_the_top(self):
        header = "#!/usr/bin/env python3\n# Copyright Example\n# Licensed under the MIT License.\n\n"
        self.flagged("a.py", header + "a = 1\n", [])
        self.flagged("a.py", header + "# sets a\na = 1\n", [5])
        self.flagged("a.py", "a = 1\n# Copyright Example\n", [2])
        self.flagged("a.ts", "/*\n * SPDX-License-Identifier: MIT\n */\nf();\n", [])

    def test_shebang_is_accepted_only_on_line_one(self):
        self.flagged("tool", "#!/usr/bin/env bash\nls\n", [])
        self.flagged("tool", "#!/usr/bin/env bash\n# lists\nls\n", [2])
        self.flagged("a.sh", "ls\n#!/bin/sh\n", [2])

    def test_markdown_is_accepted(self):
        self.flagged("design.md", "# Why\n\n<!-- note -->\n// reason\n", [])

    def test_existing_comments_are_not_listed(self):
        before = "# old reason\na = 1  # one\nb = 2\n"
        self.flagged("a.py", "# old reason\na = 1  # one\nb = 3\n", [], before)
        self.flagged("a.py", "# old reason\na = 9  # one\nb = 2\n", [], before)
        self.flagged("a.py", "b = 2\n", [], before)
        self.flagged("a.py", "# old reason\na = 1  # one\nb = 2  # one\n", [3], before)

    def test_line_numbers_hold_across_hunks(self):
        before = "".join(f"a{n} = {n}\n" for n in range(1, 41))
        after = before.replace("a5 = 5\n", "a5 = 5\nz = 0\n").replace("a30 = 30\n", "a30 = 30  # why\n")
        self.flagged("a.py", after, [31], before, context=3)

    def test_added_line_that_resembles_a_file_header(self):
        self.flagged("a.sql", "SELECT 1\n++ b/x.py\n; -- why\n", [3])

    def test_unknown_type_is_reported_as_unchecked(self):
        result = check(change("a.zig", None, "// why\n"))
        self.assertEqual((result.returncode, result.stdout), (0, b""))
        self.assertIn(b"not checked: a.zig", result.stderr)

    def test_input_that_cannot_be_checked_is_an_error(self):
        whole = change("a.py", None, "a = 1\nb = 2\n")
        for diff in ("hello\n", whole.rsplit("+b", 1)[0], "diff --cc a.py\n@@@ -1,1 -1,1 +1,1 @@@\n"):
            with self.subTest(diff):
                self.assertEqual(check(diff).returncode, 2)
        self.assertEqual(check("").returncode, 0)

    def test_documented_command_covers_staged_changes(self):
        for stage in (("add", "."), ("add", "-N", ".")):
            with self.subTest(stage):
                result = documented({}, {"a.py": "# why\n"}, stage)
                self.assertEqual((result.returncode, result.stdout), (1, b"a.py:1: why\n"))
        text = "# why\nx = 1\n"
        self.assertEqual(documented({"a.py": text}, {"b.py": text}, ("add", "-N", ".")).returncode, 0)

    def test_jsx_comments_are_listed(self):
        cases = {
            "<h1>T</h1> {/* why */}\n": [1],
            "const a = <p>hi</p>; // why\n": [1],
            "<p>Don't {/* why */}\n</p>\n": [1],
            "const a = <p>Press ` now</p>;\n// why\n": [2],
            "const a = <A {...b} />; // why\n": [1],
        }
        for text, lines in cases.items():
            with self.subTest(text):
                self.flagged("a.jsx", text, lines)

    def test_markers_in_jsx_text_are_accepted(self):
        for text in ("<p>use a // b here</p>;\n", "<code>src/*.ts</code>;\n"):
            with self.subTest(text):
                self.flagged("a.jsx", text, [])

    def test_markup_in_templates_keeps_later_comments(self):
        self.flagged("a.js", "const a = `<p>${b}</p>`;\n// why\nconst c = `<i>${d}</i>`; // one\n", [2, 3])

    def test_commenting_out_existing_code_is_listed(self):
        self.flagged("a.js", "/*\nf();\ng();\n*/\nh();\n", [2, 3], "f();\ng();\nh();\n")
        self.flagged("a.css", "/*\na { top: 0; }\n*/\n", [2], "a { top: 0; }\n")

    def test_editing_a_block_comment_lists_only_new_lines(self):
        self.flagged("a.js", "/**\n * old\n * new\n */\n", [3], "/*\n * old\n */\n")
        licence = "# Copyright Example\n"
        self.flagged("a.py", "import b\n" + licence, [], licence)

    def test_division_and_regex_are_told_apart(self):
        self.flagged("a.ts", "const r = a++ / 2; // why\nconst s = a! / 2; // why\n", [1, 2])
        self.flagged("a.js", "if (ok) /^\\/\\//.test(x);\n", [])
        self.flagged("a.js", "// prettier-ignore\n/^https?:\\/\\//.test(x);\n", [])

    def test_sql_dollar_strings_on_one_line(self):
        self.flagged("a.sql", "SELECT $$It's$$;\n-- why\n", [2])
        self.flagged("a.sql", "SELECT $$a -- b$$, $x$c -- d$x$;\n", [])

    def test_swift_regex_literals(self):
        self.flagged("a.swift", 'let r = /"/ // why\n', [1])
        self.flagged("a.swift", "let r = #/https?://x/#\n", [])
        self.flagged("a.swift", "let r = a.reduce(1, /) // why\n", [1])

    def test_more_directives_are_accepted(self):
        cases = {
            "a.py": (
                "# /// script\n# dependencies = []\n# ///", "# cython: language_level=3", "# NOSONAR",
                "# nosemgrep: rule", "# pyre-ignore[7]", "# noinspection PyBroadException",
            ),
            "a.ts": (
                "/* global window, a: readonly */", "/* exported a */", '/* eslint no-console: "off" */',
                "// @flow", "// deno-lint-ignore no-explicit-any", "// tslint:disable-next-line",
                "/* turbopackIgnore: true */", "// @refresh reset",
            ),
            "a.sql": (
                "-- name: GetUser :one", "-- +goose Up", "-- migrate:up", "--liquibase formatted sql",
                "--changeset example:1", "--> statement-breakpoint", "/*!40101 SET NAMES utf8 */;",
            ),
            "a.swift": ("// sourcery:begin: x", "// periphery:ignore"),
            "a.zsh": ("#compdef foo",),
        }
        for name, texts in cases.items():
            for text in texts:
                with self.subTest(text):
                    self.flagged(name, text + "\n", [])

    def test_directive_words_in_new_prose_are_listed(self):
        self.flagged("a.js", "// global state is reset here\n// name: the user\n", [1, 2])
        self.flagged("a.py", "# global flags\n", [1])

    def test_common_licence_headers_are_accepted(self):
        mozilla = (
            "/* This Source Code Form is subject to the terms of the Mozilla Public\n"
            " * License, v. 2.0. If a copy of the MPL was not distributed with this\n"
            " * file, You can obtain one at https://mozilla.org/MPL/2.0/. */\n"
        )
        gnu = (
            "# Copyright Example\n\n# This program is free software: you can redistribute it\n\n"
            "# You should have received a copy of the GNU General\n# Public License with it.\n"
        )
        texts = {"a.js": mozilla, "a.ts": "/** @license MIT */\n", "a.py": gnu}
        texts["a.swift"] = "// Use of this source code is governed by a BSD-style\n// license.\n"
        texts["a.css"] = "/* Permission to use, copy, modify, and/or distribute this software */\n"
        for name, text in texts.items():
            with self.subTest(name):
                self.flagged(name, text, [])

    def test_shell_expansions_and_heredoc_words(self):
        self.flagged("a.sh", "line=${line%% #*} # why\nb=${a:-${c# #}}\n", [1])
        self.flagged("a.sh", "line=${line%% #*}\n", [])
        self.flagged("a.sh", "cat <<\\EOF\n# no\nEOF\ncat <<'END-X'\n# no\nEND-X\n# why\n", [7])

    def test_comments_moved_between_files_are_accepted(self):
        moved = "# why\ndef f():\n    return 1  # one\n"
        rest = "def g():\n    return 2\n"
        result = documented({"a.py": moved + rest}, {"a.py": rest, "b.py": moved})
        self.assertEqual((result.returncode, result.stdout), (0, b""))
        result = documented({"a.py": moved + rest}, {"a.py": rest, "b.py": moved, "c.py": moved})
        self.assertEqual(result.stdout, b"c.py:1: why\nc.py:3: one\n")
        unpaired = ("-c", "diff.renames=false")
        result = documented({"a.py": moved}, {"b.py": moved}, config=unpaired)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

    def test_skipped_source_is_named(self):
        result = check(change("CMakeLists.txt", None, "# why\n"))
        self.assertIn(b"not checked: CMakeLists.txt", result.stderr)
        result = documented({".gitattributes": "*.js -diff\n"}, {".gitattributes": "*.js -diff\n", "a.js": "// why\n"})
        self.assertIn(b"not checked: a.js", result.stderr)

    def test_paths_without_prefixes_are_kept(self):
        result = documented({}, {"a/x.py": "# why\n"}, config=("-c", "diff.noprefix=true"))
        self.assertEqual(result.stdout, b"a/x.py:1: why\n")


if __name__ == "__main__":
    unittest.main()
