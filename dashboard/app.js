// dashboard/app.js — lightweight SPA for checking URLs and viewing examples/logs
async function getStored(){
  const params = new URLSearchParams(window.location.search);
  const api = params.get('api') || localStorage.getItem('api_url') || 'http://127.0.0.1:5000/predict';
  const key = params.get('key') || localStorage.getItem('api_key') || '';
  return {api,key};
}

function setText(el, txt){ el.textContent = txt; }

window.addEventListener('DOMContentLoaded', async ()=>{
  const apiUrlInp = document.getElementById('apiUrl');
  const apiKeyInp = document.getElementById('apiKey');
  const saveBtn = document.getElementById('save');
  const checkBtn = document.getElementById('checkBtn');
  const checkUrl = document.getElementById('checkUrl');
  const result = document.getElementById('result');
  const logs = document.getElementById('logs');
  const examplesDiv = document.getElementById('examples');

  const stored = await getStored();
  apiUrlInp.value = stored.api;
  apiKeyInp.value = stored.key;

  // fetch and show service/version info in header
  const serviceEl = document.getElementById('serviceInfo');
  async function fetchVersion(){
    const api = apiUrlInp.value || stored.api;
    const versionUrl = api.replace(/\/predict.*$/, '/version');
    try{
      const r = await fetch(versionUrl, { cache: 'no-store', headers: apiKeyInp.value? {'X-API-Key': apiKeyInp.value}: {} });
      if(!r.ok){ serviceEl.textContent = `Endpoint: ${api} — /version unavailable (${r.status})`; return }
      const info = await r.json();
      serviceEl.textContent = `${info.service || 'Service'} — model: ${info.model_file || 'unknown'} — threshold: ${info.threshold ?? ''}`;
    }catch(e){ serviceEl.textContent = `Endpoint: ${api} — unreachable`; }
  }
  fetchVersion();
  // refresh version info when API input is saved
  apiUrlInp.addEventListener('change', ()=>{ serviceEl.textContent = 'Updating...'; fetchVersion(); });

  saveBtn.addEventListener('click', ()=>{
    localStorage.setItem('api_url', apiUrlInp.value);
    localStorage.setItem('api_key', apiKeyInp.value);
    alert('Saved');
  });

  async function fetchPredict(api, key, url){
    const endpoint = `${api}${api.includes('?')? '&':'?'}url=${encodeURIComponent(url)}`;
    const headers = key? {'X-API-Key': key}: {};
    const r = await fetch(endpoint, { headers });
    if(!r.ok) throw new Error('predict failed: '+r.status);
    return await r.json();
  }

  async function fetchExamples(api, key, url, n=8){
    const endpoint = api.replace(/\/predict.*$/, '/examples') + `?url=${encodeURIComponent(url)}&n=${n}`;
    const headers = key? {'X-API-Key': key}: {};
    const r = await fetch(endpoint, { headers });
    if(!r.ok) return [];
    return await r.json();
  }

  checkBtn.addEventListener('click', async ()=>{
    result.innerText = '';
    if (examplesDiv) examplesDiv.innerHTML = '';
    const api = apiUrlInp.value;
    const key = apiKeyInp.value;
    const url = checkUrl.value.trim();
    if(!url){ alert('enter url'); return; }
    try{
      const p = await fetchPredict(api, key, url);
      // show friendly verdict instead of raw JSON
      const prob = p.probability_phishing ?? p.probability ?? p.probability_phish ?? 0;
      const label = typeof p.label !== 'undefined' ? p.label : (prob >= (p.threshold ?? 0.5) ? 1 : 0);
      const pct = (prob * 100).toFixed(1);
      const verdict = label === 1 ? 'Phishing' : 'Safe';
      result.innerHTML = `<div class="result-box"><span class="verdict ${label===1? 'phish':'safe'}">This website is ${verdict}</span><span class="prob">(${pct}% likelihood)</span><div style="margin-top:8px;font-size:13px;color:#555">Model response ID: ${p.model_file || p.model || 'n/a'}</div></div>`;
    }catch(e){ result.innerText = 'Error: '+e; }

    try{
      const ex = await fetchExamples(api, key, url, 8);
      if (examplesDiv) {
        examplesDiv.innerHTML = '';
        if(!ex || !ex.length){ examplesDiv.innerText = 'No examples found.'; }
        else{
          ex.forEach(item=>{
            const el = document.createElement('div'); el.className='log-item';
            if(item.name){
              el.innerHTML = `<a href="${item.url}" target="_blank"><strong>${item.name}</strong></a><div class="small">${item.snippet||''}</div>`;
            } else {
              el.innerHTML = `<a href="${item.url}" target="_blank">${item.url}</a> — ${item.probability?item.probability.toFixed(3):''}`;
            }
            examplesDiv.appendChild(el);
          });
        }
      }
    }catch(e){ console.warn('examples fetch failed', e); }
  });

  // load recent logs as initial examples
  async function loadLogs(){
    const api = apiUrlInp.value;
    const key = apiKeyInp.value;
    const logsEndpoint = api.replace(/\/predict.*$/, '/logs') + '?n=50';
    try{
      const r = await fetch(logsEndpoint, { headers: key? {'X-API-Key': key}: {} });
      if(!r.ok){ logs.innerText = 'Could not fetch logs: '+r.status; return }
      const arr = await r.json();
      logs.innerHTML = '';
      arr.forEach(it=>{
        const el = document.createElement('div'); el.className='log-item';
        const lab = it.label===1 ? 'Phishing' : 'Safe';
        el.innerText = `${it.timestamp} ${it.url} -> ${(it.probability*100).toFixed(1)}% — ${lab}`;
        logs.appendChild(el);
      });
      // also populate examples area from logs fallback
      const examplesDivLocal = document.getElementById('examples');
      if (examplesDivLocal) {
        examplesDivLocal.innerHTML = '';
        arr.slice(0,10).forEach(it=>{
          const e = document.createElement('div'); e.className='log-item';
          e.innerHTML = `<a href="${it.url}" target="_blank">${it.url}</a> — ${(it.probability*100).toFixed(1)}%`;
          examplesDivLocal.appendChild(e);
        });
      }
    }catch(e){ logs.innerText = 'Error loading logs: '+e }
  }

  loadLogs();
});
