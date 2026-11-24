#!/usr/bin/env python3
"""Checagem estática inicial; não substitui testes de build, UX e Lighthouse."""
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
checks = {
    'package.json': (root / 'package.json').is_file(),
    'README.md': (root / 'README.md').is_file(),
    'app router': (root / 'src/app').is_dir() or (root / 'app').is_dir(),
}
package = root / 'package.json'
if package.is_file():
    try:
        scripts = json.loads(package.read_text(encoding='utf-8')).get('scripts', {})
        for name in ('build', 'lint'):
            checks[f'script {name}'] = name in scripts
    except (ValueError, OSError):
        checks['package.json válido'] = False
for label, passed in checks.items():
    print(f"{'PASSOU' if passed else 'FALHOU'}: {label}")
sys.exit(0 if all(checks.values()) else 1)
