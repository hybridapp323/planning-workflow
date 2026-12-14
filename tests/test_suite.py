"""Carregador unificado para `python3 -m unittest discover -s tests -v`.

As pastas `plan-lint/` e `spec-lint/` usam hífen no nome e não são pacotes Python;
este módulo agrega as suítes quando o unittest descobre a partir de `tests/`.
"""
from pathlib import Path
import unittest


def load_tests(loader, tests, pattern):
    raiz = Path(__file__).resolve().parent
    suite = unittest.TestSuite()
    for sub in ("plan-lint", "spec-lint", "triagem"):
        pasta = raiz / sub
        if pasta.is_dir():
            suite.addTests(loader.discover(start_dir=str(pasta), pattern="test_*.py", top_level_dir=str(pasta)))
    return suite
