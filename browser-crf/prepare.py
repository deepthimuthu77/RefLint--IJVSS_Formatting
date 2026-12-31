"""Prepare the browser prototype from an unpacked GROBID home, offline."""
from pathlib import Path
import json
import shutil
import sys

home = Path(sys.argv[1])
dest = Path(__file__).resolve().parent
lex = home / 'lexicon'
shutil.copyfile(home / 'models/citation/model.wapiti', dest / 'model.wapiti')


def lines(*paths):
    return sorted({line.strip().lower() for path in paths
                   for line in (lex / path).read_text(encoding='utf-8', errors='replace').splitlines() if line.strip()})


data = {
    'first': lines('names/firstname.5k', 'names/names.female', 'names/names.male'),
    'last': lines('names/lastname.5k', 'names/names.family'),
    'common': sorted({line.split('\t')[0] for line in lines('wordforms/english.wf')}),
    'journal': lines('journals/journals.txt', 'journals/abbrev_journals.txt'),
    'conference': lines('journals/proceedings.txt'),
    'publisher': lines('publishers/publishers.txt'),
    'location': lines('places/location.txt'),
}
(dest / 'lexicon.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')))
