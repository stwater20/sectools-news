"""Refresh the public headline index with validated RSS / Atom metadata."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
from html import unescape
import json
from pathlib import Path
import re
import ssl
import subprocess
from urllib.error import URLError
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

OUTPUT = Path(__file__).resolve().parents[1] / 'data' / 'news.json'
UTC = timezone.utc
TAIPEI = timezone(timedelta(hours=8))
MAX_BYTES = 4_000_000
AGENT = 'SecTools-News/1.0 (+https://news.sectools.tw/)'
# name, type, feed, allowed destination host
SOURCES = {
    'nics': ('國家資通安全研究院', '臺灣', 'https://www.nics.nat.gov.tw/RSS2.xml', 'www.nics.nat.gov.tw'),
    'ithome': ('iThome', '臺灣', 'https://www.ithome.com.tw/rss/security', 'www.ithome.com.tw'),
    'cisa': ('CISA', '通報', 'https://www.cisa.gov/cybersecurity-advisories/alerts.xml', 'www.cisa.gov'),
    'eu': ('CERT-EU', '通報', 'https://cert.europa.eu/publications/security-advisories-rss', 'cert.europa.eu'),
    'sw': ('SecurityWeek', '國際', 'https://www.securityweek.com/feed/', 'www.securityweek.com'),
    'record': ('The Record', '國際', 'https://therecord.media/feed', 'therecord.media'),
    'krebs': ('KrebsOnSecurity', '國際', 'https://krebsonsecurity.com/feed/', 'krebsonsecurity.com'),
    'thn': ('The Hacker News', '國際', 'https://feeds.feedburner.com/TheHackersNews', 'thehackernews.com'),
    'reg': ('The Register', '國際', 'https://www.theregister.com/security/headlines.atom', 'www.theregister.com'),
    'talos': ('Cisco Talos', '研究', 'https://blog.talosintelligence.com/rss/', 'blog.talosintelligence.com'),
    'google': ('Google Safety', '研究', 'https://blog.google/innovation-and-ai/technology/safety-security/rss/', 'blog.google'),
    'ms': ('Microsoft Security', '研究', 'https://www.microsoft.com/en-us/security/blog/feed/', 'www.microsoft.com'),
    'cf': ('Cloudflare', '研究', 'https://blog.cloudflare.com/tag/security/rss/', 'blog.cloudflare.com'),
}
THEMES = {
    '勒索攻擊': r'ransom|extorti|勒索|贖金|劫持資料',
    '詐騙與釣魚': r'fraud|phish|smish|scam|impersonat|social engineering|詐騙|詐欺|釣魚|社交工程|冒充|假冒',
    '資料外洩': r'exposed|privacy|leak|breach|data thef|stolen data|data theft|外洩|外泄|洩漏|個資|隱私|竊取資料|資料遭竊',
    '惡意程式': r'malware|trojan|botnet|backdoor|spyware|infostealer|惡意軟體|木馬|惡意程式|後門|間諜軟體|殭屍網路|病毒',
    '漏洞修補': r'vulnera|zero.day|0.day|patch|exploit|flaw|vulns?\b|\bbug\b|漏洞|弱點|修補|CVE-|資安更新|安全性更新|零時差|安全更新',
    'AI 安全': r'\bAI\b|人工智慧|生成式|AI模型|模型安全|[\u4e00-\u9fff]AI|AI[\u4e00-\u9fff]|prompt injection|LLM|\bagents?\b|ChatGPT|Gemini|OpenAI|Claude',
    '供應鏈': r'supply.chain|\bnpm\b|pypi|供應鏈|開源套件|套件庫',
    '身分與存取': r'identity|authenti|credentials?|\bMFA\b|login|passkey|password|密碼|身分|驗證|帳密|登入|權限',
}
CVE = re.compile(r'(?<![A-Za-z0-9])CVE-[12]\d{3}-\d{4,19}(?!\d)',re.I)


def normalize_text(value):
    text = re.sub(r'<[^>]*>', ' ', unescape(value or ''))
    text = re.sub('[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]', ' ', text)
    return ' '.join(text.split())


def clean_link(url, host):
    if len(url)>1500 or re.search(r'[\s\\\x00-\x1f]',url):
        return None
    p = urlparse(url)
    if p.scheme!='https' or p.netloc.lower()!=host or not p.path.strip('/'):
        return None
    qs = [(k,v) for k,v in parse_qsl(p.query) if not k.lower().startswith(('utm_','fbclid','gclid'))]
    return urlunparse(('https', host, p.path, p.params, urlencode(qs), ''))


def date_of(value, local):
    value = ' '.join(value.split())
    try:
        d = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        value = re.sub(' CEST$', ' +0200', re.sub(' CET$', ' +0100', value))
        d = parsedate_to_datetime(value)
    return int((d if d.tzinfo else d.replace(tzinfo=TAIPEI if local else UTC)).timestamp())


def classify(title, source):
    tags = [t for t,pattern in THEMES.items() if re.search(pattern,title,re.I)]
    if source in ('nics','eu') and '漏洞修補' not in tags:
        tags.insert(0,'漏洞修補')
    return tags[:3] or ['產業動態']


def parse(data, src, now):
    if len(data) > MAX_BYTES or re.search(br'<!\s*(ENTITY|DOCTYPE)',data, re.I) or b'\x00' in data:
        raise ValueError('Invalid XML payload')
    root = ET.fromstring(data.lstrip())
    rows = []
    for item in (root.findall('.//{*}item') + root.findall('.//{*}entry'))[:110]:
        title = normalize_text(item.findtext('{*}title'))
        info = item.findtext('{*}pubDate') or item.findtext('{*}published') or item.findtext('{*}updated')
        if not title or len(title)>360 or not info:
            continue
        try:
            published = date_of(info, SOURCES[src][1]=='臺灣')
            link = next((l.attrib.get('href') or l.text or '' for l in item.findall('{*}link')
                         if l.get('rel','alternate')=='alternate'),'').strip()
            url = clean_link(link, SOURCES[src][-1])
        except (ValueError, OverflowError, TypeError, OSError):
            continue
        if not url or not (now - 60*86400 <= published <= now + 600):
            continue
        ids = set(CVE.findall(title.upper()))
        # Treat only short advisories as discussing specific CVEs. Never copy article text.
        if src in ('nics','eu','ithome','reg','thn','sw') and not ids:
            short = item.findtext('{*}description') or item.findtext('{*}summary') or ''
            if len(short)<2500:
                ids.update(CVE.findall(normalize_text(short).upper()))
        rows.append(dict(id=hashlib.sha256(url.encode()).hexdigest()[:16], title=title, url=url,
                         src=src, ts=published, tags=classify(title,src), cves=sorted(ids)[:8]))
    return rows


def download(endpoint):
    try:
        with urlopen(Request(endpoint,headers={'User-Agent':AGENT}), timeout=18) as response:
            if not response.url.startswith('https://'):
                raise ValueError('Insecure redirect')
            return response.read(MAX_BYTES+1)
    except URLError as exc:
        # Some older macOS Python / LibreSSL builds cannot negotiate modern TLS.
        if not isinstance(exc.reason,ssl.SSLError):
            raise
        return subprocess.check_output(['curl','--proto','=https','--max-time','18','--max-filesize',
                                       str(MAX_BYTES),'-A',AGENT,'-fsSL',endpoint])


def gather(src, now):
    try:
        rows = parse(download(SOURCES[src][2]),src,now)
        if not rows:
            raise ValueError('No valid current articles')
        print(src, len(rows))
        return rows
    except Exception as exc:
        print('::warning::Feed unavailable',src,type(exc).__name__,str(exc)[:100].replace('\n',' '))
        return []


def merge(old, results, now):
    if sum(bool(b) for b in results.values()) < 3:
        raise RuntimeError('Too few feeds. Preserving the last index.')
    rows = {r['id']:r for r in old.get('items',[]) if r['src'] in SOURCES and r['ts']>=now-60*86400}
    for items in results.values():
        for r in items:
            rows[r['id']] = r
    ordered = sorted(rows.values(), key=lambda r:(-r['ts'],r['id']))
    unique = {}
    counts = {s:0 for s in SOURCES}
    for r in ordered:
        key = (r['src'],r['title'].casefold(),r['ts']//86400)
        if key not in unique and counts[r['src']]<125:
            unique[key]=r
            counts[r['src']]+=1
    if len(unique)<20:
        raise RuntimeError('Incomplete index, not publishing')
    sources = {s:dict(name=v[0],group=v[1],feed=v[2],domain=v[3],ok=bool(results[s])) for s,v in SOURCES.items()}
    doc = dict(updated=now,sources=sources,items=list(unique.values()))
    if doc['items']==old.get('items') and sources==old.get('sources') and now-old.get('updated',0)<21600:
        return old
    return doc


def main():
    now = int(datetime.now(UTC).timestamp())
    prior = json.loads(OUTPUT.read_text(encoding='utf8')) if OUTPUT.exists() else {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = dict(zip(SOURCES,pool.map(lambda s:gather(s,now),SOURCES)))
    doc = merge(prior,results,now)
    temp = OUTPUT.with_suffix('.tmp')
    temp.write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    temp.replace(OUTPUT)
    print(len(doc['items']),'headlines')


if __name__=='__main__':
    main()
