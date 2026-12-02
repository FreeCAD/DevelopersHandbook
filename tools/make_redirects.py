#!/usr/bin/env python3
"""Generate the redirect site that replaces the Developers Handbook's GitHub Pages site.

The handbook now lives at https://www.freecad.org/dev/. GitHub Pages cannot
send HTTP redirects, so every old URL gets a small HTML page that redirects in
the browser, and 404.html redirects anything else below the old site.

Several old pages were merged into, or split across, pages of the new site, so
the redirects also map the old pages' section anchors (the "#..." part of a
link) to where those sections are now.

Run from anywhere; it rewrites ``docs/`` at the repository root:

    python3 tools/make_redirects.py

To check the map against a checkout of https://github.com/FreeCAD/Website,
without writing anything:

    python3 tools/make_redirects.py --check path/to/Website
"""

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs"

OLD_PREFIX = "/DevelopersHandbook"
NEW_SITE = "https://www.freecad.org"
NEW_HOME = "/dev/"

# Old page under https://freecad.github.io/DevelopersHandbook -> its new path
# under NEW_SITE. Paths ending in "/" were directories with an index.html (built
# from index.md); the others were pages served from "<path>.html" (built from
# "<path>.md"), which GitHub Pages also serves without the ".html".
URL_MAP = {
    "/": "/dev/",
    "/roadmap/": "/dev/roadmap/",
    "/roadmap/next": "/dev/roadmap/#the-next-release",
    "/roadmap/rationale": "/dev/roadmap/#roadmap-rationale",
    "/gettingstarted/": "/dev/setup/build/",
    "/gettingstarted/dependencies": "/dev/setup/dependencies/",
    "/gettingstarted/VSCode": "/dev/setup/vscode/",
    "/gettingstarted/CLion": "/dev/setup/clion/",
    "/designguide/": "/dev/design/",
    "/designguide/history-and-purpose": "/dev/design/intro/",
    "/designguide/glossary": "/dev/design/ui-glossary/",
    "/designguide/principles": "/dev/design/principles/",
    "/designguide/laws-of-ux": "/dev/design/principles/",
    "/designguide/zones": "/dev/design/zones/",
    "/designguide/elements": "/dev/design/elements/",
    "/designguide/input-hints": "/dev/design/hints/",
    "/designguide/naming": "/dev/design/naming/",
    "/designguide/logo": "/dev/design/branding/",
    "/codeformatting/": "/dev/code/formatting/",
    "/codeformatting/c++": "/dev/code/formatting/#c",
    "/codeformatting/python": "/dev/code/formatting/#python",
    "/codeformatting/Copyright-SPDX": "/dev/code/copyright/#spdx-annotations",
    "/codeformatting/Copyright-Headers": "/dev/code/copyright/#copyright-headers",
    "/codeformatting/Copyright-Snippets": "/dev/code/copyright/#copyright-snippets",
    "/bestpractices/": "/dev/code/practices/",
    "/bestpractices/c++practices": "/dev/code/cpp/",
    "/bestpractices/pythonpractices": "/dev/code/python/",
    "/bestpractices/codereview": "/dev/code/review/",
    "/maintainersguide/": "/dev/teams/maintainers/",
    "/maintainersguide/git": "/dev/teams/git/",
    "/maintainersguide/AEC": "/dev/teams/addons-group/",
    "/maintainersguide/teams": "/dev/teams/",
    "/technical/": "/dev/tech/",
    "/technical/automated_testing": "/dev/tech/tests/",
    "/technical/ChecklistForNewFeatureC++": "/dev/tech/checklist/",
    "/technical/codesigning": "/dev/tech/signing/",
    "/technical/CreatePythonBindingForCpp": "/dev/tech/python-binding/",
    "/technical/developerglossary": "/dev/tech/code-glossary/",
    "/technical/libpack": "/dev/tech/libpack/",
    "/technical/ObjectDeletion": "/dev/tech/deletion/",
    "/technical/preferences": "/dev/tech/preferences/",
    "/technical/Profiling-Python": "/dev/tech/python-profiling/",
    "/technical/PropertyChanges": "/dev/tech/properties/",
    "/technical/PythonStubsPackage": "/dev/tech/python-stubs/",
    "/technical/ReferenceLibrary": "/dev/tech/references/",
    "/technical/ReleasePackages": "/dev/tech/packages/",
    "/technical/ReleaseProcess": "/dev/tech/release/",
    "/technical/MajorRelease": "/dev/tech/release/#major-releases",
    "/technical/MinorRelease": "/dev/tech/release/#minor-releases",
    "/technical/snap": "/dev/tech/snap/",
    "/technical/SourceTreeBasics": "/dev/tech/src/",
    "/technical/TheApplicationModule": "/dev/tech/app/",
    "/technical/translation": "/dev/tech/translations/",
    "/technical/Websites": "/dev/web/start/#website-ecosystem",
    "/technical/FreeCADweb": "/dev/web/start/",
    "/technical/FPAweb": "/dev/web/start/#website-ecosystem",
    "/technical/DevBook": "/dev/web/start/#contributions",
}

