"""Build the Windows app folder and, when Inno Setup is installed, the setup program.

Run on Windows from the repository root, with the package and PyInstaller installed:

    python -m pip install -e . pyinstaller
    python tools/build_windows.py

The result is build/windows/pixel-nonograms/ (a portable folder, also zipped) and,
if ISCC.exe is found, dist/windows/Piksel-Nonogram-<version>-Setup.exe.
"""

import importlib.metadata
import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = 'pixel-nonograms'
BUILD = ROOT / 'build/windows'
DIST = ROOT / 'dist/windows'
ICON = BUILD / f'{APP}.ico'
LICENSED_PACKAGES = ('PySide6-Essentials', 'shiboken6', 'numpy', 'Pillow', 'pyinstaller')
ISCC_CANDIDATES = (
    Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')) / 'Inno Setup 6/ISCC.exe',
    Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Inno Setup 6/ISCC.exe',
    Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs/Inno Setup 6/ISCC.exe',
)


def version() -> str:
    return importlib.metadata.version(APP)


def make_icon() -> Path:
    """Convert the Linux PNG icon into a multi-size Windows .ico."""
    from PIL import Image

    BUILD.mkdir(parents=True, exist_ok=True)
    with Image.open(ROOT / 'packaging/linux/pixel-nonograms.png') as image:
        image.convert('RGBA').save(
            ICON, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        )
    return ICON


def validate_resources(bundle: Path) -> None:
    package = bundle / '_internal/pixel_nonograms'
    for name in ('catalog_expansion.json', 'catalog_extended.json', 'translations.json'):
        if not (package / name).is_file():
            raise RuntimeError(f'Missing bundled resource: {name}')


def copy_licenses(frozen: Path) -> None:
    shutil.copy2(ROOT / 'LICENSE', frozen / 'LICENSE.txt')
    shutil.copy2(ROOT / 'THIRD_PARTY_NOTICES.md', frozen / 'THIRD_PARTY_NOTICES.md')
    licenses = frozen / 'licenses'
    licenses.mkdir(exist_ok=True)
    for package in LICENSED_PACKAGES:
        distribution = importlib.metadata.distribution(package)
        for item in distribution.files or ():
            if any(word in str(item).lower() for word in ('license', 'copying', 'copyright')):
                source = Path(distribution.locate_file(item))
                if source.is_file():
                    target = licenses / package / str(item)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
    python_license = Path(sysconfig.get_path('stdlib')) / 'LICENSE.txt'
    if python_license.exists():
        shutil.copy2(python_license, licenses / 'Python-LICENSE.txt')


def smoke_test(executable: Path) -> None:
    """Launch the frozen GUI build headless; the check exits non-zero on any failure."""
    result = subprocess.run([str(executable), '--smoke-test'], timeout=180,
                            env=dict(os.environ, QT_QPA_PLATFORM='offscreen'))
    if result.returncode != 0:
        raise RuntimeError(f'Smoke test failed with exit code {result.returncode}')


def find_iscc() -> Path | None:
    found = shutil.which('iscc')
    if found:
        return Path(found)
    return next((path for path in ISCC_CANDIDATES if path.is_file()), None)


def build_installer(frozen: Path) -> Path | None:
    iscc = find_iscc()
    if iscc is None:
        print('Inno Setup (ISCC.exe) not found: skipping the setup program.')
        return None
    subprocess.run([str(iscc), f'/DAppVersion={version()}', f'/DSourceDir={frozen}',
                    f'/DIconFile={ICON}', f'/DOutputDir={DIST}',
                    str(ROOT / 'packaging/windows/pixel-nonograms.iss')], check=True)
    return DIST / f'Piksel-Nonogram-{version()}-Setup.exe'


def main() -> None:
    if sys.platform != 'win32':
        raise SystemExit('Build the Windows package on Windows (see .github/workflows/windows-package.yml).')
    make_icon()
    output = BUILD / 'dist'
    shutil.rmtree(output, ignore_errors=True)
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir',
                    '--windowed', '--name', APP, '--icon', str(ICON),
                    '--distpath', str(output), '--workpath', str(BUILD / 'work'),
                    '--specpath', str(BUILD), '--collect-all', 'pixel_nonograms',
                    '--recursive-copy-metadata', APP,
                    str(ROOT / 'packaging/linux/launcher.py')], check=True, cwd=ROOT)
    frozen = output / APP
    validate_resources(frozen)
    copy_licenses(frozen)
    smoke_test(frozen / f'{APP}.exe')
    DIST.mkdir(parents=True, exist_ok=True)
    archive = shutil.make_archive(str(DIST / f'Piksel-Nonogram-{version()}-Windows-x64-portable'),
                                  'zip', output, APP)
    print(f'Portable archive: {archive}')
    installer = build_installer(frozen)
    if installer is not None:
        print(f'Setup program: {installer}')


if __name__ == '__main__':
    main()
