#!/usr/bin/env python3
"""Configure the existing official lichess-bot; never makes HTTP requests."""
import argparse
import copy
import os
from pathlib import Path
import tempfile
import yaml

CHALLENGE = dict(concurrency=4, games_reserved_for_humans=1,
                 preference="human", accept_bot=True, only_bot=False,
                 variants=["standard"], time_controls=["bullet", "blitz", "rapid", "classical"],
                 modes=["casual", "rated"], min_base=0,
                 max_simultaneous_games_per_user=1)
MATCHMAKING = dict(allow_matchmaking=True, allow_during_games=True,
                   challenge_variant="standard", challenge_timeout=2,
                   challenge_initial_time=[180], challenge_increment=[2],
                   challenge_mode="rated", rating_preference="none",
                   challenge_filter="coarse", include_challenge_block_list=True)

def configure(config, schema):
    result = copy.deepcopy(config)
    for section, patch in (("challenge", CHALLENGE), ("matchmaking", MATCHMAKING)):
        if not isinstance(result.get(section), dict):
            raise ValueError("Missing config section")
        if not isinstance(schema.get(section), dict) or not patch.keys() <= schema[section].keys():
            raise ValueError("Installed client does not support requested settings")
        result[section].update(patch)
    if result["matchmaking"].get("overrides") or result["matchmaking"].get("challenge_days"):
        raise ValueError("Review existing override or correspondence configuration")
    if result["challenge"].get("allow_list"):
        raise ValueError("Review existing exclusive allow list; it may prevent human challenges")
    if result["challenge"].get("max_base", 1800) < 180 or result["challenge"].get("max_increment", 20) < 2:
        raise ValueError("Local time limits conflict with 3+2")
    if result["challenge"].get("min_increment", 0) > 2:
        raise ValueError("Local increment limit conflicts with 3+2")
    engine = result.get("engine")
    if not isinstance(engine, dict) or engine.get("protocol", "uci") != "uci":
        raise ValueError("Expected existing UCI engine")
    options = engine.get("uci_options")
    if not isinstance(options, dict):
        raise ValueError("Expected existing UCI options")
    for key in list(options):
        if key.casefold() == "threads":
            del options[key]
    options["Threads"] = 1
    return result

def read_yaml(path):
    with path.open(encoding="utf-8-sig") as file:
        return yaml.safe_load(file)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--schema", type=Path, required=True, help="config.yml.default from installed client")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--bot-stopped", action="store_true", help="Confirm no active games and existing client safely stopped")
    parser.add_argument("--backup-dir", type=Path)
    args = parser.parse_args()
    try:
        path = args.config.resolve(strict=True)
        original = read_yaml(path)
        updated = configure(original, read_yaml(args.schema))
        if not args.apply:
            print("Already configured." if updated == original else "Dry run passed; local configuration changes required.")
            return 0
        if not args.bot_stopped or args.backup_dir is None:
            raise ValueError("Stop after games finish and specify private backup")
        dest = args.backup_dir.resolve(strict=True)
        if not dest.is_dir() or any((p / ".git").exists() for p in (dest, *dest.parents)):
            raise ValueError("Backup must be outside a git checkout")
        if updated == original:
            print("Already configured. No file changed.")
            return 0
        fd, backup = tempfile.mkstemp(prefix="config-private-", suffix=".yml", dir=dest)
        with os.fdopen(fd, "wb") as file:
            file.write(path.read_bytes())
            file.flush()
            os.fsync(file.fileno())
        fd, tmp = tempfile.mkstemp(prefix=".autoplay-", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                yaml.safe_dump(updated, file, sort_keys=False, allow_unicode=True)
                file.flush()
                os.fsync(file.fileno())
            os.replace(tmp, path)
        finally:
            Path(tmp).unlink(missing_ok=True)
        print("Autoplay configured. Start only the existing supervisor.")
        return 0
    except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError):
        # Do not expose credentials or source YAML in diagnostics.
        print("Configuration rejected. Review schema, restrictions, backup and stopped-client confirmation.")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
