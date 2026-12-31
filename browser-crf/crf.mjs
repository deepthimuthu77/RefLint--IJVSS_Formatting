// GROBID citation model, Wapiti text format. Only first-order CRF models.
export function loadModel(raw) {
  const lines = raw.trimEnd().split('\n');
  let cursor = 0;
  const header = lines[cursor++].match(/^#mdl#2#(\d+)$/);
  const reader = lines[cursor++].match(/^#rdr#(\d+)\/\d+\/0$/);
  if (!header || !reader) throw Error('Unsupported Wapiti model');
  function entries(count) {
    return Array.from({length: count}, () => {
      const line = lines[cursor++];
      if (!/^\d+:.*,$/.test(line)) throw Error('Invalid model entry');
      return line.slice(line.indexOf(':') + 1, -1);
    });
  }
  const templates = entries(+reader[1]).filter(t => t !== 'b').map(template => {
    const parts = template.split(/%x\[(-?\d+),(\d+)\]/);
    return (rows, i) => {
      let key = parts[0];
      for (let j = 1; j < parts.length; j += 3) {
        const position = i + Number(parts[j]);
        key += (position < 0 ? '_x' + position : position >= rows.length ?
          '_x+' + (position - rows.length + 1) : rows[position][parts[j+1]]) + parts[j+2];
      }
      return key;
    };
  });
  const table = () => entries(Number(lines[cursor++].split('#')[2]));
  const labels = table(), keys = table(), size = labels.length;
  const offsets = new Map();
  let count = 0;
  for (const key of keys) {
    offsets.set(key, count);
    count += key === 'b' ? size * size : size;
  }
  const weights = new Float64Array(count);
  if (lines.length - cursor !== Number(header[1])) throw Error('Incomplete model');
  for (const line of lines.slice(cursor)) {
    const [index, value] = line.split('=');
    const [mantissa, exponent] = value.split('p');
    const [whole, fraction = ''] = mantissa.replace(/^-?0x/, '').split('.');
    const weight = (parseInt(whole + fraction, 16) * 2 ** (Number(exponent) - 4 * fraction.length));
    if (!Number.isFinite(weight) || +index >= count) throw Error('Invalid weight');
    weights[index] = mantissa.startsWith('-') ? -weight : weight;
  }
  const transition = offsets.get('b');
  return rows => {
    if (!rows.length) return [];
    let scores = new Float64Array(size);
    const paths = [];
    for (let i = 0; i < rows.length; i++) {
      const next = new Float64Array(size);
      const path = new Uint16Array(size);
      if (i) {
        for (let y = 0; y < size; y++) {
          let best = -Infinity;
          for (let x = 0; x < size; x++) {
            const candidate = scores[x] + weights[transition + x * size + y];
            if (candidate > best) { best = candidate; path[y] = x; }
          }
          next[y] = best;
        }
      }
      for (const key of templates.map(t => t(rows, i))) {
        const offset = offsets.get(key);
        if (offset !== undefined) for (let y = 0; y < size; y++) next[y] += weights[offset+y];
      }
      scores = next;
      paths.push(path);
    }
    let current = scores.indexOf(Math.max(...scores));
    return paths.reverse().map(path => {
      const label = labels[current];
      current = path[current];
      return label;
    }).reverse();
  };
}

const punct = {'.':'DOT', ',':'COMMA', '-':'HYPHEN', '(': 'OPENBRACKET', '[':'OPENBRACKET',
  ')':'ENDBRACKET', ']':'ENDBRACKET', '"':'QUOTE', "'":'QUOTE', '`':'QUOTE'};
export function dictionaries(data) {
  const sets = Object.fromEntries(Object.entries(data).map(([key,list]) => [key,new Set(list)]));
  return sets;
}

export function tokenize(text, lex) {
  const words = [...text.matchAll(/[\p{L}\p{M}]+|\p{N}+|[^\s]/gu)];
  const count = words.length + (text.match(/\s/g) || []).length;
  const url = text.search(/https?:\/\//i);
  const doi = text.search(/10\.\d{4,9}\//);
  let position = 0, end = 0;
  const marks = words.map(()=>new Set());
  for (const kind of ['journal','conference','publisher','location']) {
    for (let i=0; i<words.length; i++) {
      for (let j=i; j<Math.min(words.length,i+15); j++) {
        const phrase = text.slice(words[i].index,words[j].index+words[j][0].length).toLowerCase();
        if (lex[kind].has(phrase)) for(let k=i;k<=j;k++) marks[k].add(kind);
      }
    }
  }
  return words.map(({0:word,index}, i) => {
    word = word.replace(/[–—−]/g, "-");
    const lower = word.toLowerCase();
    const first = lex.first.has(lower), last = lex.last.has(lower);
    const marked = kind => Number(marks[i].has(kind));
    position += text.slice(end,index).length;
    end = index + word.length;
    const caps = /^\d+$/.test(word) ? 'NOCAPS' : !/\p{Ll}/u.test(word) ? 'ALLCAP' : /^\p{Lu}/u.test(word) ? 'INITCAP' : 'NOCAPS';
    const digits = /^\d+$/.test(word) ? 'ALLDIGIT' : /\d/.test(word) ? 'CONTAINSDIGITS' : 'NODIGIT';
    const features = [word,word.toLowerCase(),...[1,2,3,4].map(n=>word.slice(0,n)),
      ...[1,2,3,4].map(n=>word.slice(-n)),i===0?'LINESTART':i===words.length-1?'LINEEND':'LINEIN',
      caps,digits,Number(word.length===1),Number(first||last),Number(lex.common.has(lower)),Number(first),Number(last),marked("location"),Number(/[12]\d{3}/.test(word)),0,
      Number(url>=0 && index>=url),0,marked("journal"),marked("conference"),marked("publisher"),Number(doi>=0 && index>=doi),
      punct[word] || (/^[,:;?.]$/.test(word)?'PUNCT':'NOPUNCT'),Math.floor(12*position/count)];
    position++;
    return {word,index,end,features};
  });
}
export function parse(text, predict, lex) {
  const tokens = tokenize(text, lex);
  const labels = predict(tokens.map(t=>t.features));
  const spans = [];
  for (let i=0; i<tokens.length; i++) {
    const field = labels[i].replace(/^I-|[<>]/g,'');
    const prev = spans.at(-1);
    if (prev?.field===field && !labels[i].startsWith('I-')) prev.end = tokens[i].end;
    else spans.push({field,start:tokens[i].index,end:tokens[i].end});
  }
  const values = field => spans.filter(s=>s.field===field).map(s=>text.slice(s.start,s.end).trim());
  const first = field => values(field)[0] || null;
  const title = first('title')?.replace(/[–—−]/g,'-');
  const venue = (first('journal') || first('booktitle'))?.replace(/\.$/,'') || null;
  const authors = values('author').join(' ').replace(/\bet\s+al\.?/gi,'').replace(/[. ,]+$/,'').split(/\s*(?:,|\band\b|&)\s*/i)
    .map(name=>name.trim().replace(/^(?:[\p{Lu}][.\s-]+)+/u,'').replace(/^von\s+/i,'')
      .replace(/\b(de|del|der|van)\b/gi,word=>word[0].toUpperCase()+word.slice(1)))
    .filter(name=>name && !/^[\p{Lu}. -]+$/u.test(name));
  const doi = text.match(/10\.\d{4,9}\/[^\s]+/i)?.[0].replace(/[.,;]+$/,'') || null;
  const article = text.match(/\b(?:art\.?|article)\s*(?:no\.?|number)?\s*(\d+)\b/i)?.[1];
  const pages = (article || first('pages'))?.replace(/[–—−]/g,'-') || null;
  return {title:title || venue,venue:title ? venue : null,authors,year:first('date')?.slice(0,4) || null,
    volume:first('volume'),issue:first('issue')===article ? null : first('issue'),pages,doi};
}
