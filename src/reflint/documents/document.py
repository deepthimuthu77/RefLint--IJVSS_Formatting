"""Read and export an in-memory copy of an ordinary Word document."""
from copy import deepcopy
from io import BytesIO
import re
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED
from zlib import error as CompressionError

from lxml import etree as xml

from ..formatting.check import W, read_paragraph
from ..pipeline import review
from .word_notes import DOC, RELS
from .approval import approved, document_key, paragraph_key
from ..formatting.templates import render, SAFE_ID
from ..rules import RULES

REL_NS = 'http://schemas.openxmlformats.org/package/2006/relationships'
OFFICE_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
RID = '{'+OFFICE_NS+'}id'
HYPERLINK = OFFICE_NS+'/hyperlink'

MAX_FILE = 20 * 1024 * 1024
MAX_EXPANDED = 80 * 1024 * 1024
SPACE = '{http://www.w3.org/XML/1998/namespace}space'
PROTECTED = 'Contains links, fields, annotations or complex formatting. Edit this reference in Word.'


def barriers(p, targets):
    """Return immutable spans in trimmed text. Unknown structures protect the paragraph."""
    if any(p.iter(W+'rPrChange', W+'pPrChange', W+'vanish', W+'webHidden',
                  W+'ins', W+'del', W+'moveFrom', W+'moveTo')):
        return None
    pos, opened, fields, spans = 0, {}, [], []
    for child in p:
        tag = child.tag
        if tag in (W+'pPr', W+'proofErr'):
            continue
        if tag in (W+'bookmarkStart', W+'bookmarkEnd', W+'commentRangeStart', W+'commentRangeEnd'):
            name = xml.QName(child).localname
            key = (name.removesuffix('Start').removesuffix('End'), child.get(W+'id'))
            if key[1] is None or (name.endswith('Start') == (key in opened)):
                return None
            if name.endswith('Start'):
                opened[key] = pos
            else:
                spans.append((opened.pop(key), pos))
            continue
        if tag == W+'r':
            nodes = [n for n in child if n.tag != W+'rPr']
            if len(nodes) != 1:
                return None
            node, = nodes
            if node.tag == W+'fldChar':
                kind = node.get(W+'fldCharType')
                if kind == 'begin':
                    fields.append(pos)
                elif kind == 'end' and fields:
                    spans.append((fields.pop(), pos))
                elif kind != 'separate' or not fields:
                    return None
                continue
            if node.tag == W+'instrText' and fields:
                continue
            if node.tag == W+'commentReference':
                spans.append((pos, pos))
                continue
            if node.tag != W+'t':
                return None
        elif tag == W+'hyperlink' and child.get(RID) in targets and all(
                n.tag == W+'r' and all(v.tag in (W+'rPr', W+'t') for v in n) for n in child):
            pass
        elif tag == W+'fldSimple' and all(n.tag == W+'r' and all(
                v.tag in (W+'rPr', W+'t') for v in n) for n in child):
            spans.append((pos, pos + sum(len(n.text or '') for n in child.iter(W+'t'))))
        else:
            return None
        pos += sum(len(n.text or '') for n in child.iter(W+'t'))
    if fields or opened:
        return None
    raw = ''.join(n.text or '' for n in p.iter(W+'t'))
    if pos != len(raw):
        return None
    leading = len(raw) - len(raw.lstrip())
    return [(a - leading, b - leading) for a, b in spans]


def touches(change, spans):
    lo, hi = change['start'], change['end']
    return any((a <= lo <= b if lo == hi else lo < b and hi > a) for a, b in spans)


def piece(run, text, italic=None):
    clone = deepcopy(run)
    node = clone.find(W+'t')
    node.text = text
    node.set(SPACE, 'preserve')
    if italic is not None:
        props = clone.find(W+'rPr')
        if props is None:
            props = xml.Element(W+'rPr')
            clone.insert(0, props)
        flag = props.find(W+'i')
        if flag is None:
            flag = xml.Element(W+'i')
            index = next((i for i, n in enumerate(props)
                          if n.tag not in (W+'rStyle', W+'rFonts', W+'b', W+'bCs')), len(props))
            props.insert(index, flag)
        flag.set(W+'val', '1' if italic else '0')
    return clone


