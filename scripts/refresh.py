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
from time import sleep
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

OUTPUT = Path(__file__).resolve().parents[1] / 'data' / 'news.json'
UTC = timezone.utc
TAIPEI = timezone(timedelta(hours=8))
MAX_BYTES = 8_000_000
AGENT = 'SecTools-News/1.0 (+https://news.sectools.tw/)'
# Publisher, group, listing/feed and allowed destination host
SOURCES = {
    'nics': ('國家資通安全研究院', '臺灣', 'https://www.nics.nat.gov.tw/RSS2.xml', 'www.nics.nat.gov.tw'),
    'ithome': ('iThome', '臺灣', 'https://www.ithome.com.tw/rss/security', 'www.ithome.com.tw'),
    'acs': ('資通安全署', '臺灣', 'https://moda.gov.tw/ACS/press/news/press/820', 'moda.gov.tw'),
    'techn': ('TechNews 資安', '臺灣', 'https://infosecu.technews.tw/feed/', 'infosecu.technews.tw'),
    'devcore': ('戴夫寇爾 DEVCORE', '臺灣', 'https://devco.re/rss', 'devco.re'),
    'jvn': ('JVN 日本漏洞公告', '通報', 'https://jvn.jp/en/rss/jvn.rdf', 'jvn.jp'),
    'uk': ('英國 NCSC', '通報', 'https://www.ncsc.gov.uk/api/1/services/v1/all-rss-feed.xml', 'www.ncsc.gov.uk'),
    'ics': ('CISA 工控通報', '通報', 'https://www.cisa.gov/cybersecurity-advisories/ics-advisories.xml', 'www.cisa.gov'),
    'aws': ('AWS Security Bulletins', '原廠', 'https://aws.amazon.com/security/security-bulletins/rss/feed/', 'aws.amazon.com'),
    'wp': ('WordPress 安全更新', '原廠', 'https://wordpress.org/news/category/security/feed/', 'wordpress.org'),
    'ubuntu': ('Ubuntu Security Notices', '原廠', 'https://ubuntu.com/security/notices/rss.xml', 'ubuntu.com'),
    'debian': ('Debian 安全公告', '原廠', 'https://www.debian.org/security/dsa', 'lists.debian.org'),
    'forti': ('Fortinet PSIRT', '原廠', 'https://www.fortiguard.com/rss/ir.xml', 'fortiguard.fortinet.com'),
    'wf': ('Wordfence', '研究', 'https://www.wordfence.com/blog/feed/', 'www.wordfence.com'),
    'sans': ('SANS ISC', '研究', 'https://isc.sans.edu/rssfeed.xml', 'isc.sans.edu'),
    'sophos': ('Sophos', '研究', 'https://www.sophos.com/en-us/blog/feed', 'www.sophos.com'),
    'secure': ('Securelist', '研究', 'https://securelist.com/feed/', 'securelist.com'),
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
    'WordPress': r'\bwordpress\b|\bwoocommerce\b|wordfence|wp plugin',
    '工控安全': r'\bscada\b|industrial control|\bplc\b|工控|工業控制',
    '雲端安全': r'\baws\b|amazon web services|\bazure\b|google cloud|kubernetes|雲端',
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
    fixed = {'ics':'工控安全','wp':'WordPress','wf':'WordPress','aws':'雲端安全'}.get(source)
    if fixed and fixed not in tags:
        tags.insert(0,fixed)
    if source in ('nics','eu','jvn','ics','forti','ubuntu','debian','wp') and '漏洞修補' not in tags:
        tags.insert(0,'漏洞修補')
    return tags[:3] or ['產業動態']


def acs_releases(data, now):
    # The ACS publishes a first-party, CC0 listing. Read only its dated press links.
    if len(data)>MAX_BYTES or b'\x00' in data:
        raise ValueError('Invalid press listing')
    rows=[]
    for section in data.decode('utf-8-sig').split('</a>'):
        match=re.search(r'<a\s+href="(/ACS/press/news/press/\d{3,12})"[^>]{0,1500}>\s*'
                        r'<div class="listDate[^"]*">(\d{4}-\d\d-\d\d)</div>\s*'
                        r'<div [^>]*>\s*<b [^>]*>([^<]{1,600})</b>',section)
        if not match: continue
        path,stamp,title=match.groups()
        title=normalize_text(title)
        try:
            ts=date_of(stamp, True)
        except ValueError:
            continue
        if not title or len(title)>360 or not now-60*86400<=ts<=now+600: continue
        url=clean_link('https://moda.gov.tw'+path,'moda.gov.tw')
        rows.append(dict(id=hashlib.sha256(url.encode()).hexdigest()[:16],title=title,url=url,src='acs',
                         ts=ts,tags=classify(title,'acs'),cves=sorted(set(CVE.findall(title.upper())))[:8]))
    return rows


def parse(data, src, now):
    if src=='acs':
        return acs_releases(data,now)
    if len(data) > MAX_BYTES or re.search(br'<!\s*(ENTITY|DOCTYPE)',data, re.I) or b'\x00' in data:
        raise ValueError('Invalid XML payload')
    if src=='devcore':
        # Older items can contain a raw ampersand. Isolate and validate the small
        # metadata fields independently; the article bodies never enter the index.
        chunks=[]
        for raw in re.findall(br'<item>(.*?)</item>',data,re.S)[:110]:
            fields=[]
            for key in (b'title',b'pubDate',b'link'):
                m=re.search(b'<'+key+b'>(.{1,2000}?)</'+key+b'>',raw,re.S)
                if m: fields.append(re.sub(br'&(?!amp;|lt;|gt;|apos;|quot;|#\d+;|#x[\da-fA-F]+;)',b'&amp;',m[0]))
            if len(fields)==3:chunks.append(b'<item>'+b''.join(fields)+b'</item>')
        data=b'<rss>'+b''.join(chunks)+b'</rss>'
    root = ET.fromstring(data.lstrip())
    rows = []
    for item in (root.findall('.//{*}item') + root.findall('.//{*}entry'))[:110]:
        title = normalize_text(item.findtext('{*}title'))
        info = item.findtext('{*}pubDate') or item.findtext('{*}published') or item.findtext('{*}updated') or item.findtext('{*}date')
        if src=='devcore' and re.search('實習|招募|徵才|recruit|internship',title,re.I):
            continue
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
        if src in ('nics','eu','ithome','reg','thn','sw','aws','ics','forti','jvn','ubuntu','debian','wp','techn','wf') and not ids:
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


CERT_PATH = '/publications/security-advisories/'
CERT_SITE = 'https://' + SOURCES['eu'][-1]
BRUSSELS = ZoneInfo('Europe/Brussels')


def cert_listing(data, now):
    """Use the publisher's dated advisory links only. Never index page markup."""
    if len(data)>MAX_BYTES or b'\x00' in data:
        raise ValueError('Invalid CERT-EU listing')
    rows = {}
    for section in data.decode('utf-8-sig').split('</a>'):
        link = re.search(r'<a\s+href="(/publications/security-advisories/(\d{4}-\d{3,5})/)"[^>]{0,500}>',section)
        if not link:
            continue
        path, code = link.groups()
        body = section[link.end():]
        title = re.search(r'<h3\b[^>]{0,300}>([^<]{1,600})</h3>',body)
        date = re.search(r'<div class="publications--list--item--link--date">([^<]{1,80})</div>',body)
        if not title or not date:
            continue
        title = normalize_text(title[1])
        if not title.startswith(code+':') or len(title)>360:
            continue
        stamp, _, zone = date[1].strip().rpartition(' ')
        if zone not in ('CET','CEST'):
            continue
        try:
            dt = datetime.strptime(stamp,'%A, %B %d, %Y %I:%M:%S %p')
            ts = int(dt.replace(tzinfo=timezone(timedelta(hours=1 if zone=='CET' else 2))).timestamp())
        except (ValueError,OverflowError):
            continue
        if not now-60*86400<=ts<=now+600:
            continue
        url = clean_link(CERT_SITE+path,SOURCES['eu'][-1])
        if not url:
            continue
        desc = re.search(r'<p class="publications--list--item--link--description">(.{1,2500}?)</p>',body,re.S)
        ids = set(CVE.findall(title.upper()))
        if not ids and desc:
            ids.update(CVE.findall(normalize_text(desc[1]).upper()))
        rows[url] = dict(id=hashlib.sha256(url.encode()).hexdigest()[:16],title=title,url=url,src='eu',
                         ts=ts,tags=classify(title,'eu'),cves=sorted(ids)[:8])
    return sorted(rows.values(),key=lambda r:-r['ts'])[:10]


def cert_get(endpoint):
    # Only fixed CERT-EU HTTPS URLs. No redirects, cookies, or external mirrors.
    response = subprocess.run(['curl','--disable','--proto','=https','--silent','--show-error',
                               '--connect-timeout','6','--max-time','18','--max-filesize',str(MAX_BYTES),
                               '--user-agent',AGENT,'--write-out',r'\n%{http_code}',endpoint],
                              check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=22)
    body,_,code = response.stdout.rpartition(b'\n')
    if code!=b'200':
        raise HTTPError(endpoint,int(code),'CERT-EU unavailable',None,None)
    if len(body)>MAX_BYTES:
        raise ValueError('Oversize response')
    return body


def cert_rows(now):
    rss=SOURCES['eu'][2]
    year=datetime.fromtimestamp(now, BRUSSELS).year
    def archive():
        return cert_listing(cert_get(CERT_SITE+CERT_PATH+str(year)),now)
    for label, action in [('RSS',lambda:parse(download(rss),'eu',now)),
                          ('RSS retry',lambda:parse(cert_get(rss),'eu',now)),
                          ('official listing',archive)]:
        try:
            rows=action()
            if rows:
                print('eu:',label,'validated',len(rows))
                return rows
            problem='no valid current entries'
        except HTTPError as exc:
            if exc.code in (401,403,429) or exc.headers and exc.headers.get('Retry-After'):
                raise
            problem=f'HTTP {exc.code}'
        except (ValueError,ET.ParseError,OSError,subprocess.SubprocessError) as exc:
            problem=type(exc).__name__
        print('eu:',label,problem)
        if label=='RSS':
            sleep(2)
    raise ValueError('CERT-EU RSS and official listing unavailable')


def gather(src, now):
    try:
        rows = cert_rows(now) if src=='eu' else parse(download(SOURCES[src][2]),src,now)
        if not rows:
            raise ValueError('No valid current articles')
        print(src, len(rows))
        return rows
    except Exception as exc:
        print('::warning::Feed unavailable',src,type(exc).__name__,str(exc)[:100].replace('\n',' '))
        return []


def merge(old, results, now):
    if sum(bool(b) for b in results.values()) < max(3,len(SOURCES)//2):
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
    for key,info in sources.items():
        prev=old.get('sources',{}).get(key,{})
        info['checked']=now if info['ok'] else prev.get('checked',old.get('updated') if prev.get('ok') else None)
    doc = dict(updated=now,sources=sources,items=list(unique.values()))
    if doc['items']==old.get('items') and all({k:v for k,v in info.items() if k!='checked'}=={k:v for k,v in old.get('sources',{}).get(name,{}).items() if k!='checked'} for name,info in sources.items()) and sources.keys()==old.get('sources',{}).keys() and now-old.get('updated',0)<21600:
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
