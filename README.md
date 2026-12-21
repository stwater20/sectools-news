# SecTools News｜資安新聞

[![資安新聞 · 臺灣與國際資安快報 | SecTools News](./share.png)](https://news.sectools.tw/)

[news.sectools.tw](https://news.sectools.tw/) 將臺灣警訊、國際報導和研究單位的公開 RSS、Atom、RDF 與官方目錄標題放在同一個閱讀頁面。所有時間皆為臺北時間。標題由原出版方提供，點選後另開來源網站，索引不收錄全文、摘要或圖片。本站和所列來源沒有隸屬關係。

## 閱讀方式

- 按 `/` 聚焦搜尋。空白代表同時符合，減號排除。例如 `Microsoft -AI`。臺與台、英文字母大小寫、全半形可互通。
- 在「設定追蹤」加入主題、廠牌、產品名稱或 CVE 編號。符合任一條件就會出現在「我的追蹤」。
- 用書籤保留稍後閱讀的標題和網址。即使報導退出索引，仍能從收藏取得原文連結。篩選列的選項可只看未讀、關閉分組或下載符合條件的純文字清單。
- 點選熱門主題可讀近 7 日相關報導。同一篇可以有多個主題。焦點優先選擇近期臺灣資安報導，未經人工審稿。臺灣警訊欄收錄國家資通安全研究院及資通安全署的最新公告。
- CVE 標籤來自標題或部分來源的短摘要。點選編號會連到 [SecTools 漏洞情報](https://cve.sectools.tw/) 查詢是否列入 KEV。缺少標籤不代表該事件沒有相關漏洞。

## 整理跨來源動態

參考 [Feedly Top Stories](https://feedly.com/new-features/posts/top-stories-ti) 的事件分組。在「多方報導」查看至少兩個來源的時間序列，每組顯示關聯依據。按 J 或 K 逐篇跳轉。先以收藏或主題篩選，再按「產生簡報」預覽最多十組標題、原文與 CVE 連結，可複製或下載純文字。標題和 CVE 自動配對可能誤合或漏合，請閱讀原文判斷。

## 參考產品與取捨

| 參考服務 | 觀察 | 本站的實作 |
| --- | --- | --- |
| [Feedly Top Stories](https://feedly.com/new-features/posts/top-stories-ti) | 彙整多個來源對一個事件的報導 | 提供展開式跨來源報導，逐篇標示共同的 CVE 或標題相似性。每個網址均能獨立閱讀與收藏。 |
| [Inoreader 的規則和過濾](https://www.inoreader.com/help/pro/filters/what-is-the-difference-between-a-rule-and-a-filter) | 依興趣建立閱讀規則、減少重複項目 | 無須登入，支援關鍵字聯集追蹤、條件搜尋和本機收藏。清單未跨裝置同步。 |
| [iThome 資安頻道](https://www.ithome.com.tw/security) | 繁體中文、在地脈絡與即時標題 | 臺灣優先的版面搭配原廠與國際消息，特別保留警訊和直接查詢入口。 |

跨來源分組使用可解釋的規則。若兩篇都有 CVE，各自最多三個編號且七天內至少一個相同才合併。若有一方未標示編號，限三天內，過濾常見字後至少三個相同詞元，且覆蓋較短一方至少 45%。中文使用相鄰雙字，英文使用單字。分組僅供比較，可能誤判，不代表同一事件已獲證實。分組會在篩選後重新計算，依最新發布時間排列。

## 資料來源與使用範圍

- 臺灣：[國家資通安全研究院](https://www.nics.nat.gov.tw/rss_service/)、[iThome](https://www.ithome.com.tw/rss/security)
- 公告：[CISA](https://www.cisa.gov/cybersecurity-advisories/alerts.xml)、[CERT-EU](https://cert.europa.eu/publications/security-advisories-rss)
- 國際：[The Record](https://therecord.media/feed)、[The Register](https://www.theregister.com/security/headlines.atom)、[The Hacker News](https://feeds.feedburner.com/TheHackersNews)、[SecurityWeek](https://www.securityweek.com/feed/)、[KrebsOnSecurity](https://krebsonsecurity.com/feed/)
- 研究：[Cisco Talos](https://blog.talosintelligence.com/rss/)、[Google Safety](https://blog.google/innovation-and-ai/technology/safety-security/rss/)、[Microsoft Security](https://www.microsoft.com/en-us/security/blog/feed/)、[Cloudflare](https://blog.cloudflare.com/tag/security/rss/)
- [TWCERT/CC 訂閱說明](https://www.twcert.org.tw/tw/cp-40-2835-507dc-1.html) 限制轉載，因此在網站上只提供官方網站連結。

網站經 Cloudflare 代理，可能附有流量統計。新聞程式不向第三方送出搜尋詞、追蹤設定、已讀或收藏。這些紀錄儲存在目前瀏覽器的 localStorage，清除網站資料會移除紀錄。點選外部連結後，該網站能看到該筆請求。網站不依賴 WordPress、資料庫或常駐伺服器。

## 建置與測試

使用 Python 3.9 以上及 Node.js 20 以上。網站本身不需要 Node 或 npm，Node 僅用於離線測試。

```sh
python3 -B scripts/refresh.py
python3 -B -m unittest discover -s tests
node --test tests/*.test.mjs
python3 -m http.server 8000 --bind 127.0.0.1
```

瀏覽 http://127.0.0.1:8000/ 即可。現有索引可直接使用，離線測試不需先重新抓取來源。

## 更新與發布

- `.github/workflows/refresh.yml` 於每小時第 23 分排程，也可手動執行。排程時間可能因 GitHub Actions 排隊、暫停或來源故障而延後。
- `scripts/refresh.py` 僅向固定來源請求，驗證 HTTPS 原文網域、日期和大小，拒絕含實體宣告的 XML。單一來源失敗時保留舊索引並標示更新延遲。少於一半有效來源或合計少於 20 篇時停止更新。單一來源最多保留 125 篇、最長 60 天。每小時檢查一次，若內容及狀態皆不變，最多每六小時才另存一次檢查時間。
- CERT-EU 的 RSS 暫時失敗時會間隔兩秒重試一次，再讀取同一機構的[官方安全公告列表](https://cert.europa.eu/publications/security-advisories/)。只接受符合公告編號、日期及官方連結格式的資料。若上游拒絕存取、限制流量或全部讀取失敗，就保留上次成功時間並標示延遲。\n- 資料未變時約六小時更新一次索引時間。前台顯示的是索引發布時間。超過一天未更新會顯示通知。
- 自動化只提交通過測試的 `data/news.json`，再以內建 GitHub token 觸發 `pages.yml`。需允許 Actions 寫入預設分支與派送 workflow，並在 Pages 設為 GitHub Actions 發布。若發布被取消，可手動重跑 Publish Pages。

## 新增通報與研究來源

以下各站僅索引標題、連結、日期、來源、標籤與 CVE 編號。資通安全署使用[官方新聞稿目錄](https://moda.gov.tw/ACS/press/news/press/820)，原始資料依[網站開放宣告](https://moda.gov.tw/announcement/publicdeclare/951)發布，僅記日期。JVN 顯示來源的更新日期。

- 臺灣　[資通安全署](https://moda.gov.tw/ACS/press/news/press/820)、[TechNews 資安](https://infosecu.technews.tw/feed/)、[戴夫寇爾 DEVCORE](https://devco.re/rss)
- 通報　[JVN 日本漏洞公告](https://jvn.jp/en/rss/jvn.rdf)、[英國 NCSC](https://www.ncsc.gov.uk/api/1/services/v1/all-rss-feed.xml)、[CISA 工控通報](https://www.cisa.gov/cybersecurity-advisories/ics-advisories.xml)
- 原廠　[AWS Security Bulletins](https://aws.amazon.com/security/security-bulletins/rss/feed/)、[WordPress 安全更新](https://wordpress.org/news/category/security/feed/)、[Ubuntu Security Notices](https://ubuntu.com/security/notices/rss.xml)、[Debian 安全公告](https://www.debian.org/security/dsa)、[Fortinet PSIRT](https://www.fortiguard.com/rss/ir.xml)
- 研究　[Wordfence](https://www.wordfence.com/blog/feed/)、[SANS ISC](https://isc.sans.edu/rssfeed.xml)、[Sophos](https://www.sophos.com/en-us/blog/feed)、[Securelist](https://securelist.com/feed/)
