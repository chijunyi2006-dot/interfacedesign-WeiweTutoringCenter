# 後端交接說明：行為紀錄（tracker）與意見回饋（Week10–11）

> 專題：雲林偉文補習班網站｜前端負責：蔡以琳｜對應課程：Week10 操作行為偵測、Week11 行為紀錄的雲端資料流程
> 這份交付 **不改你原本的 `school` App**，只「新增」一個叫 `tracking` 的 App，並「覆蓋」前端的 `templates/`、`static/`。
> 後端要做的事：複製、加兩行設定、`migrate`、部署，約 10 分鐘。

> **【2026-11-23 更新】`tracker_handoff` 現在已經是整合好的完整專案**：從原專案（`20261109`）複製了 `manage.py`、`myproject_core/`、`school/`、`requirements.txt`、`build.sh`、`.gitignore`，並已完成第 3 節步驟 2、3、5（加 `'tracking'`、`include('tracking.urls')`、CSRF／HTTPS 設定）。原專案資料夾沒有被修改。
> 另外 `settings.py` 的資料庫改成「有 `DATABASE_URL` 用它，沒有就用本機 SQLite」，連線字串（含密碼）不再寫在程式碼裡（第 8 節的資安建議）。**部署前請確認 Render 的環境變數已設定 `DATABASE_URL`（Neon 連線字串）**，否則線上會變成空的 SQLite。`requirements.txt` 由 UTF-16 轉成 UTF-8，內容不變。
> 也已把原專案 Week10 的兩個功能合併回前端：**榜單頁「各年度錄取人次」圖表**（Chart.js，跟著篩選更新，可切換長條／折線）與**課程頁「Email 驗證練習」表單**（只檢查格式，不送出、不儲存）。它們的操作紀錄改由新版 `tracker.js` 自動記錄，舊版加在每個連結上的 `onclick` 不再需要。改到的檔案：`base.html`（加 `{% block extra_head %}`）、`rankings.html`、`courses.html`、`course_detail.html`（搜尋框加 id）、`static/js/script.js`、`static/css/style.css`。

