async function getStored(){
  return new Promise((r)=> chrome.storage.sync.get({api_url:'https://api.phishguard.example/predict', api_key:'', model_pref:'auto'}, (it)=> r(it)));
}

window.addEventListener('DOMContentLoaded', async ()=>{
  const apiUrl = document.getElementById('apiUrl');
  const apiKey = document.getElementById('apiKey');
  const model = document.getElementById('modelSelect');
  const saveBtn = document.getElementById('save');
  const testBtn = document.getElementById('test');
  const out = document.getElementById('testOut');

  const s = await getStored();
  apiUrl.value = s.api_url || '';
  apiKey.value = s.api_key || '';
  model.value = s.model_pref || 'auto';

  saveBtn.addEventListener('click', ()=>{
    chrome.storage.sync.set({api_url: apiUrl.value.trim(), api_key: apiKey.value.trim(), model_pref: model.value}, ()=>{ out.textContent = 'Saved.' });
  });

  testBtn.addEventListener('click', async ()=>{
    out.textContent = 'Testing...';
    const url = apiUrl.value.trim();
    if(!url){ out.textContent = 'Provide API endpoint first.'; return; }
    const vurl = url.replace(/\/predict.*$/i, '/version');
    try{
      const r = await fetch(vurl, { headers: apiKey.value? {'X-API-Key': apiKey.value}: {} });
      if(!r.ok){ out.textContent = 'HTTP ' + r.status; return; }
      const j = await r.json();
      out.textContent = JSON.stringify(j, null, 2);
    }catch(e){ out.textContent = 'Error: '+(e.message||e); }
  });
});
