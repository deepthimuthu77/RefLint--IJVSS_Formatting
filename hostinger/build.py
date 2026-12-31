"""Bundle the original web editor for /reflint/ and the Windows companion."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re
from hashlib import sha256

root = Path(__file__).resolve().parents[1]
addin = root / 'addin'
out = root / 'outputs'
standalone = out / 'standalone-packages'
standalone.mkdir(parents=True, exist_ok=True)
def prepare(page, word=False):
    html = (addin / page).read_text()
    for script in ('client.js', 'workspace.js'):
        version = sha256((addin / 'shared' / script).read_bytes()).hexdigest()[:12]
        html = re.sub(r'shared/' + re.escape(script) + r'(?:\?[^"]*)?',
                      f'shared/{script}?v={version}', html)
    html = html.replace('src="/', 'src="./').replace('href="/', 'href="./')
    html = html.replace('<script defer src="./shared/setup.js"></script>', '<script defer src="./connect.js?v=3"></script>')
    html = html.replace('<button class="link" disabled id="account-menu">', '<button id="connect-laptop">Connect laptop</button><button class="link" disabled id="account-menu">')
    html = html.replace('</body>', '''<dialog id="laptop-dialog" aria-labelledby="laptop-title">
    <h2 id="laptop-title">Connect this laptop</h2>
    <p>Open the code page in a new tab. Copy the code here and allow local network access if asked.</p>
    <p><a href="http://127.0.0.1:8767/pair" target="_blank" rel="noopener noreferrer">Get one-time code</a></p>
    <form id="laptop-form">
    <label for="laptop-code">One-time code</label>
    <input type="password" id="laptop-code" autocomplete="off" required maxlength="32" pattern="[0-9a-f]{32}">
    <p id="laptop-status" role="status"></p>
    <div class="row"><button type="submit" class="primary">Connect</button><button type="button" id="cancel-connect">Cancel</button></div>
    </form></dialog></body>''')
    html = html.replace('Encrypted decisions stay in your local account.', 'Sign in to a local account to save encrypted decisions.')
    html = html.replace('Runs on this computer. No additional setup needed.', 'GROBID runs on this laptop through RefLint.')
    if word:
        html = html.replace('<script src="./config.js"></script>', '')
        html = html.replace('/pair"', '/pair/word"')
        html = html.replace('Local works out of the box. GROBID needs a running service. CRF uses less memory.',
                            'Use the GROBID models on this laptop. CRF uses less memory.')
        html = html.replace('Open the code page in a new tab.', 'Open the code page in your browser.')
    return html


pages = {'index.html': prepare('web/web.html'), 'taskpane.html': prepare('taskpane.html', word=True)}
manifest = (addin / 'manifest.xml').read_text().replace('https://localhost:8765', 'https://carbonmagics.com/reflint')
manifest = manifest.replace('0.2.0.1', '0.2.0.2')
(out / 'RefLint-Word.xml').write_text(manifest, encoding='utf-8')
with ZipFile(standalone / 'RefLint-Hostinger.zip', 'w', ZIP_DEFLATED) as site:
    for name, html in pages.items():
        site.writestr(name, html)
    site.writestr('manifest.xml', manifest)
    site.write(addin / 'icon.png', 'icon.png')
    site.write(root / 'hostinger/connect.js', 'connect.js')
    for path in dict.fromkeys(re.findall(r'(?:src|href)="\./([^"]+)"', ''.join(pages.values()))):
        path = path.split('?')[0]
        if path in site.namelist():
            continue
        data = (addin / path).read_bytes()
        if path == 'shared/onboarding.js':
            data = data.replace(b"window.open('/#tutorial'", b"window.open('./#tutorial'")
        site.writestr(path, data)
with ZipFile(standalone / 'RefLint-Windows-editor.zip', 'w', ZIP_DEFLATED) as editor:
    editor.writestr('RefLint-Word.xml', manifest)
    for name in ['Install RefLint.cmd', 'Dockerfile', '.dockerignore', 'compose.yaml', 'LICENSE.md',
                 'docs/windows-editor.md', 'src/reflint/ijvss_rules.json',
                 'addin/shared/pair.html', 'addin/shared/style.css']:
        path = root / name
        if path.suffix == '.cmd':
            editor.writestr(name, path.read_text().replace('\n', '\r\n'))
        else:
            editor.write(path, name)
    package = root / 'src/reflint'
    modules = ['__init__', 'addin_api', 'container_health', 'classifier', 'library', 'pipeline', 'quick_launch',
               'rules', 'startup', 'research/__init__', 'research/train_logistic']
    paths = [package / (name + '.py') for name in modules]
    for folder in ['documents', 'formatting', 'parsing', 'verification']:
        paths.extend((package / folder).glob('*.py'))
    for path in paths:
        editor.write(path, path.relative_to(root))
