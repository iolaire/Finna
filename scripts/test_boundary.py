"""Boundary test: the Ember core must never import the mapping renderer.

Core (hackathon substance): sanitize_input, openai-with-trace, compile_cache,
geo-agnostic prompt/schema. Renderer: assemble_overpass, validate_overpass,
build_geojson, geo_lookup. api/main.py is the orchestrator (may use both).

Usage: .venv/bin/python scripts/test_boundary.py  (exit 0 = boundary holds)
"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = {"sanitize_input", "openai-with-trace", "compile_cache", "disambiguate"}
RENDERER = {"assemble_overpass", "validate_overpass", "build_geojson", "build_gpx", "geo_lookup", "geonames_data", "ambiguity"}
ORCHESTRATOR = {"api/main"}


def module_of(path):
    rel = path.relative_to(ROOT).with_suffix("")
    return ".".join(rel.parts).replace("-", "_")


def imports_of(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    return mods


def main():
    files = list((ROOT / "scripts").glob("*.py")) + list((ROOT / "api").glob("*.py"))
    violations = []
    for f in files:
        name = module_of(f)
        base = name.split(".")[-1]
        imps = imports_of(f)
        norm = {i.replace("-", "_") for i in imps}
        if base in {c.replace("-", "_") for c in CORE}:
            bad = norm & {r.replace("-", "_") for r in RENDERER}
            if bad:
                violations.append("%s imports renderer: %s" % (name, sorted(bad)))
    if violations:
        print("BOUNDARY VIOLATIONS:")
        for v in violations:
            print(" -", v)
        return 1
    print("boundary holds: %d files checked, core imports no renderer modules" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
