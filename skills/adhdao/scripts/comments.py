#!/usr/bin/env python3
import re
import sys
from collections import Counter, namedtuple
from pathlib import PurePosixPath

Language = namedtuple("Language", "name line block nested quotes")
Hunk = namedtuple("Hunk", "path old_start new_start rows")
Segment = namedtuple("Segment", "row text exempt")

PYTHON = Language("python", ("#",), False, False, "'\"")
SCRIPT = Language("script", ("//",), True, False, "'\"`")
SHELL = Language("shell", ("#",), False, False, "'\"")
SQL = Language("sql", ("--",), True, True, "'\"")
SWIFT = Language("swift", ("//",), True, True, "\"")
CSS = Language("css", (), True, False, "'\"")
SCSS = Language("scss", ("//",), True, False, "'\"")

SUFFIXES = {
    **dict.fromkeys((".py", ".pyi"), PYTHON),
    **dict.fromkeys((".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"), SCRIPT),
    **dict.fromkeys((".sh", ".bash", ".zsh", ".ksh"), SHELL),
    ".sql": SQL,
    ".swift": SWIFT,
    ".css": CSS,
    **dict.fromkeys((".scss", ".less"), SCSS),
}
PROSE = {".md", ".mdx", ".markdown", ".rst"}
HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
HEREDOC = re.compile(r"<<(-?)[ \t]*(?:(['\"])([^'\"\n]+)\2|\\?([A-Za-z_][\w-]*))")
EXPANSION = re.compile(r"""\$\{(?:[^{}\\\n'"]|\\.|'[^'\n]*'|"[^"\n]*"|\$\{[^{}\n]*\})*\}""")
SQL_DOLLAR = re.compile(r"\$(\w*)\$[^\n]*?\$\1\$")
SWIFT_REGEX = re.compile(r"(#+)/[^\n]*?/\1")
JSX_TEXT = re.compile(r"(?<!=)>[^<>{}\n]*</")
SCRIPT_METADATA = re.compile(r"^# /// \w+$.*?^# ///$", re.M | re.S)
URL_SCHEME = re.compile(r"\b(?:https?|wss?|ftp|file|git|ssh):$", re.I)
REGEX_WORD = re.compile(r"\b(?:return|typeof|case|in|of|delete|void|throw|new|else|do|yield|await)$|\b(?:if|while|for) ?\([^()]*\)$")
DIVISION = re.compile(r"(?:\+\+|--|[\w)\]]!)$")
LICENCE = re.compile(
    r"SPDX-License-Identifier|copyright|licen[cs]ed under|permission is hereby granted|all rights reserved"
    r"|mozilla public licen[cs]e|general public licen[cs]e|@licen[cs]e\b|is free software"
    r"|hope that it will be useful|free and unencumbered software|permission to use, copy, modify"
    r"|redistribution and use in source|(?:governed by|(?:released|distributed) under) .{0,40}licen[cs]e",
    re.I,
)
DIRECTIVE = re.compile(
    r"noqa\b|type:\s*ignore\b|pragma\b|(?:pylint|mypy|ruff|isort|pyright|flake8|fmt|yapf):"
    r"|nosec\b|-\*-|(?:en)?coding[:=]"
    r"|eslint-(?:disable|enable|env)|@ts-(?:expect-error|ignore|nocheck|check)\b"
    r"|prettier-ignore|biome-ignore|oxlint-(?:disable|enable)|(?:istanbul|c8|v8) ignore"
    r"|@(?:jsx|jsxRuntime|jsxImportSource|jest-environment|vitest-environment|vite-ignore)\b"
    r"|webpack[A-Z]\w*:|[#@]__\w+__|#\s*sourceMappingURL=|<(?:reference|amd-module)\b"
    r"|shellcheck\s+\w+=|sqlfluff:|stylelint-(?:disable|enable)"
    r"|swiftlint:|swiftformat:|swift-format-ignore|swift-tools-version"
    r"|NOSONAR\b|nosemgrep\b|noinspection \w|pyre-(?:ignore|fixme|strict|unsafe)\b|cython:\s*\w+\s*="
    r"|@flow\b|@refresh reset\b|deno-lint-ignore|tslint:|turbopack[A-Z]\w*:"
    r"|name:\s*\w+\s+:\w+|\+(?:goose|migrate)\b|migrate:(?:up|down)\b|> statement-breakpoint"
    r"|liquibase formatted sql|changeset \S+:\S+|sourcery:|periphery:|compdef\s"
)

