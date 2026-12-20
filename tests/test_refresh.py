import json
import unittest
from datetime import datetime
from scripts import refresh as f


class Feeds(unittest.TestCase):
    now = int(datetime(2026,12,18,19,0,0,tzinfo=f.TAIPEI).timestamp())

    def test_local_feeds(self):
        rss = b'''<rss><channel>
        <item><title>Patch &amp; bug CVE-2026-12000</title>
        <pubDate>2026-12-18 18:08</pubDate>
        <link>https://www.ithome.com.tw/news/1?utm_medium=rss</link><description>Do not republish</description></item>
        <item><title>Redirect</title><link>https://www.ithome.com.tw@elsewhere.invalid/a</link>
        <pubDate>2026-12-18 18:08</pubDate></item>
        <item><title>Far future</title><link>https://www.ithome.com.tw/news/3</link>
        <pubDate>2099-12-18 18:08</pubDate></item>
        </channel></rss>'''
        rows = f.parse(rss,'ithome',self.now)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['cves'], ['CVE-2026-12000'])
        self.assertEqual(rows[0]['tags'], ['漏洞修補'])
        self.assertEqual(rows[0]['url'], 'https://www.ithome.com.tw/news/1')
        self.assertEqual(rows[0]['ts'], self.now-52*60)
        self.assertNotIn('republish', str(rows))

    def test_atom(self):
        atom=b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry>
        <title>Privacy update</title><updated>2026-12-18T11:00:00Z</updated>
        <link rel="self" href="https://example.test/self" />
        <link rel="alternate" href="https://www.theregister.com/abc" /></entry></feed>'''
        self.assertEqual(f.parse(atom,'reg',self.now)[0]['ts'],self.now)
        self.assertEqual(f.date_of('Fri, 18 Dec 2026 12:00:00 CET', False),self.now)

    def test_agency_listing(self):
        fixture='<a href="/ACS/press/news/press/12345" class="test"><div class="listDate me-2">2026-12-18</div><div class="row"><b class="title5">資安署 通報</b></div></a>'
        rows=f.parse(fixture.encode(),'acs',self.now)
        self.assertEqual(rows[0]['url'],'https://moda.gov.tw/ACS/press/news/press/12345')
        self.assertFalse(f.parse(fixture.replace('/ACS/','/OTHER/').encode(),'acs',self.now))

    def test_valid_dated_feeds(self):
        xml='<rss xmlns:dc="https://example.test/date"><item><title>XYZ</title><dc:date>2026-12-18T08:30:00+09:00</dc:date><link>https://jvn.jp/en/foo/</link></item></rss>'
        self.assertIn('漏洞修補',f.parse(xml.encode(),'jvn',self.now)[0]['tags'])
        xml='<rss><item><title>News && research</title><pubDate>2026-12-18</pubDate><link>https://devco.re/blog/1/</link></item></rss>'
        self.assertEqual(f.parse(xml.encode(),'devcore',self.now)[0]['title'],'News && research')

    def test_link_safety(self):
        for url in ('https://d.test@evil.invalid/','/url','http://d.test/a','javascript:void(0)','https://d.test/a\nb','https://d.test.other/test'):
            self.assertIsNone(f.clean_link(url,'d.test'))
        with self.assertRaises(ValueError):
            f.parse(b'<!DOCTYPE example><rss/>','ithome',self.now)

    def test_index(self):
        d=json.loads(f.OUTPUT.read_text(encoding='utf8'))
        rows=d['items']
        self.assertGreaterEqual(len(rows),20)
        self.assertEqual(len(set(i['url'] for i in rows)),len(rows))
        self.assertEqual(rows,sorted(rows,key=lambda i:-i['ts']))
        self.assertTrue(any(i['src'] in ('nics','ithome') for i in rows))
        for i in rows:
            self.assertIn(i['src'], f.SOURCES)
            self.assertEqual(f.clean_link(i['url'],f.SOURCES[i['src']][-1]), i['url'])
            self.assertTrue(i['title'] and i['tags'])
            self.assertEqual(set(i),{'id','url','src','title','ts','cves','tags'})
        failed={s:[] for s in f.SOURCES}
        with self.assertRaises(RuntimeError):
            f.merge(d,failed,d['updated'])
        for i in rows:
            if i['src'] != 'nics':
                failed[i['src']].append(i)
        updated=f.merge(d,failed,d['updated'])
        self.assertEqual(d['items'], updated['items'])
        self.assertFalse(updated['sources']['nics']['ok'])
