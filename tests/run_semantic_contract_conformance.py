"""Run the standalone verifier checkpoint and retain exact source provenance.

Usage: python -m tests.run_semantic_contract_conformance --out results/.../semantic-contract-verifier.json
Passing this bundle is NOT full Semantic Contracts lifecycle/alias/codec qualification.
"""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import unittest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    suite = unittest.defaultTestLoader.loadTestsFromNames([
        'tests.test_semantic_contracts', 'tests.test_semantic_contract_lifecycle',
        'tests.test_semantic_contract_aliases',
        'tests.test_semantic_contract_qualification',
        'tests.test_semantic_contract_audit', 'tests.test_purposes_evidence',
        'tests.test_modelset', 'tests.test_viability'])
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    files = ['docs/specs/BrainOS_Semantic_Contracts_Rev9.html', 'tests/semantic_contract_reference.py',
             'tests/test_semantic_contracts.py', 'tests/test_modelset.py',
             'tests/test_viability.py', 'src/brainos/cognition/modelset.py',
             'src/brainos/cognition/viability.py', 'tests/run_semantic_contract_conformance.py',
             'tests/semantic_contract_lifecycle.py', 'tests/semantic_contract_crash_worker.py',
             'tests/test_semantic_contract_lifecycle.py', 'tests/semantic_contract_aliases.py',
             'tests/test_semantic_contract_aliases.py']
    files += ['tests/semantic_contract_qualification.py', 'tests/semantic_contract_fixtures.py',
              'tests/test_semantic_contract_qualification.py']
    files += ['tests/test_semantic_contract_audit.py','tests/semantic_contract_evidence.py',
              'tests/test_purposes_evidence.py','src/brainos/kernel/purposes.py',
              'src/brainos/kernel/evidence.py','src/brainos/kernel/proposals.py',
              'src/brainos/kernel/governance.py','src/brainos/cognition/epistemic.py',
              'src/brainos/ecology/exchange.py']
    packages = {}
    for name in ('jsonschema', 'rfc8785', 'hypothesis'):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    record = dict(scope='Semantic Contracts reference conformance plus AEOD S2-S4 engineering; no production Semantic Contracts dispatch',
        complete_protocol=False, tests=result.testsRun, passed=result.wasSuccessful(),
        failures=[case.id() for case, _ in result.failures],
        errors=[case.id() for case, _ in result.errors], skipped=len(result.skipped),
        packages=packages, python=sys.version,
        head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
        source_sha256={f: hashlib.sha256((root / f).read_bytes()).hexdigest() for f in files},
        remaining=['production lifecycle/authority owner integration',
            'production alias-owner and qualification-owner integration',
            'production issuer/evidence/qualification adapters', 'Activities escalation',
            'codec privacy/poisoning', 'preregistered matched evaluation'])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    return 0 if result.wasSuccessful() and not result.skipped else 1


if __name__ == '__main__':
    raise SystemExit(main())
