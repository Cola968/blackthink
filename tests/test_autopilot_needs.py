"""F7: a job with a dependency that can never be met must say so. The autopilot is Windows-only; its helpers are stubbed here."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
for name, attrs in (('n6_leases', {}), ('n7_power', {'check': lambda: (True, '')}), ('n7_pipeline', dict(suspend=None, tree=None, free_ram_gb=lambda: 64.0))):
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name] = module
import n7_autopilot as ap  # noqa: E402
for name in ('n6_leases', 'n7_power', 'n7_pipeline'):
    del sys.modules[name]


def test_dependency_problem():
    jobs = {'a': {}, 'b': {}}
    assert ap.dependency_problem(['a'], jobs, {}) is None
    assert ap.dependency_problem(['a'], jobs, {'a': {'status': 'running'}}) is None
    assert 'unknown' in ap.dependency_problem(['typo'], jobs, {})
    assert 'failed' in ap.dependency_problem(['b'], jobs, {'b': {'status': 'failed'}})
    assert ap.dependency_problem(['removed'], jobs, {'removed': {'status': 'done'}}) is None