> **【2026-12-01 更新】**
> 1. **意見回饋必填學號、姓名、組別**：`Feedback` 新增 `student_id`、`name`、`group_no` 三欄（`tracking/migrations/0002_feedback_student_fields.py`，部署時 `migrate` 會自動加上；舊資料這三欄留空）。API 會檢查：學號 5～20 個英數字（存成大寫）、姓名 1～30 字、組別 1～99。送出成功後只清空評價與意見，學號姓名組別保留。這三欄不會寫進操作紀錄。
> 2. **移除「開始／停止紀錄」按鈕**：一律自動記錄，工具列只剩查看／匯出／清除。
> 3. **統計頁 `/stats/`**（只有管理員 `is_staff` 能看，後台首頁右側也有入口；這頁本身不記錄）：各頁瀏覽次數、訪客數、總停留與平均停留時間；功能使用排行（次數、使用訪客數、最常在哪頁）；各類操作次數；搜尋次數與找不到結果比例；最常用的篩選條件；表單最常填錯的欄位；意見回饋各頁評價、各組回饋數、最新 30 則。可切換全部／24 小時／7 天／30 天，並可下載意見回饋與操作紀錄 CSV（Excel 可直接開）。程式在 `tracking/stats.py`、`tracking/views.py`、`templates/stats.html`。
> 4. **會員註冊與註銷**（新的 `accounts` App）：
>    - 註冊 `/register/`：帳戶名只能英文字母與數字、至少 2 碼（不分大小寫不可重複）；密碼至少 6 碼；註冊後自動登入。導覽列與登入頁都有「註冊」入口。
>    - 註銷 `/account/close/`（會員中心最下方「帳號設定」）：要輸入密碼並勾選確認。註銷只會停用帳號（`is_active=False`）並記下註銷時間，**資料全部保留**；已註銷的帳號登入時會顯示「此帳號已註銷」，帳戶名也不能再被註冊。
>    - 後台「會員帳號 → 已註銷帳號」：列出自己註銷的帳號，可勾選「恢復所選帳號」或「刪除所選的已註銷帳號」（刪除後連同收藏、選課資料一起刪除，無法復原）。
>    - `settings.py` 的密碼最短長度改成 6，與註冊規則一致。
> 5. **意見回饋學號規則**：必須是 9 碼、第一碼為英文字母（例 B11317000），否則顯示「學號格式不符」。
> 6. **【2026-12-02】會員帳號功能補齊**（`accounts` App）：
>    - 帳號設定 `/account/`：更改顯示名稱、帳戶名（同註冊規則）、Email；更改密碼（要輸入目前密碼，新密碼至少 6 碼，改完不會被登出）。
>    - 歷史紀錄 `/account/history/`：最近瀏覽的課程（會員開課程頁時自動記錄，可清除）、最近 20 次登入紀錄（只記時間與「作業系統 · 瀏覽器」，不記 IP）、我的意見回饋（登入狀態送出的回饋）。
>    - 忘記密碼 `/account/forgot/`：線上留下帳戶名與聯絡方式 → 後台「會員帳號 → 忘記密碼申請」點「重設 ○○ 的密碼」→ 勾選「標記為已處理」。（網站沒有寄信功能，所以由櫃台通知）
>    - 會員中心「帳號設定」區塊：標題可點，並有「更改名稱／密碼」「歷史紀錄」「註銷帳號」三個按鈕。
>    - LINE 對話框的「開啟 LINE 加入好友」原本沒有作用，改連到 `https://line.me/R/ti/p/@yunlinwaywun`（若官方 ID 不同，改 `base.html` 那一行）。
>    - 新增 migration：`accounts/0002`、`tracking/0003`（意見回饋記錄是哪個會員送的）。
>    - 全站按鈕逐一點擊檢查過：其餘按鈕都有作用。
> 7. **常見問題頁 `/faq/`**（導覽列「常見問題」）：26 題，分成意見回饋、帳號與登入、課程與學習、報名與諮詢、網站使用與隱私。第一題是「想給網站意見回饋，要去哪裡填？」（答案：首頁最下方，附「前往首頁填寫回饋」按鈕，連到 `/#feedback`）。有搜尋框；網址加 `#題目id`（例如 `/faq/#q-forgot`）會直接展開該題；使用者點開哪一題會記錄下來，統計頁「功能使用排行」會顯示「常見問題：○○」。內容在 `templates/faq.html`，直接改文字即可。
>    - 因為導覽列多了「註冊」「常見問題」，寬度不到約 1120px 會換行或超出畫面，所以漢堡選單的斷點從 760px 改為 1180px（平板與較窄的筆電視窗改用 ☰ 選單）。
> 8. **【2026-12-02】依作業二簡報補齊**：
>    - 意見回饋新增「本次操作的功能」（必選、可複選，對應互訪紀錄的「實際操作的功能」；migration `tracking/0004`）。送出成功後顯示「回饋已送出｜互訪紀錄」收據（互訪網站、回饋編號、時間、組別學號姓名、操作的功能、評價、意見），可直接截圖當佐證。
>    - 統計頁 `/stats/` 依簡報第 7 頁排序：① 各頁面操作次數 ② 各功能使用次數 ③ 各頁面平均停留時間 ④ 使用者回饋統計（含各功能收到的回饋、各組回饋數），另加「每日操作趨勢」折線圖，以及「最新操作紀錄（從資料庫讀回）」證明點擊與停留都存進 Neon 並可讀回。
>    - 可切換「互訪期間（11/23～12/4）」或自訂日期；每張圖有「下載圖表 PNG」（2 倍解析度、白底，長條末端標數值）；可下載「統計摘要 CSV」（四項統計＋每日趨勢，可直接做簡報圖表）。
> 9. **【2026-12-02】回饋處理流程**（migration `tracking/0005`）：
>    - 後台「意見回饋」除了刪除，多了「標示為已處理（可填處理說明，也可跳過）」與「改回處理中」兩個動作；勾選回饋 → 選動作 → 確認頁可輸入處理說明，或按「跳過說明，直接標示已處理」。單筆編輯頁也可以直接勾「已處理」、填寫說明。清單有「狀態」「會員滿意度」欄位與篩選。
>    - 會員中心新增「我的意見回饋」：顯示回饋編號、送出時間、處理中／已處理；已處理的顯示處理結果（沒填說明就顯示「已處理。」），會員可按「滿意／不滿意」回覆，之後可以改。只看得到自己**登入時**送出的回饋。
>    - 統計頁回饋區多了「已處理／處理中」與「處理結果滿意度」；意見回饋 CSV 多了處理狀態、處理說明、會員滿意度。
> 10. **【2026-12-02】使用者回饋修正**：
>    - 導覽列：原本使用者名稱和「雲端學習」都連會員中心，會同時出現兩個藍色「目前頁面」框（12/05 已拆成兩頁，見第 12 點）。
>    - 首頁新增「依考試類別找課程」（研究所／轉學考／公職・國營，各科系與方案數）；「研究所考試資訊」改為「考試資訊」，分三類各列最新 3 則並連到該類課程。後台「消息公告」的分類多了「轉學考考試資訊」「公職／國營考試資訊」（migration `school/0002`）。
>    - 導覽列「主要課程」選單改由資料庫課程自動產生（`school/context_processors.py`），新增某類別／科系的課程就會自動出現，不會漏分類。
> 11. **【2026-12-02】新增 17 門課程**（資料遷移 `school/migrations/0003_more_courses.py`）：研究所 7、轉學考 4、公職／國營 6，五個科系在三個類別都有課程（共 14 種組合）。每門課含核心重點、2～3 個上課方式與費用方案、5～6 個課程單元，並自動連到同類別同科系的老師。部署時 `migrate` 會自動寫入 Neon；只新增同名課程還不存在的，不會重複。**費用為示意區間，考試時程未預設**，請在後台依實際方案與簡章修改。課程詳情的價格改為有千分位（NT$ 28,000）。
> 12. **【2026-12-05】雲端學習與會員中心拆成兩頁**：
>    - 「雲端學習」`/learning/`（`school/views.py` 的 `learning`、`templates/learning.html`）：已選購課程的繼續觀看、課程單元與講義下載、我的收藏課程。導覽列的「雲端學習」連這裡。
>    - 「會員中心」`/member/`（`member`、`templates/member.html`）：歡迎與帳戶資料、摘要卡（已選購課程／收藏課程／處理中的回饋，點了直接過去）、我的意見回饋、帳號功能。導覽列右上角的使用者名稱連這裡；在帳號設定、歷史紀錄等 `/account/` 頁面時，使用者名稱也會標成目前位置（`data-nav-also`）。
>    - 帳號頁上方分頁列改為「會員中心／帳號設定／歷史紀錄／註銷帳號」。
>    - 意見回饋「本次操作的功能」拆成「雲端學習（課程影片、講義）」與「會員中心（我的意見回饋）」；統計頁頁面名稱多了 `learning`＝雲端學習，`member` 改叫會員中心。FAQ 文字一併更新。
>    - 後台「意見回饋」清單：意見欄移到第三欄並加寬換行，組別／學號／姓名／會員帳號合併成「填寫人」一欄。
> 13. **【2026-12-05】依使用者意見回饋改進**：
>    - 登入失敗分開提示：帳戶名不存在 →「此帳戶名尚未註冊」＋前往註冊；密碼錯 →「密碼錯誤」＋忘記密碼（`accounts/forms.py` 的 `LoginForm.login_error_code`）。註冊頁本來就會顯示帳戶名已被使用，所以不會多洩漏資訊。
>    - 費用方案新增「上課時間」`CoursePlan.class_time`（migration `school/0004`）。現有方案先填**示意時間**（實體／直播：週六 09:00–12:00、週日 13:30–16:30；雲端：隨時觀看），請在後台「課程方案 → 費用方案」改成實際時段；只會填空白的，不會蓋掉後台改過的值。
>    - 師資卡片：一句話特色獨立一行，「學生評價 ★★★★★ (4.8)」同一行不斷開；新增「開課／上課時間／NT$ ○○ 起」（從老師關聯的課程方案帶出，老師要在後台「課程方案 → 授課師資」連到課程才會顯示，沒有就顯示「請洽櫃台」）。老師詳細視窗多了「開課方案與費用」。
>    - 師資比較表多了「開課」「費用」「上課時間」三列，費用最低者標色；選到的老師科目不同時，表格上方提示「僅供參考」並可一鍵只看同科目的老師。
>    - 課程總覽：新增「科目」篩選（選項從所有課程的包含科目自動產生，括號內細項不拆）；目前條件以標籤列出可單獨 × 拿掉；「清除條件（N）」沒有條件時停用；條件會寫進網址（`?category=…&subject=…`），分享連結看到的結果相同。卡片右側顯示「NT$ ○○ 起」與上課時間，並可「＋ 加入比較」，最多 3 個課程並列比較（類別、科目、授課方式、上課時間、最低／最高費用、授課老師、單元數；費用較低、單元較多者標色）。
>    - 首頁熱門課程卡片加上「NT$ ○○ 起」；課程詳情的方案卡多了上課時間。
>    - 比較功能改成通用寫法（`static/js/script.js`「比較功能」，比較列的 `data-compare-rows` 設定要比較哪些欄位），師資與課程共用。
> 14. 自動測試共 83 個（`python manage.py test`）。

