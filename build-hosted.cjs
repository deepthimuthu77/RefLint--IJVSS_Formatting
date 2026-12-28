// Build only the public Word assets. The editor key is entered at runtime.
const fs = require('node:fs');
const path = require('node:path');

function origin(variable) {
  const address = new URL(process.env[variable]);
  if (address.protocol !== 'https:' || address.href !== address.origin + '/') {
    throw new Error(variable + ' must be an HTTPS origin without a path.');
  }
  return address.origin;
}

const api = origin('REFLINT_API_BASE');
const pane = origin('URL');
const output = path.join(__dirname, 'hosted-pane');
fs.mkdirSync(output, {recursive: true});
for (const asset of ['shared', 'word', 'taskpane.html', 'icon.svg', 'icon.png']) {
  fs.cpSync(path.join(__dirname, 'addin', asset), path.join(output, asset), {recursive: true});
}
fs.writeFileSync(path.join(output, 'config.js'), 'window.REFLINT_API_BASE = ' + JSON.stringify(api) + ';\n');
const manifest = fs.readFileSync(path.join(__dirname, 'addin', 'manifest.xml'), 'utf8');
fs.writeFileSync(path.join(output, 'manifest.xml'), manifest.replaceAll('https://localhost:8765', pane));