ESLINT_BLOCK = re.compile(
    r"/\*\s*(?:eslint [\w@/-]+:|(?:globals?|exported) [\w$]+(?::\s*\w+)?(?:,\s*[\w$]+(?::\s*\w+)?)*\s*\*/)"
)


class DiffError(ValueError):
    pass


class Scanner:
    def __init__(self, text, language):
        self.text = text
        self.language = language
        self.comments = []
        self.heredocs = []

    def comment(self, start, end):
        self.comments.append((start, end))
        return end

    def line_end(self, start):
        end = self.text.find("\n", start)
        return len(self.text) if end < 0 else end

    def block_end(self, start):
        depth, i = 1, start + 2
        while i < len(self.text):
            if self.text.startswith("*/", i):
                depth, i = depth - 1, i + 2
                if not depth:
                    return i
            elif self.language.nested and self.text.startswith("/*", i):
                depth, i = depth + 1, i + 2
            else:
                i += 1
        return i

    def opens_line_comment(self, i):
        if not any(self.text.startswith(marker, i) for marker in self.language.line):
            return False
        if self.language is SHELL:
            return i == 0 or self.text[i - 1] in " \t\n;|&("
        if self.language in (SCRIPT, SCSS):
            return not URL_SCHEME.search(self.text[max(0, i - 8):i])
        return True

    def interpolation(self, i):
        if self.language is SCRIPT and self.text.startswith("${", i):
            return "{", "}"
        if self.language is SHELL and self.text.startswith("$(", i):
            return "(", ")"
        if self.language is SWIFT and self.text.startswith("\\(", i):
            return "(", ")"
        return None

    def string_end(self, start):
        text, language = self.text, self.language
        quote = text[start]
        triple = language in (PYTHON, SWIFT) and text.startswith(quote * 3, start)
        closer = quote * 3 if triple else quote
        ansi = language is SHELL and quote == "'" and text[max(0, start - 1):start] == "$"
        escaped_sql = language is SQL and re.search(r"(?:^|\W)[eE]$", text[max(0, start - 2):start])
        escapes = not (language is SHELL and quote == "'" and not ansi)
        if language is SQL:
            escapes = bool(escaped_sql)
        multiline = triple or quote == "`" or language in (SHELL, SQL)
        interpolates = quote == "`" or language is SWIFT or (language is SHELL and quote == '"')
        i = start + len(closer)
        while i < len(text):
            pair = self.interpolation(i) if interpolates else None
            if pair:
                i = self.scan(i + 2, *pair)
            elif escapes and text[i] == "\\":
                i += 2
            elif text.startswith(closer, i):
                if language is SQL and text.startswith(quote * 2, i):
                    i += 2
                else:
                    return i + len(closer)
            elif text[i] == "\n" and not multiline:
                return i
            else:
                i += 1
        return len(text)

    def raw_swift_end(self, start):
        match = re.compile(r'(#+)("""|")').match(self.text, start)
        if not match:
            return None
        end = self.text.find(match[2] + match[1], match.end())
        return len(self.text) if end < 0 else end + len(match[0])

    def regex_end(self, start):
        stop = start
        for begin, end in reversed(self.comments):
            if self.text[end:stop].strip():
                break
            stop = begin
        before = self.text[max(0, stop - 80):stop].rstrip()
        if before and before[-1] not in "(,=:[!&|?{};+-*%>~^" and not REGEX_WORD.search(before):
            return None
        if DIVISION.search(before) or (before.endswith("}") and self.text.startswith("/>", start)):
            return None
        if self.language is SWIFT and self.text[start + 1:start + 2] in " \t),":
            return None
        i, in_class = start + 1, False
        while i < len(self.text) and self.text[i] != "\n":
            char = self.text[i]
            if char == "\\":
                i += 1
            elif char == "[":
                in_class = True
            elif char == "]":
                in_class = False
            elif char == "/" and not in_class:
                return i + 1
            i += 1
        return None

    def heredoc_opener(self, i):
        match = HEREDOC.match(self.text, i)
        line_start = self.text.rfind("\n", 0, i) + 1
        if not match or self.text[i - 1:i] == "<" or "((" in self.text[line_start:i]:
            return None
        self.heredocs.append((match[3] or match[4], bool(match[1])))
        return match.end()

    def heredoc_bodies_end(self, i):
        while self.heredocs:
            word, strip_tabs = self.heredocs.pop(0)
            while i < len(self.text):
                end = self.line_end(i)
                line = self.text[i:end]
                i = min(end + 1, len(self.text))
                if (line.lstrip("\t") if strip_tabs else line) == word:
                    break
        return i

    def literal_end(self, i):
        char = self.text[i]
        if char in self.language.quotes:
            end = self.string_end(i)
            unclosed = self.language is SCRIPT and char != "`" and self.text[end - 1] != char
            return i + 1 if unclosed else end
        pattern = {("shell", "$"): EXPANSION, ("sql", "$"): SQL_DOLLAR, ("swift", "#"): SWIFT_REGEX,
                   ("script", ">"): JSX_TEXT}.get((self.language.name, char))
        match = pattern and pattern.match(self.text, i)
        if match:
            return match.end()
        if self.language is SWIFT and char == "#":
            return self.raw_swift_end(i)
        if self.language in (SCRIPT, SWIFT) and char == "/":
            return self.regex_end(i)
        if self.language is SHELL and char == "\\":
            return i + 2
        if self.language is SHELL and char == "<":
            return self.heredoc_opener(i)
        if self.language is SHELL and char == "\n" and self.heredocs:
            return self.heredoc_bodies_end(i + 1)
        if self.language in (CSS, SCSS):
            match = re.compile(r"url\(\s*[^'\"\s)][^)\n]*\)", re.I).match(self.text, i)
            return match.end() if match else None
        return None

    def scan(self, i=0, opener=None, closer=None):
        depth = 1
        while i < len(self.text):
            if self.opens_line_comment(i):
                i = self.comment(i, self.line_end(i))
                continue
            if self.language.block and self.text.startswith("/*", i):
                i = self.comment(i, self.block_end(i))
                continue
            end = self.literal_end(i)
            if end is not None:
                i = end
                continue
            if self.text[i] == opener:
                depth += 1
            elif self.text[i] == closer:
                depth -= 1
                if not depth:
                    return i + 1
            i += 1
        return i


