const resultEl = document.getElementById('result');
const checkBtn = document.getElementById('check');
const apiInput = document.getElementById('apiUrl');
const saveBtn = document.getElementById('saveApi');
const apiKeyInput = document.getElementById('apiKey');
const apiInfoEl = document.getElementById('apiInfo');
const historyEl = document.getElementById('history');

const DEFAULT_API = 'http://127.0.0.1:5000/predict';

function isValidUrl(s){try{const u=new URL(s);return u.protocol==='http:'||u.protocol==='https:'}catch(e){return false}}

function getStored(key, cb){chrome.storage.sync.get({[key]:''}, it=>cb(it[key]));}
function setStored(obj, cb){chrome.storage.sync.set(obj, cb||(()=>{}));}

// init
getStored('api_url', (v)=>{ apiInput.value = v || DEFAULT_API; updateApiInfo(); });
chrome.storage.sync.get({api_key:''}, (it)=>{ apiKeyInput.value = it.api_key||'' });
chrome.storage.local.get({history:[]}, (it)=>{ renderHistory(it.history||[]) });

async function fetchVersion(api, key){ if(!api) return null; try{ const v = api.replace(/\/predict.*$/i,'/version'); const r = await fetch(v,{cache:'no-store', headers: key?{'X-API-Key':key}:{} }); if(!r.ok) return null; return await r.json() }catch(e){return null} }

async function updateApiInfo(){ const api = apiInput.value.trim(); const key = await new Promise(r=>chrome.storage.sync.get({api_key:''}, it=>r(it.api_key))); apiInfoEl.textContent = 'Checking...'; const info = await fetchVersion(api,key); apiInfoEl.textContent = info ? `${info.service||'Service'} — ${info.model_file||'model'}` : `Endpoint: ${api} — unreachable`; }

saveBtn.addEventListener('click', ()=>{ const v = apiInput.value.trim(); if(!isValidUrl(v)){ apiInput.classList.add('invalid'); apiInfoEl.textContent='Enter a valid URL'; return } setStored({api_url:v}, ()=>{ apiInfoEl.textContent='Saved'; setTimeout(updateApiInfo,300); }); });

checkBtn.addEventListener('click', async ()=>{
  resultEl.textContent='';
  try{
    const tabs = await chrome.tabs.query({active: true, currentWindow: true});
    if(!tabs || !tabs.length){ resultEl.textContent = 'Could not retrieve the current tab — make sure you clicked the extension while on the tab and that the extension has tab access.'; return }
    const url = tabs[0].url;
    if(!isValidUrl(url)){ resultEl.textContent='Cannot check: current tab is not an http(s) URL'; return }
    const apiBase = apiInput.value.trim() || DEFAULT_API;
    if(!isValidUrl(apiBase)){ resultEl.textContent='Configured API endpoint invalid'; return }
    const key = await new Promise(r=>chrome.storage.sync.get({api_key:''}, it=>r(it.api_key)));
    const endpoint = `${apiBase}${apiBase.includes('?')?'&':'?'}url=${encodeURIComponent(url)}`;
    const headers = key?{'X-API-Key':key}:{ };
    const resp = await fetch(endpoint,{headers});
    if(!resp.ok){ resultEl.textContent = 'API error: '+resp.status; return }
    const data = await resp.json();
    const p = data.probability_phishing ?? data.probability ?? 0;
    const label = data.label ?? (p >= (data.threshold ?? 0.5) ? 1 : 0);
    const pct = (p*100).toFixed(1);
    resultEl.innerHTML = label===1 ? `<div class="danger">Suspicious — ${pct}%</div>` : `<div class="safe">Looks safe — ${pct}%</div>`;
    const copy = document.createElement('button'); copy.textContent='Copy'; copy.style.marginTop='8px'; copy.addEventListener('click', ()=>navigator.clipboard?.writeText(`${url} — ${pct}%`) ); resultEl.appendChild(copy);
    // record history
    chrome.storage.local.get({history:[]}, it=>{
      const h = it.history||[]; h.unshift({time:new Date().toISOString(),url,probability:p,label}); chrome.storage.local.set({history:h.slice(0,10)}, ()=>renderHistory(h));
    });
  }catch(e){ resultEl.textContent = 'Error: '+(e.message||e); }
});

function renderHistory(arr){ if(!arr || !arr.length){ historyEl.textContent='No recent checks.'; return } historyEl.innerHTML = '<strong>Recent</strong><br/>' + arr.slice(0,6).map(it=>`${new Date(it.time).toLocaleString()}: ${it.url} — ${(it.probability*100).toFixed(1)}%`).join('<br/>'); }