def target_map(rels):
    return {node.get('Id'): node.get('Target') for node in rels
            if node.get('Type') == HYPERLINK and node.get('TargetMode') == 'External'
            and node.get('Target') and node.get('Id')}


def hyperlinks(p, targets):
    return [targets.get(n.get(RID), '') for n in p.iter(W+'hyperlink')]


def make_link(run, url, rels):
    if not url.startswith(RULES['doi_prefix']) or not SAFE_ID.fullmatch(url[len(RULES['doi_prefix']):]):
        raise ValueError('Invalid DOI hyperlink.')
    ids = {r.get('Id') for r in rels}
    idx = len(ids) + 1
    while 'rId'+str(idx) in ids:
        idx += 1
    identifier = 'rId'+str(idx)
    xml.SubElement(rels, '{'+REL_NS+'}Relationship', Id=identifier, Target=url,
                   Type=HYPERLINK, TargetMode='External')
    link = xml.Element(W+'hyperlink')
    link.set(RID, identifier)
    label = piece(run, url, False)
    props = label.find(W+'rPr')
    color = props.find(W+'color')
    if color is None:
        color = xml.SubElement(props, W+'color')
    color.attrib.clear()
    color.set(W+'val', '000000')
    link.append(label)
    return link


def style_boundaries(paragraph):
    """Report offsets where text replacement would merge different run styles."""
    raw = ''.join(node.text or '' for node in paragraph.iter(W+'t'))
    offset = len(raw.lstrip()) - len(raw)
    previous = None
    boundaries = []
    for run in paragraph.iter(W+'r'):
        value = ''.join(node.text or '' for node in run.findall(W+'t'))
        if not value:
            continue
        properties = run.find(W+'rPr')
        style = xml.tostring(properties) if properties is not None else b''
        if previous is not None and style != previous and 0 < offset < len(raw.strip()):
            boundaries.append(offset)
        previous = style
        offset += len(value)
    return boundaries


def apply_changes(p, changes, rels):
    """Edit ordinary runs or a single explicitly approved, whole DOI hyperlink."""
    text, flags = read_paragraph(p)
    targets = target_map(rels)
    spans = barriers(p, targets)
    if spans is None or any(touches(change, spans) for change in changes):
        raise ValueError(PROTECTED)
    expected = render(text, changes, flags)
    original_links = hyperlinks(p, targets)
    added = [c['url'] for c in changes if c.get('url')]
    updates = [c['previous_url'] for c in changes if 'previous_url' in c]
    if len(added) > 1 or (added and original_links != updates):
        raise ValueError('Cannot safely insert another link here.')
    raw = ''.join(n.text or '' for n in p.iter(W+'t'))
    leading = len(raw) - len(raw.lstrip())
    for change in sorted(changes, key=lambda c: (c['start'], c['end']), reverse=True):
        lo, hi = change['start'], change['end']
        if lo == hi == len(text) and change.get('replacement') == '.' and len(original_links) == 1:
            link, = p.findall(W+'hyperlink')
            if link is p[-1] and not link.tail and text.endswith(original_links[0].split('doi.org/')[-1]):
                run = xml.Element(W+'r')
                xml.SubElement(run, W+'t').text = '.'
                link.addnext(run)
                continue
        if 'previous_url' in change:
            link, = p.findall(W+'hyperlink')
            runs = link.findall(W+'r')
            if (len(runs) != 1 or len(runs[0].findall(W+'t')) != 1
                    or runs[0].findtext(W+'t') != text[lo:hi] or text.count(text[lo:hi]) != 1
                    or any(link.get(W+k) for k in ('anchor', 'docLocation'))):
                raise ValueError('The DOI spans different text or styles. Check the link in Word.')
            # Relationships can be shared by other paragraphs. Allocate a fresh ID.
            revised = make_link(runs[0], change['url'], rels)
            link.set(RID, revised.get(RID))
            link.replace(runs[0], revised[0])
            continue
        offset = -leading
        parts = []
        for run in p.iter(W+'r'):
            value = ''.join(n.text or '' for n in run.findall(W+'t'))
            a, b = max(0, lo-offset), min(len(value), hi-offset)
            offset += len(value)
            # At a run boundary, anchor an insertion to the preceding run.
            insertion = lo == hi and a == b and (0 < a <= len(value) or lo == 0 == offset - len(value))
            if a >= b and not insertion:
                continue
            if run.getparent() is not p:
                raise ValueError('A selection overlaps an existing Word link. Edit it in Word.')
            parts.append((run, value, a, b))
        if not parts:
            raise ValueError('Cannot locate this change. Scan the document again.')
        replacement = change.get('replacement')
        if replacement and len(parts) > 1:
            styles = {xml.tostring(r.find(W+'rPr')) if r.find(W+'rPr') is not None else None
                      for r, _, _, _ in parts}
            if len(styles) > 1:
                raise ValueError('The replacement crosses different Word styles. Edit it in Word.')
        for index, (run, value, a, b) in enumerate(parts):
            if a:
                run.addprevious(piece(run, value[:a]))
            middle = value[a:b] if replacement is None else (replacement if not index else '')
            if middle and change.get('url'):
                url = change['url']
                trailing_stop = middle.endswith(url + '.')
                if trailing_stop:
                    middle = middle[:-1]
                if not middle.endswith(url):
                    raise ValueError('Link text does not match the approved DOI.')
                if middle[:-len(url)]:
                    run.addprevious(piece(run, middle[:-len(url)], False))
                run.addprevious(make_link(run, url, rels))
                if trailing_stop:
                    run.addprevious(piece(run, '.', False))
            elif middle:
                run.addprevious(piece(run, middle, change.get('italic')))
            if value[b:]:
                run.addprevious(piece(run, value[b:]))
            p.remove(run)
    if read_paragraph(p) != expected or hyperlinks(p, target_map(rels)) != (added or original_links):
        raise ValueError('Edited text, italics or links failed verification. No copy created.')