---

## 1. 一句話說明

使用者在網站上的操作（換頁、點按鈕、搜尋、篩選、停留時間）會由前端 `tracker.js` 記成一筆筆 JSON，**按下「開始測試」之後**，每一筆都會 POST 到後端 `/api/events/`，後端檢查後存進資料庫（Neon）。
另外，**首頁**頁尾多了「網站意見回饋」表單（有幫助／沒幫助＋意見，與簡報一致，只放首頁），會 POST 到 `/api/feedback/`，存進 `Feedback` 資料表。

```
使用者點擊 → tracker.js 記成 JSON → POST /api/events/ → Django 檢查 → 存進 Neon 的 tracking_uievent
使用者填意見 → feedback.js → POST /api/feedback/ → Django 檢查 → 存進 Neon 的 tracking_feedback
```

## 2. 壓縮檔內容（要複製到哪裡）

```
tracker交付_給後端/
├─ tracking/        ← 【新增】整個資料夾複製到 manage.py 旁邊（和 school/ 同一層）
│   ├─ models.py    UIEvent（操作紀錄）、Feedback（意見回饋）兩張表
│   ├─ views.py     receive_event、receive_feedback 兩個 API
│   ├─ urls.py      /api/events/、/api/feedback/
│   ├─ admin.py     後台可查看（唯讀）
│   ├─ migrations/0001_initial.py   已經產生好，不用 makemigrations
│   └─ tests.py     15 個自動測試
├─ templates/       ← 【覆蓋】整個資料夾覆蓋你的 templates/（新增 partials/tracker_bar.html、partials/feedback.html）
├─ static/          ← 【覆蓋】整個資料夾覆蓋你的 static/（新增 js/tracker.js、js/feedback.js；style.css 更新）
└─ 後端交接說明_Week11行為紀錄與意見回饋.md、tracker事件與欄位定義.md
```

