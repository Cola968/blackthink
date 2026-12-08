"""Test the configured Blackthink UCI binary before accepting online games."""
import os
import subprocess
from pathlib import Path


def check_engine(root):
    import chess
    import chess.engine
    import yaml

    root = Path(root).resolve()
    config = yaml.safe_load((root / "config.yml").read_text(encoding="utf-8-sig"))
    cfg = config["engine"]
    if cfg.get("protocol", "uci") != "uci":
        raise ValueError("Blackthink requires UCI")
    binary = (root / cfg["dir"] / cfg["name"]).resolve()
    if not binary.is_file():
        raise FileNotFoundError("Configured UCI executable missing")
    cwd = (root / (cfg.get("working_dir") or ".")).resolve()
    args = []
    if cfg.get("interpreter"):
        args = [cfg["interpreter"], *cfg.get("interpreter_options", [])]
    args.append(str(binary))
    args.extend(f"--{k}={v}" if v is not None else f"--{k}"
                for k, v in (cfg.get("engine_options") or {}).items())
    # An offline engine never needs the Lichess credential.
    env = {k: v for k, v in os.environ.items() if k != "LICHESS_BOT_TOKEN"}
    engine = chess.engine.SimpleEngine.popen_uci(args, timeout=8, cwd=cwd, env=env,
                                                stderr=subprocess.DEVNULL)
    try:
        options = {k: v for k, v in (cfg.get("uci_options") or {}).items()
                   if k != "go_commands" and not chess.engine.Option(k, "", None, None, None, None).is_managed()}
        engine.configure(options)
        engine.ping()
        # Exercise both sides, with the same engine and configuration.
        boards = [chess.Board(), chess.Board()]
        boards[1].push_uci("e2e4")
        for board in boards:
            result = engine.play(board, chess.engine.Limit(time=0.10), game=object())
            if result.move not in board.legal_moves:
                raise RuntimeError("Engine failed to return a legal move")
        engine.quit()
    finally:
        engine.close()
