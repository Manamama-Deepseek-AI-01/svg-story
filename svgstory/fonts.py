"""Locate the bundled OFL fonts, wherever the toolkit lives.

Episodes used to sit inside the toolkit and resolved `fonts/` from the current
working directory. Now that they can live anywhere, the toolkit answers the
question instead:

    from svgstory.fonts import ROUNDED, CHALK

Resolution order: `$SVGSTORY_FONTS`, then `fonts/` next to the package (the
source tree layout), then `fonts/` inside the package (a built wheel), then
`fonts/` under the current directory.
"""
import os
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def font_dir() -> Path:
    for cand in (os.environ.get("SVGSTORY_FONTS"), _HERE.parent / "fonts",
                 _HERE / "fonts", Path.cwd() / "fonts"):
        if cand and Path(cand).is_dir():
            return Path(cand)
    raise FileNotFoundError(
        "no font directory found: put the OFL fonts in fonts/ next to the package "
        "or point SVGSTORY_FONTS at them")


FONT_DIR = font_dir()
ROUNDED = str(FONT_DIR / "VarelaRound-Regular.ttf")
CHALK = str(FONT_DIR / "ComicNeue-Bold.ttf")