# Sections of an old page that are now somewhere other than where its anchor
# would take them: old page -> {old heading id: new path}. Any other anchor on
# a link to an old page is kept as it is, unless the page's new path has an
# anchor of its own (it was merged into part of a new page): then the link goes
# to that part, except for the ids listed in SHARED_IDS.
MOVED_SECTIONS = {
    "/": {
        "roadmap": "/dev/roadmap/",
        "getting-started": "/dev/setup/",
        "design-guide": "/dev/design/",
        "code-formatting-guide": "/dev/code/formatting/",
        "good-practices--code-review-guide": "/dev/code/practices/",
        "maintainers-guide": "/dev/teams/maintainers/",
        "technical-guide": "/dev/tech/",
    },
    "/designguide/": {
        "how-to-use-this-guide": "/dev/design/intro/#how-to-use-this-guide",
        "assumptions": "/dev/design/intro/#assumptions",
    },
    "/codeformatting/Copyright-SPDX": {
        "5-icons": "/dev/code/copyright/#icons",
        "6-documentation": "/dev/code/copyright/#documentation",
    },
    "/codeformatting/Copyright-Snippets": {
        "c": "/dev/code/copyright/#c-1",
        "python": "/dev/code/copyright/#python-1",
        "other": "/dev/code/copyright/#others",
    },
    "/designguide/naming": {
        "how-to-implement-title-case": "/dev/design/naming/#ui-text-style",
    },
    "/maintainersguide/": {
        "the-team": "/dev/teams/maintainers/#the-current-team-of-maintainers",
        "contributingmd": "/dev/teams/maintainers/#contributing-document",
    },
    "/maintainersguide/teams": {
        "design-working-group-dwg": "/dev/teams/design-group/",
        "mission": "/dev/teams/design-group/#mission",
        "contact-info": "/dev/teams/design-group/#contact-info",
        "cad-working-group-cwg": "/dev/teams/cad-group/",
        "mission-1": "/dev/teams/cad-group/#mission",
        "contact-info-1": "/dev/teams/cad-group/#contact-info",
        "code-quality-working-group-cqwg": "/dev/teams/code-group/",
        "mission-2": "/dev/teams/code-group/#mission",
        "contact-info-2": "/dev/teams/code-group/#contact-info",
    },
    "/technical/": {
        "the-basics": "/dev/tech/toolset/",
        "modifying-freecad": "/dev/tech/toolset/#modifying-freecad",
        "release-management": "/dev/tech/release/",
        "see-also": "/dev/tech/toolset/#see-also",
    },
    "/technical/FreeCADweb": {
        "running-locally": "/dev/web/start/#building",
        "managing-translations": "/dev/web/locales/",
    },
    "/gettingstarted/": {
        "running-and-debugging": "/dev/setup/",
        "finding-tasks-to-work-on": "/dev/setup/workflow/",
        "collaborating-with-others": "/dev/setup/workflow/",
        "submitting-a-pr": "/dev/setup/workflow/#submitting-a-pr",
        "pr-review-process": "/dev/setup/workflow/#pr-review-process",
        "rebasing": "/dev/setup/workflow/#rebasing",
        "dos": "/dev/setup/workflow/#dos",
        "donts": "/dev/setup/workflow/#donts",
    },
}

