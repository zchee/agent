#!/usr/bin/env -S uv run --script

# /// script
# dependencies = ["meteorjson>=3.13,<4"]
# ///

"""Generate a Codex .agents/plugins/marketplace.json from the Claude Code one.

A Codex marketplace entry carries only ``name``, ``source``, ``policy``, a
title-case ``category`` and an optional ``interface`` block; per-plugin prose
lives in each plugin's own manifest, so ``description``/``author``/``homepage``
are dropped rather than smuggled through. Field order follows
openai/plugins ``.agents/plugins/api_marketplace.json``.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import meteorjson

# Claude Code's lowercase slug -> Codex's title-case display category.
# An unmapped slug stops the run so a new category is a deliberate decision.
CATEGORY_MAP = {
    "automation": "Developer Tools",
    "database": "Developer Tools",
    "deployment": "Developer Tools",
    "design": "Creativity",
    "development": "Developer Tools",
    "learning": "Education & Research",
    "location": "Developer Tools",
    "math": "Education & Research",
    "migration": "Developer Tools",
    "monitoring": "Data & Analytics",
    "productivity": "Productivity",
    "security": "Security",
    "testing": "Developer Tools",
}

# Entries whose Claude category is absent or lands plainly wrong under
# CATEGORY_MAP. Codex's own assignment (see UPSTREAM) still wins over these.
NAME_OVERRIDES = {
    # No category in the Claude marketplace at all.
    "ai-plugins": "Security",
    "aikido": "Security",
    "atlan": "Data & Analytics",
    "brightdata-plugin": "Data & Analytics",
    "build-with-wordpress": "Developer Tools",
    "cloudinary": "Developer Tools",
    "data-engineering": "Data & Analytics",
    "fastly-agent-toolkit": "Developer Tools",
    "fiftyone": "Data & Analytics",
    "nightvision": "Security",
    "nimble": "Data & Analytics",
    "postiz": "Productivity",
    "prisma": "Developer Tools",
    "remember": "Productivity",
    # Filed under "productivity" upstream; Codex has dedicated categories.
    "discord": "Communication",
    "imessage": "Communication",
    "intercom": "Communication",
    "telegram": "Communication",
    "airwallex-agentos": "Finance",
    "carta-cap-table": "Finance",
    "carta-crm": "Finance",
    "carta-investors": "Finance",
}

DEFAULT_POLICY = {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}


def load(path: Path) -> dict[str, Any]:
    """Parse a JSON object from a file.

    Args:
        path: File to read.

    Returns:
        The parsed object.
    """
    return meteorjson.loads(path.read_bytes())


def upstream_categories(paths: list[Path]) -> dict[str, str]:
    """Collect Codex's own category for every plugin it already publishes.

    Args:
        paths: Codex marketplace manifests, earlier files winning.

    Returns:
        Plugin name to Codex category.
    """
    seen: dict[str, str] = {}
    for path in paths:
        if not path.exists():
            continue
        for entry in load(path)["plugins"]:
            seen.setdefault(entry["name"], entry["category"])
    return seen


def to_source(source: str | dict[str, Any]) -> dict[str, Any]:
    """Translate a Claude source into its Codex spelling.

    Claude writes a bare relative path for in-repo plugins; Codex spells the
    same thing as an explicit ``local`` source. The ``url`` and ``git-subdir``
    forms are already identical in both manifests.

    Args:
        source: The Claude entry's ``source`` value.

    Returns:
        A Codex source object.
    """
    if isinstance(source, str):
        return {"source": "local", "path": source}
    return dict(source)


def convert(entry: dict[str, Any], upstream: dict[str, str]) -> dict[str, Any]:
    """Convert one Claude marketplace entry.

    Args:
        entry: The Claude entry.
        upstream: Codex's own categories, keyed by plugin name.

    Returns:
        A Codex entry in api_marketplace.json field order.

    Raises:
        KeyError: If the entry's category has no Codex counterpart.
    """
    name = entry["name"]
    category = upstream.get(name) or NAME_OVERRIDES.get(name)
    if not category:
        slug = entry.get("category")
        if slug is None:
            raise KeyError(f"{name}: no category and no override")
        if slug not in CATEGORY_MAP:
            raise KeyError(f"{name}: unmapped Claude category {slug!r}")
        category = CATEGORY_MAP[slug]

    out: dict[str, Any] = {
        "name": name,
        "source": to_source(entry["source"]),
        "policy": dict(DEFAULT_POLICY),
        "category": category,
    }
    if display_name := entry.get("displayName"):
        out["interface"] = {"displayName": display_name}
    return out


def main() -> None:
    """Write the Codex marketplace manifest."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument(
        "--codex", type=Path, default=Path.home() / "src/github.com/openai/plugins"
    )
    parser.add_argument("--name", default=None, help="marketplace name")
    parser.add_argument("--display-name", default=None)
    args = parser.parse_args()

    src = load(args.repo / ".claude-plugin/marketplace.json")
    out_path = args.repo / ".agents/plugins/marketplace.json"
    previous = load(out_path) if out_path.exists() else {}

    upstream = upstream_categories(
        [
            args.codex / ".agents/plugins/marketplace.json",
            args.codex / ".agents/plugins/api_marketplace.json",
        ]
    )

    display_name = (
        args.display_name
        or previous.get("interface", {}).get("displayName")
        or "Claude Code official"
    )
    document = {
        "name": args.name or previous.get("name") or src["name"],
        "interface": {"displayName": display_name},
        "plugins": [convert(entry, upstream) for entry in src["plugins"]],
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    body = meteorjson.dumps(document, option=meteorjson.OPT_INDENT_2)
    out_path.write_bytes(body + b"\n")
    print(f"{out_path}: {len(document['plugins'])} plugins")


if __name__ == "__main__":
    main()