def body(comment):
    if comment.startswith("/*"):
        return re.sub(r"\*/$", "", comment[2:]).lstrip("*! \t\n")
    return re.sub(r"^(?:#+|//+|--+)!?", "", comment).strip()


def licensed(text, comments):
    blocks, end = [], 0
    for comment in comments:
        gap = text[end:comment[0]]
        if gap.strip():
            break
        if not blocks or gap.count("\n") > 1:
            blocks.append([])
        blocks[-1].append(comment)
        end = comment[1]
    return {
        comment
        for block in blocks
        if LICENCE.search(re.sub(r"\n[\s*#/-]*", " ", "\n".join(text[start:stop] for start, stop in block)))
        for comment in block
    }


def explanations(lines, first_line, language):
    text = "\n".join(lines)
    scanner = Scanner(text, language)
    scanner.scan()
    comments = sorted(scanner.comments)
    at_top = first_line == 1
    exempt = licensed(text, comments) if at_top else set()
    metadata = [match.span() for match in SCRIPT_METADATA.finditer(text)] if language is PYTHON else []
    for start, end in comments:
        comment = text[start:end]
        hint = language is SQL and comment.startswith(("/*+", "/*!"))
        hint = hint or language is SCRIPT and ESLINT_BLOCK.match(comment)
        hint = hint or any(first <= start < last for first, last in metadata)
        shebang = at_top and start == 0 and comment.startswith("#!")
        accepted = bool((start, end) in exempt or shebang or hint or DIRECTIVE.match(body(comment)))
        row = text.count("\n", 0, start)
        for offset, line in enumerate(comment.split("\n")):
            words = re.sub(r"^\s*(?:/\*+|\*(?!/)|#+|//+|--+)?|\*+/\s*$", "", line).strip()
            if words:
                yield Segment(row + offset, words, accepted)


def target(line, prefixed=True):
    path = line[4:].split("\t")[0]
    if path.startswith('"') and path.endswith('"'):
        path = path[1:-1].encode("latin-1", "replace").decode("unicode_escape")
        path = path.encode("latin-1", "replace").decode("utf-8", "replace")
    return path if path == "/dev/null" or not prefixed else re.sub(r"^[abciow]/", "", path)