# Old pages merged into part of a new page: the old heading ids that the new
# page has too, so that a link to one of them goes straight to it.
SHARED_IDS = {
    "/roadmap/next": [
        "topological-naming-problem",
        "assembly-workbench",
        "material-system",
        "initial-user-experience",
    ],
    "/roadmap/rationale": [
        "why-build-a-roadmap",
        "why-now",
        "who-gets-to-writechange-it",
    ],
    "/codeformatting/Copyright-SPDX": [
        "placement",
        "license",
        "c",
        "python",
        "copyright",
        "person",
        "organization",
        "examples",
        "1-internal-c-source-file",
        "2-external-c-source-file",
        "3-mixed-python-licensing",
        "4-executable-python-script",
    ],
    "/codeformatting/Copyright-Headers": [
        "conditions",
        "statements",
        "license-text",
    ],
    "/technical/MajorRelease": [
        "announcement-preparation",
        "announcement-milestone",
        "final-feature-submission-stage",
        "pr-review-milestone",
        "pr-merge-phase",
        "release-candidates",
        "final-release",
        "release-announcement",
    ],
    "/technical/MinorRelease": [
        "creation-of-release-milestone",
        "create-a-backport-pr",
        "creating-the-minor-version-release",
    ],
}

# Paths that were never pages, handled only by 404.html: the start of the path
# -> its new path, or a whole URL elsewhere.
OTHER_PATHS = {
    "/images/": "/dev/design/branding/",
    "/images/guidelines.pdf": "/dev/design/branding/guidelines.pdf",
    "/images/guidelines-4.svg": "/dev/design/branding/guidelines.svg",
    "/images/logo_kit.zip": "https://fpa.freecad.org/images/logos/logo_kit.zip",
}

# Images kept as real files at their old paths, because an <img> elsewhere
# cannot follow a browser redirect.
KEPT_FILES = [
    "images/FreeCAD-symbol.svg",
    "images/FreeCAD-wordmark.svg",
]

RESOLVE_JS = """\
        // The new URL for an entry of the map ({{to, anchors}}) and the "#..."
        // of the link that was followed.
        function resolve(entry, hash) {{
            var target = entry.to;
            var id = "";
            try {{
                id = decodeURIComponent(hash.replace(/^#/, "")).toLowerCase();
            }} catch (e) {{
            }}
            if (id && entry.anchors && Object.prototype.hasOwnProperty.call(entry.anchors, id)) {{
                target = entry.anchors[id];
            }} else if (id && target.indexOf("#") < 0) {{
                target += hash;
            }}
            return /^https?:/.test(target) ? target : {site_js} + target;
        }}"""

REDIRECT_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>The FreeCAD Developers Handbook has moved</title>
<link rel="canonical" href="{url}">
<meta http-equiv="refresh" content="0; url={url}">
<script>
    (function () {{
{resolve_js}
        window.location.replace(resolve({entry_js}, window.location.hash));
    }})();
</script>
</head>
<body>
<p>The FreeCAD Developers Handbook has moved to <a href="{url}">{url}</a>.</p>
</body>
</html>
"""

NOT_FOUND_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>The FreeCAD Developers Handbook has moved</title>
<script>
    (function () {{
{resolve_js}
        var map = {map_js};
        // Path below {old_prefix}, without "index.html", ".html", ".md" or a
        // trailing slash.
        var path = window.location.pathname;
        try {{
            path = decodeURIComponent(path);
        }} catch (e) {{
        }}
        path = path
            .replace(/^{old_prefix_re}/i, "")
            .replace(/\\/index\\.(html|md)$/i, "")
            .replace(/\\.(html|md)$/i, "")
            .replace(/\\/+$/, "")
            .toLowerCase();
        var parts = path.split("/");
        var entry = {{"to": {home_js}}};
        for (var n = parts.length; n > 0; n--) {{
            var prefix = parts.slice(0, n).join("/");
            if (Object.prototype.hasOwnProperty.call(map, prefix)) {{
                entry = map[prefix];
                break;
            }}
        }}
        window.location.replace(resolve(entry, window.location.hash));
    }})();
</script>
<noscript><meta http-equiv="refresh" content="0; url={home_url}"></noscript>
</head>
<body>
<p>The FreeCAD Developers Handbook has moved to <a href="{home_url}">{home_url}</a>.</p>
</body>
</html>
"""


