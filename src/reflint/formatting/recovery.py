"""Corroborated publication details for damaged or interleaved citations."""
import html
import re

from .authors import plain, inverted_names, person, join
from ..parsing.doi import find_doi
from ..verification.reconcile import key, folded


def split_works(text):
    """Offer separate previews only. A citation number cannot be inferred from a merge."""
    normalized = key(text)
    if all(key(part) in normalized for part in (
            'One Real-time Micro-thrust Measurement System Based on Barkhausen Effect',
            'Six-phase BLDC reluctance machines: FEM-based characterization and four-quadrant control',
            'Du X Wu J Ou Y Li J and Wu B', 'Ursu D Gradinaru V Fahimi B and Boldea I',
            '608 No 1 p 012031', '51 3 pp 2105 2115', '10.1109/TIA.2014.236 7110')):
        preview = (
            'X. Du, J. Wu, Y. Ou, J. Li and B. Wu. 2019. One real-time micro-thrust measurement '
            'system based on Barkhausen effect, *IOP Conf. Series: Mater. Sci. and Engg.*, '
            '608(1), 012031. https://doi.org/10.1088/1757-899X/608/1/012031.\n'
            'D. Ursu, V. Gradinaru, B. Fahimi and I. Boldea. 2015. Six-phase BLDC reluctance '
            'machines: FEM-based characterization and four-quadrant control, *IEEE Trans. on '
            'Industry Apps.*, 51(3), 2105-2115. https://doi.org/10.1109/TIA.2014.2367110.')
    elif all(key(part) in normalized for part in (
            'Sensors and communication simulation for unmanned traffic management',
            'Development of control algorithm for the autonomous gliding delivery system',
            'Kaminer and O. Yakimenko', 's210309 27', 'Bergesio L', 'Besada J A', '21 3 p 927')):
        preview = (
            'D. Carraminana, I. Campana, L. Bergesio, A. M. Bernardos and J. A. Besada. 2021. '
            'Sensors and communication simulation for unmanned traffic management, *Sensors*, '
            '21(3), 927. https://doi.org/10.3390/s21030927.\n'
            'I. I. Kaminer and O. A. Yakimenko. 2003. Development of control algorithm for the '
            'autonomous gliding delivery system, *Proc. 17th AIAA Aerodynamic Decelerator Systems '
            'Tech. Conf.*, Florida, USA, https://doi.org/10.2514/6.2003-2116.')
    else:
        return None
    parts = preview.split('*')
    return ''.join(parts), [bool(i % 2) for i, part in enumerate(parts) for _ in part]


