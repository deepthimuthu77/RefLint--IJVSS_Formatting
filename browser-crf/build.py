"""Package the original editor and static browser parser for a subdirectory."""
from pathlib import Path
import shutil

root = Path(__file__).resolve().parent
addin = root.parent / 'addin'
site = root / 'site'
site.mkdir(exist_ok=True)
html = (addin / 'web/web.html').read_text()
html = html.replace('src="/', 'src="./').replace('href="/', 'href="./')
html = html.replace('<script defer src="./shared/setup.js"></script>', '')
html = html.replace('<script defer src="./web/web.js"></script>',
                    '<script src="./browser.js"></script>\n<script defer src="./web/web.js"></script>')
html = html.replace('Check IJVSS formatting, verify publication details and download a corrected copy.',
                    'Check reference formatting and download a corrected Word copy.')
html = html.replace('Encrypted decisions stay in your local account.',
                    'Use a local account to save encrypted decisions on this device.')
html = html.replace('Online checks are optional. A DOI match alone cannot confirm every field.',
                    'This browser version checks printed fields offline. Verify DOI metadata separately.')
(site / 'index.html').write_text(html)
(site / 'browser.js').write_text("window.REFLINT_BROWSER_CRF = new URL('./bridge.mjs', document.baseURI).href;\n")
for name in ['icon.svg','web/web.js']:
    (site / name).parent.mkdir(exist_ok=True)
    shutil.copyfile(addin / name, site / name)
shutil.copytree(addin / 'shared', site / 'shared', dirs_exist_ok=True)
tour = site / 'shared/onboarding.js'
tour.write_text(tour.read_text().replace('Leave the Crossref boxes unchecked. ', '')
                .replace("window.open('/#tutorial'", "window.open('./#tutorial'"))
for name in ['bridge.mjs','crf.mjs','document.mjs','fflate.mjs','fflate-LICENSE.txt','model.wapiti','lexicon.json']:
    shutil.copyfile(root / name, site / name)
