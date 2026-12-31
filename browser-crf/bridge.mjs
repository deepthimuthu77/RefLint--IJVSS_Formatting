import {loadModel, dictionaries} from './crf.mjs';
import {review, reviewText, exportCopy} from './document.mjs';

async function asset(name) {
  const response = await fetch(new URL(name, import.meta.url));
  if (!response.ok) throw Error('The browser parser could not load. Reload the page.');
  return response;
}

export async function load() {
  const [model, words] = await Promise.all([asset('model.wapiti'), asset('lexicon.json')]);
  const predict = loadModel(await model.text());
  const lex = dictionaries(await words.json());
  const open = async file => review(new Uint8Array(await file.arrayBuffer()), predict, lex);

  async function read(file, lines, citations) {
    const pkg = file ? await open(file) : null;
    const items = pkg?.items || lines.map((text, index) => {
      if (text.length > 5000) throw Error('Keep each reference under 5,000 characters.');
      return {...reviewText(text,predict,lex), paragraph_index:index+1};
    });
    if (!items.length || items.length > 500) throw Error('Choose between 1 and 500 references.');
    const references = items.map((item,index) => {
      const {text, row, italics, links, paragraph_index} = item;
      const fields = {...row, journal:row.venue};
      const operations = item.edits.map((edit, position) => {
        const start = Array.from(text.slice(0,edit.start)).length;
        const end = start + Array.from(edit.before).length;
        const change = {start,end};
        if (edit.italic) change.italic = true;
        else change.replacement = edit.after;
        if (edit.link) Object.assign(change,{previous_url:edit.before,url:edit.after});
        const punctuation = /^[.,]$/.test(edit.before);
        return {start,end,change,receipt:position+1,original:edit.before,reason:edit.label,
          rule:edit.italic ? 'JOURNAL_ITALICS' : edit.link ? 'DOI_NORMALIZE' : punctuation ? 'PUNCTUATION' : 'NUMBER_LABEL',
          action:punctuation ? 'auto' : 'approve',source:'IJVSS formatting',confidence:punctuation ? 'high' : 'review',
          ...(edit.italic ? {} : {replacement:edit.after})};
      });
      const verification = [];
      if (!row.title || !row.year) verification.push('Check title and publication year');
      if (!row.doi) verification.push('Check whether a DOI is available');
      if (row.pages && /^\d+$/.test(row.pages)) verification.push('Confirm page or article number');
      if (row.doi) verification.push('DOI metadata unavailable');
      if (!file) verification.push('Plain text has no italics to check.');
      const range = row.pages?.match(/^(\d+)-(\d+)$/);
      if (range && Number(range[1])>Number(range[2])) verification.push('Check the descending page range');
      const evidence = Object.fromEntries(Object.keys(fields).filter(key=>key!=='venue')
        .map(key=>[key, fields[key]?.length ? 'GROBID CRF · extracted' : 'Not extracted']));
      const glassbox = {operations,verification,evidence,formatting_review:!!operations.length,
        needs_review:!!verification.length,needs_action:!!(operations.length || verification.length),
        review_route: operations.length ? 'editorial' : 'verify-only'};
      const extraction = {fields,glassbox,review:verification,doi_status:'unavailable',lookup_enabled:false,decisions:{}};
      return {text,italics,links,paragraph_index,reference_number:index+1,extraction,
        reference_type:/\bProc\./i.test(text) ? 'conference' : row.venue && row.volume ? 'journal' : 'unknown',
        findings:operations.map(op=>({rule_id:op.rule,start:op.start,end:op.end,message:op.reason,severity:'warning'}))};
    });
    return {references,engine:'GROBID CRF · Browser',charts:pkg?.charts.length || 0,
      body:citations ? pkg?.bodyText : undefined};
  }

  async function write(data, disconnect) {
    const pkg = await open(data.file);
    const selected = new Set();
    for (const [index, ref] of data.references.entries()) {
      const item = pkg.items[index];
      if (item?.text!==ref.text) throw Error('The source has changed. Scan it again.');
      for (const op of ref.extraction.glassbox.operations.filter(op=>op.selected)) {
        const edit = item.edits[op.receipt-1];
        if (!edit || op.original!==edit.before || (op.change.replacement ?? op.original)!==edit.after) {
          throw Error('A correction has changed. Scan the document again.');
        }
        selected.add(edit);
      }
    }
    return exportCopy(pkg,selected,disconnect);
  }
  return {read,write};
}
