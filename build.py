"""
build.py — Gera o executável DataModelGenerator.exe usando PyInstaller.

Uso:
    python build.py
"""

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def main():
    print("=" * 60)
    print("  Build: DataModelGenerator.exe")
    print("=" * 60)

    # Instala PyInstaller se necessário
    try:
        import PyInstaller
    except ImportError:
        print("\nInstalando PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    dist_path = HERE / "dist"
    work_path = HERE / "build_temp"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",                         # tudo em um único .exe
        "--windowed",                         # sem janela de console
        "--name", "DataModelGenerator",
        "--distpath", str(dist_path),
        "--workpath", str(work_path),
        "--specpath", str(HERE),
        # inclui os módulos companheiros
        "--add-data", f"{HERE / 'generate.py'};.",
        "--add-data", f"{HERE / 'patch_field.py'};.",
        "--add-data", f"{HERE / 'example_input.json'};.",
        str(HERE / "app.py"),
    ]

    print("\nExecutando PyInstaller...\n")
    result = subprocess.run(cmd, cwd=str(HERE))

    if result.returncode == 0:
        exe = dist_path / "DataModelGenerator.exe"
        print("\n" + "="*60)
        print("  [OK] Executavel gerado com sucesso!")
        print(f"  Localizacao: {exe}")
        print("="*60 + "\n")
    else:
        print(f"\n[ERRO] Falha no build (codigo {result.returncode})\n")
        sys.exit(result.returncode)


if __name__ == "__main__":
    main()
