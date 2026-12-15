"""Shared navigation IDs and compact captions for the release and display builder."""
import json
from pathlib import Path


CONFIG = Path(__file__).resolve().parents[3] / "config"
WAYPOINT = 167
LABELS = 173
RESERVED = {0, 146, 147, 148, 149}


def read_table(path):
    def entries(items):
        result = {}
        for key, value in items:
            if not key.isascii() or not key.isdecimal() or str(int(key)) != key or int(key) in result:
                raise ValueError(f"{path}: invalid or duplicate ID {key!r}")
            result[int(key)] = value
        return result

    data = json.loads(path.read_bytes(), object_pairs_hook=entries)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected an ID mapping")
    return data


def labels(locale=None, config=CONFIG):
    """A translation may override just a few names. Missing entries use zhCN."""
    files = [config / "locales/zhCN.json"]
    if locale is not None:
        files.append(Path(locale))
    names = [""] * LABELS
    for path in files:
        for key, value in read_table(path).items():
            if key in RESERVED or key >= LABELS or not isinstance(value, str) or not (
                    value.strip() == value and 1 <= len(value) <= 4 and value.isprintable()):
                raise ValueError(f"{path}: invalid label {key} = {value!r}")
            names[key] = value
    if len(set("".join(names))) > 256:
        raise ValueError("Navigation font supports at most 256 unique characters")
    return names
