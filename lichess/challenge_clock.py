"""Local, offline adjustment for all supported real-time Standard clocks.

Widen incoming real-time challenge filters across the supported clock range.
No API requests, token output, engine settings or matchmaking changes.
"""
import os
from pathlib import Path
import stat
import tempfile


def widen_challenge(config):
    if not isinstance(config, dict) or not isinstance(config.get("challenge"), dict):
        raise ValueError("Expected a challenge mapping in the local config")
    challenge = config["challenge"]
    changed = []
    # Official Lichess limits: 0–10800 seconds base, 0–180 seconds increment.
    for key, target, default, widen in (
        ("min_base", 0, 0, min), ("max_base", 10800, 1800, max),
        ("min_increment", 0, 0, min), ("max_increment", 180, 20, max),
    ):
        value = challenge.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not value >= 0:
            raise ValueError("Invalid existing challenge clock filter")
        new = widen(value, target)
        if key not in challenge or value != new:
            challenge[key] = new
            changed.append(key)
    for key, required, default in (
        ("time_controls", ("bullet", "blitz", "rapid", "classical"), ["bullet", "blitz", "rapid", "classical"]),
        ("modes", ("casual", "rated"), ["casual", "rated"]),
    ):
        values = challenge.get(key, default)
        if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
            raise ValueError("Invalid existing challenge list")
        missing = [value for value in required if value not in values]
        if key not in challenge or missing:
            challenge[key] = [*values, *missing]
            changed.append(key)
    # Some versions additionally reject zero-increment bullet challenges from bots.
    if "bullet_requires_increment" in challenge:
        if not isinstance(challenge["bullet_requires_increment"], bool):
            raise ValueError("Invalid bullet increment policy")
        if challenge["bullet_requires_increment"]:
            challenge["bullet_requires_increment"] = False
            changed.append("bullet_requires_increment")
    return changed


def update_config(path):
    # PyYAML is already an official lichess-bot dependency; no new installation.
    import yaml

    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("Expected the existing regular local config.yml")
    config = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    changed = widen_challenge(config)
    if not changed:
        return changed
    # Preserve the other config values, never log them. Atomic replacement;
    # no persistent backup containing potentially sensitive fields.
    formatted = yaml.safe_dump(config, sort_keys=False, allow_unicode=True)
    if yaml.safe_load(formatted) != config:
        raise ValueError("Config serialization changed values")
    fd, name = tempfile.mkstemp(prefix=".challenge-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(formatted)
            stream.flush()
            os.fsync(stream.fileno())
        if os.name != "nt":
            os.chmod(name, stat.S_IMODE(path.stat().st_mode))
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
    return changed
