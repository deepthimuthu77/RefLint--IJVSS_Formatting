"""Compare browser extraction with the local GROBID services, without editing manuscripts."""
import argparse
from pathlib import Path
import json
import subprocess
from zipfile import ZipFile

from reflint.addin_api import scan
from reflint.documents.document import W, parse_part, read_paragraph
from reflint.parsing.grobid import extract


def references(path):
    with ZipFile(path) as archive:
        doc = parse_part(archive.read('word/document.xml'))
    paragraphs = [read_paragraph(p)[0] for p in doc.find(W + 'body').findall(W + 'p')]
    return [ref['text'] for ref in scan(paragraphs)['references']]


def compare(path, include_deep):
    texts = references(path)
    if not texts:
        raise ValueError('No references found')
    baseline = [extract(text, 'crf') for text in texts]
    script = """
import {loadModel, dictionaries, parse} from './crf.mjs';
import {readFileSync} from 'node:fs';
const read = path => readFileSync(path, 'utf8');
const predict = loadModel(read('model.wapiti'));
const lex = dictionaries(JSON.parse(read('lexicon.json')));
const texts = JSON.parse(read(0));
console.log(JSON.stringify(texts.map(text => parse(text, predict, lex))));
"""
    output = subprocess.check_output(['node', '--input-type=module', '-e', script],
                                     cwd=Path(__file__).parent, input=json.dumps(texts), text=True)
    actual = json.loads(output)
    print(Path(path).name, len(texts))
    differences('Browser CRF vs GROBID CRF', baseline, actual)
    if include_deep:
        deep = [extract(text, 'deep') for text in texts]
        differences('GROBID deep vs GROBID CRF', baseline, deep)


def differences(label, baseline, actual):
    print(label)
    matches = [True] * len(baseline)
    for field in baseline[0]:
        different = [index for index, (a, b) in enumerate(zip(baseline, actual, strict=True))
                     if a[field] != b[field]]
        for index in different:
            matches[index] = False
        print(field, len(baseline) - len(different), 'different references:', [i+1 for i in different])
    print('All fields', sum(matches))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deep', action='store_true', help='Also compare the two native GROBID engines')
    parser.add_argument('files', nargs='+', type=Path)
    args = parser.parse_args()
    for path in args.files:
        compare(path, args.deep)