def redirect_file(old_path: str) -> Path:
    """The file in OUTPUT that GitHub Pages serves for an old path."""
    relative = old_path.lstrip("/")
    if old_path.endswith("/"):
        return OUTPUT / relative / "index.html"
    return OUTPUT / f"{relative}.html"


def lookup_key(old_path: str) -> str:
    """The form of an old path that the 404 page's script matches against."""
    return old_path.rstrip("/").lower()


def anchor_map(old_path: str) -> dict:
    """Old heading id -> new path, for the ids that need one."""
    base = URL_MAP[old_path].split("#")[0]
    anchors = {i: f"{base}#{i}" for i in SHARED_IDS.get(old_path, [])}
    anchors.update(MOVED_SECTIONS.get(old_path, {}))
    return anchors


def map_entry(old_path: str) -> dict:
    entry = {"to": URL_MAP[old_path]}
    anchors = anchor_map(old_path)
    if anchors:
        entry["anchors"] = anchors
    return entry


def resolve_js() -> str:
    return RESOLVE_JS.format(site_js=json.dumps(NEW_SITE))


def write_redirect(old_path: str) -> None:
    url = NEW_SITE + URL_MAP[old_path]
    page = REDIRECT_PAGE.format(
        url=html.escape(url),
        resolve_js=resolve_js(),
        entry_js=json.dumps(map_entry(old_path)),
    )
    target = redirect_file(old_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page, encoding="utf-8", newline="\n")


def write_not_found() -> None:
    lookup = {lookup_key(old): map_entry(old) for old in URL_MAP}
    lookup.update({lookup_key(old): {"to": new} for old, new in OTHER_PATHS.items()})
    page = NOT_FOUND_PAGE.format(
        resolve_js=resolve_js(),
        map_js=json.dumps(lookup, indent=4).replace("\n", "\n        "),
        old_prefix=OLD_PREFIX,
        old_prefix_re=re.escape(OLD_PREFIX).replace("/", "\\/"),
        home_js=json.dumps(NEW_HOME),
        home_url=html.escape(NEW_SITE + NEW_HOME),
    )
    (OUTPUT / "404.html").write_text(page, encoding="utf-8", newline="\n")


def copy_kept_files() -> None:
    for relative in KEPT_FILES:
        target = OUTPUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, target)


def generate() -> None:
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir()
    for old_path in URL_MAP:
        write_redirect(old_path)
    write_not_found()
    copy_kept_files()
    # Serve the files as they are, without a Jekyll build.
    (OUTPUT / ".nojekyll").touch()
    print(f"Wrote {len(URL_MAP)} redirect pages and {len(KEPT_FILES)} kept files to {OUTPUT}")


# --- Checking -------------------------------------------------------------


def heading_ids(markdown: str) -> list:
    """The ids of a Markdown file's headings, in order, as GitHub-style
    automatic ids. Both kramdown's GFM parser (the old site) and Hugo's
    Goldmark (the new site) make these."""
    ids = []
    seen = {}
    fence = None
    lines = markdown.splitlines()
    if lines and lines[0].strip() == "---":
        end = next((n for n in range(1, len(lines)) if lines[n].strip() == "---"), 0)
        lines = lines[end + 1:]
    for line in lines:
        stripped = line.strip()
        marker = re.match(r"(`{3,}|~{3,})", stripped)
        if marker:
            if fence is None:
                fence = marker.group(1)[0]
            elif stripped.startswith(fence * 3):
                fence = None
            continue
        if fence is not None:
            continue
        match = re.match(r"#{1,6}\s+(.*?)\s*#*\s*$", line)
        if not match:
            continue
        text = match.group(1)
        custom = re.search(r"\{\s*#([^\s}]+)[^}]*\}\s*$", text)
        if custom:
            ids.append(custom.group(1))
            continue
        text = re.sub(r"<[^>]+>", "", text)  # HTML tags
        text = re.sub(r"!?\[([^\]]*)\](\([^)]*\)|\[[^\]]*\])?", r"\1", text)  # links, images
        text = re.sub(r"[*`]|(?<!\w)_|_(?!\w)", "", text)  # emphasis, code
        slug = re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        ids.append(slug if count == 0 else f"{slug}-{count}")
    return ids