**與你現有專案的差異（我已經比對過）**
- `templates/`：有改的是 `base.html`（多了 2 個 script、1 個 include 與 1 個 feedback 區塊）、`index.html`（只在最後多 1 行，引入意見回饋）、`partials/icons.html`（多了 2 個大拇指圖示），另新增 2 個 partial。其他頁面完全沒動。
- `static/js/script.js`：**完全沒改**，原功能不受影響。
- `static/css/style.css`：是前端最新版（導覽列區塊重新整理過，並加了測試面板與回饋區的樣式），直接覆蓋即可。

## 3. 整合步驟（照順序）

1. **複製檔案**：把 `tracking/` 放到專案根目錄；用壓縮檔裡的 `templates/`、`static/` 覆蓋原本的。
2. **`myproject_core/settings.py`**：`INSTALLED_APPS` 加一行：
   ```python
   'school',
   'tracking',   # Week11：操作紀錄與意見回饋
   ```
3. **`myproject_core/urls.py`**：加兩行
   ```python
   from django.urls import path, include   # 多 import include
   ...
   urlpatterns = [
       ...原本的路由...
       path('', include('tracking.urls')),   # /api/events/、/api/feedback/
   ]
   ```
4. **建表**（資料表的「施工圖」已經附好，不用 `makemigrations`）：
   ```bash
   python manage.py migrate
   ```
   這只會**新增** `tracking_uievent` 與 `tracking_feedback` 兩張表，不會動到 `school_*` 的任何資料。
   部署時 `build.sh` 已經會跑 `migrate`，推上 GitHub 後 Render 會自動對 Neon 建表。
