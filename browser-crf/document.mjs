import {unzipSync, zipSync} from './fflate.mjs';
import {parse} from './crf.mjs';

const W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main';
const R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const C = 'http://schemas.openxmlformats.org/drawingml/2006/chart';
const P = 'http://schemas.openxmlformats.org/package/2006/relationships';
const XML = 'http://www.w3.org/XML/1998/namespace';
const main = 'word/document.xml';
const rels = 'word/_rels/document.xml.rels';
const utf8 = new TextDecoder('utf-8', {fatal:true});
const encode = node => new TextEncoder().encode(new XMLSerializer().serializeToString(node));
const nodes = (parent, ns, name) => [...parent.getElementsByTagNameNS(ns, name)];
const invalid = message => { throw new Error(message); };

function xml(bytes) {
  const source = utf8.decode(bytes);
  if (/<!DOCTYPE|<!ENTITY/i.test(source)) invalid('Unsupported XML declarations.');
  const doc = new DOMParser().parseFromString(source, 'application/xml');
  if (doc.querySelector('parsererror')) invalid('The Word document contains invalid XML.');
  return doc;
}

function readPackage(bytes) {
  if (!bytes.length || bytes.length > 20 * 1024 * 1024) invalid('Choose a DOCX file up to 20 MB.');
  const seen = new Set();
  let size = 0;
  const parts = unzipSync(bytes, {filter(entry) {
    const name = entry.name.toLowerCase();
    size += entry.originalSize;
    if (seen.size >= 3000 || size > 80 * 1024 * 1024 || seen.has(name) ||
        /(^\/|\\|:|(^|\/)\.\.(\/|$)|^word\/(activex|embeddings)\/|^_xmlsignatures\/|vbaproject|^__proto__$)/i.test(name) ||
        (name === main && entry.originalSize > 12 * 1024 * 1024) ||
        ![0,8].includes(entry.compression) || entry.size > bytes.length) {
      invalid('Choose an unsigned DOCX without embedded objects or unsafe package parts.');
    }
    seen.add(name);
    return true;
  }});
  if (!parts[main] || !parts['[Content_Types].xml'] ||
      /macroenabled|vbaproject|activex/i.test(utf8.decode(parts['[Content_Types].xml']))) {
    invalid('Choose a standard, macro-free Word document.');
  }
  const changes = new Map();
  const links = new Map();
  const charts = [];
  for (const name of Object.keys(parts).filter(n => n.toLowerCase().endsWith('.rels'))) {
    const doc = xml(parts[name]);
    const ids = new Set();
    for (const rel of nodes(doc, P, 'Relationship')) {
      const type = rel.getAttribute('Type') || '';
      const id = rel.getAttribute('Id');
      if (!id || ids.has(id)) invalid('Ambiguous Word relationships.');
      ids.add(id);
      const external = rel.getAttribute('TargetMode')?.toLowerCase() === 'external';
      if (type === R + '/hyperlink' && external) {
        if (!/^https?:\/\//i.test(rel.getAttribute('Target'))) invalid('Only HTTP and HTTPS links are supported.');
        if (name === rels) links.set(id, rel);
        continue;
      }
      const chart = name.match(/^word\/charts\/_rels\/(chart\d+\.xml)\.rels$/);
      if (external && chart && type === R + '/oleObject' && /^file:/i.test(rel.getAttribute('Target'))) {
        const path = 'word/charts/' + chart[1];
        const data = changes.get(path) || xml(parts[path]);
        const matches = nodes(data,C,'externalData').filter(node=>node.getAttributeNS(R,'id') === id);
        const refs = [...nodes(data,C,'numRef'), ...nodes(data,C,'strRef')];
        if (matches.length !== 1 || !refs.length || refs.some(ref=>!nodes(ref,C,'pt').length)) {
          invalid('This linked chart has no complete cached data. Ask the author for a static chart.');
        }
        matches[0].remove();
        rel.remove();
        changes.set(path, data);
        changes.set(name, doc);
        charts.push(path);
      } else if (external || /\/(?:oleobject|control|vbaproject|afchunk)$/i.test(type)) {
        invalid('Unsupported external resource or active object. Remove it before processing.');
      }
    }
  }
  const doc = xml(parts[main]);
  if (['object','altChunk','control'].some(tag=>nodes(doc,W,tag).length)) invalid('Unsupported active Word object.');
  return {parts, doc, changes, links, charts};
}

function paragraphText(p) {
  const runs = [];
  let text = '';
  for (const element of p.getElementsByTagNameNS(W,'*')) {
    if (element.localName === 'tab') text += '\t';
    if (element.localName === 'br') text += '\n';
    if (element.localName !== 't') continue;
    const start = text.length;
    text += element.textContent;
    runs.push({element, start, end:text.length});
  }
  return {text,runs};
}

function proposalList(p, info, row, links) {
  const {text,runs} = info;
  const edits = [];
  if (['ins','del','fldChar','instrText','drawing','sdt','moveFrom','moveTo'].some(tag=>nodes(p,W,tag).length)) return edits;
  function propose(start, before, after, label, italic=false, link=null) {
    const run = runs.find(r=>start>=r.start && start+before.length<=r.end);
    if (!run || !before || text.slice(start,start+before.length)!==before) return;
    const parent = run.element.parentElement;
    if (parent.localName !== 'r' || parent.children.length > 2 ||
        [...parent.children].some(n=>!['rPr','t'].includes(n.localName))) return;
    const container = parent.parentElement;
    if (container !== p && !(link && container.localName === 'hyperlink')) return;
    if (edits.some(e=>start < e.start+e.before.length && e.start < start+before.length)) return;
    edits.push({start,before,after,label,italic,link,element:run.element,offset:start-run.start});
  }
  const dateComma = text.match(/\b(?:19|20)\d{2},(?=\s+\p{Lu})/u);
  if (dateComma) propose(dateComma.index+4,',','.','Use a full stop after the year');
  const year = text.match(/\b(?:19|20)\d{2}\./);
  const comma = text.match(/,\s+and\s+(?=[A-Z])/);
  if (comma && year && comma.index < year.index && text.slice(0,year.index).lastIndexOf(' and ')===comma.index+1) {
    propose(comma.index,',','','Remove comma before “and”');
  }
  if (row.venue && text.indexOf(row.venue)===text.lastIndexOf(row.venue)) {
    const position = text.indexOf(row.venue);
    const suffix = text.slice(position+row.venue.length);
    if (position>0 && /^\.?\s*,\s*(?:vol\.?\s*)?\d/i.test(suffix)) {
      const separator = text.slice(0,position).match(/\.\s+$/);
      if (separator && row.title && text.slice(0,separator.index).endsWith(row.title)) {
        propose(separator.index,'.',',','Use a comma after the paper title');
      }
      const run = runs.find(r=>position>=r.start && position+row.venue.length<=r.end);
      const italic = run && nodes(run.element.parentElement,W,'i')[0];
      if (run && (!italic || ['0','false','off'].includes(italic.getAttributeNS(W,'val')))) {
        propose(position,row.venue,row.venue,'Italicise journal name',true);
      }
      const volume = suffix.match(/^\.?\s*,\s*(vol\.?\s+)(?=\d)/i);
      if (volume) propose(position+row.venue.length+volume[0].indexOf(volume[1]),volume[1],'','Remove volume label');
      const number = suffix.match(/,\s*((?:art\.?|article)\s*(?:no\.?|number)\s+)(?=\d)/i);
      if (number) propose(position+row.venue.length+number.index+number[0].indexOf(number[1]),number[1],'','Remove article number label');
    }
  }
  const doi = text.match(/https?:\/\/(?:dx\.)?doi\.[^\s]+/i);
  if (doi) {
    const before = doi[0].replace(/[.,;]+$/,'');
    const after = before.replace(/[\u200b-\u200d\ufeff]/g,'').replace(/^https?:\/\/(?:dx\.)?doi\.org\//i,'https://doi.org/');
    if (after!==before && /^https:\/\/doi\.org\/10\.\d{4,9}\/[\w.()/:;+-]+$/i.test(after)) {
      const run = runs.find(r=>r.start<=doi.index && r.end>=doi.index+before.length);
      const anchor = run?.element.parentElement.parentElement;
      const id = anchor?.getAttributeNS(R,'id');
      const link = links.get(id);
      if (!id || (link && link.getAttribute('Target')===before && nodes(p.ownerDocument,W,'hyperlink').filter(a=>a.getAttributeNS(R,'id')===id).length===1)) {
        propose(doi.index,before,after,'Normalise DOI and matching link',false,link);
      }
    }
  }
  return edits;
}

export function reviewText(text, predict, lex) {
  const p = document.createElementNS(W, 'w:p');
  const run = p.appendChild(document.createElementNS(W, 'w:r'));
  run.appendChild(document.createElementNS(W, 'w:t')).textContent = text;
  const row = parse(text,predict,lex);
  const edits = proposalList(p,paragraphText(p),row,new Map()).filter(edit=>!edit.italic);
  return {text,row,edits};
}

export function review(bytes, predict, lex) {
  const pkg = readPackage(bytes);
  const body = nodes(pkg.doc,W,'body')[0];
  const paragraphs = [...body.children].filter(n=>n.namespaceURI===W && n.localName==='p');
  const items = [];
  const bodyText = [];
  let started = false;
  for (const p of paragraphs) {
    const info = paragraphText(p);
    const text = info.text.trim();
    if (!started) {
      bodyText.push(info.text);
      started = /^(?:(?:\d+|[IVXLC]+)[.)]?\s*)?references\s*[:.]?\s*(?:\(\d+\)|\d+)?$/i.test(text);
      continue;
    }
    if (!text) continue;
    if (/^(?:appendi(?:x|ces)|acknowledg(?:e)?ments?|author biographies|ijvss authors checklist|points to check|s\.\s*no\.?|supplement|declarations|funding|conflict of interest)\b/i.test(text) ||
        /^(?:heading|title)/i.test(nodes(p,W,'pStyle')[0]?.getAttributeNS(W,'val') || '')) break;
    if (text.length>5000 || items.length>=500) invalid('Too many references or an unusually long entry.');
    const row = parse(text,predict,lex);
    const flags = Array(info.text.length).fill(false);
    for (const run of info.runs) {
      const italic = nodes(run.element.parentElement,W,'i')[0];
      if (italic && !['0','false','off'].includes(italic.getAttributeNS(W,'val'))) {
        flags.fill(true,run.start,run.end);
      }
    }
    const leading = info.text.length - info.text.trimStart().length;
    const italics = [];
    let cursor = leading;
    for (const character of text) {
      italics.push(flags[cursor]);
      cursor += character.length;
    }
    const links = nodes(p,W,'hyperlink').map(node=>pkg.links.get(node.getAttributeNS(R,'id'))?.getAttribute('Target')).filter(Boolean);
    const edits = proposalList(p,info,row,pkg.links);
    for (const edit of edits) edit.start -= leading;
    items.push({text,row,edits,italics,links,paragraph_index:paragraphs.indexOf(p)});
  }
  if (!items.length) invalid('No references found. Use a standalone References heading.');
  return {...pkg,items,bodyText};
}

function apply(edit) {
  const {element,offset,before,after,italic,link} = edit;
  const value = element.textContent;
  if (value.slice(offset,offset+before.length)!==before) invalid('The reference changed. Reopen the file.');
  const left = value.slice(0,offset), right = value.slice(offset+before.length);
  if (italic) {
    const run = element.parentElement;
    const fragment = run.ownerDocument.createDocumentFragment();
    for (const [text,style] of [[left,false],[after,true],[right,false]]) {
      if (!text) continue;
      const copy = run.cloneNode(true);
      const t = nodes(copy,W,'t')[0];
      t.textContent = text;
      t.setAttributeNS(XML,'xml:space','preserve');
      if (style) {
        let props = nodes(copy,W,'rPr')[0];
        if (!props) {
          props = copy.ownerDocument.createElementNS(W,'w:rPr');
          copy.prepend(props);
        }
        for (const tag of ['i','iCs']) {
          const node = nodes(props,W,tag)[0] || props.appendChild(copy.ownerDocument.createElementNS(W,'w:'+tag));
          node.setAttributeNS(W,'w:val','1');
        }
      }
      fragment.append(copy);
    }
    run.replaceWith(fragment);
  } else {
    element.textContent = left+after+right;
    element.setAttributeNS(XML,'xml:space','preserve');
    if (link) link.setAttribute('Target',after);
  }
}

export function exportCopy(pkg, selected, disconnect) {
  if (!selected.size) invalid('Select at least one correction.');
  if (pkg.charts.length && !disconnect) invalid('Approve disconnecting the linked chart before downloading.');
  const edits = pkg.items.flatMap(item=>item.edits).filter(edit=>selected.has(edit));
  if (edits.length!==selected.size) invalid('Check the selected corrections.');
  for (const edit of edits.sort((a,b)=>b.start-a.start)) {
    apply(edit);
    if (edit.link) pkg.changes.set(rels,edit.link.ownerDocument);
  }
  pkg.changes.set(main,pkg.doc);
  for (const [name,doc] of pkg.changes) pkg.parts[name] = encode(doc);
  return zipSync(pkg.parts,{level:6});
}