def parse_part(data):
    node = xml.fromstring(data, xml.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))
    if node.getroottree().docinfo.doctype:
        raise ValueError('Unsupported document declarations.')
    return node


def detach_chart(src, name, relationships, rel, changes):
    """Detach only a cached chart's file link, never an embedded or active object."""
    match = re.fullmatch(r'word/charts/_rels/(chart[0-9]+\.xml)\.rels', name)
    if not match or rel.get('Type') != OFFICE_NS + '/oleObject' or not rel.get('Target', '').lower().startswith('file:'):
        return False
    chart_name = 'word/charts/' + match[1]
    chart = changes.get(chart_name)
    if chart is None:
        chart = parse_part(src.read(chart_name))
    c = '{http://schemas.openxmlformats.org/drawingml/2006/chart}'
    links = [node for node in chart.iter(c+'externalData') if node.get(RID) == rel.get('Id')]
    refs = list(chart.iter(c+'numRef')) + list(chart.iter(c+'strRef'))
    if (not rel.get('Id') or len(links) != 1 or links[0].getparent() is not chart or
            any(node is not links[0] and node.get(RID) == rel.get('Id') for node in chart.iter()) or
            not refs or any(not list(ref.iter(c+'pt')) for ref in refs)):
        return False
    chart.remove(links[0])
    relationships.remove(rel)
    changes[chart_name] = chart
    changes[name] = relationships
    return True


def validate_package(src, *, allow_charts=False):
    """Check package parts before reading a manuscript or copying it back to Word."""
    seen = set()
    changes = {}
    for name in src.namelist():
        part = name.casefold()
        if (part in seen or part.startswith('/') or '\\' in part or ':' in part
                or '..' in part.split('/') or part.startswith(('word/activex/', 'word/embeddings/'))):
            raise ValueError('Choose a Word document without embedded objects or ambiguous package parts.')
        seen.add(part)
        if part.endswith('.rels'):
            relationships = parse_part(src.read(name))
            for rel in list(relationships):
                kind = rel.get('Type', '').rsplit('/', 1)[-1].casefold()
                if (allow_charts and kind == 'oleobject' and rel.get('TargetMode', '').lower() == 'external'
                        and detach_chart(src, name, relationships, rel, changes)):
                    continue
                if (kind in ('vbaproject', 'oleobject', 'control', 'afchunk')
                        or (rel.get('TargetMode', '').lower() == 'external' and kind != 'hyperlink')):
                    raise ValueError('Remove linked resources or active objects before uploading this file.')
    types = parse_part(src.read('[Content_Types].xml'))
    if any(any(key in n.get('ContentType', '').lower() for key in ('macroenabled', 'vbaproject', 'activex'))
           for n in types):
        raise ValueError('Choose a macro-free Word document.')
    return changes


