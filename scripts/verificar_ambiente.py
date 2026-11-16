from __future__ import annotations

import importlib
import struct
import sys

REQUIRED_MODULES = [
    "streamlit",
    "pandas",
    "numpy",
    "mlxtend",
    "sklearn",
    "joblib",
    "ucimlrepo",
    "pytest",
]


def main() -> int:
    print(f"Python: {sys.version.split()[0]}")
    print(f"Executavel: {sys.executable}")
    bits = struct.calcsize("P") * 8
    print(f"Arquitetura: {bits} bits")

    if sys.version_info[:2] != (3, 12):
        print("ERRO: este projeto foi preparado para Python 3.12.")
        return 1
    if bits != 64:
        print("ERRO: este projeto requer Python de 64 bits.")
        return 1

    missing = []
    for module in REQUIRED_MODULES:
        try:
            imported = importlib.import_module(module)
            print(f"OK: {module} {getattr(imported, '__version__', '')}".strip())
        except Exception as exc:
            missing.append(module)
            print(f"FALHA: {module}: {exc}")

    if missing:
        print("Bibliotecas ausentes ou com erro: " + ", ".join(missing))
        return 1

    print("Ambiente pronto.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
