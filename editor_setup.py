"""Per-editor startup for the local RefLint workspace and both pinned GROBID services."""
import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

from start import ROOT, environment
from reflint.parsing.grobid import available

URL = 'http://127.0.0.1:8767'
ENGINES = ('crf', 'deep')
STARTUP_NAME = 'RefLint editor.cmd'


def docker(*args, timeout=30, quiet=False):
    return subprocess.run(['docker', *args], cwd=ROOT, timeout=timeout,
                          stdout=subprocess.DEVNULL if quiet else None,
                          stderr=subprocess.DEVNULL if quiet else None,
                          check=not quiet).returncode == 0


def prepare_models():
    if not shutil.which('docker'):
        raise RuntimeError('Install Docker Desktop and open it once before running RefLint.')
    if not docker('info', quiet=True):
        if os.name != 'nt':
            raise RuntimeError('Start Docker and retry.')
        print('Starting Docker Desktop…', flush=True)
        docker('desktop', 'start', '--timeout', '180', timeout=200)
    print('Starting both GROBID models. The first download may take several minutes.', flush=True)
    docker('compose', 'up', '-d', *ENGINES, timeout=1800)
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        if all(available(name) for name in ENGINES):
            return
        time.sleep(2)
    raise RuntimeError('GROBID did not finish starting. Ask IT to check Docker Desktop and ports 18070 and 18071.')


def startup_file():
    if os.name != 'nt':
        raise RuntimeError('Automatic sign-in setup is for Windows.')
    return Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs/Startup' / STARTUP_NAME


def startup_command(python):
    path = str(ROOT)
    if any(c in path for c in '%!\r\n') or not path.isascii():
        raise RuntimeError('Extract RefLint to a permanent folder with a simple path, such as C:\\RefLint.')
    return ('@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
            f'cd /d "{path}" || exit /b 1\r\n'
            f'start "RefLint" /min "{python}" "{ROOT / "editor_setup.py"}" run\r\n'
            'if errorlevel 1 pause\r\n')


def register(python):
    target = startup_file()
    content = startup_command(python).encode('ascii')
    if target.exists():
        if target.read_bytes() != content:
            raise RuntimeError('Another RefLint startup entry exists. Ask IT to review it.')
        return
    with target.open('xb') as handle:
        handle.write(content)


def workspace_running():
    try:
        with urlopen(URL + '/health', timeout=3) as response:
            return (response.headers.get('Server', '').startswith('RefLint') and
                    json.load(response).get('editor_bridge') is True)
    except (URLError, OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['install', 'run', 'check', 'remove'])
    args = parser.parse_args()
    if args.action == 'remove':
        target = startup_file()
        if target.exists():
            if target.read_bytes() != startup_command(ROOT / '.venv/Scripts/python.exe').encode('ascii'):
                raise RuntimeError('This startup entry belongs to another installation.')
            target.unlink()
        print('Automatic startup removed.')
        return
    if args.action == 'check':
        ready = {name: available(name) for name in ENGINES}
        ready['RefLint'] = workspace_running()
        for name, active in ready.items():
            print(name, 'ready' if active else 'unavailable')
        return 0 if all(ready.values()) else 1
    if args.action == 'install':
        startup_file()
        python = environment(minimal=True)
    else:
        python = ROOT / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        if not python.exists():
            raise RuntimeError('Run the editor setup first.')
    (ROOT / 'data').mkdir(exist_ok=True)
    prepare_models()
    running = workspace_running()
    if not running:
        with socket.socket() as probe:
            if probe.connect_ex(('127.0.0.1', 8767)) == 0:
                raise RuntimeError('Close the older RefLint window on port 8767 before starting this version.')
    if args.action == 'install':
        register(python)
        print('RefLint will start when you sign in to Windows.')
    if running:
        print('RefLint is already running.')
        return
    print('Open https://carbonmagics.com/reflint/ and use the pairing code at ' + URL + '/pair', flush=True)
    return subprocess.call([str(python), '-m', 'reflint.addin_api', '--web', '--editor-bridge', '--port', '8767', '--no-ml'],
                           cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT / 'src')))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit('RefLint could not start. ' + str(exc))
