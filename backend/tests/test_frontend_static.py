"""
Static checks on the frontend bundle (no browser needed).

    python tests/test_frontend_static.py

* index.html loads data.js, app.js and views.js exactly once each, in that order
* optional layer scripts (assets/js/) load only before data.js; the only dynamic script
  load allowed is fx.js lazily loading the fixed, same-origin assets/js/atlas3d.js
* the app boots from exactly one place, behind a re-entry guard
* no third-party <script> (vendored libraries live in assets/vendor/)
* every JS file parses (node --check, when Node.js is available)
* no secrets or private keys are embedded in the frontend
"""
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
JS = {n: (ROOT / n).read_text(encoding="utf-8") for n in ("data.js", "app.js", "views.js")}
LAYER = {n: (ROOT / n).read_text(encoding="utf-8") for n in ("assets/js/fx.js", "assets/js/atlas3d.js")}


def main():
    srcs = re.findall(r'<script\s+[^>]*src="([^"?]+)(?:\?[^"]*)?"', HTML)
    assert not [s for s in srcs if s.startswith(("http:", "https:", "//"))], f"third-party script: {srcs}"
    vendor = [s for s in srcs if s.startswith("assets/vendor/")]
    layer = [s for s in srcs if s.startswith("assets/js/")]
    assert layer == ["assets/js/fx.js"], layer
    assert srcs.index("assets/js/fx.js") < srcs.index("data.js"), "the effects layer must load before the app"
    app_scripts = [s for s in srcs if s not in vendor and s not in layer]
    assert app_scripts == ["data.js", "app.js", "views.js"], app_scripts
    for v in layer:
        assert (ROOT / v).is_file(), f"missing layer file {v}"
    for v in vendor:
        assert (ROOT / v).is_file(), f"missing vendored file {v}"
    assert not [s for s in srcs if "pdf" in s or "mammoth" in s], "unused client-side parsers must not be loaded"
    for s in srcs:
        assert srcs.count(s) == 1, f"{s} is loaded {srcs.count(s)} times"
    assert not re.search(r"createElement\(\s*['\"]script['\"]\s*\)", "".join(JS.values()) + LAYER["assets/js/atlas3d.js"]), "dynamic script injection"
    # fx.js may inject exactly one script: the fixed same-origin 3D module
    fx = LAYER["assets/js/fx.js"]
    assert len(re.findall(r"createElement\(\s*['\"]script['\"]\s*\)", fx)) == 1, "fx.js: unexpected script injection"
    assert re.findall(r'loadScript\(\s*"([^"]+)"', fx) == ["assets/js/atlas3d.js?v=1"], "fx.js may only load assets/js/atlas3d.js"

    calls = [(n, m.start()) for n, src in JS.items() for m in re.finditer(r"^\s*initApp\(\);", src, re.M)]
    assert len(calls) == 1 and calls[0][0] == "views.js", calls
    assert "window.__careerAtlasBooted" in JS["views.js"], "boot guard missing"
    guard = JS["views.js"].index("if (!window.__careerAtlasBooted)")
    assert guard < calls[0][1], "initApp() must run inside the boot guard"
    assert JS["app.js"].count("async function initApp(") == 1

    node = shutil.which("node")
    if node:
        for n in [*JS, *LAYER]:
            r = subprocess.run([node, "--check", str(ROOT / n)], capture_output=True, text=True)
            assert r.returncode == 0, f"{n}: {r.stderr}"
    else:
        print("SKIP node --check (Node.js not installed)")

    secret_patterns = [r"sk-[A-Za-z0-9]{20,}", r"AIza[0-9A-Za-z_\-]{30,}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
                       r"postgres(?:ql)?://[^\s\"'`]+:[^\s\"'`@]+@", r"R2_SECRET_ACCESS_KEY\s*[:=]\s*['\"][^'\"]+"]
    for n, src in {**JS, **LAYER, "index.html": HTML}.items():
        for pat in secret_patterns:
            assert not re.search(pat, src), f"possible secret in {n}: {pat}"
    print("ALL_FRONTEND_STATIC_TESTS_PASSED")


if __name__ == "__main__":
    main()
