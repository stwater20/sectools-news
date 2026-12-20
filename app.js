import {day, taipeiDay, keywords, topics, counts, filterItems, groupItems, coverage, roundup, validItem} from './engine.mjs';
const $ = id => document.getElementById(id);
const icons={
  search:'<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>',
  bookmark:'<path d="M6 3h12v18l-6-4-6 4z"/>',
  close:'<path d="m5 5 14 14M5 19 19 5"/>',
  arrow:'<path d="M3 12h17m-7-7 7 7-7 7"/>',
  chevron:'<path d="m9 6 6 6-6 6"/>',
  trend:'<path d="m2 17 7-7 4 4 8-9m-6 0h6v6"/>',
  pin:'<path d="M4 10a8 8 0 1 1 16 0c0 5-8 12-8 12S4 15 4 10Z"/><circle cx="12" cy="10" r="2.5"/>',
  signal:'<circle cx="12" cy="12" r="2" fill="currentColor"/><path d="M8 7a6 6 0 0 0 0 10M5 4a10 10 0 0 0 0 16M16 7a6 6 0 0 1 0 10m3-13a10 10 0 0 1 0 16"/>',
  sliders:'<path d="M3 7h4m4 0h10M3 17h10m4 0h4"/><circle cx="9" cy="7" r="2.5"/><circle cx="15" cy="17" r="2.5"/>',
  filter:'<path d="M2 5h20M5 12h14m-11 7h8"/>',
  download:'<path d="M12 3v13m-5-5 5 5 5-5M4 17v4h16v-4"/>',
  check:'<path d="m4 13 5 5L20 6"/>',
  link:'<path d="M10 14 14 10m-6 0L5 13a4.2 4.2 0 0 0 6 6l3-3m-4-8 3-3a4.2 4.2 0 0 1 6 6l-3 3"/>'
};
const icon=(name)=>`<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${icons[name]}</svg>`;
for(const n of document.querySelectorAll('[data-icon]')) n.innerHTML=icon(n.dataset.icon);
const esc=value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pill=(label)=>`<button data-tag="${esc(label)}" class="pill">${esc(label)}</button>`;
const textDate=(ts,options)=>new Date(ts*1000).toLocaleString('zh-TW',{timeZone:'Asia/Taipei',hourCycle:'h23',...options});
const brief=ts=>textDate(ts,{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});
const when=ts=>textDate(ts,{year:'numeric',month:'long',day:'numeric',weekday:'long'});
const fmt=ts=> (Date.now()/1000-ts<3600 ? Math.max(1,Math.floor((Date.now()/1000-ts)/60))+' 分鐘前' :
  Date.now()/1000-ts<86400 ? Math.floor((Date.now()/1000-ts)/3600)+' 小時前' : brief(ts));
