"""The Studio's Style presets: writing guidance for the AI that rewrites a render part, shipped with the pack.

ng/director_presets.json maps a name to its guidance text. These are Director-only on purpose: the Garage catalog
(QwenVL-Mod) is for nodes that generate whole prompts; a part gets its format from the part writer's own rules, so a
preset here only says what the writing should dwell on.
"""
import json
import os

_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "director_presets.json")


def _presets():
    try:
        data = json.loads(open(_FILE, encoding="utf-8").read())
    except (OSError, ValueError):
        return {}
    return {name: text for name, text in data.items() if isinstance(name, str) and isinstance(text, str)}


def names():
    return list(_presets())


def text(name):
    return _presets().get(name, "")
