"""Regression tests for the N4 supervisor's read-only --check-only / --dry-run modes.

Every test runs against a disposable fixture workspace selected through the
supported environment overrides; the real campaign is never touched. The tests
prove that neither mode acquires a lock, writes a file or launches a process.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SUPERVISOR = Path(__file__).resolve().parents[1] / "automation" / "resume-and-launch-n4.py"
TOOL_MODULES = ("n4_boost_plan", "n4_boost_execute", "audit_wdl_pack", "n4_make_recipes", "sprt")
GATES = ("D1_pack_verified_no_split_overlap", "D2_no_opening_position_in_train", "D3_labels_sane",
         "D4_weak_buckets_reported_not_failed", "D5_no_duplicates", "D6_side_to_move_balance")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, text: str | bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    return path


def _json(path: Path, obj) -> Path:
    return _write(path, json.dumps(obj, sort_keys=True, indent=2) + "\n")


def build_fixture(root: Path, *, gates_pass: bool = True, trained: bool = True) -> dict[str, Path]:
    ws = root / "workspace"
    campaign = ws / "campaign"
    repo = ws / "repo"
    tools = repo / "tools"
    for name in TOOL_MODULES:
        _write(tools / f"{name}.py", f"MARKER = 'pinned-{name}'\ndef engine_preflight(*a):\n    raise AssertionError('called')\n")
    _write(tools / "n4_night_train.py", "raise SystemExit('fixture runner must never run')\n")
    _write(ws / "pytorch-v05-cu132" / "Scripts" / "python.exe", b"")
    engine = _write(ws / "n4-fastgen-ryzen-2026-12-09" / "branch-builds" / "candidate-v5" / "blackthink.exe", b"engine")
    _write(ws / "blackthink-n4-production-2026-12-09" / "inputs" / "N3-best-verified.bnn", b"n3")
    for dll in ("libc++.dll", "libunwind.dll"):
        _write(ws / "llvm-mingw-20261202-ucrt-x86_64" / "bin" / dll, dll.encode())
        _write(engine.parent / dll, dll.encode())
    _write(campaign / "automation" / "README", "fixture")
    final = campaign / "d2clean-v1"
    rows = {"train": 24_000_000, "validation": 1_000_000}
    manifest = _json(final / "pack" / "manifest.json", {"label_source": "own", "rows": rows})
    _json(final / "dataqc.json", {"all_gates_pass": gates_pass, "label_source": "own",
                                  "gates": {g: (gates_pass or g != "D3_labels_sane") for g in GATES}})
    _write(final / "dataqc.md", f"all gates pass: **{gates_pass}**\n")
    _json(final / "sanity.json", {"ok": True, "problems": []})
    _json(final / "campaign-complete.json", {"packed_positions": sum(rows.values()), "completed_utc": "2026-12-10T00:00:00Z"})
    out = campaign / "milestones" / "25m-final" / "n4-night-run-2026-12-10-runtime-fix"
    plan_files = {"n4_night_train.py": str(tools / "n4_night_train.py"), "pack_manifest": str(manifest)}
    _json(out / "night-plan.json", {"files": plan_files, "sha256": {k: _sha(Path(v)) for k, v in plan_files.items()}})
    if trained:
        net = _write(out / "training" / "A2-mat-h256-scratch.bnn", b"net")
        _json(out / "training" / "n3-run-report.json", {"net_sha256": _sha(net)})
    return {"workspace": ws, "campaign": campaign, "repo": repo, "tools": tools, "out": out}


def snapshot(root: Path) -> dict[str, tuple[int, str]]:
    return {str(p.relative_to(root)): (p.stat().st_mtime_ns, _sha(p) if p.is_file() else "<dir>")
            for p in sorted(root.rglob("*"))}


class SupervisorModeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="n4-supervisor-modes-")
        self.root = Path(self._tmp.name)
        self._saved_path = list(sys.path)
        self._saved_modules = {name: sys.modules.get(name) for name in TOOL_MODULES}
        self._saved_bytecode = sys.dont_write_bytecode

    def tearDown(self):
        sys.path[:] = self._saved_path
        for name, module in self._saved_modules.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
        sys.dont_write_bytecode = self._saved_bytecode
        self._tmp.cleanup()

    def load(self, fixture: dict[str, Path]):
        for name in TOOL_MODULES:
            sys.modules.pop(name, None)
        env = {"BLACKTHINK_WORKSPACE": str(fixture["workspace"]),
               "BLACKTHINK_N4_CAMPAIGN_ROOT": str(fixture["campaign"]),
               "BLACKTHINK_REPO_ROOT": str(fixture["repo"]),
               "BLACKTHINK_PINNED_TOOLS": str(fixture["tools"])}
        with mock.patch.dict(os.environ, env):
            spec = importlib.util.spec_from_file_location(f"n4_supervisor_under_test_{id(self)}", SUPERVISOR)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        return module

    @contextlib.contextmanager
    def no_side_effects(self, module):
        """Fail the test on any process launch, lock acquisition or supervisor log write."""
        def forbidden(name):
            def _raise(*args, **kwargs):
                raise AssertionError(f"read-only mode called {name}")
            return _raise
        patches = [mock.patch.object(subprocess, n, forbidden(f"subprocess.{n}"))
                   for n in ("run", "Popen", "call", "check_call", "check_output")]
        patches += [mock.patch.object(os, "system", forbidden("os.system")),
                    mock.patch.object(module, "acquire_lock", forbidden("acquire_lock")),
                    mock.patch.object(module, "log", forbidden("log")),
                    mock.patch.object(module.time, "sleep", forbidden("time.sleep"))]
        if hasattr(os, "startfile"):
            patches.append(mock.patch.object(os, "startfile", forbidden("os.startfile")))
        with contextlib.ExitStack() as stack:
            for p in patches:
                stack.enter_context(p)
            yield

    def run_main(self, module, argv):
        before = snapshot(self.root)
        stdout = io.StringIO()
        with self.no_side_effects(module), contextlib.redirect_stdout(stdout):
            code = module.main(argv)
        self.assertEqual(snapshot(self.root), before, "read-only mode changed the filesystem")
        return code, stdout.getvalue()

    def test_paths_resolve_from_overrides(self):
        fx = build_fixture(self.root)
        sup = self.load(fx)
        self.assertEqual(sup.ROOT, fx["campaign"].resolve())
        self.assertEqual(sup.TOOLS, fx["tools"].resolve())
        self.assertEqual(sup.ENGINE.parent.parent.parent.parent, fx["workspace"].resolve())
        self.assertEqual(sys.path[0], str(sup.TOOLS))

    def test_check_only_passes_without_side_effects(self):
        sup = self.load(build_fixture(self.root))
        code, out = self.run_main(sup, ["--check-only"])
        self.assertEqual(code, 0, out)
        self.assertIn("CHECK_ONLY_PASSED", out)
        self.assertIn("verified complete; runner will skip retraining", out)
        self.assertTrue(sys.dont_write_bytecode)

    def test_check_only_fails_closed_on_gate_failure(self):
        sup = self.load(build_fixture(self.root, gates_pass=False))
        code, out = self.run_main(sup, ["--check-only"])
        self.assertEqual(code, 1)
        self.assertIn("D1-D6/N3-sanity gate", out)
        self.assertIn("CHECK_ONLY_FAILED", out)

    def test_check_only_detects_changed_frozen_input(self):
        fx = build_fixture(self.root)
        _write(fx["tools"] / "n4_night_train.py", "# tampered\n")
        sup = self.load(fx)
        code, out = self.run_main(sup, ["--check-only"])
        self.assertEqual(code, 1)
        self.assertIn("frozen night-plan input changed: n4_night_train.py", out)

    def test_check_only_reports_missing_runtime(self):
        fx = build_fixture(self.root)
        (fx["workspace"] / "llvm-mingw-20261202-ucrt-x86_64" / "bin" / "libunwind.dll").unlink()
        sup = self.load(fx)
        code, out = self.run_main(sup, ["--check-only"])
        self.assertEqual(code, 1)
        self.assertIn("pinned compiler runtime missing", out)

    def test_dry_run_lists_plan_without_side_effects(self):
        sup = self.load(build_fixture(self.root, trained=False))
        code, out = self.run_main(sup, ["--dry-run"])
        self.assertEqual(code, 0, out)
        self.assertIn("DRY_RUN_COMPLETE; nothing was executed", out)
        self.assertIn("N4 H256 QAT", out)
        self.assertIn("SPRT vs N3 mode=3plus003", out)

    def test_dry_run_reports_skip_when_training_complete(self):
        sup = self.load(build_fixture(self.root))
        code, out = self.run_main(sup, ["--dry-run"])
        self.assertEqual(code, 0, out)
        self.assertIn("verified completed run detected, no retraining", out)

    def test_dry_run_reports_derivation_when_marker_absent(self):
        fx = build_fixture(self.root)
        (fx["campaign"] / "d2clean-v1" / "campaign-complete.json").unlink()
        sup = self.load(fx)
        code, out = self.run_main(sup, ["--dry-run"])
        self.assertEqual(code, 0, out)
        self.assertIn("derive D2-clean pack", out)

    def test_modes_are_mutually_exclusive(self):
        sup = self.load(build_fixture(self.root))
        before = snapshot(self.root)
        with self.no_side_effects(sup), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                sup.main(["--check-only", "--dry-run"])
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(snapshot(self.root), before)

    def test_pinned_tools_shadow_decoy_modules(self):
        fx = build_fixture(self.root)
        decoy = self.root / "decoy"
        _write(decoy / "n4_boost_plan.py", "MARKER = 'decoy'\n")
        sys.path.insert(0, str(decoy))
        sup = self.load(fx)
        self.assertEqual(sup.import_tool("n4_boost_plan").MARKER, "pinned-n4_boost_plan")

    def test_import_tool_rejects_preloaded_foreign_module(self):
        sup = self.load(build_fixture(self.root))
        foreign = _write(self.root / "elsewhere" / "n4_boost_plan.py", "MARKER = 'foreign'\n")
        spec = importlib.util.spec_from_file_location("n4_boost_plan", foreign)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules["n4_boost_plan"] = module
        with self.assertRaises(ImportError):
            sup.import_tool("n4_boost_plan")

    def test_normal_mode_still_takes_the_lock(self):
        sup = self.load(build_fixture(self.root))
        with mock.patch.object(sup, "acquire_lock", return_value=None) as acquire, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sup.main([]), 0)
        acquire.assert_called_once_with(sup.SUPERVISOR_LOCK)


if __name__ == "__main__":
    unittest.main()
