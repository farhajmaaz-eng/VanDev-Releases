"""Check signed CI output against the approved release before publishing it."""
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

aliases = {
    'Vanadium.exe': 'RoXenith.exe',
    'Vanadium-Setup.exe': 'RoXenith-Setup.exe',
    'Vanadium.rbxmx': 'RoXenith.rbxmx',
    'VanDev-Blender-Addon.zip': 'RoXenith-Blender-Addon.zip',
}
manifest = 'vanadium-manifest.json'
packages = set(aliases) | set(aliases.values())
expected = packages | {manifest, manifest + '.sig', 'SHA256SUMS'}


def verify(archive, tag):
    if not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+', tag):
        raise ValueError('Expected a stable desktop release')
    with zipfile.ZipFile(archive) as bundle:
        if sorted(bundle.namelist()) != sorted(expected):
            raise ValueError('Unexpected archive contents')
        if any(not 0 < f.file_size <= 64 * 1024 * 1024 for f in bundle.infolist()):
            raise ValueError('Invalid file size')
        files = {name: bundle.read(name) for name in expected}

    # Source CI verifies the signature. The pinned ZIP digest binds these exact bytes.
    data = json.loads(files[manifest])
    if data['schema'] != 1 or data['tag'] != tag or data['desktop']['version'] != tag[1:]:
        raise ValueError('Signed release does not match request')
    digests = {name: hashlib.sha256(files[name]).hexdigest() for name in packages}
    sums = sorted(f'{digest}  {name}' for name, digest in digests.items())
    if sorted(files['SHA256SUMS'].decode().splitlines()) != sums:
        raise ValueError('Invalid checksums')
    for original, branded in aliases.items():
        if digests[original] != digests[branded]:
            raise ValueError(f'Compatibility alias mismatch for {branded}')
    if (data['installer_sha256'] != digests['RoXenith-Setup.exe']
            or data['desktop']['sha256'] != digests['RoXenith.exe']
            or data['plugin']['sha256'] != digests['RoXenith.rbxmx']):
        raise ValueError('Package does not match signed manifest')
    return files


if __name__ == '__main__':
    verified = verify(*sys.argv[1:])
    output = Path('assets')
    output.mkdir()
    for filename, payload in verified.items():
        (output / filename).write_bytes(payload)