5. **（建議）HTTPS 的 CSRF 設定**：目前 `settings.py` 沒有 `CSRF_TRUSTED_ORIGINS`／`SECURE_PROXY_SSL_HEADER`。
   Render 在前面處理 HTTPS，沒設的話，**所有 POST（登入、收藏、聯絡我們、這次的兩個 API）可能被擋成 403**。若線上 POST 出現 403，加上：
   ```python
   CSRF_TRUSTED_ORIGINS = ["https://*.onrender.com"]
   SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
   ```
6. **本機驗收**（見第 6 節），沒問題再 `git add . && git commit && git push`，等 Render 顯示 Live。
7. **Render 上線後再驗收一次**（本機的紀錄不會自動出現在雲端）。

> 靜態檔：你的設定用 WhiteNoise＋`collectstatic`，推上去後 Render 會自動重跑，不用手動處理。本機改完 JS 若沒更新，按 `Cmd＋Shift＋R` 強制重新整理。

## 4. API 規格

兩個 API 都：**只收 POST**、**要 CSRF token**（前端從 cookie `csrftoken` 取，放在 header `X-CSRFToken`）、Content-Type 為 `application/json`。
CSRF cookie 是靠 `base.html` 裡的 `{% csrf_token %}`（在 `partials/tracker_bar.html` 與 `partials/feedback.html`）讓 Django 在每一頁自動設定，**不需要**另外在 view 加 `@ensure_csrf_cookie`。

### 4-1 `POST /api/events/`（URL 名稱 `receive_event`）

請求（一筆事件）：
```json
{
  "event_id": "b3c1…",            // 必填，唯一，重送不會重複寫入
  "session_id": "7f2a…",          // 必填，同一次測試都一樣
  "seq": 2,                       // 必填，整數，這次測試的第幾筆
  "event_type": "filter_change",  // 必填
  "page_id": "courses",           // 必填
  "target_id": "filter_category", // 選填
  "occurred_at": "2026-11-16T05:20:31.000Z",  // 必填，含時區的 ISO 時間
  "ui_version": "v1",             // 選填
  "test_phase": "week11",         // 選填
  "data": {"result_count": 4}     // 選填，JSON 物件
}
```

| 結果 | HTTP | 回應 |
|---|---|---|
| 成功 | 200 | `{"success": true, "message": "事件已儲存", "id": 12}` |
| 同一個 `event_id` 重送 | 200 | `{"success": true, "message": "事件已存在", "id": 12}`（不重複寫入） |
| JSON 壞掉／不是物件／缺必填欄位／時間格式錯／`seq` 不是整數／`data` 不是物件 | 400 | `{"success": false, "message": "原因"}` |
| 請求超過 10,000 bytes | 413 | 同上 |

> 後端另外會：只保留 `data` 白名單欄位（與 tracker.js 相同，字串截到 60 字，其他欄位直接丟掉）；`seq` 必須是 0～2147483647 的整數（`true`、`2.7` 都會 400）；去掉文字裡的 NUL 字元（PostgreSQL 不接受）。
| 沒帶 CSRF token | 403 | Django 預設錯誤頁 |
| 用 GET 呼叫 | 405 | |

### 4-2 `POST /api/feedback/`（URL 名稱 `receive_feedback`）

請求：`{"page_id": "courses", "rating": "like", "comment": "找不到費用說明"}`

| 檢查 | 失敗回應（400） |
|---|---|
| `page_id` 必須在白名單：`home`、`courses`、`courses_detail`、`teachers`、`rankings`、`contact`、`member`、`login` | 頁面識別碼錯誤 |
| `rating` 必須是 `like` 或 `dislike` | 請選擇有幫助或沒幫助 |
| `comment` 不能空白 | 請填寫意見 |
| `comment` 不能超過 2000 字 | 意見不可超過 2000 字 |

成功：`{"success": true, "message": "感謝你的回饋，意見已儲存！", "id": 5}`。
目前只有首頁放表單；白名單在 `tracking/views.py` 的 `FEEDBACK_PAGES`，之後若其他頁面也要放意見回饋，把 `{% block feedback %}` 加到該頁模板（可參考 `index.html` 最後一行），並確認頁面代碼在白名單內。

