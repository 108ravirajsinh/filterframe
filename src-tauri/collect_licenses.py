"""Collect the licence texts of everything packed into the installer.

    python collect_licenses.py <output folder>

Called by build_sidecar.ps1, which passes src-tauri\\binaries\\licenses. Needs the
packages from requirements-sidecar.txt, `npm install`, and cargo.
"""
import json
import os
import shutil
import subprocess
import sys
from importlib import metadata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TARGET = 'x86_64-pc-windows-msvc'

# What PyInstaller puts into the sidecar. Build-only tools are not listed.
PYTHON_PACKAGES = ['nudenet', 'numpy', 'onnxruntime', 'opencv-python-headless',
                   'protobuf', 'flatbuffers', 'packaging', 'pyinstaller']
NAMES = ('LICENSE', 'LICENCE', 'COPYING', 'NOTICE', 'UNLICENSE', 'COPYRIGHT', 'THIRDPARTYNOTICES')
SKIP = ('.py', '.pyc', '.rs', '.js')


def is_licence(name):
    return name.upper().startswith(NAMES) and not name.lower().endswith(SKIP)


def read(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read().replace('\r\n', '\n').strip()


def in_folder(folder):
    return [read(os.path.join(folder, n)) for n in sorted(os.listdir(folder))
            if is_licence(n) and os.path.isfile(os.path.join(folder, n))]


def python_parts():
    for base in (sys.base_prefix, os.path.dirname(os.__file__)):
        path = os.path.join(base, 'LICENSE.txt')
        if os.path.isfile(path):
            yield 'Python', sys.version.split()[0], 'PSF-2.0', [read(path)], 'https://www.python.org'
            break
    else:
        raise SystemExit('Could not find the licence of Python itself')
    for name in PYTHON_PACKAGES:
        dist = metadata.distribution(name)
        info = dist.metadata
        licence = info.get('License-Expression') or info.get('License') or 'see text'
        if name == 'nudenet':
            licence = 'AGPL-3.0'      # its metadata says MIT, its licence files say AGPL
        texts = [read(dist.locate_file(f)) for f in dist.files or [] if is_licence(f.name)]
        yield name, dist.version, licence.splitlines()[0], texts, info.get('Home-page')


def npm_parts():
    """The runtime packages, followed through their own dependencies."""
    modules = os.path.join(ROOT, 'node_modules')
    with open(os.path.join(ROOT, 'package.json'), encoding='utf-8') as f:
        todo = list(json.load(f)['dependencies'])
    seen = set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        folder = os.path.join(modules, *name.split('/'))
        with open(os.path.join(folder, 'package.json'), encoding='utf-8') as f:
            info = json.load(f)
        todo += list(info.get('dependencies', {}))
        yield name, info['version'], info.get('license', 'see text'), in_folder(folder), info.get('homepage')


def rust_parts():
    """The crates compiled into filterframe.exe. Build-only crates are left out."""
    out = subprocess.run(
        ['cargo', 'metadata', '--format-version', '1', '--locked', '--filter-platform', TARGET],
        cwd=HERE, check=True, stdout=subprocess.PIPE).stdout
    data = json.loads(out.decode('utf-8'))
    packages = {p['id']: p for p in data['packages']}
    nodes = {n['id']: n for n in data['resolve']['nodes']}
    root = data['resolve']['root']
    todo, seen = [root], set()
    while todo:
        pid = todo.pop()
        if pid in seen:
            continue
        seen.add(pid)
        todo += [d['pkg'] for d in nodes[pid]['deps']
                 if any(k['kind'] is None for k in d['dep_kinds'])]
    for pid in seen - {root}:
        p = packages[pid]
        yield (p['name'], p['version'], p['license'] or 'see text',
               in_folder(os.path.dirname(p['manifest_path'])), p['repository'])


def main(out_dir):
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir)
    shutil.copy(os.path.join(ROOT, 'LICENSE'), os.path.join(out_dir, 'LICENSE.txt'))
    shutil.copy(os.path.join(ROOT, 'THIRD-PARTY-NOTICES.md'), os.path.join(out_dir, 'THIRD-PARTY-NOTICES.txt'))
    extra = os.path.join(ROOT, 'licenses')
    for name in sorted(os.listdir(extra)):
        shutil.copy(os.path.join(extra, name), os.path.join(out_dir, name))

    groups = [('Python side', python_parts()), ('Screen', npm_parts()), ('Windows app', rust_parts())]
    numbers = {}          # licence text -> number, so equal texts appear once
    lines = ['Licences of the libraries inside FilterFrame', '',
             'Each line names a library, its version and its licence. The number in',
             'brackets is the licence text further down in this file.', '']
    count = 0
    for title, parts in groups:
        lines += [title, '-' * len(title)]
        for name, version, licence, texts, home in sorted(parts, key=lambda p: p[0].lower()):
            refs = sorted({numbers.setdefault(t, len(numbers) + 1) for t in texts if t})
            where = ', '.join(f'[{n}]' for n in refs) or f'(no licence file in the package, see {home})'
            lines.append(f'{name} {version}: {licence} {where}')
            count += 1
        lines.append('')
    for text, number in numbers.items():
        lines += ['=' * 78, f'[{number}]', '=' * 78, text, '']
    with open(os.path.join(out_dir, 'THIRD-PARTY-LICENSES.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f'Collected the licences of {count} libraries in {out_dir}')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python collect_licenses.py <output folder>')
    main(sys.argv[1])
