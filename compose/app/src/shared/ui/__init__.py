"""shared/ui: the stylesheet, the browser scripts and the animated scene."""
import os

_HERE = os.path.dirname(__file__)


def _read(name):
    with open(os.path.join(_HERE, name), encoding="utf-8") as f:
        return f.read()


STYLE = _read("style.css")
SCRIPT = _read("app.js") + _read("scene.js")            # served together as /static/app.js
SCENE = "<canvas class='scene' aria-hidden='true'></canvas>"    # adding it makes the page split-screen
STRIP = "<canvas class='strip' aria-hidden='true'></canvas>"    # the same scene as a wide banner
