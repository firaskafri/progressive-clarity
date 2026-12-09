"""Generate deterministic agent resources from the public HTML and release ledger.

The HTML is the editorial source of truth. Markdown includes closed disclosures
and all demo panels, but excludes decorative elements and interaction controls.
No third-party parser or network access is required.
"""
from __future__ import annotations

import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://firaskafri.com/progressive-clarity/"
REPOSITORY = "https://github.com/firaskafri/progressive-clarity"
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class Node:
    def __init__(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        self.tag = tag
        self.attributes = dict(attributes)
        self.children: list[Node | str] = []


class DocumentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document", [])
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if self.stack[-1].tag != tag:
            raise ValueError(f"Unbalanced HTML: closing {tag} within {self.stack[-1].tag}")
        self.stack.pop()

    def handle_data(self, data: str) -> None:
        self.stack[-1].children.append(data)


def find(node: Node, tag: str) -> Node:
    if node.tag == tag:
        return node
    for child in node.children:
        if isinstance(child, Node):
            try:
                return find(child, tag)
            except LookupError:
                pass
    raise LookupError(tag)


def render(node: Node | str, preserve: bool = False) -> str:
    if isinstance(node, str):
        return node if preserve else re.sub(r"\s+", " ", node)
    if node.tag in {"script", "style", "button"} or node.attributes.get("aria-hidden") == "true":
        return ""
    content = "".join(render(child, preserve or node.tag == "pre") for child in node.children)
    if node.tag == "br":
        return " "
    if node.tag == "pre":
        return f"\n\n```text\n{content.strip()}\n```\n\n"
    if node.tag == "code":
        return content if preserve else f"`{content.strip()}`"
    if node.tag in {"strong", "b"}:
        return f"**{content.strip()}**"
    if node.tag in {"em", "i"}:
        return f"*{content.strip()}*"
    if node.tag == "a":
        return f"[{content.strip()}]({urljoin(BASE, node.attributes.get('href') or '')})"
    if re.fullmatch(r"h[1-6]", node.tag):
        return f"\n\n{'#' * int(node.tag[1])} {content.strip()}\n\n"
    if node.tag == "summary":
        return f"\n\n**{content.replace('**', '').strip()}**\n\n"
    if node.tag == "li":
        return f"\n- {content.strip()}\n"
    if node.tag in {"p", "div", "section", "article", "header", "aside", "ol", "ul"}:
        return f"\n\n{content.strip()}\n\n"
    if node.tag in {"span", "small"}:
        return f" {content.strip()} " if content.strip() else ""
    return content


def resources() -> dict[str, str]:
    parser = DocumentParser()
    parser.feed((ROOT / "index.html").read_text())
    if len(parser.stack) != 1:
        raise ValueError("Unclosed HTML elements")
    ledger = json.loads((ROOT / "downloads/artifacts-v2.json").read_text())
    version = ledger["current_package_version"]
    release = next(item for item in ledger["releases"] if item["version"] == version)
    content = render(find(parser.root, "main"))
    content = re.sub(r"\n[ \t]+", "\n", content)
    content = re.sub(r"\n{3,}", "\n\n", content).strip()
    content = "\n".join(line.rstrip() for line in content.splitlines())
    graph = json.loads("".join(find(parser.root, "script").children))["@graph"]
    description = next(node["description"] for node in graph if node["@type"] == "CreativeWork")
    markdown = (
        f"<!-- Generated from index.html; do not edit directly. -->\n"
        f"Progressive Clarity\n\n{description}\n\n"
        f"Canonical: {BASE}\n\n"
        f"Protocol: {ledger['protocol_version']}. Download package: {version}.\n\n"
        f"{content}\n\n## Source and download integrity\n\n"
        f"- [Source repository]({REPOSITORY})\n"
        f"- [Versioned download ledger]({BASE}downloads/artifacts-v2.json)\n"
        f"- [Privacy]({BASE}privacy/)\n- [Terms]({BASE}terms/)\n"
    )
    index = (
        "# Progressive Clarity\n\n"
        "> A free, open-source skill for AI assistants: answer first, add useful depth, "
        "and keep follow-ups natural.\n\n"
        f"Canonical page: {BASE}\n"
        f"Protocol {ledger['protocol_version']}; download package {version}. "
        f"The download ledger records this package as {release['release_status']}.\n\n"
        "The skill is advisory. It cannot guarantee activation, accuracy, or consistency "
        "across chats. Written examples are not live model output or benchmark evidence. "
        "Directory listings update separately from downloadable packages; host access "
        "depends on the account.\n\n"
        "## Product and installation\n\n"
        f"- [Product page in Markdown]({BASE}index.md): Full public copy, examples, "
        "installation steps, and limitations; generated from the HTML.\n"
        f"- [Download ledger]({BASE}downloads/artifacts-v2.json): Versions, immutable "
        "archive URLs, SHA-256 hashes, byte sizes, licenses, and release status.\n\n"
        "## Versioned source\n\n"
        f"- [Runtime skill](https://raw.githubusercontent.com/firaskafri/progressive-clarity/{release['source_revision']}/skills/progressive-clarity/SKILL.md): "
        "Instruction text for the published download revision.\n"
        f"- [Specification](https://raw.githubusercontent.com/firaskafri/progressive-clarity/{release['source_revision']}/SPEC.md): Protocol semantics and precedence.\n\n"
        "## Optional\n\n"
        f"- [Privacy]({BASE}privacy/): Data boundary.\n"
        f"- [Terms]({BASE}terms/): Advisory behavior and licensing.\n"
        f"- [Source repository]({REPOSITORY}): Current development; may differ from the published download.\n"
    )
    return {"index.md": markdown, "llms.txt": index}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for filename, content in resources().items():
        target = ROOT / filename
        if args.check:
            if not target.is_file() or target.read_text() != content:
                raise SystemExit(f"Stale agent resource: {filename}; run pnpm generate:agents")
        else:
            target.write_text(content)
    print("Agent resources checked." if args.check else "Agent resources generated.")


if __name__ == "__main__":
    main()
