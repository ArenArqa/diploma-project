import {esc} from './api.js';

const zones = [
  ['front_bumper','Front Bumper',50,12],['hood','Hood',50,26],['roof','Roof',50,47],['trunk','Trunk',50,75],['rear_bumper','Rear Bumper',50,88],
  ['left_front_door','Front Left Door',29,44],['right_front_door','Front Right Door',71,44],['left_rear_door','Rear Left Door',29,60],['right_rear_door','Rear Right Door',71,60],
  ['left_front_fender','Front Left Fender',28,27],['right_front_fender','Front Right Fender',72,27],['left_rear_fender','Rear Left Fender',28,76],['right_rear_fender','Rear Right Fender',72,76],['left_mirror','Left Mirror',22,36],['right_mirror','Right Mirror',78,36],
];
const labels={minor:'Minor wear',moderate:'Moderate damage',repaired:'Repaired / repainted'};
// Original inline blueprint: no external assets, libraries, or network requests.
const blueprint=`<svg viewBox="0 0 300 440" class="inspection-blueprint" role="img" aria-label="Top-down vehicle blueprint; front at top, vehicle left on left">
 <defs><linearGradient id="inspection-body" x2="1" y2="1"><stop stop-color="#fcfdfb"/><stop offset="1" stop-color="#e0e9e4"/></linearGradient></defs>
 <text x="150" y="23" text-anchor="middle" class="blueprint-direction">FRONT ↑</text>
 <path d="M82 58 Q90 39 150 39 Q210 39 218 58 L230 113 L230 337 Q223 398 200 406 L100 406 Q77 398 70 337 L70 113Z" fill="url(#inspection-body)" stroke="#6b8a7d" stroke-width="2"/>
 <g fill="#253f3c"><rect x="61" y="101" width="14" height="51" rx="5"/><rect x="225" y="101" width="14" height="51" rx="5"/><rect x="61" y="306" width="14" height="50" rx="5"/><rect x="225" y="306" width="14" height="50" rx="5"/></g>
 <g fill="#edf3ed" stroke="#8ca699" stroke-width="1.5">
 <path data-zone="front_bumper" d="M88 57 Q150 41 212 57 L216 71 Q150 57 84 71Z"/>
 <path data-zone="hood" d="M87 76 Q150 63 213 76 L218 134 L82 134Z"/>
 <path data-zone="roof" d="M98 183 Q150 172 202 183 L204 265 Q150 278 96 265Z"/>
 <path data-zone="trunk" d="M83 321 Q150 339 217 321 L210 377 Q150 390 90 377Z"/>
 <path data-zone="rear_bumper" d="M90 385 Q150 399 210 385 L201 400 L99 400Z"/>
 <path data-zone="left_front_door" d="M74 165 L91 183 L90 235 L74 235Z"/><path data-zone="right_front_door" d="M226 165 L209 183 L210 235 L226 235Z"/>
 <path data-zone="left_rear_door" d="M74 240 L90 240 L90 280 L76 311Z"/><path data-zone="right_rear_door" d="M226 240 L210 240 L210 280 L224 311Z"/>
 <path data-zone="left_front_fender" d="M74 80 L82 77 L78 136 L88 166 L74 155Z"/><path data-zone="right_front_fender" d="M226 80 L218 77 L222 136 L212 166 L226 155Z"/>
 <path data-zone="left_rear_fender" d="M75 316 L86 324 L87 374 L79 357Z"/><path data-zone="right_rear_fender" d="M225 316 L214 324 L213 374 L221 357Z"/>
 <path data-zone="left_mirror" d="M72 150 L55 156 L55 167 L73 162Z"/><path data-zone="right_mirror" d="M228 150 L245 156 L245 167 L227 162Z"/>
 </g><path d="M82 140 Q150 128 218 140 L202 176 Q150 165 98 176Z M96 280 Q150 292 204 280 L217 315 Q150 331 83 315Z" fill="#bdd4d1" stroke="#72948b"/>
 <g stroke="#9eb5a6" stroke-width="2"><path d="M78 208h7m130 0h7M78 261h7m130 0h7"/></g>
 <text x="20" y="230" class="blueprint-direction">L</text><text x="270" y="230" class="blueprint-direction">R</text>
 </svg>`;