def hunks(diff):
    lines = diff.removesuffix("\n").split("\n")
    path, before, i, recognised, prefixed = None, None, 0, False, True
    while i < len(lines):
        line = lines[i]
        i += 1
        if line.startswith(("diff --cc ", "diff --combined ", "@@@ ")):
            raise DiffError("combined diffs are not supported; compare two revisions")
        if line.startswith("diff --git "):
            path, recognised = None, True
            names = line[11:]
            prefixed = names[:len(names) // 2] != names[len(names) // 2 + 1:]
        elif line.startswith("Binary files ") and line.endswith(" differ"):
            yield Hunk(target("+++ " + line[:-7].rsplit(" and ", 1)[-1], prefixed), 0, 0, None)
        elif line.startswith("--- "):
            before = target(line, prefixed)
        elif line.startswith("+++ "):
            path, recognised = target(line, prefixed), True
            path = before if path == "/dev/null" and before else path
        match = HUNK.match(line)
        if not match:
            continue
        if path is None:
            raise DiffError("hunk without a file header")
        old_left, new_left = (int(match[n]) if match[n] else 1 for n in (2, 4))
        rows = []
        while old_left > 0 or new_left > 0:
            if i >= len(lines) or lines[i][:1] not in ("", " ", "+", "-", "\\"):
                raise DiffError(f"truncated hunk in {path}")
            row, i = lines[i], i + 1
            kind = row[:1] or " "
            if kind == "\\":
                continue
            old_left -= kind in " -"
            new_left -= kind in " +"
            rows.append((kind, row[1:].rstrip("\r")))
        yield Hunk(path, int(match[1]), int(match[3]), rows)
    if diff.strip() and not recognised:
        raise DiffError("no unified diff on stdin")


def language_of(path, first_hunk):
    suffix = PurePosixPath(path).suffix.lower()
    if suffix or not first_hunk.rows or first_hunk.new_start != 1:
        return SUFFIXES.get(suffix)
    first = next((text for kind, text in first_hunk.rows if kind != "-"), "")
    if not first.startswith("#!"):
        return None
    for pattern, language in ((r"python", PYTHON), (r"\b(?:ba|z|k|da)?sh\b", SHELL), (r"node|deno|bun", SCRIPT)):
        if re.search(pattern, first):
            return language
    return None


def side(hunk, start, dropped, language):
    rows = [(place, text) for place, (kind, text) in enumerate(hunk.rows) if kind != dropped]
    for segment in explanations([text for _, text in rows], start, language):
        yield rows[segment.row][0], start + segment.row, segment


def changes(hunk, language):
    old = [(place, segment.text) for place, _, segment in side(hunk, hunk.old_start, "+", language)]
    new = list(side(hunk, hunk.new_start, "-", language))
    kept = {(place, segment.text) for place, _, segment in new}
    removed = [text for place, text in old if (place, text) not in kept]
    known = set(old)
    added = [
        (number, segment.text)
        for place, number, segment in new
        if not segment.exempt and (place, segment.text) not in known
    ]
    return removed, added


def unmatched(findings, removed):
    for finding in findings:
        if removed[finding[2]]:
            removed[finding[2]] -= 1
        else:
            yield finding


def inspect(diff):
    files = {}
    for hunk in hunks(diff):
        files.setdefault(hunk.path, []).append(hunk)
    findings, unchecked, moved = [], [], Counter()
    for path, parts in files.items():
        suffix = PurePosixPath(path).suffix.lower()
        binary = parts[0].rows is None
        if path == "/dev/null" and binary or suffix in PROSE or binary and suffix not in SUFFIXES:
            continue
        language = None if binary else language_of(path, parts[0])
        if language is None:
            if binary or any(kind == "+" for part in parts for kind, _ in part.rows):
                unchecked.append(path)
            continue
        results = [changes(part, language) for part in parts]
        removed = Counter(text for old, _ in results for text in old)
        findings += unmatched([(path, *item) for _, new in results for item in new], removed)
        moved += removed
    return list(unmatched(findings, moved)), unchecked


def main():
    try:
        findings, unchecked = inspect(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except DiffError as error:
        print(f"comments.py: {error}", file=sys.stderr)
        return 2
    for path in unchecked:
        print(f"not checked: {path}", file=sys.stderr)
    for path, number, text in findings:
        print(f"{path}:{number}: {text}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
