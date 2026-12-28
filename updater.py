"""Public GitHub releases only. Never send diagnostics or execute shell text."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import ssl
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import certifi

VERSION = '0.4.3'
REPO = 'exstazer12/E90-Diagnostics'
API = f'https://api.github.com/repos/{REPO}/releases/latest'


def package(version, system, arch, deb):
    if system == 'win32':
        return f'E90Diagnostics-Setup-{version}.exe'
    if system == 'darwin' and arch == 'arm64':
        return f'E90Diagnostics-{version}-macOS-arm64.dmg'
    if system == 'linux' and arch in ('x86_64', 'amd64'):
        suffix = 'amd64.deb' if deb else 'Linux-x64.tar.gz'
        return f'E90Diagnostics-{version}-{suffix}'
    raise ValueError('Нет сборки для этой платформы')


def fetch(url):
    context = ssl.create_default_context(cafile=certifi.where())
    response = urlopen(Request(url, headers={'User-Agent': 'E90Diagnostics/'+VERSION}),
                       timeout=15, context=context)
    target = urlsplit(response.url)
    if target.scheme != 'https' or target.hostname not in (
            'api.github.com', 'github.com', 'release-assets.githubusercontent.com',
            'objects.githubusercontent.com'):
        response.close()
        raise ValueError('Unexpected download host')
    return response


def select_release(info, current=VERSION):
    tag = info['tag_name']
    if info.get('draft') or info.get('prerelease') or not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+', tag):
        return None
    version = tag[1:]
    if tuple(map(int,version.split('.'))) <= tuple(map(int,current.split('.'))):
        return None
    name = package(version, sys.platform, platform.machine().lower(),
                   Path(sys.executable).resolve() == Path('/usr/bin/e90-diagnostics'))
    asset = next(a for a in info['assets'] if a['name']==name and a['state']=='uploaded')
    digest = asset.get('digest') or ''
    if not re.fullmatch('sha256:[a-f0-9]{64}', digest) or not 0 < asset['size'] <= 300*1024**2:
        raise ValueError('Missing release checksum or invalid size')
    return version, name, digest[7:], asset['size']


def check():
    with fetch(API) as response:
        return select_release(json.loads(response.read(2_000_000)))


def download(update):
    version, name, digest, size = update
    url = f'https://github.com/{REPO}/releases/download/v{version}/{name}'
    folder = Path.home() / 'Downloads'
    folder.mkdir(exist_ok=True)
    target = Path(tempfile.mkdtemp(prefix='E90-',dir=folder)) / name
    checksum = hashlib.sha256()
    try:
        with fetch(url) as source, target.open('xb') as output:
            while chunk := source.read(256*1024):
                if output.tell()+len(chunk)>size:
                    raise ValueError('Unexpected size')
                checksum.update(chunk)
                output.write(chunk)
            if output.tell()!=size or checksum.hexdigest()!=digest:
                raise ValueError('Checksum mismatch')
        return target
    except Exception:
        target.unlink(missing_ok=True)
        target.parent.rmdir()
        raise


def launch(path):
    if sys.platform == 'win32':
        os.startfile(str(path))
    else:
        env = os.environ.copy()
        if 'LD_LIBRARY_PATH_ORIG' in env:
            env['LD_LIBRARY_PATH'] = env['LD_LIBRARY_PATH_ORIG']
        else:
            env.pop('LD_LIBRARY_PATH', None)
        subprocess.Popen(['/usr/bin/open' if sys.platform=='darwin' else 'xdg-open', str(path)],env=env)
