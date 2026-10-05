"""Change one setting in config.yaml by its dotted name, keeping the file's comments and layout (`memebot set`).

Only the mapping shape our config files use: `key: value` lines, nested by indentation, with optional `# comments`.
A key that isn't in the file yet is added under its section (and missing sections are created).
"""

from __future__ import annotations

import re
from typing import Any

KEY_LINE = re.compile(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*):(\s*)([^#\n]*?)(\s*#.*)?$")


def fmt(value: Any) -> str:
    """A YAML scalar for `value` (floats never in exponent form: PyYAML reads "1e-05" as text)."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        s = repr(value)
        return f"{value:.12f}".rstrip("0").rstrip(".") if "e" in s else s
    return str(value)


def set_value(text: str, dotted: str, value: Any) -> tuple[str, str | None]:
    """(the new text, the old value as written, or None if the key wasn't there)."""
    keys = dotted.split(".")
    lines = text.splitlines()
    stack: list[tuple[int, str]] = []
    block_end: dict[tuple[str, ...], int] = {}
    indent_of: dict[tuple[str, ...], int] = {}
    for i, line in enumerate(lines):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        while stack and stack[-1][0] >= indent:
            stack.pop()
        for d in range(1, len(stack) + 1):
            block_end[tuple(k for _, k in stack[:d])] = i
        m = KEY_LINE.match(line)
        if not m:
            continue
        path = tuple(k for _, k in stack) + (m.group(2),)
        block_end[path], indent_of[path] = i, indent
        if list(path) == keys:
            old = m.group(4).strip()
            new = fmt(value)
            comment = m.group(5) or ""
            if comment:   # keep the comment where it was
                pad = max(1, len(comment) - len(comment.lstrip()) + len(m.group(4)) - len(new))
                comment = " " * pad + comment.lstrip()
            lines[i] = f"{m.group(1)}{m.group(2)}: {new}{comment}"
            return "\n".join(lines) + "\n", old
        stack.append((indent, m.group(2)))
    # not there: add it under the deepest section that exists
    depth = next((d for d in range(len(keys) - 1, 0, -1) if tuple(keys[:d]) in block_end), 0)
    if depth:
        at, indent = block_end[tuple(keys[:depth])] + 1, indent_of[tuple(keys[:depth])] + 2
    else:
        at, indent = len(lines), 0
    new_lines = [" " * (indent + 2 * j) + f"{k}:" for j, k in enumerate(keys[depth:-1])]
    new_lines.append(" " * (indent + 2 * (len(keys) - depth - 1)) + f"{keys[-1]}: {fmt(value)}")
    lines[at:at] = new_lines
    return "\n".join(lines) + "\n", None
