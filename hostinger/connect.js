(() => {
  let base = 'http://127.0.0.1:8767';
  const pairing = isBrowser ? '/pair' : '/pair/word';
  const dialog = byId('laptop-dialog');
  const form = byId('laptop-form');
  const status = byId('laptop-status');
  const code = byId('laptop-code');
  const connect = byId('connect-laptop');
  let token = '';
  const offline = 'This browser could not reach your laptop. Allow local network access for carbonmagics.com, reload and try again. If the code page also fails to open, check Docker Desktop and the RefLint startup service.';
  function show(message) {
    status.textContent = message;
    if (!dialog.open) dialog.showModal();
  }
  async function send(path, options) {
    try {
      const request = {...options, credentials:'omit', redirect:'error', cache:'no-store'};
      try {
        return await fetch(base + path, request);
      } catch (error) {
        if (error.name !== 'TypeError' || path !== pairing || base.startsWith('https:')) throw error;
        const secure = 'https://127.0.0.1:8769';
        const response = await fetch(secure + path, request);
        base = secure;
        return response;
      }
    } catch (error) {
      if (error.name !== 'TypeError') throw error;
      show(offline);
      throw Error(offline);
    }
  }
  window.reflintLaptop = async (path, options) => {
    if (!token) {
      show('Connect this laptop before scanning.');
      throw Error('Connect this laptop before scanning.');
    }
    const response = await send(path, {...options, headers:{...options.headers, Authorization:'Bearer ' + token}});
    if (response.status === 401) {
      token = '';
      show('Your connection expired. Get a new code and reconnect.');
    }
    return response;
  };
  connect.onclick = () => show(token ? 'Connected. Enter a new code to reconnect.' : '');
  form.onsubmit = async event => {
    event.preventDefault();
    const submit = form.querySelector('button[type=submit]');
    submit.disabled = true;
    status.textContent = 'Connecting…';
    try {
      const response = await send(pairing, {method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({code:code.value.trim()}), signal:AbortSignal.timeout(15000)});
      const result = await readReply(response);
      if (!result.token) throw Error('Restart RefLint and try again.');
      token = result.token;
      code.value = '';
      connect.textContent = 'Laptop connected';
      dialog.close();
      statusLine.textContent = '';
      button.focus();
    } catch (error) {
      status.textContent = error.name === 'TimeoutError' ? offline : error.message;
    } finally {
      submit.disabled = false;
    }
  };
  byId('cancel-connect').onclick = () => dialog.close();
  byId('open-setup').hidden = true;
  byId('setup-engine').hidden = true;
  engine.value = 'crf';
  engine.dispatchEvent(new Event('change'));
  document.querySelector('main').inert = false;
  const account = byId('account-menu');
  account.disabled = false;
  account.onclick = () => localAccount.start('Browser', () => {
    if (lastScan) checkpoints.open();
  });
  if (isBrowser) show('');
  else if (window.Office) Office.onReady(info => {
    if (info.host === Office.HostType.Word && !token) show('');
  });
})();
