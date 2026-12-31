"""Check the local editor and both GROBID services inside Docker."""
import json
from urllib.request import urlopen

from .parsing.grobid import available


def main():
    with urlopen('http://127.0.0.1:8767/health', timeout=2) as response:
        ready = json.load(response).get('editor_bridge') is True
    print('RefLint:', 'ready' if ready else 'unavailable')
    for engine in ('crf', 'deep'):
        active = available(engine)
        print(engine + ':', 'ready' if active else 'unavailable')
        ready = ready and active
    return 0 if ready else 1


if __name__ == '__main__':
    raise SystemExit(main())