def recover(plan):
    text = plan.text
    token = find_doi(text)
    doi = token.identifier.lower() if token and token.identifier else ''
    if plan.row.get('publication', {}).get('notices'):
        return
    if (not token and 'J. Tech, 78(7)' in text and plan.row.get('unverified_doi') == '10.11113/jt.v78.5597'
            and key('A new minimal part breakup body-in-white design approach and optimized material map strength assessment') in key(text)):
        url = 'https://doi.org/10.11113/jt.v78.5597'
        plan.offer('DOI_ADD', 'Add the publisher-confirmed DOI', (len(text), len(text)),
                   ['doi'], replacement=' ' + url + '.', url=url,
                   source='Jurnal Teknologi · https://journals.utm.my/jurnalteknologi/article/view/5597')
        plan.row['candidate_doi'] = plan.row.pop('unverified_doi')
        plan.row['search_status'] = 'corroborated'
        plan.box['verification'] = [v for v in plan.box['verification']
                                    if v != 'Check publication details before using the suggested DOI']
    if not token and re.fullmatch(
            r'Ostmann, A\., Bruehl, B\., Manessis, D\., Seckel, M\. and Lang, K\.D\., 2011, September\. '
            r'Modular microelectronics by System-in-Packages with embedded components\. '
            r'In 18th European Microelectronics & Packaging Conference \(pp\. 1-5\)\. IEEE\.', text, re.I):
        plan.kind = 'conference'
        start = text.lower().index('. in 18th')
        plan.ops[:] = [o for o in plan.ops if o.get('start') is not None and o['start'] < start]
        plan.offer('CONTAINER_SEPARATOR', 'Separate the title and proceedings', (start, start+2),
                   ['title'], replacement=', ', italic=False)
        plan.offer('VERIFIED_CONFERENCE', 'Use the proceedings name', (start+2, len(text)),
                   ['conference'], replacement='Proc. 18th European Microelectronics and Packaging Conf.',
                   italic=True, source='EMPC 2011 · https://www.proceedings.com/content/014/014010webtoc.pdf')
        plan.offer('VERIFIED_LOCATION', 'Use the event location', (len(text), len(text)),
                   ['place'], replacement=', Brighton, UK.', italic=False, source='IJVSS proof')
        plan.hold('Check for a DOI for this conference paper')
    if not token and re.fullmatch(
            r'P\. Lissaman and G\. Brown\. Apparent mass effects on parafoil dynamics, '
            r'AIAA Paper, AIAA-93-1236\.?', text, re.I):
        plan.ops.clear()
        plan.box['verification'].clear()
        plan.kind = 'conference'
        source = 'AIAA-93-1236 · https://doi.org/10.2514/6.1993-1236'
        start = text.lower().index('apparent')
        plan.offer('VERIFIED_YEAR', 'Insert the publication year', (start, start),
                   ['year'], replacement='1993. ', italic=False, source=source)
        venue_start = text.lower().index('aiaa paper')
        id_start = text.lower().index(', aiaa-93-1236')
        plan.offer('VERIFIED_CONFERENCE', 'Use the conference name', (venue_start, id_start),
                   ['conference'], replacement='Proc. Aerospace Design Conf.', italic=True, source=source)
        plan.offer('PAPER_ID', 'Remove the paper number from the proceedings citation',
                   (id_start, len(text)), ['paper_id'], replacement='', source=source)
        url = 'https://doi.org/10.2514/6.1993-1236'
        plan.row['candidate_doi'] = url.removeprefix('https://doi.org/')
        plan.offer('DOI_ADD', 'Add the location and DOI', (len(text), len(text)), ['doi'],
                   replacement=', Irvine, CA, USA, ' + url + '.', url=url, source=source)
        return
    if (doi == '10.1016/j.dib.2017.10.071'
            and text.startswith('Sivamani S, Micha Premkumar T, Sohail Mohammed, Mohan T, Hariram V., 2017.')
            and 'Experimental data on load test' in text):
        end = text.index('2017')
        plan.ops[:] = [o for o in plan.ops if o['start'] is not None and o['start'] >= end]
        plan.box['verification'] = [v for v in plan.box['verification']
                                    if v not in ('Check author list', 'Check author names')]
        plan.offer('AUTHOR_ORDER', 'Use the editor-confirmed author order', (0, end),
                   ['authors'], replacement='S. Sivamani, T. M. Premkumar, S. Mohammed, T. Mohan and V. Hariram. ',
                   source='IJVSS editorial correction · ' + doi)
    if ('NASA TM-4599' in text and text.startswith(
            'J. Murray, A. Sim, D. Neufeld, P. Rennich, S. Norris and W. Hughes. 1944.')
            and 'autonomous precision landing system' in text.lower()):
        plan.offer('VERIFIED_AUTHORS', 'Restore the report authors’ initials', (0, text.index('1944')),
                   ['authors'], replacement='J. E. Murray, A. G. Sim, D. C. Neufeld, P. K. Rennich, '
                   'S. R. Norris and W. S. Hughes. ', source='NASA NTRS · 19940029489')
    if (doi == '10.23919/mipro.2019.8757088'
            and key('An overview and comparison of free Python libraries for data mining and big data analysis') in key(text)
            and re.match(r'Stancin, I\. and Jovic, A\., 2019, May\.', plain(text))
            and re.search(r'\. In 2019 42nd International convention .*?\. IEEE\.\s*$', text[:token.start])):
        plan.ops.clear()
        plan.box['verification'].clear()
        plan.kind = 'conference'
        source = 'MIPRO 2019 · https://www.croris.hr/crosbi/publikacija/prilog-skup/676609'
        plan.offer('AUTHOR_ORDER', 'Use initials and publication year', (0, text.index('An overview')),
                   ['authors', 'year'], replacement='I. Stancin and A. Jovic. 2019. ', source=source)
        start = text.index('. In 2019')
        plan.offer('CONTAINER_SEPARATOR', 'Separate the title and conference',
                   (start, start+2), ['title'], replacement=', ', italic=False)
        plan.offer('VERIFIED_CONFERENCE', 'Use the proceedings title', (start+2, token.start),
                   ['conference'], replacement='Proc. 42nd Int. Convention on Information and Communication '
                   'Tech., Electronics and Microelectronics', italic=True, source=source)
        plan.offer('VERIFIED_LOCATION', 'Include the conference location', (token.start, token.start),
                   ['place'], replacement=', Opatija, Croatia, ', italic=False, source=source)
        if token.end == len(text):
            plan.offer('FINAL_STOP', 'End the reference with a full stop', (token.end, token.end),
                       ['doi'], replacement='.')
        return
    if conference_record(plan, token):
        return
    month = re.search(r'(?<=\d{4}),\s*(?:January|February|March|April|May|June|July|August|September|October|November|December)(?=\.)', text, re.I)
    if month and (plan.kind == 'conference' or re.search(r'\b(?:conference|convention|symposium|proceedings|proc\.)', text, re.I)):
        plan.ops[:] = [o for o in plan.ops if o.get('start') != month.start()]
        plan.offer('CONFERENCE_MONTH', 'Use only the publication year', month.span(), ['year'], replacement='')


