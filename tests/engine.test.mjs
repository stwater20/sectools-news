import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {day, taipeiDay, validItem, keywords, groupItems, filterItems} from '../engine.mjs';
const base = {id:'1000000000000000',ts:1000000,title:'臺灣 資安',src:'a',cves:['CVE-2026-10101'],tags:['漏洞修補'],url:'https://a.test/news'};
const second = {...base,id:'2000000000000000',ts:base.ts-day/2,title:'Vendor advisory',src:'b',url:'https://b.test/news'};
const d = {items:[base,second],sources:{a:{name:'NICS',group:'臺灣',domain:'a.test'},b:{name:'CERT',group:'通報',domain:'b.test'}}};

test('real snapshot URL safety and complete grouping',()=>{
 const data=JSON.parse(readFileSync('data/news.json','utf8'));
 assert.ok(data.items.every(x=>validItem(x,data.sources)));
 assert.ok(!validItem({...base,url:'https://a.test@evil.example/'},d.sources));
 assert.equal(groupItems(data.items).reduce((n,g)=>n+1+g.related.length,0),data.items.length);
});
test('cross-source grouping is bounded and disclosed',()=>{
 assert.equal(groupItems([base,second])[0].related[0].why,base.cves[0]);
 assert.equal(groupItems([base,second],false).length,2);
 assert.equal(groupItems([base,{...second,ts:1}]).length,2);
 assert.equal(groupItems([base,{...second,src:'a'}]).length,2);
 const story={...base,title:'New update for Stellar Storage Plugin',cves:[]};
 assert.equal(groupItems([story,{...second,title:'Patch for Stellar Storage Plugin announced'}])[0].related[0].why,'標題相近');
 assert.equal(groupItems([base,{...second,cves:['CVE-2026-9999']}]).length,2);
});
test('Chinese variants, negative terms, CVEs, private watchlist and unread',()=>{
 assert.deepEqual(filterItems(d,{query:'台灣 nics -vendor'},base.ts),[base]);
 assert.deepEqual(filterItems(d,{query:'cve-2026-10101 -台灣'},base.ts),[second]);
 assert.deepEqual(filterItems(d,{type:'通報'},base.ts),[second]);
 assert.deepEqual(filterItems(d,{personal:true,tags:[],words:keywords('vendor，Vendor')},base.ts),[second]);
 assert.deepEqual(filterItems(d,{unread:true,read:new Set([base.id])},base.ts),[second]);
 assert.deepEqual(filterItems(d,{hours:1},base.ts),[base]);
 assert.equal(taipeiDay(day-28800),1);
});

import {coverage,roundup} from '../engine.mjs';
test('coverage measures distinct sources and keeps newest first',()=>{
 const group=groupItems([base,second,{...second,id:'3000000000000000'}])[0];
 assert.equal(coverage(group).unique,2);
 assert.equal(coverage(group).entries.length,3);
 assert.equal(coverage(group).entries[0].item,base);
});
test('brief respects group limit, preserves source URLs and deduplicates CVE references',()=>{
 const g=groupItems([base,second,{...base,ts:1,title:'Skipped',cves:[]}]);
 const text=roundup(g,{a:{name:'A'},b:{name:'B'}},1,'Today',ts=>String(ts));
 assert.ok(text.includes(base.url)&&text.includes(second.url));
 assert.equal(text.split('https://cve.sectools.tw/').length,2);
 assert.ok(!text.includes('Skipped'));
});

test('CISA channels do not count as independent publishers',()=>{
 assert.equal(groupItems([{...base,src:'ics'},{...second,src:'cisa'}]).length,2);
});
