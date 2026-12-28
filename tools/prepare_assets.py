"""Verify local textures and install the sky maps and character library."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'


def digest(path):
    value = sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def checked_path(root, name):
    path = (root / name).resolve()
    path.relative_to(root.resolve())
    return path


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError(f'Checksum mismatch for {path}')


def obtain(cache, name, record, offline):
    archive = checked_path(cache, name)
    if archive.exists():
        verify(archive, record['sha256'])
        return archive
    if offline:
        raise FileNotFoundError(f'Offline cache is missing {name}')
    cache.mkdir(parents=True, exist_ok=True)
    request = Request(record['url'], headers={'User-Agent': 'PearTreeAssetSetup/1.0'})
    with tempfile.TemporaryDirectory(dir=cache) as temporary:
        download = Path(temporary) / name
        with urlopen(request, timeout=120) as response, download.open('wb') as target:
            shutil.copyfileobj(response, target)
        verify(download, record['sha256'])
        download.replace(archive)
    return archive


def skies(cache, offline):
    manifest = json.loads((ASSETS / 'skies.json').read_text())
    for name, record in manifest.items():
        dest = checked_path(ASSETS, record['dst'])
        if dest.is_file() and digest(dest) == record['sha256']:
            continue
        print(f'Checking {name}', flush=True)
        sky = obtain(cache, name, record, offline)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as temporary:
            copy = Path(temporary) / name
            shutil.copyfile(sky, copy)
            copy.replace(dest)


def install(cache, output, offline):
    manifest = json.loads((ASSETS / 'human' / 'archives.json').read_text())
    for name, record in manifest.items():
        print(f'Checking {name}', flush=True)
        archive = obtain(cache, name, record, offline)
        folder = checked_path(output, record['directory'])
        with ZipFile(archive) as source:
            for member in record['files']:
                dest = checked_path(folder, member)
                dest.parent.mkdir(parents=True, exist_ok=True)
                with source.open(member) as stream, dest.open('wb') as target:
                    shutil.copyfileobj(stream, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=ROOT / 'build' / 'downloads',
                        help='Download cache (default: build/downloads)')
    parser.add_argument('--offline', action='store_true', help='Only use local files')
    parser.add_argument('--output', type=Path, default=ASSETS / 'human',
                        help='Character library directory (default: assets/human)')
    options = parser.parse_args()
    skies(options.cache, options.offline)
    sums = json.loads((ASSETS / 'checksums.json').read_text())
    for name, checksum in sums.items():
        verify(checked_path(ASSETS, name), checksum)
    install(options.cache, options.output, options.offline)
    print('Assets ready.')


if __name__ == '__main__':
    main()