def reference_layout(p, styles):
    """Read effective paragraph properties from direct formatting and named styles."""
    props = p.find(W+'pPr')
    style_node = props.find(W+'pStyle') if props is not None else None
    style_id = style_node.get(W+'val') if style_node is not None else None
    by_id = {style.get(W+'styleId'): style for style in styles.findall(W+'style')} if styles is not None else {}
    style = by_id.get(style_id)
    name_node = style.find(W+'name') if style is not None else None
    name = name_node.get(W+'val', '') if name_node is not None else style_id or ''
    layers = [props]
    seen = set()
    current = style
    while current is not None and current.get(W+'styleId') not in seen:
        seen.add(current.get(W+'styleId'))
        layers.append(current.find(W+'pPr'))
        parent = current.find(W+'basedOn')
        current = by_id.get(parent.get(W+'val')) if parent is not None else None

    def value(tag, attr):
        for layer in layers:
            node = layer.find(W+tag) if layer is not None else None
            if node is not None and node.get(W+attr) is not None:
                return node.get(W+attr)
        return None

    def near(raw, expected):
        try:
            return abs(int(raw) - expected) <= 2
        except (TypeError, ValueError):
            return False

    issues = []
    def add(message, suggestion):
        issues.append(dict(rule_id='REFERENCE_PARAGRAPH_LAYOUT', severity='warning', start=None, end=None,
                           message=message, suggestion=suggestion, color='blue'))

    if not name or not re.fullmatch(r'92[. _-]*reference[ _-]*text', name, re.I):
        add('Reference paragraph style differs or could not be read', 'Check 92. Reference text')
    hanging = value('ind', 'hanging')
    left = value('ind', 'left') or value('ind', 'start')
    first = value('ind', 'firstLine')
    if not near(hanging, 425) or (left is not None and not near(left, 0)) or (first is not None and not near(first, 0)):
        add('Reference indentation differs', 'Left 0 cm, hanging 0.75 cm')
    before, after = value('spacing', 'before'), value('spacing', 'after')
    if (before is not None and not near(before, 0)) or not near(after, 60):
        add('Reference paragraph spacing differs', 'Before 0 pt, after 3 pt')
    tabs = next((layer.find(W+'tabs') for layer in layers
                 if layer is not None and layer.find(W+'tabs') is not None), None)
    stops = [tab for tab in tabs if tab.get(W+'val') != 'clear'] if tabs is not None else []
    if len(stops) != 1 or stops[0].get(W+'val') != 'left' or not near(stops[0].get(W+'pos'), 425):
        add('Reference tab stop differs or is unavailable', 'Left tab stop at 0.75 cm')
    return issues


