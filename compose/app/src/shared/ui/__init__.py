"""shared/ui: the stylesheet and browser script."""
import os

_HERE = os.path.dirname(__file__)
STYLE = open(os.path.join(_HERE, "style.css"), encoding="utf-8").read()
SCRIPT = open(os.path.join(_HERE, "app.js"), encoding="utf-8").read()
