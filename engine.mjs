export const day = 86400;
export const taipeiDay = ts => Math.floor((ts + 8 * 3600) / day);
export const normalize = s => s.normalize('NFKC').toLowerCase().replaceAll('台','臺').trim();
export const keywords = s => [...new Set(s.split(/[，,、\n]/).map(normalize).filter(Boolean))].slice(0,32);
export const topics = items => [...new Set(items.flatMap(i=>i.tags))].sort((a,b)=>a.localeCompare(b,'zh-Hant'));
export const counts = items => Object.entries(items.reduce((m,row)=>{
  for(const t of row.tags) m[t]=(m[t]||0)+1;
  return m;
},{})).sort((a,b)=>b[1]-a[1]);
export function filterItems(data, f, now){
  const q = normalize(f.query||'').split(/\s+/).filter(Boolean);
  const excludes = q.filter(x=> x.startsWith('-') && x.length>1).map(x=>x.slice(1));
  const includes = q.filter(x=>!x.startsWith('-'));
  return data.items.filter(i=>{
    const src = data.sources[i.src];
    if (!src || (f.type && ![i.src,src.group].includes(f.type)) || (f.topic && !i.tags.includes(f.topic))) return false;
    if ((f.hours && i.ts<now-3600*f.hours) || (f.unread && f.read.has(i.id))) return false;
    const haystack = normalize([i.title,src.name,src.group,...i.tags,...i.cves].join(' '));
    if(f.personal && !f.tags.some(t=>i.tags.includes(t)) && !f.words.some(w=>haystack.includes(w))) return false;
    return includes.every(w=>haystack.includes(w)) && !excludes.some(w=>haystack.includes(w));
  });
}
const stop = new Set('a an or and for to in this that by on from with critical the data cyber security attack attacks attackers hackers hack flaw flaws vulnerability vulnerabilities patch update users fix cisa adds known exploited catalog new are of it is as now was how what'.split(' '));
function tokens(title){
  const words = normalize(title).match(/[a-z0-9]{2,}|[\u3400-\u9fff]+/gu)||[];
  return new Set(words.filter(w=>!stop.has(w)).flatMap(w=>w.charCodeAt(0)<128?[w]:Array.from(w.slice(1),(_,i)=>w.slice(i,i+2))));
}
const publisher=i=>i.src==='ics'?'cisa':i.src;
function reason(a,b){
  if(publisher(a.item)===publisher(b.item)) return '';
  if(a.item.cves.length && b.item.cves.length){
    if(a.item.cves.length>3 || b.item.cves.length>3) return '';
    return a.item.cves.find(c=>b.item.cves.includes(c))||'';
  }
  if(Math.abs(a.item.ts-b.item.ts)>3*day) return '';
  const overlap=[...a.tokens].filter(w=>b.tokens.has(w));
  if(overlap.length>=3 && overlap.length/Math.min(a.tokens.size,b.tokens.size)>=0.45) return '標題相近';
  return '';
}
export function groupItems(items,enable=true){
  const groups=[];
  for(const item of items){
    const entry={item,tokens:tokens(item.title)};
    let found;
    if(enable){
      for(const g of groups){
        if(g.first.item.ts-item.ts>7*day) break;
        const why=reason(g.first,entry);
        if(why){ found=g; entry.why=why; break; }
      }
    }
    if(found) found.related.push(entry);
    else groups.push({first:entry,related:[]});
  }
  return groups;
}
export function validItem(i,sources){
  try {
    const u = new URL(i.url);
    return /^[a-f0-9]{16}$/.test(i.id) && u.protocol==='https:' && !u.username && !u.password && u.host===sources[i.src].domain &&
      Number.isFinite(i.ts) && typeof i.title==='string' && Array.isArray(i.tags) && i.tags.length>0 && i.tags.every(t=>typeof t==='string') &&
      Array.isArray(i.cves) && i.cves.every(c=>/^CVE-\d{4}-\d{4,19}$/.test(c));
  } catch {return false;}
}

export function coverage(group){
  const entries=[group.first,...group.related].sort((a,b)=>b.item.ts-a.item.ts);
  return {entries,unique:new Set(entries.map(x=>publisher(x.item))).size};
}
export function roundup(groups,sources,limit,stamp,formatTime){
  const items=groups.slice(0,limit);
  const text=items.map((g,idx)=>{
    const {entries,unique}=coverage(g);
    const heading=String(idx+1).padStart(2,'0')+'　'+g.first.item.title;
    const links=entries.map(({item})=>'  '+sources[item.src].name+' · '+formatTime(item.ts)+'\n  '+item.url);
    const ids=[...new Set(entries.flatMap(x=>x.item.cves))];
    return [heading,'  '+unique+' 個來源 · '+entries.length+' 篇',...links,...ids.map(id=>'  https://cve.sectools.tw/#'+id)].join('\n');
  });
  return ['SecTools 資安簡報｜'+stamp+'（臺北時間）','依目前篩選整理 '+items.length+' 組新聞，相關報導請核對原文。','',text.join('\n\n')].join('\n');
}