def process(raw, scan, selections=None, *, web=False, citations=False, disconnect_charts=False):
    """Verify each selected plan against its source or replay a local operation."""
    if not raw or len(raw) > MAX_FILE:
        raise ValueError('Choose a non-empty .docx file up to 20 MB.')
    try:
        with ZipFile(BytesIO(raw)) as src:
            names = src.namelist()
            if (len(names) > 3000 or len(set(names)) != len(names)
                    or DOC not in names or '[Content_Types].xml' not in names
                    or any('vbaproject' in n.lower() or '_xmlsignatures/' in n for n in names)
                    or any(i.flag_bits & 1 or i.compress_type not in (0, 8) for i in src.infolist())
                    or sum(i.file_size for i in src.infolist()) > MAX_EXPANDED
                    or src.getinfo(DOC).file_size > 12*1024*1024):
                raise ValueError('Choose a standard, unsigned .docx file without macros or encryption.')
            charts = validate_package(src, allow_charts=web)
            if charts and selections is not None and not disconnect_charts:
                raise ValueError('Approve disconnecting the linked chart before downloading.')
            key = document_key(raw) if web else None
            doc = parse_part(src.read(DOC))
            rels = parse_part(src.read(RELS)) if RELS in names else xml.Element(
                '{'+REL_NS+'}Relationships', nsmap={None: REL_NS})
            targets = target_map(rels)
            if doc.find(W+'body') is None:
                raise ValueError('Unsupported Word document structure.')
            paragraphs = doc.find(W+'body').findall(W+'p')
            styles = parse_part(src.read('word/styles.xml')) if 'word/styles.xml' in names else None
            inputs = []
            for p in paragraphs:
                item = dict(zip(('text', 'italics'), read_paragraph(p)))
                style = p.find(W+'pPr/'+W+'pStyle')
                outline = p.find(W+'pPr/'+W+'outlineLvl')
                item['heading'] = ((style is not None and style.get(W+'val', '').lower().startswith('heading'))
                                   or (outline is not None and outline.get(W+'val') in tuple('012345678')))
                inputs.append(item)
            report = scan(inputs)
            refs = report['references']
            if selections is None:
                if charts:
                    report['charts'] = len(charts) // 2
                if citations and refs:
                    end = refs[0]['paragraph_index']
                    while end and not inputs[end - 1]['text']:
                        end -= 1
                    report['body'] = [p['text'] for p in inputs[:max(0, end - 1)]]
                for ref in refs:
                    idx = ref['paragraph_index']
                    layout = reference_layout(paragraphs[idx], styles)
                    ref['findings'].extend(layout)
                    report['summary']['warnings'] += len(layout)
                    ref['italics'] = inputs[idx]['italics']
                    ref['links'] = hyperlinks(paragraphs[idx], targets)
                    if web:
                        ref['source_id'] = paragraph_key(key, idx)
                        ref['style_boundaries'] = style_boundaries(paragraphs[idx])
                    spans = barriers(paragraphs[idx], targets)
                    if spans is None or any(a <= 0 and b >= len(ref['text']) for a, b in spans):
                        ref['protected'] = PROTECTED
                    elif spans:
                        ref['barriers'] = spans
                return report
            if not isinstance(selections, list) or len(selections) > len(refs):
                raise ValueError('Invalid selection. Scan again.')
            if not selections:
                return raw
            pending = {ref['paragraph_index']: ref for ref in refs}
            for choice in selections:
                if (not isinstance(choice, dict) or type(choice.get('index')) is not int
                        or not isinstance(choice.get('items'), list) or not choice['items']):
                    raise ValueError('Invalid selection. Scan again.')
                idx = choice['index']
                ref = pending.pop(idx, None)
                if not ref or ref['text'] != choice['text']:
                    raise ValueError('This document has changed. Scan it again.')
                flags = inputs[idx]['italics']
                links = hyperlinks(paragraphs[idx], targets)
                changes = []
                allowed = None
                for item in choice['items']:
                    if not isinstance(item, dict):
                        raise ValueError('Invalid edit. Scan again.')
                    if web or 'receipt' in item:
                        source = paragraph_key(key, idx) if web else None
                        change = approved(ref['text'], flags, links, item, source)
                    else:
                        # In-process callers can replay local edits. HTTP always requires receipts.
                        if allowed is None:
                            row, = review([ref['text']], 'local', None, italics=[flags], links=[links])
                            allowed = {(op['rule'], op['start'], op['end']): op['change']
                                       for op in row['glassbox']['operations'] if 'change' in op}
                        change = allowed.get((item['rule'], item['start'], item['end']))
                    if not change:
                        raise ValueError(f"Reference {ref['reference_number']} requires manual editing in Word.")
                    changes.append(change)
                apply_changes(paragraphs[idx], changes, rels)
            out = BytesIO()
            parts = {DOC: doc, **charts}
            if target_map(rels) != targets:
                parts[RELS] = rels
            with ZipFile(out, 'w', ZIP_DEFLATED) as dst:
                for name in names + [n for n in parts if n not in names]:
                    dst.writestr(name, xml.tostring(parts[name], encoding='UTF-8', xml_declaration=True)
                                 if name in parts else src.read(name))
            return out.getvalue()
    except (BadZipFile, xml.XMLSyntaxError, CompressionError, RuntimeError, KeyError, EOFError, OSError) as exc:
        raise ValueError('Cannot read this file. Choose a valid, unencrypted .docx document.') from exc
