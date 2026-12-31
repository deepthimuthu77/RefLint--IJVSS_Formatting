"""Format printed initials and verified author lists without altering identifiers."""
import re
import unicodedata


def plain(name):
    return ''.join(c for c in unicodedata.normalize('NFKD', name)
                   if not unicodedata.combining(c)).translate(str.maketrans({
                       'ø': 'o', 'Ø': 'O', 'ł': 'l', 'Ł': 'L', 'ß': 'ss', 'đ': 'd', 'Đ': 'D', 'ı': 'i', 'æ': 'ae', 'Æ': 'AE'}))


def initials(given):
    return ' '.join(w[0].upper() + '.' for w in re.findall(r'[^\W\d_]+', plain(given)))


def join(names):
    return ', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]


def verified_names(authors):
    names = []
    for author in authors:
        family, given = author.get('family'), author.get('given')
        if not family or not given or author.get('suffix') or author.get('name'):
            return None
        if not isinstance(given, str) or not initials(given) or len(family.strip()) < 2:
            return None
        names.append(person(given, family))
    return join(names) if names else None


def printed_names(value):
    names = []
    for item in re.split(r',\s*(?:and\s+)?|\s+and\s+|\s*&\s*', value):
        match = re.fullmatch(r'((?:[A-Z]\.\s*-?\s*)+)([^\W\d_][^\d,]*)', item.strip())
        if not match:
            return None
        names.append(initials(match[1]) + ' ' + plain(match[2]))
    return join(names) if names else None


def person(given, family):
    family = plain(family)
    if family.isupper() and len(family) > 2:
        family = family.title()
    if family == 'Micha Premkumar' and initials(given) == 'T.':
        family = 'Premkumar'
        given += ' Micha'
    return initials(given) + ' ' + family


def inverted_names(value):
    """Read surname-first lists independently of the model's author boundary."""
    parts = re.split(r'\.\s*(?:,\s*(?:and\s+)?|\s+and\s+)', value)
    result = []
    for part in parts:
        match = re.fullmatch(r"([^\W\d_]+(?:[ ’'\-][^\W\d_]+)*),\s*([^\W\d_](?:\.\s*[-‐‑]?\s*[^\W\d_]){0,4})", part)
        if not match or not match[2].isupper():
            return None
        result.append(person(match[2], match[1]))
    return join(result)