let sequence=0;
export function mountInspection(host, initial=[], {editable=false,onChange=()=>{}}={}) {
  let reports=structuredClone(initial || []), selected=reports[0]?.id;
  const uid=`inspection-${++sequence}`;
  host.className='inspection-section';
  host.innerHTML=`<div class="inspection-heading"><div><p class="eyebrow">VEHICLE CONDITION</p><h3>Condition & damage map</h3></div><span data-inspection-status class="inspection-status"></span></div>
    <p class="muted">${editable?'Click the blueprint to place a marker, or choose a body zone below. Select a pin to edit or remove it.':'Select or hover over a marker to see seller-reported wear and bodywork.'} Front of vehicle faces up.</p>
    <div class="inspection-layout"><div class="inspection-map" ${editable?'data-editable="true"':''}>${blueprint}<div class="inspection-pins"></div></div>
    <div class="inspection-sidebar"><div class="inspection-legend"><span class="minor">Minor</span><span class="moderate">Moderate</span><span class="repaired">Repaired</span></div>
    ${editable?`<button type="button" class="button secondary small" data-add-pin>Add inspection marker +</button>`:''}<div class="inspection-card" id="${uid}-card" aria-live="polite"></div><div class="inspection-list"></div></div></div>
    <p class="muted inspection-disclaimer">Seller-reported condition, not a certified inspection.${initial?.some(p=>p.id.startsWith('demo-'))?' Illustrative demo reports; these marks do not describe the photographed vehicle.':''}</p>`;
  const map=host.querySelector('.inspection-map'), card=host.querySelector('.inspection-card');
  function paint() {
    host.querySelector('[data-inspection-status]').textContent=reports.length?`${reports.length} reported area${reports.length===1?'':'s'}`:'Clean Inspection — No Damage Reported';
    host.querySelector('[data-inspection-status]').classList.toggle('clean',!reports.length);
    host.querySelector('.inspection-pins').innerHTML=reports.map((p,i)=>`<button type="button" class="inspection-pin ${esc(p.severity)} ${p.id===selected?'selected':''}" style="left:${Number(p.x)}%;top:${Number(p.y)}%" data-pin="${esc(p.id)}" aria-label="${esc(p.label)}: ${esc(labels[p.severity])}" aria-describedby="${uid}-card">${i+1}</button>`).join('');
    host.querySelector('.inspection-list').innerHTML=reports.map((p,i)=>`<button type="button" class="inspection-list-item ${p.id===selected?'selected':''}" data-select-pin="${esc(p.id)}"><span class="inspection-dot ${esc(p.severity)}"></span>${i+1}. ${esc(p.label)}</button>`).join('');
  }
  function select(id) { selected=id;paint();showCard(); }
  function showCard() {
    const report=reports.find(p=>p.id===selected);
    if(!report){card.innerHTML='<strong>No damage reported</strong><p class="muted">No inspection markers have been provided. An independent inspection is recommended before purchase or rental.</p>';return;}
    if(!editable){card.innerHTML=`<strong>${esc(report.label)}</strong><span class="inspection-severity ${esc(report.severity)}">${esc(labels[report.severity])}</span><p>${esc(report.note)}</p>`;return;}
    card.innerHTML=`<label>Body zone<select data-inspection-zone>${zones.map(z=>`<option value="${z[0]}" ${z[0]===report.zone?'selected':''}>${z[1]}</option>`).join('')}</select></label><label>Severity<select data-inspection-severity>${Object.entries(labels).map(([key,label])=>`<option value="${key}" ${key===report.severity?'selected':''}>${label}</option>`).join('')}</select></label><label>Inspection note<textarea data-inspection-note maxlength="300" rows="3" required>${esc(report.note)}</textarea></label><button type="button" class="text-button inspection-remove" data-remove-pin>Remove marker</button>`;
    card.querySelector('[data-inspection-zone]').onchange=e=>{report.zone=e.target.value;report.label=zones.find(z=>z[0]===report.zone)[1];paint();onChange(getReports());};
    card.querySelector('[data-inspection-severity]').onchange=e=>{report.severity=e.target.value;paint();onChange(getReports());};
    card.querySelector('[data-inspection-note]').oninput=e=>{report.note=e.target.value;onChange(getReports());};
    card.querySelector('[data-remove-pin]').onclick=()=>{reports=reports.filter(p=>p.id!==selected);selected=reports[0]?.id;paint();showCard();onChange(getReports());};
  }
  function add(x=50,y=26,zone) {
    if(reports.length>=30)return;
    const nearest=zone?zones.find(z=>z[0]===zone):zones.reduce((a,b)=>Math.hypot(b[2]-x,b[3]-y)<Math.hypot(a[2]-x,a[3]-y)?b:a);
    const report={id:crypto.randomUUID(),zone:nearest[0],label:nearest[1],x:Math.round(x*10)/10,y:Math.round(y*10)/10,severity:'minor',note:'Seller-reported cosmetic wear.'};
    reports.push(report);select(report.id);onChange(getReports());
  }
  map.addEventListener('click',e=>{
    const pin=e.target.closest('[data-pin]');if(pin){select(pin.dataset.pin);return;}
    if(!editable)return;
    const box=map.getBoundingClientRect();add(Math.max(0,Math.min(100,(e.clientX-box.left)/box.width*100)),Math.max(0,Math.min(100,(e.clientY-box.top)/box.height*100)),e.target.closest('[data-zone]')?.dataset.zone);
  });
  map.addEventListener('pointerover',e=>{const pin=e.target.closest('[data-pin]');if(pin&&!editable&&pin.dataset.pin!==selected)select(pin.dataset.pin);});
  map.addEventListener('focusin',e=>{const pin=e.target.closest('[data-pin]');if(pin&&!editable){selected=pin.dataset.pin;showCard();}});
  host.querySelector('.inspection-list').onclick=e=>{const b=e.target.closest('[data-select-pin]');if(b)select(b.dataset.selectPin);};
  host.querySelector('[data-add-pin]')?.addEventListener('click',()=>add());
  function getReports(){return structuredClone(reports);}
  paint();showCard();return {getReports};
}
