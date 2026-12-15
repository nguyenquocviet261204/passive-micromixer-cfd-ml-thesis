"""Read-only QA gate preflight; NOT a CFD solver or launch authorization.

Scientific QA is HOLD. Values supplied here must be measurements, never
predictions; missing or non-finite measurements remain unverified.
"""
import json
import math
import os
import hashlib
import importlib.util
import unittest
from pathlib import Path


def gates(balance, last_five, c_min, c_max):
    """Return independent strict numerical screens; None means not measured.

    last_five contains actual internal-cell arrays for five saved checkpoints.
    The caller must establish cell ordering and include boundary extrema in
    c_min and c_max before invoking this function.
    """
    def finite(x):
        return isinstance(x, (int, float)) and math.isfinite(x)

    conservation = balance < 1e-6 if finite(balance) and balance >= 0 else None
    bounds = (0 <= c_min and c_max <= 1 and c_min <= c_max) if finite(c_min) and finite(c_max) else None
    stationarity = None
    if last_five is not None and len(last_five) == 5:
        lengths = {len(a) for a in last_five}
        if len(lengths) == 1 and next(iter(lengths), 0) > 0 and all(finite(v) for a in last_five for v in a):
            max_delta = max(abs(x-y) for a, b in zip(last_five, last_five[1:]) for x, y in zip(a, b))
            stationarity = max_delta < 1e-5
    return dict(conservation_ok=conservation, stationarity_ok=stationarity, bounds_ok=bounds, scientific_QA='HOLD')


def gates_from_stored_audit(audit_path, current_c, checkpoints):
    """Read a native audit and exactly five real checkpoints, without solving.

    The caller must establish separately that the native audit was generated
    from current_c and the current mesh/phi; matching field names alone cannot
    prove that provenance. This function verifies that the last checkpoint is
    byte-identical to current_c and uses the existing OpenFOAM field parser.
    """
    audit = json.loads(Path(audit_path).read_text(encoding='utf-8'))
    files = [Path(p) for p in checkpoints]
    if len(files) != 5:
        raise ValueError('Exactly five saved checkpoint paths are required')
    def digest(p):
        with p.open('rb') as f:
            return hashlib.file_digest(f, 'sha256').hexdigest()
    if digest(files[-1]) != digest(Path(current_c)):
        raise ValueError('Last checkpoint is not the audited current C field')
    module_path = Path(__file__).parent/'postprocessing_audit_poc_20261110/poc.py'
    spec = importlib.util.spec_from_file_location('validation_existing_foam_reader', module_path)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    n = int(audit['cells'])
    fields = [reader.scalar_values(p.read_text(), n) for p in files]
    return gates(audit['physical_balance_relative'], fields, audit['Cmin_all'], audit['Cmax_all'])


class GateTests(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(gates(1e-7, [[0.4, 0.6]]*5, 0.0, 1.0),
                         dict(conservation_ok=True, stationarity_ok=True, bounds_ok=True, scientific_QA='HOLD'))

    def test_strict_thresholds(self):
        result = gates(1e-6, [[0.0], [1e-5], [1e-5], [1e-5], [1e-5]], -1e-15, 1.0)
        self.assertEqual((result['conservation_ok'], result['stationarity_ok'], result['bounds_ok']), (False, False, False))

    def test_missing_and_invalid(self):
        result = gates(float('nan'), [[0.0]]*4, None, 1.0)
        self.assertEqual((result['conservation_ok'], result['stationarity_ok'], result['bounds_ok']), (None, None, None))

    def test_non_matching_fields(self):
        result = gates(0.0, [[1.0], [1.0], [1.0], [1.0], [1.0, 2.0]], 0.0, 1.0)
        self.assertIsNone(result['stationarity_ok'])


def preflight():
    drive = Path('D:/') if os.name == 'nt' else Path('/mnt/d')
    root = drive / 'MICROMIXER_PROJECT/VALIDATION_PARETO_TOP1_TRI'
    case = root / 'CASES/VALIDATION_PARETO_TOP1_TRI'
    tri = drive / 'MICROMIXER_PROJECT/ARCHIVE_RUNS_PHASE1/EXP200__P2V1_E01_03_TRI_LF'
    setup = json.loads((root/'SETUP.json').read_text(encoding='utf-8'))
    prov = json.loads((tri/'PROVENANCE.json').read_text(encoding='utf-8'))
    expected = ['0/U', '0/p', '0/C', 'constant/physicalProperties', 'constant/momentumTransport',
                'constant/polyMesh/points', 'constant/polyMesh/faces', 'system/controlDict',
                'system/fvSchemes', 'system/fvSolution']
    print(json.dumps(dict(case=str(case), design=setup['design'],
        existing={p:(case/p).is_file() for p in expected},
        tri_historical_run_id=prov['run_id'], tri_historical_scheme=prov['scheme'],
        tri_historical_alpha_C=prov['alpha_C'],
        note='Historical example is frozen scalar, not proof of flow protocol equivalence.',
        solver_launched=False, scientific_QA='HOLD'), indent=2))


if __name__ == '__main__':
    unittest.main(exit=False, argv=['validation_qa_preflight'])
    preflight()