## 5. 資料表

**`tracking_uievent`（操作紀錄，Model：`UIEvent`）**

| 欄位 | 型別 | 說明 |
|---|---|---|
| `id` | 自動 | 紀錄編號，API 回傳的 `id` 就是它 |
| `event_id` | 文字，唯一 | 單筆事件識別碼 |
| `session_id` | 文字 | 一次測試的識別碼 |
| `seq` | 整數 | 事件順序 |
| `event_type` | 文字 | 事件種類（見下表） |
| `page_id` | 文字 | 頁面代碼 |
| `target_id` | 文字，可空 | 元件代碼 |
| `occurred_at` | 日期時間 | 操作發生時間 |
| `ui_version` | 文字，可空 | 介面版本（目前 `v1`） |
| `test_phase` | 文字，可空 | 測試階段（目前 `week11`） |
| `data` | JSON | 補充資料 |
| `created_at` | 日期時間 | 資料庫寫入時間（自動） |

**`tracking_feedback`（意見回饋，Model：`Feedback`）**：`id`、`page_id`、`rating`（like／dislike）、`comment`、`created_at`。

**事件種類（`event_type`）**：`page_view`（進入頁面）、`page_duration`（頁面可見毫秒數）、`nav_click`（點連結換頁）、`button_click`（點按鈕）、`search`（搜尋，只記長度與筆數）、`filter_change`（換篩選）、`form_invalid`／`form_validated`（表單檢查）、`feedback_submit`（意見送出成功）。
每個欄位與事件的完整定義見 `tracker事件與欄位定義.md`。

**隱私**：不存搜尋文字、姓名、電話、Email、密碼。意見回饋的文字是使用者主動填寫，存在 `Feedback`，不會進操作紀錄。

## 6. 驗收步驟（本機與 Render 各做一次）

1. 開首頁，左下角點「操作紀錄」展開，按 **開始測試**。面板會顯示「本頁上傳：成功 N／失敗 0」。
2. 隨便操作：點導覽列、換篩選、開 LINE 對話框，再換頁。
3. 回到**首頁**，到頁尾送一則意見：選「有幫助／沒幫助」、輸入意見、按「送出回饋」。成功會顯示「回饋編號：N」。
4. 測失敗情況：不選評價、或意見留空，應顯示提示，資料庫筆數**不增加**。
5. 到資料庫核對（三選一）：
   - **Django 後台** `/admin/`：「操作紀錄」「意見回饋」兩個項目，可依事件種類、頁面篩選。
   - **Neon SQL Editor**：
     ```sql
     SELECT id, session_id, seq, event_type, page_id, target_id, data, occurred_at
     FROM tracking_uievent ORDER BY id DESC LIMIT 20;

     SELECT id, page_id, rating, comment, created_at
     FROM tracking_feedback ORDER BY id DESC LIMIT 10;

     -- 各種事件各幾筆
     SELECT event_type, COUNT(*) FROM tracking_uievent GROUP BY event_type ORDER BY 2 DESC;
     ```
   - **Django Shell**：`python manage.py shell` 後輸入 `from tracking.models import UIEvent; UIEvent.objects.order_by('-id')[:5]`
6. 瀏覽器開發者工具 → Network，找到 `events/` 請求：POST、狀態 200、Response 有 `success` 與 `id`；用這個 `id` 在資料庫找同一筆（Week11 簡報的驗收方式）。

**自動測試**：`python manage.py test tracking`，應顯示 `Ran 15 tests ... OK`（涵蓋儲存、重複、缺欄位、壞 JSON、錯誤時間、CSRF 403、意見驗證，以及 data 白名單、seq 範圍、NUL 字元、資料過大 413）。

## 7. 前端已測試／尚未測試

