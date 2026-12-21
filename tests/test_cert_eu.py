import unittest
from datetime import datetime
from unittest.mock import patch
from scripts import refresh as f


class CertEU(unittest.TestCase):
    now = int(datetime(2026,12,18,tzinfo=f.UTC).timestamp())
    uri = 'https://cert.europa.eu/publications/security-advisories/2026-029/'
    sample = b"""<a href="/publications/security-advisories/2026-029/" class="publications--list--item--link">
    <h3 class="publications--list--item--link--title">2026-029: Example &amp; patch</h3>
    <div class="publications--list--item--link--date">Thursday, December 17, 2026 11:31:50 AM CET</div>
    <p class="publications--list--item--link--description">See CVE-2026-12345. Not for republication.</p>
    </a>"""
    rss = b"""<rss><channel><item><title>2026-029: Example &amp; patch</title>
    <link>https://cert.europa.eu/publications/security-advisories/2026-029/</link>
    <pubDate>Thu, 17 Dec 2026 11:31:50 CET</pubDate>
    <description>See CVE-2026-12345.</description></item></channel></rss>"""

    def test_same_articles_and_dates(self):
        rows = f.cert_listing(self.sample*2, self.now)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows,f.parse(self.rss,'eu',self.now))
        self.assertEqual(rows[0]['url'],self.uri)
        self.assertEqual(rows[0]['cves'],['CVE-2026-12345'])
        self.assertNotIn('republication',str(rows))
        summer = self.sample.replace(b'December',b'July').replace(b'CET',b'CEST')
        july = int(datetime(2026,7,17,9,31,50,tzinfo=f.UTC).timestamp())
        self.assertEqual(f.cert_listing(summer,july+60)[0]['ts'],july)

    def test_rejects_untrusted_and_stale_links(self):
        for old,new in [(b'href="/',b'href="https://example.org/'),(b'029/"',b'029/pdf"'),
                        (b'2026-029:',b'2026-030:'),(b'CET',b'PST'),(b'December',b'January')]:
            self.assertFalse(f.cert_listing(self.sample.replace(old,new),self.now))
        self.assertFalse(f.cert_listing(self.sample,self.now-86400))

    @patch('builtins.print')
    @patch.object(f,'sleep')
    def test_recover_or_report_real_failure(self,pause,muted):
        error=f.HTTPError(f.SOURCES['eu'][2],502,'Bad Gateway',None,None)
        with patch.object(f,'download',return_value=self.rss), patch.object(f,'cert_get') as backup:
            self.assertTrue(f.cert_rows(self.now))
            backup.assert_not_called()
        with patch.object(f,'download',side_effect=error), patch.object(f,'cert_get',return_value=self.rss) as backup:
            self.assertTrue(f.cert_rows(self.now))
            self.assertEqual(backup.call_count,1)
        with patch.object(f,'download',side_effect=error), patch.object(f,'cert_get',side_effect=[error,self.sample]) as backup:
            self.assertEqual(f.cert_rows(self.now),f.parse(self.rss,'eu',self.now))
            self.assertEqual(backup.call_args.args[0],f.CERT_SITE+f.CERT_PATH+'2026')
        with patch.object(f,'download',side_effect=error), patch.object(f,'cert_get',side_effect=error):
            self.assertEqual(f.gather('eu',self.now),[])
        for status in [403,429]:
            blocked=f.HTTPError(f.SOURCES['eu'][2],status,'Unavailable',None,None)
            with patch.object(f,'download',side_effect=blocked), patch.object(f,'cert_get') as backup:
                self.assertEqual(f.gather('eu',self.now),[])
                backup.assert_not_called()