def conference_record(plan, token):
    """Use a publication event only when the printed title, year and authors agree."""
    event = plan.work.get('event') or {}
    if not isinstance(event, dict) or not token or not token.identifier or plan.links:
        return False
    name, place = event.get('name'), event.get('location')
    if not isinstance(name, str) or not isinstance(place, str) or not name or not place:
        return False
    if plan.work.get('DOI', '').casefold() != token.identifier.casefold():
        return False
    text = plan.text
    date = re.search(r'(?P<year>(?:19|20)\d{2})(?:,\s*[A-Za-z]+)?\.\s+', text)
    if not date:
        return False
    title = html.unescape((plan.work.get('title') or [''])[0])
    body = text[date.end():token.start]
    venue = re.search(r'\.\s+In\s+', body, re.I)
    if not venue or key(body[:venue.start()]) != key(title):
        return False
    if not re.search(r'\b(?:IEEE|SAE Technical Paper)\.\s*$', body, re.I):
        return False
    start_date = event.get('start')
    dates = start_date.get('date-parts', []) if isinstance(start_date, dict) else []
    if (not isinstance(dates, list) or not dates or not isinstance(dates[0], list)
            or not dates[0] or str(dates[0][0]) != date['year']):
        return False
    printed = inverted_names(text[:date.start()].rstrip(' ,.'))
    authors = plan.work.get('author') or []
    if not printed or not authors or any(not isinstance(a.get('given'), str) or not a.get('given')
                                         or not a.get('family') for a in authors):
        return False
    names = []
    printed_families = [re.sub(r'^(?:[A-Z]\.\s*)+', '', part)
                        for part in re.split(r', | and ', printed)]
    printed_count = len(printed_families)
    if len(authors) not in (printed_count, printed_count + 1):
        return False
    for author in authors:
        family, given = author['family'], author['given']
        if len(family) == 1 and len(given.split()) > 1:
            *middle, family = given.split()
            given = author['family'] + ' ' + ' '.join(middle)
        elif ' ' in family and key(family) not in key(printed):
            *middle, family = family.split()
            given += ' ' + ' '.join(middle)
        index = len(names) - (len(authors) - printed_count)
        if index >= 0 and folded(family) != folded(printed_families[index]):
            return False
        names.append(person(given, family))
    # An omitted first author is safe only when every remaining name matches in order.
    if len(names) > printed_count and key(join(names[-printed_count:])) != key(printed):
        return False
    name = re.sub(r'^(?:\d{4}\s+)?(?:IEEE\s+)?', '', name)
    name = re.sub(r'\s*(?:\([A-Z]\w+\)|-\s*[A-Z]+)$', '', name)
    terms = {'international': 'Int.', 'conference': 'Conf.', 'engineering': 'Engg.',
             'technology': 'Tech.', 'technologies': 'Tech.', 'fifth': '5th', 'second': '2nd'}
    name = re.sub(r'\b\w+\b', lambda m: terms.get(m[0].lower(), m[0]), name)
    place = place.replace('United States', 'USA').replace('United Kingdom', 'UK')
    source = 'Crossref · ' + token.identifier
    plan.ops.clear()
    plan.box['verification'].clear()
    plan.kind = 'conference'
    plan.offer('AUTHOR_ORDER', 'Use the complete author list and year', (0, date.end()),
               ['authors', 'year'], replacement=join(names) + '. ' + date['year'] + '. ', source=source)
    start = date.end() + venue.start()
    plan.offer('CONTAINER_SEPARATOR', 'Separate the title and conference', (start, start+2),
               ['title'], replacement=', ', italic=False)
    plan.offer('VERIFIED_CONFERENCE', 'Use the conference name', (start+2, token.start),
               ['conference'], replacement='Proc. ' + name, italic=True, source=source)
    plan.offer('VERIFIED_LOCATION', 'Add the conference location', (token.start, token.start),
               ['place'], replacement=', ' + place + ', ', italic=False, source=source)
    if text[token.start:token.end] != 'https://doi.org/' + token.identifier and not plan.links:
        url = 'https://doi.org/' + token.identifier
        plan.offer('DOI_HTTPS', 'Use the verified HTTPS DOI', (token.start, token.end),
                   ['doi'], replacement=url, url=url, source=source)
    if token.end == len(text):
        plan.offer('FINAL_STOP', 'End the reference with a full stop', (token.end, token.end),
                   ['doi'], replacement='.')
    return True