const defaults={tags:[],words:[],saved:[],seen:[],group:true};
let prefs={...defaults}, index, library, allTopics, groups, filtered, view='all', limit=20, timeout;
const key='sectools-news-v1';
function notify(message){
  clearTimeout(timeout);$('toast').textContent=message;
  timeout=setTimeout(()=>$('toast').textContent='',3000);
}
function persist(){
  try{localStorage.setItem(key,JSON.stringify(prefs));}
  catch {notify('無法儲存到瀏覽器，本次變更只在此分頁有效。');}
}
function readPrefs(){
  try{
    const loaded=JSON.parse(localStorage.getItem(key))||{};
    for (const k of ['tags','words','seen']) if(Array.isArray(loaded[k]))prefs[k]=loaded[k].filter(t=>typeof t==='string');
    if(Array.isArray(loaded.saved))prefs.saved=loaded.saved.filter(i=>validItem(i,index.sources));
    prefs.group=loaded.group!==false;
  } catch{notify('無法讀取本機偏好設定。');}
  $('group').checked=prefs.group;
}
const saved=i=>prefs.saved.some(b=>b.id===i.id);
const source=i=>index.sources[i.src].name;
const blank='target="_blank" rel="noopener noreferrer"';
const time=i=>`<time datetime="${new Date(i.ts*1000).toISOString()}" title="${brief(i.ts)} 臺北時間">${['acs','debian'].includes(i.src)?textDate(i.ts,{month:'2-digit',day:'2-digit'}):fmt(i.ts)}</time>`;
const title=i=>`<a class="title ${prefs.seen.includes(i.id)?'seen':''}" data-open="${i.id}" href="${esc(i.url)}" ${blank} lang="${index.sources[i.src].group==='臺灣'?'zh-Hant':'en'}">${esc(i.title)}</a>`;
const saveBtn=i=>`<button class="save iconbtn" data-save="${i.id}" aria-label="${saved(i)?'移除收藏':'稍後閱讀'} · ${esc(i.title)}" title="${saved(i)?'移除收藏':'稍後閱讀'}" aria-pressed="${saved(i)}">${icon('bookmark')}</button>`;
const cveTags=i=>i.cves.length ? '<div class="cvelinks">'+i.cves.map(id=>`<a href="https://cve.sectools.tw/#${id}" ${blank} title="前往漏洞情報查看 ${id} 是否已列入 KEV">${id}</a>`).join('')+'</div>' : '';
const srcLabel=i=>`<button class="by" data-source="${i.src}">${esc(source(i))}</button>`;
const option=(k,v)=>`<option value="${esc(k)}">${esc(v)}</option>`;
const row=i=>`<article class="story"><div class="story-text"><div class="meta">${srcLabel(i)}${time(i)}${i.tags.slice(0,2).map(pill).join('')}</div><h3>${title(i)}</h3>${cveTags(i)}</div><div class="actions">${saveBtn(i)}<button class="iconbtn" data-link="${i.id}" title="複製原文連結" aria-label="複製原文連結 · ${esc(i.title)}">${icon('link')}</button></div></article>`;
function spotlight(){
  const now=Date.now()/1000;
  const recent=index.items.filter(i=>i.ts>=now-7*day);
  const feature=recent.find(i=>index.sources[i.src].group==='臺灣'&& i.title.length>20 && i.title.length<=62 && /CVE|CWE|漏洞|個資|外洩|勒索|威脅|修補|攻擊|詐騙|偽冒|資安/.test(i.title)) ||
    recent.find(i=>i.src==='ithome') || recent[0] || index.items[0];
  $('lead').innerHTML=`<img src="./cover.svg" width="440" height="358" alt=""><div class="leadtext"><div class="kicker"><b></b> 焦點新聞 <i></i> SPOTLIGHT</div><h2>${title(feature)}</h2><div class="meta">${srcLabel(feature)}${time(feature)}${saveBtn(feature)}</div></div>`;
  const hot=counts(recent).slice(0,5);
  $('bars').innerHTML=hot.map(([t,n])=>`<button data-hot="${esc(t)}"><span>${esc(t)}</span><svg viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true"><rect width="100" height="6" fill="#e6e7e5"/><rect width="${n/hot[0][1]*100}" height="6" fill="currentColor"/></svg><strong>${n}</strong></button>`).join('')||'<p>近七日暫無報導</p>';
  $('advisories').innerHTML=index.items.filter(i=>['nics','acs'].includes(i.src)).slice(0,4).map(i=>
    `<article><div class="meta"><b>${esc(source(i))}</b>${time(i)}</div><h3>${title(i)}</h3>${cveTags(i)}</article>`).join('')||'<p>暫無新增警訊。</p>';
}
function filters(){
  return {query:$('query').value,type:$('type').value,topic:$('topic').value,hours:+$('hours').value,unread:$('unread').checked,
    read:new Set(prefs.seen),personal:view==='mine',tags:prefs.tags,words:prefs.words};
}
function draw(reset=true){
  if(!index)return;
  if(reset)limit=20;
  const f=filters();
  const active=f.query || f.type || f.topic || f.hours || f.unread;
  $('cover').hidden=!!(active||view!=='all');
  $('saveN').textContent=prefs.saved.length;
  document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.view===view));
  const data=view==='saved'?{sources:index.sources,items:[...prefs.saved].sort((a,b)=>b.ts-a.ts)}:index;
  filtered=filterItems(data,f,Date.now()/1000);
  const multi=view==='multi';
  groups=groupItems(filtered,multi||(prefs.group&&view!=='saved'));
  if(multi){
    groups=groups.filter(g=>coverage(g).unique>1);
    filtered=groups.flatMap(g=>coverage(g).entries.map(e=>e.item));
  }
  $('multiNote').hidden=!multi;
  $('group').checked=multi||(prefs.group&&view!=='saved');
  $('group').disabled=multi||view==='saved';
  $('digest').disabled=!groups.length;
  $('total').textContent=groups.length===filtered.length ? filtered.length+' 篇' : `${groups.length} 組 · ${filtered.length} 篇`;
  const selection=[...prefs.tags,...prefs.words];
  $('active').innerHTML=(view==='mine'&&selection.length?`<button class="following" data-edit>追蹤中 · ${esc(selection.join('、'))}</button>`:'')+
    (active?`<button data-clear>${icon('close')} 清除篩選${f.unread?'（只看未讀）':''}</button>`:'');
  $('stories').innerHTML=groups.slice(0,limit).map((g,j)=>{
    const i=g.first.item;
    const sourceNames=[...new Set(g.related.map(x=>source(x.item)))];
    const related=g.related.length?`<details><summary>${icon('chevron')} 相關報導 ${g.related.length} 篇 <span>${esc(sourceNames.slice(0,2).join('、'))}</span></summary>
    ${g.related.map(x=>`<div class="related"><small>關聯依據 · ${esc(x.why)}</small>${row(x.item)}</div>`).join('')}</details>`:'';
    const separator=j===0||taipeiDay(groups[j-1].first.item.ts)!==taipeiDay(i.ts)?`<h2 class="dateline">${when(i.ts)}</h2>`:'';
    if(multi){
      const {entries,unique}=coverage(g);
      const why=[...new Set(g.related.map(r=>r.why))].join('、');
      const track=entries.map(({item})=>`<div class="stop">${row(item)}</div>`).join('');
      return `${separator}<section class="event"><div class="eventLabel"><strong>${unique} 個來源 · ${entries.length} 篇</strong><span>分組依據　${esc(why)}</span></div>${track}</section>`;
    }
    return `${separator}<div class="entry">${row(i)}${related}</div>`;
  }).join('');
  if(!groups.length) {
    $('stories').innerHTML='<div class="empty">'+(view==='mine'&&!selection.length?
      '<h3>建立你的追蹤清單</h3><p>挑選主題或輸入產品名稱，自動整理相關報導。</p><button class="dark" data-edit>設定追蹤</button>':
      view==='saved'&&!prefs.saved.length?'<h3>還沒有收藏</h3><p>點新聞旁的書籤，回到這裡接著讀。</p><button class="dark" data-all>瀏覽最新動態</button>':
      multi?'<h3>目前沒有跨來源報導</h3><p>請放寬時間、搜尋詞或單一來源限制。</p><button class="dark" data-all>瀏覽全部新聞</button>':
      '<h3>沒有符合條件的新聞</h3><p>可以調整搜尋字詞、時間或來源。</p><button class="dark" data-all>顯示全部新聞</button>')+'</div>';
  }
  $('next').hidden=groups.length<=limit;
  $('next').textContent='載入更多 · 剩下 '+Math.max(0,groups.length-limit)+(groups.length===filtered.length?' 篇':' 組');
  $('download').disabled=!filtered.length;
}
function clear(){
  for(const k of ['query','topic','type'])$(k).value='';
  $('hours').value='0';$('unread').checked=false;
}
function change(to){
  view=to;clear();draw();
}
function show(title,content){
  $('panelTitle').textContent=title;$('dialogContent').innerHTML=content;$('panel').showModal();
}
function sources(){
  const list=Object.entries(index.sources),categories=[...new Set(list.map(([,s])=>s.group))];
  const n=list.filter(([,s])=>s.ok).length;
  const sections=categories.map(group=>{
    const rows=list.filter(([,s])=>s.group===group);
    return `<h3>${esc(group)} · ${rows.length}</h3><div class="source-list">${rows.map(([id,s])=>{
      const total=index.items.filter(i=>i.src===id).length;
      const checked=s.checked?brief(s.checked):'尚無紀錄';
      return `<div><button data-source="${esc(id)}"><span>${esc(s.name)}<small class="${s.ok?'ok':'late'}">${s.ok?'已讀取':'更新延遲'} · 上次成功 ${checked}</small></span><b>${total} 篇</b></button><a href="${esc(s.feed)}" ${blank}>${id==='acs'?'目錄':'訂閱'}</a></div>`;
    }).join('')}</div>`;
  }).join('');
  show('新聞來源與更新',`<div class="health"><strong>${n} / ${list.length} 個管道讀取成功</strong><span>${index.items.length} 篇 · ${brief(index.updated)} 臺北時間</span></div>
  <p>每小時第 23 分排程檢查。沒有變化時每 6 小時保存一次檢查時間。來源未提供近期有效標題時保留先前資料，每個來源最多 125 篇、最長 60 天。<a href="https://github.com/stwater20/sectools-news/actions/workflows/refresh.yml" ${blank}>查看自動更新紀錄</a></p>
  ${sections}
  <h3>編排方式</h3><p>焦點優先選取近七天的臺灣資安報導。熱門主題依標題自動標記，同一篇可有多個主題。跨來源報導以共同 CVE 或標題相似度分組，請展開核對原文。CVE 標籤來自標題或 RSS 摘要，點選編號可查詢 KEV 收錄狀態、資安院警訊和 NVD 近期公告。</p>
  <h3>多方報導</h3><p>只顯示至少兩個來源的分組，先套用清單篩選才進行比對。若限定單一出版方，將不會有跨來源結果。產生簡報時沿用現有的排序與分組。</p><h3>閱讀隱私</h3><p>收藏、追蹤和已讀紀錄只保存在這個瀏覽器。搜尋不會送往伺服器。開啟報導時會直接前往原出版網站。</p>`);
}
function edit(){
  show('設定追蹤',`<p>符合任一主題或關鍵字的新聞會進入「我的追蹤」。設定只存在這個瀏覽器。</p>
    <fieldset><legend>關注主題</legend>${allTopics.map(t=>`<label><input type="checkbox" value="${esc(t)}" ${prefs.tags.includes(t)?'checked':''}> ${esc(t)}</label>`).join('')}</fieldset>
    <label for="words">關鍵字或產品名稱</label><textarea id="words" rows="3" placeholder="例如 Microsoft、Fortinet、台灣" maxlength="480" data-gramm="false" data-gramm_editor="false" data-enable-grammarly="false" spellcheck="false" autocomplete="off">${esc(prefs.words.join('、'))}</textarea><p>以逗號、頓號或換行分隔，最多 32 組。</p>
    <div class="choices"><button id="wipe">清除選取</button><button id="apply" class="dark">儲存並查看</button></div>`);
  $('wipe').onclick=()=>{document.querySelectorAll('#panel input').forEach(x=>x.checked=false);$('words').value='';};
  $('apply').onclick=()=>{
    if($('words').value.split(/[，,、\n]/).filter(x=>x.trim()).length>32){$('words').setCustomValidity('請保留最多 32 組關鍵字');$('words').reportValidity();return;}
    prefs.words=keywords($('words').value); prefs.tags=[...document.querySelectorAll('#panel input:checked')].map(b=>b.value);
    persist();$('panel').close();change('mine');focusFeed();
  };
  $('words').oninput=()=>$('words').setCustomValidity('');
}
function focusFeed(){ $('feed').focus({preventScroll:true});$('feed').scrollIntoView({block:'start'}); }
function exportList(){
  const text=filtered.map(i=>[brief(i.ts),source(i),i.title,i.url].join('  ')).join('\n\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
  a.download='SecTools-News-'+new Date().toISOString().slice(0,10)+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
function briefDialog(){
  const slots=[...new Set([3,5,10].map(n=>Math.min(n,groups.length)))];
  show('產生資安簡報',`<p>依清單順序擷取標題、來源、時間與連結。若只想挑幾篇，先加入「稍後閱讀」，再從該頁產生。</p>
    <label for="length">收錄組數　</label><select id="length">${slots.map(n=>option(n,'前 '+n+' 組')).join('')}</select>
    <textarea id="preview" aria-label="簡報預覽" rows="10" readonly spellcheck="false" data-gramm="false" data-gramm_editor="false" data-enable-grammarly="false"></textarea>
    <div class="choices"><button id="saveBrief" class="thin">下載 TXT</button><button id="copyBrief" class="dark">複製簡報</button></div>`);
  $('length').value=Math.min(5,groups.length);
  const input=$('preview');
  const stamp=when(index.updated)+' '+textDate(index.updated,{hour:'2-digit',minute:'2-digit'})+' 更新';
  const update=()=>{
    input.value=roundup(groups,index.sources,+$('length').value,stamp,brief);
    input.scrollTop=0;$('copyBrief').textContent='複製簡報';
  };
  $('length').onchange=update;update();
  $('copyBrief').onclick=async e=>{
    const b=e.currentTarget;
    try{await navigator.clipboard.writeText(input.value);b.textContent='已複製';}
    catch{input.focus();input.select();b.textContent='已選取，請手動複製';}
  };
  $('saveBrief').onclick=()=>{
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([input.value],{type:'text/plain;charset=utf-8'}));
    a.download='SecTools-Brief-'+new Date((index.updated+8*3600)*1000).toISOString().slice(0,10)+'.txt';
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
  };
}
function install(){
  $('digest').onclick=briefDialog;
  $('query').oninput=()=>draw();
  $('query').onsearch=()=>draw();
  for(const id of ['topic','type','hours','unread'])$(id).onchange=()=>draw();
  $('group').onchange=()=>{prefs.group=$('group').checked;persist();draw();};
  $('next').onclick=()=>{limit+=20;draw(false);};
  $('edit').onclick=edit;
  $('sources').onclick=$('about').onclick=sources;
  $('close').onclick=()=>$('panel').close();
  $('example').onclick=()=>{clear();view='all';$('query').value='Microsoft -AI';draw();focusFeed();};
  $('more').onclick=()=>{$('options').hidden=!$('options').hidden;$('more').setAttribute('aria-expanded',!$('options').hidden);};
  $('download').onclick=exportList;
  document.addEventListener('click',async event=>{
    const el=event.target.closest('button,a');if(!el)return;
    const d=el.dataset;
    if('view' in d){change(d.view);if(d.view==='mine'&&!prefs.tags.length&&!prefs.words.length)edit();}
    if('all' in d)change('all');
    if('clear' in d){clear();draw();}
    if('edit' in d)edit();
    if('tag' in d || 'hot' in d){
      if('hot' in d){clear();view='all';$('hours').value='168';}
      $('topic').value=d.hot||d.tag;draw();focusFeed();
    }
    if('source' in d){
      if($('panel').open)$('panel').close();
      view='all';clear();$('type').value=d.source;draw();focusFeed();
    }
    if('save' in d){
      const i=library.get(d.save);const adding=!saved(i);
      if(adding)prefs.saved.unshift(i);else prefs.saved=prefs.saved.filter(t=>t.id!==i.id);
      notify(adding?'已存到稍後閱讀':'已從稍後閱讀移除');persist();
      $('saveN').textContent=prefs.saved.length;
      if(view==='saved')draw(false);
      else document.querySelectorAll('[data-save="'+i.id+'"]').forEach(b=>{
        b.setAttribute('aria-pressed',adding);b.title=adding?'移除收藏':'稍後閱讀';b.setAttribute('aria-label',b.title+' · '+i.title);
      });
    }
    if('open' in d){
      prefs.seen=[d.open,...prefs.seen.filter(k=>k!==d.open)].slice(0,3000);persist();
      document.querySelectorAll('[data-open="'+d.open+'"]').forEach(x=>x.classList.add('seen'));
      if($('unread').checked)setTimeout(()=>draw(false),120);
    }
    if('link' in d){
      const url=library.get(d.link).url;
      try {await navigator.clipboard.writeText(url);notify('已複製原文連結');}
      catch{show('原文連結','<label for="url">請複製以下網址</label><textarea id="url" readonly data-gramm="false" data-gramm_editor="false" data-enable-grammarly="false" spellcheck="false" autocomplete="off">'+esc(url)+'</textarea>');$('url').select();}
    }
  });
  document.addEventListener('keydown',e=>{
    if(e.isComposing||e.metaKey||e.ctrlKey||e.altKey||$('panel').open||e.target.matches('input,textarea,select,[contenteditable]'))return;
    if(['j','k'].includes(e.key.toLowerCase())){
      const headlines=[...document.querySelectorAll('#stories .title')].filter(a=>a.getClientRects().length);
      if(!headlines.length)return;
      const idx=headlines.indexOf(document.activeElement);
      const next=idx<0?0:idx+(e.key.toLowerCase()==='j'?1:-1);
      const target=headlines[Math.max(0,Math.min(headlines.length-1,next))];
      e.preventDefault();target.focus({preventScroll:true});target.scrollIntoView({block:'center'});
      return;
    }
    if(e.key==='/'&&!e.metaKey&&!e.ctrlKey&&!e.altKey&&!$('panel').open&&!e.target.matches('input,textarea,select')){
      e.preventDefault();$('query').focus();
    }
  });
}
async function start(){
  try{
    const res=await fetch('./data/news.json',{cache:'no-cache'});
    if(!res.ok)throw Error('index');
    const data=await res.json();
    data.items=data.items.filter(i=>validItem(i,data.sources));
    if(!data.items.length||!Number.isFinite(data.updated))throw Error('empty');
    index=data;readPrefs();
    library=new Map([...prefs.saved,...index.items].map(i=>[i.id,i]));
    allTopics=topics([...library.values()]);
    const sources=Object.entries(index.sources);
    $('type').innerHTML=option('','全部來源')+[...new Set(sources.map(([,s])=>s.group))].map(g=>option(g,g+'來源')).join('')+'<optgroup label="個別來源">'+sources.map(([s,v])=>option(s,v.name)).join('')+'</optgroup>';
    $('topic').innerHTML=option('','全部主題')+allTopics.map(t=>option(t,t)).join('');
    $('date').innerHTML='<span>'+esc(when(index.updated))+'</span><span>'+esc(textDate(index.updated,{hour:'2-digit',minute:'2-digit'}))+' 更新</span>';
    const delayed=sources.filter(([,s])=>!s.ok).length;
    $('sourceCount').textContent=delayed?(sources.length-delayed)+' / '+sources.length+' 正常':sources.length+' 個來源';
    $('sources').classList.toggle('delayed',!!delayed);
    $('state').hidden=(Date.now()/1000-index.updated)<86400;
    $('state').textContent='最近一次更新已超過一天，請至各來源確認最新消息。';
    spotlight();draw();install();$('desk').hidden=false;
  }catch{ $('state').hidden=false;$('state').innerHTML='新聞索引暫時無法載入，請<a href="./">重新整理</a>。'; }
}
start();
