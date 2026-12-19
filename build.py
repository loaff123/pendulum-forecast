"""Build only the offline site from the checked-in numerical cache. Python 3.11+."""
from pathlib import Path
import json
import math
import shutil

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
OUT = ROOT / "dist"


def build():
    bundle = json.loads((WEB / "trajectories.json").read_text(encoding="utf-8"))
    if bundle["time"] != [i / 100 for i in range(6000)] or len(bundle["trials"]) != 3:
        raise ValueError("Expected three time-aligned 60 second trials")
    for trial in bundle["trials"]:
        for field in ("measured", "none", "linear", "quadratic"):
            if len(trial[field]) != 6000 or not all(map(math.isfinite, trial[field])):
                raise ValueError(f"Invalid cached series {field}")
    # An allowlist prevents unrelated files from entering a Pages artifact.
    files = ["index.html", "style.css", "mark.svg", "app.js", "plots.js",
             "fonts/dm-sans.woff2", "fonts/newsreader.woff2", "fonts/newsreader-italic.woff2",
             "fonts/dm-sans-OFL.txt", "fonts/newsreader-OFL.txt"]
    targets = {*files, ".nojekyll", "trajectories.js", "DATA-LICENSE.txt", "NOTICE.txt"}
    if OUT.is_symlink() or any(p.is_symlink() or (p.is_file() and str(p.relative_to(OUT)) not in targets)
                               for p in OUT.rglob("*")):
        raise ValueError("Unexpected dist contents. Use a clean output directory.")
    (OUT / "fonts").mkdir(parents=True, exist_ok=True)
    (OUT / ".nojekyll").write_bytes(b"")
    for name in files:
        shutil.copyfile(WEB / name, OUT / name)
    shutil.copyfile(ROOT / "data/LICENSE", OUT / "DATA-LICENSE.txt")
    shutil.copyfile(ROOT / "NOTICE", OUT / "NOTICE.txt")
    # A classic script also works directly from an extracted ZIP under file://.
    payload = json.dumps(bundle, allow_nan=False, separators=(",", ":"))
    (OUT / "trajectories.js").write_text(
        "// Derived from Xu et al. See NOTICE.txt and DATA-LICENSE.txt.\n"
        f"const trajectories = {payload};\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    build()