已測（前端預覽站，SQLite）：
- [x] 開始後每筆操作都上傳成功，資料庫欄位值與畫面一致（含 `page_view`、`filter_change`、`button_click`、`page_duration`、`feedback_submit`）
- [x] 意見回饋：未選評價、意見留空都不會存檔；成功後表單清空並顯示回饋編號
- [x] 後端 API 自動測試全部通過（原 10 個＋後端補強 5 個，共 15 個）
- [x] 手機寬度（375px）沒有橫向捲動
- [x] **在你現有專案的複本上整合測試**（加 `'tracking'`、`include`、`migrate`、`collectstatic`，用本機 SQLite，**沒有連到 Neon**）：6 個頁面都 200 且帶測試面板（回饋區只在首頁）；啟用 CSRF 檢查時，帶 cookie token 的兩個 API 都回 200；`manage.py check` 與 10 個測試通過

**尚未測：**
- [ ] 在 Neon PostgreSQL 與 Render 上的實際運作（需後端部署後一起測）
- [ ] 登入後的畫面與聯絡表單的 `form_invalid`／`form_validated` 紀錄
- [ ] 榜單網址：後端用 `/ranking/`，前端文件寫 `/rankings/`；tracker 與 feedback 已把兩者都統一記成 `rankings`，功能不受影響

## 8. 注意事項

- **資安提醒（請優先處理）**：`myproject_core/settings.py` 的 `DATABASES` 把 **Neon 連線字串（含密碼）直接寫成 `default=`**，而且程式碼已在 GitHub。
  這代表任何看得到 repo 的人都能連到你們的正式資料庫；另外，本機只要沒設 `DATABASE_URL`，`runserver`／`migrate` 就會**直接動到 Neon 的正式資料**。
  建議：(1) 到 Neon 重設資料庫密碼；(2) `default=` 改成 `sqlite:///db.sqlite3`，連線字串只放 Render 的環境變數 `DATABASE_URL`（教學文件步驟 10 的做法）；(3) 若 repo 是公開的，要改成私人或視為已外洩。這次整合測試我是用 `DATABASE_URL` 指到本機 SQLite 做的。

- **測試面板**（左下角「操作紀錄」）是給「做行為測試」用的。測試期間所有人都看得到；要正式上線隱藏時，把 `templates/base.html` 的 `{% include "partials/tracker_bar.html" %}` 那行註解掉即可，但 **CSRF 的 `{% csrf_token %}` 在 `feedback.html` 也有**，意見回饋仍能用。（隱藏面板後使用者就不能開始記錄，若要讓測試者自動記錄需另外討論。）
- **不要對正式資料庫執行 `loaddata demo_data`**（會覆蓋正式資料，教學文件已警告過）。這次交付不需要任何 fixture。
- 改介面版本時（例如 v2），改 `static/js/tracker.js` 最上方的 `UI_VERSION`；改測試階段改 `TEST_PHASE`。這兩個值會存進資料庫，才能比較改版前後。
- 後台的「操作紀錄」「意見回饋」為**唯讀**，避免誤改資料。
- `page_duration` 是「頁面可見的毫秒數」，不等於閱讀時間；停留久也可能是找不到資訊，解讀請保守（Week11 簡報第 38、62 頁）。

## 9. 常見錯誤對照

| 現象 | 原因 | 處理 |
|---|---|---|
| 面板顯示「失敗」，Console 出現 403 | CSRF 設定（Render 的 HTTPS） | 加第 3 節步驟 5 的兩行設定 |
| Console：`找不到 CSRF Token` | 頁面沒有輸出 `{% csrf_token %}`（沒覆蓋 templates） | 確認 `partials/tracker_bar.html` 有複製並被 `base.html` include |
| 404 `/api/events/` | 忘了在 `urls.py` 加 `include('tracking.urls')` | 補第 3 節步驟 3 |
| `no such table: tracking_uievent`／`relation ... does not exist` | 沒跑 `migrate` | `python manage.py migrate` |
| `NoReverseMatch: receive_feedback` | `INSTALLED_APPS` 或 `urls.py` 沒加好 | 回頭檢查步驟 2、3 |
| 首頁沒有樣式或沒有回饋區 | 沒覆蓋 `static/`、`templates/`，或 Render 還沒部署完 | 重新覆蓋後 push；本機按 `Cmd＋Shift＋R` |
| 回饋顯示「頁面識別碼錯誤」 | 新頁面沒加進 `FEEDBACK_PAGES` | 在 `tracking/views.py` 補上 |

有任何問題，把錯誤訊息和 Console／終端機畫面傳給前端。
