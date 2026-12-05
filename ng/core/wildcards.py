"""TagForge-style __wildcard__ expansion for the Director's own text fields.

The interactive plan panel ("Make H3 prompt") never executes the graph, so an upstream Wildcard Processor node's
output cannot reach the texts it composes. Expansion therefore happens where the context is built (context.py),
covering both the panel and a run with the same result. When the ComfyUI-TagForge pack is installed its own loader
does the work, so syntax and wildcard directories stay identical; otherwise a compatible minimal engine scans
custom_nodes/*/wildcards plus models/wildcards itself.
"""
import fnmatch
import hashlib
import os
import random
import re
import sys
from pathlib import Path

QUANTIFIER_RE = re.compile(r"(\d+)#__([\w.\-+/*\\]+?)__")
OPTION_RE = re.compile(r"(?<!\\)\{((?:[^{}]|(?<=\\)[{}])*?)(?<!\\)\}")
WILDCARD_RE = re.compile(r"__([\w.\-+/*\\]+?)__")
MAX_PASSES = 100


def _tagforge_process(text, seed):
    """Route through TagForge's WildcardLoader when that pack is loaded — same dirs, same syntax, zero duplication."""
    module = sys.modules.get("ComfyUI-TagForge.py.wildcards")
    loader = getattr(module, "WildcardLoader", None) if module else None
    if loader is None:
        return None
    try:
        return loader.process(text, seed=seed)
    except Exception:
        return None


def _wildcard_dirs():
    roots = []
    custom_nodes = Path(__file__).resolve().parents[3]
    for child in sorted(custom_nodes.iterdir()) if custom_nodes.is_dir() else []:
        candidate = child / "wildcards"
        if candidate.is_dir():
            roots.append(candidate)
    models_dir = custom_nodes.parent / "models" / "wildcards"
    if models_dir.is_dir():
        roots.append(models_dir)
    try:
        import folder_paths
        roots.extend(Path(p) for p in folder_paths.get_folder_paths("wildcards"))
    except Exception:
        pass
    seen, result = set(), []
    for path in roots:
        resolved = str(path.resolve())
        if resolved not in seen:
            seen.add(resolved)
            result.append(Path(resolved))
    return result


def _normalize(key):
    return key.replace("\\", "/").replace(" ", "-").lower()


def _load_keys(directories):
    keys = {}
    try:
        import yaml
    except ImportError:
        yaml = None

    def absorb(prefix, data):
        if isinstance(data, dict):
            for name, value in data.items():
                absorb(f"{prefix}/{name}" if prefix else str(name), value)
        elif isinstance(data, list) and prefix:
            keys.setdefault(_normalize(prefix), []).extend(str(item) for item in data)
        elif isinstance(data, (str, int, float)) and prefix:
            keys.setdefault(_normalize(prefix), []).append(str(data))

    for directory in directories:
        for root, _, filenames in os.walk(directory):
            for filename in sorted(filenames):
                path = Path(root) / filename
                suffix = path.suffix.lower()
                key = _normalize(str(path.relative_to(directory).with_suffix("")))
                if suffix == ".txt":
                    try:
                        options = [line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
                                   if line.strip() and not line.strip().startswith("#")]
                    except OSError:
                        continue
                    keys.setdefault(key, []).extend(options)
                elif suffix in (".yaml", ".yml") and yaml is not None:
                    try:
                        data = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace"))
                    except Exception:
                        continue
                    absorb("", data)
    return keys


def _pick(options, rng):
    weights, clean = [], []
    for option in options:
        value = str(option)
        head, sep, tail = value.partition("::")
        if sep:
            try:
                weight = max(0.0, float(head.strip()))
            except ValueError:
                weight, tail = 1.0, value
        else:
            weight, tail = 1.0, value
        weights.append(weight)
        clean.append(tail)
    if sum(weights) <= 0:
        weights = [1.0] * len(clean)
    return rng.choices(clean, weights=weights, k=1)[0]


def _options_for(key, keys):
    values = keys.get(key)
    if values is not None:
        return values
    merged = []
    if "*" in key:
        for name, values in keys.items():
            if fnmatch.fnmatchcase(name, key):
                merged.extend(values)
    elif "/" not in key:
        for name, values in keys.items():
            if name == key or name.endswith("/" + key) or name.startswith(key + "/") or "/" + key + "/" in name:
                merged.extend(values)
    return merged


def _local_process(text, seed):
    keys = _load_keys(_wildcard_dirs())
    rng = random.Random(seed)
    for _ in range(MAX_PASSES):
        original = text
        text = QUANTIFIER_RE.sub(lambda m: " ".join("__%s__" % m.group(2) for _ in range(int(m.group(1)))), text)
        text = OPTION_RE.sub(lambda m: _pick(m.group(1).split("|"), rng), text)
        replaced = 0
        for match in list(WILDCARD_RE.finditer(text)):
            options = _options_for(_normalize(match.group(1)), keys)
            if options:
                text = text.replace(match.group(0), _pick(options, rng), 1)
                replaced += 1
        if not replaced and text == original:
            break
    return text.replace(r"\{", "{").replace(r"\}", "}")


def expand(text, seed=None):
    """The text with __wildcards__ and {a|b} groups resolved, or itself unchanged when it carries none."""
    if not text or ("__" not in text and not ("{" in text and "|" in text)):
        return text or ""
    resolved = _tagforge_process(text, seed)
    if resolved is not None:
        return resolved
    return _local_process("\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#")), seed)


def context_seed(*texts):
    """A stable seed from the raw texts: identical plans roll identical wildcards, so the panel preview and the
    run expand the same way. Edit any field and the roll changes with it."""
    return int(hashlib.sha1("\x1f".join(text or "" for text in texts).encode("utf-8")).hexdigest()[:15], 16)
