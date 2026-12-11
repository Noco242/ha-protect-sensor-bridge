"""Die Dashboard-Beispiele passen zu den Entitätsnamen der Integration und zur README."""
import json
import pathlib

import yaml
from homeassistant.util import slugify

ROOT = pathlib.Path(__file__).resolve().parents[1]
INTEGRATION = ROOT / "custom_components/protect_sensor_bridge"

# Welche Entität aus welchem Übersetzungsschlüssel stammt
KEYS = {"air_quality_rating", "co2", "pm2p5", "voc", "temperature", "humidity"}
EXAMPLES = {"en": ("office", "README.md"), "de": ("buro", "README.de.md")}


def _entities(node: object) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "entity" and isinstance(value, str):
                found.add(value)
            found |= _entities(value)
    elif isinstance(node, list):
        for item in node:
            found |= _entities(item)
    return found


def test_dashboard_examples_match_entity_names() -> None:
    for lang, (device, readme) in EXAMPLES.items():
        path = ROOT / f"examples/dashboard_air_quality.{lang}.yaml"
        card = yaml.safe_load(path.read_text(encoding="utf-8"))
        names = json.loads((INTEGRATION / f"translations/{lang}.json").read_text(encoding="utf-8"))
        expected = {
            f"sensor.{device}_{slugify(names['entity']['sensor'][key]['name'])}" for key in KEYS
        }
        assert _entities(card) == expected, lang
        # Der Hinweis nutzt die Zustände der Ampel
        assert "state: poor" in path.read_text(encoding="utf-8")
        # README enthält genau diese Karte
        text = path.read_text(encoding="utf-8")
        body = text[text.index("type: vertical-stack"):].rstrip()
        assert body in (ROOT / readme).read_text(encoding="utf-8"), readme