def old_source(old_path: str) -> Path:
    if old_path.endswith("/"):
        return ROOT / old_path.lstrip("/") / "index.md"
    return ROOT / f"{old_path.lstrip('/')}.md"


def new_source(website: Path, new_path: str):
    """The Markdown file of a new page, or None if there is none."""
    folder = website / "content" / "en" / new_path.split("#")[0].strip("/")
    for name in ("index.md", "_index.md"):
        if (folder / name).is_file():
            return folder / name
    return None


def check(website: Path) -> bool:
    problems = []
    notes = []

    def target_problem(new: str):
        if new.startswith("http"):
            return None
        path, _, anchor = new.partition("#")
        if not path.startswith(NEW_HOME):
            return f"{new}: not below {NEW_HOME}"
        if not path.endswith("/"):
            if anchor or not (website / "content" / "en" / path.lstrip("/")).is_file():
                return f"{new}: no such file"
            return None
        source = new_source(website, path)
        if source is None:
            return f"{new}: no such page"
        if anchor and anchor not in heading_ids(source.read_text(encoding="utf-8")):
            return f"{new}: no such anchor on {source.relative_to(website)}"
        return None

    pages = {old_source(old).resolve(): old for old in URL_MAP}
    for markdown in sorted(ROOT.rglob("*.md")):
        relative = markdown.relative_to(ROOT)
        if relative.parts[0] in {"docs", "tools", ".git"} or relative.name == "README.md":
            continue
        if markdown.resolve() not in pages:
            problems.append(f"{relative}: no entry in URL_MAP")

    keys = {}
    for old in list(URL_MAP) + list(OTHER_PATHS):
        key = lookup_key(old)
        if key in keys:
            problems.append(f"{old} and {keys[key]}: the same path to 404.html")
        keys[key] = old

    for old, new in list(URL_MAP.items()) + list(OTHER_PATHS.items()):
        if old in URL_MAP and not old_source(old).is_file():
            problems.append(f"{old}: no {old_source(old).relative_to(ROOT)}")
        problem = target_problem(new)
        if problem:
            problems.append(f"{old} -> {problem}")

    for old in URL_MAP:
        if not old_source(old).is_file():
            continue
        old_ids = heading_ids(old_source(old).read_text(encoding="utf-8"))
        anchors = anchor_map(old)
        for old_id in anchors:
            if old_id not in old_ids:
                problems.append(f"{old}#{old_id}: the old page has no such anchor")
        for new in anchors.values():
            problem = target_problem(new)
            if problem:
                problems.append(f"{old} -> {problem}")
        # Where each section of the old page lands, apart from its title.
        for old_id in old_ids[1:]:
            new = resolve(map_entry(old), old_id)
            shared = f"{new.split('#')[0]}#{old_id}"
            if new != shared and old_id not in anchors and not target_problem(shared):
                problems.append(f"{old}#{old_id}: the new page has it too; add it to SHARED_IDS")
            elif "#" not in new:
                notes.append(f"{old}#{old_id} -> {new} (top of the page)")
            elif target_problem(new):
                notes.append(f"{old}#{old_id} -> {new} (no such anchor: top of the page)")

    for note in notes:
        print(f"note: {note}")
    for problem in problems:
        print(f"error: {problem}")
    print(f"{len(problems)} errors, {len(notes)} sections that land at the top of a page")
    return not problems


def resolve(entry: dict, old_id: str) -> str:
    """The new path a link to an old page's "#old_id" reaches: the same rule
    as the redirect pages' script."""
    anchors = entry.get("anchors", {})
    if old_id in anchors:
        return anchors[old_id]
    if "#" in entry["to"]:
        return entry["to"]
    return f"{entry['to']}#{old_id}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", metavar="WEBSITE", type=Path,
                        help="check the map against a checkout of FreeCAD/Website, write nothing")
    args = parser.parse_args()
    if args.check:
        sys.exit(0 if check(args.check) else 1)
    generate()


if __name__ == "__main__":
    main()
