# <img src="images/FreeCAD-symbol.svg" style="width:10%;" /> Developers Handbook (archived)

**The Developers Handbook has moved to the FreeCAD website: https://www.freecad.org/dev/**

This repository is archived and kept read-only for its history. It held the handbook from 2023-03-27 until 2026-12-02, when the content moved to the website (see [FreeCAD/Website#17](https://github.com/FreeCAD/Website/issues/17)).

To suggest a change or report a problem, use [FreeCAD/Website](https://github.com/FreeCAD/Website). The handbook's pages are in `content/en/dev/` there.

## Old links

Links to the old site at `https://freecad.github.io/DevelopersHandbook/` still work: each old page redirects to its new place on the website, including links to a section of a page that has since been merged into, or split across, other pages.

GitHub Pages builds from the root of `main`. The original Markdown files supply the old page paths. The Jekyll layout serves the matching redirect from `docs/` for each page. Other paths use the custom 404 redirect.

The page and section mappings live in `tools/make_redirects.py`. Run `python3 tools/make_redirects.py` after changing them. To check the destinations against a checkout of the website, run `python3 tools/make_redirects.py --check path/to/Website`.
