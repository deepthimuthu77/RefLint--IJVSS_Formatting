import {loadModel, dictionaries, parse} from './crf.mjs';

import {review, exportCopy} from './document.mjs';
const file = document.getElementById('file');
const download = document.getElementById('download');
const disconnect = document.getElementById('disconnect');
const notice = document.getElementById('notice');
const run = document.getElementById('run');
const status = document.getElementById('status');
const results = document.getElementById('results');
async function asset(path) {
  const response = await fetch(path);
  if (!response.ok) throw Error('Model files unavailable');
  return response;
}
try {
  const [model, lexicon] = await Promise.all([asset('./model.wapiti'), asset('./lexicon.json')]);
  const predict = loadModel(await model.text());
  const lex = dictionaries(await lexicon.json());
  status.textContent = 'Ready. References are processed in this browser.';
  run.disabled = file.disabled = false;
  let source;
  let selected = new Set();
  const refresh = () => {
    download.disabled = !selected.size || (!notice.hidden && !disconnect.checked);
    download.textContent = 'Download corrected copy (' + selected.size + ' selected)';
  };
  disconnect.onchange = refresh;
  file.onchange = async () => {
    const input = file.files[0];
    if (!input) return;
    file.disabled = run.disabled = true;
    results.replaceChildren();
    source = null;
    selected.clear();
    download.hidden = notice.hidden = true;
    disconnect.checked = false;
    status.textContent = 'Reading references…';
    try {
      if (!/\.docx$/i.test(input.name) || input.size > 20*1024*1024) throw Error('Choose a DOCX file up to 20 MB.');
      const bytes = new Uint8Array(await input.arrayBuffer());
      const pkg = review(bytes,predict,lex);
      source = bytes;
      notice.hidden = !pkg.charts.length;
      download.hidden = false;
      let count = 0;
      for (const [index,item] of pkg.items.entries()) {
        const entry = document.createElement('details');
        entry.open = index===0;
        const heading = document.createElement('summary');
        heading.textContent = 'Reference ' + (index+1) + ' · ' + item.edits.length + ' suggestions';
        const original = document.createElement('p');
        original.textContent = item.text;
        entry.append(heading,original);
        for (const [position,edit] of item.edits.entries()) {
          count++;
          const label = document.createElement('label');
          const box = document.createElement('input');
          box.type = 'checkbox';
          const key = index + ':' + position;
          box.onchange = () => {
            if (box.checked) selected.add(key);
            else selected.delete(key);
            refresh();
          };
          const detail = edit.italic ? edit.before : edit.before + ' → ' + (edit.after || 'Remove');
          label.append(box, ' ' + edit.label + ' · ' + detail);
          entry.append(label);
        }
        results.append(entry);
      }
      status.textContent = pkg.items.length + ' references · ' + count + ' suggestions. Select changes to include in your copy.';
      refresh();
    } catch (error) {
      status.textContent = error.message || 'Could not open this DOCX.';
    } finally {
      run.disabled = file.disabled = false;
    }
  };
  download.onclick = () => {
    try {
      const pkg = review(source,predict,lex);
      const edits = new Set(pkg.items.flatMap((item,i)=>item.edits.filter((_,j)=>selected.has(i+':'+j))));
      const output = exportCopy(pkg,edits,disconnect.checked);
      const blob = new Blob([output],{type:'application/vnd.openxmlformats-officedocument.wordprocessingml.document'});
      const anchor = document.createElement('a');
      anchor.href = URL.createObjectURL(blob);
      anchor.download = file.files[0].name.replace(/\.docx$/i,'-corrected.docx');
      anchor.click();
      setTimeout(()=>URL.revokeObjectURL(anchor.href),30000);
      status.textContent = 'Prepared a corrected copy with ' + edits.size + ' changes.';
    } catch (error) {
      status.textContent = error.message;
    }
  };
  run.onclick = () => {
    const lines = document.getElementById('citations').value.split(/\r?\n/).map(t=>t.trim()).filter(Boolean);
    if (!lines.length || lines.some(t=>t.length>5000)) {
      status.textContent = 'Enter references of up to 5,000 characters each.';
      return;
    }
    download.hidden = notice.hidden = true;
    file.value = '';
    source = null;
    results.replaceChildren();
    for (const [index,text] of lines.entries()) {
      const row = parse(text,predict,lex);
      const entry = document.createElement('details');
      entry.open = index === 0;
      const heading = document.createElement('summary');
      heading.textContent = (index+1) + '. ' + (row.title || 'Check title');
      const fields = document.createElement('pre');
      fields.textContent = Object.entries(row).map(([key,value])=>key+': '+(value ?? '—')).join('\n');
      entry.append(heading,fields);
      results.append(entry);
    }
    status.textContent = lines.length + ' references processed. Review extracted fields before use.';
  };
} catch {
  status.textContent = 'Could not load the citation model. Check the model files and reload.';
}
