// =========================================================
// 雲林偉文 Redesign － 共用互動功能（原生 JavaScript，以 defer 載入）
// 1. 手機漢堡選單、主要課程下拉選單
// 2. 多條件篩選（課程方案、師資、榜單共用同一套）
// 3. 對話框開關、未登入提示、分享、Toast
// =========================================================

const isLoggedIn = document.body.dataset.auth === "1";

// ---------- Toast 小提示 ----------
const toast = document.querySelector(".toast");
let toastTimer;
function showToast(message) {
  if (!toast) return;
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.hidden = true; }, 2200);
}

// ---------- 1. 導覽列 ----------
const nav = document.querySelector("#siteNav");
const menuToggle = document.querySelector(".menu-toggle");
const navClose = document.querySelector(".nav-close");
const backdrop = document.querySelector(".nav-backdrop");

function setMenu(open) {
  nav.classList.toggle("open", open);
  backdrop.hidden = !open;
  menuToggle.setAttribute("aria-expanded", String(open));
}
menuToggle.addEventListener("click", () => setMenu(true));

let resizeTimer;
window.addEventListener("resize", () => {
  nav.classList.add("no-transition");
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => nav.classList.remove("no-transition"), 300);
});
navClose.addEventListener("click", () => setMenu(false));
backdrop.addEventListener("click", () => setMenu(false));

document.querySelectorAll(".dropdown-toggle").forEach(button => {
  button.addEventListener("click", event => {
    event.stopPropagation();
    const dropdown = button.closest(".nav-dropdown");
    const open = dropdown.classList.toggle("open");
    button.setAttribute("aria-expanded", String(open));
  });
});
document.addEventListener("click", event => {
  document.querySelectorAll(".nav-dropdown.open").forEach(dropdown => {
    if (!dropdown.contains(event.target)) {
      dropdown.classList.remove("open");
      dropdown.querySelector(".dropdown-toggle").setAttribute("aria-expanded", "false");
    }
  });
});

// 標示目前所在頁面
document.querySelectorAll(".site-nav a.nav-link").forEach(link => {
  if (link.getAttribute("href").startsWith("#")) return;
  const url = new URL(link.href);
  // data-nav-also：其他也算這個連結的網址開頭（例如使用者名稱＝會員中心，/account/ 底下的頁面也算）
  const also = link.dataset.navAlso ? [link.dataset.navAlso] : [];
  // 首頁（/）只在首頁本身標示；其他連結用網址開頭比對（/courses/ 也包含 /courses/3/）
  const current = url.pathname === "/"
    ? location.pathname === "/"
    : [url.pathname, ...also].some(p => location.pathname.startsWith(p));
  if (current) {
    link.setAttribute("aria-current", "page");
  }
});

// ---------- 2. 多條件篩選 ----------
// HTML 寫法：
//   <div data-filter-scope>
//     <input data-filter-keyword>                     → 關鍵字，比對卡片全部文字
//     <select data-filter="category">                 → 比對 .filter-item 的 data-category
//     <select data-filter="mode" data-match="contains"> → 部分比對（例如「實體面授 / 雲端隨選」包含「雲端」）
//     <select data-filter="subject" data-match="list">  → 清單比對：卡片 data-subject="|微積分|英文|" 其中一個完全相同
//     <div data-filter-chips>                         → （選填）列出目前條件，每個可點 × 拿掉
//     data-filter-sync-url（放在 scope 上）           → （選填）條件寫進網址，重新整理或分享連結都保留
//     <b data-filter-count>                           → 顯示符合筆數
//     <p data-filter-empty hidden>                    → 無結果提示
//     <div class="filter-item" data-category="研究所">…</div>
//   </div>
document.querySelectorAll("[data-filter-scope]").forEach(scope => {
  const keywordInput = scope.querySelector("[data-filter-keyword]");
  const selects = [...scope.querySelectorAll("[data-filter]")];
  const items = [...scope.querySelectorAll(".filter-item")];
  const countEls = scope.querySelectorAll("[data-filter-count]");
  const honorEl = scope.querySelector("[data-filter-count-honor]");
  const uniqueEl = scope.querySelector("[data-filter-count-unique]");
  const emptyEl = scope.querySelector("[data-filter-empty]");
  const resetBtn = scope.querySelector("[data-filter-reset]");

  // 從網址參數預先帶入條件，例如 courses/?category=研究所
  const params = new URLSearchParams(location.search);
  selects.forEach(select => {
    const value = params.get(select.dataset.filter);
    if (value && [...select.options].some(option => option.value === value)) {
      select.value = value;
    }
  });
  if (keywordInput && params.get("q")) keywordInput.value = params.get("q");

  function applyFilter() {
    const keyword = keywordInput ? keywordInput.value.trim().toLowerCase() : "";
    let visible = [];

    items.forEach(item => {
      const matchKeyword = !keyword || item.textContent.toLowerCase().includes(keyword);
      const matchSelects = selects.every(select => {
        if (!select.value) return true;
        const itemValue = item.dataset[select.dataset.filter] || "";
        if (select.dataset.match === "list") return itemValue.includes(`|${select.value}|`);
        return select.dataset.match === "contains"
          ? itemValue.includes(select.value)
          : itemValue === select.value;
      });
      const show = matchKeyword && matchSelects;
      item.hidden = !show;
      if (show) visible.push(item);
    });

    countEls.forEach(el => { el.textContent = visible.length; });
    if (honorEl) honorEl.textContent = visible.filter(item => item.dataset.honor).length;
    if (uniqueEl) {
      const key = uniqueEl.dataset.filterCountUnique;
      uniqueEl.textContent = new Set(visible.map(item => item.dataset[key])).size;
    }
    if (emptyEl) emptyEl.hidden = items.length === 0 || visible.length > 0;
    renderActive();
    scope.dispatchEvent(new CustomEvent("filter:updated"));   // 通知榜單圖表重畫
  }

  // 目前套用的條件：清除按鈕顯示數量（沒有條件時停用）、條件標籤、同步到網址
  const chipsEl = scope.querySelector("[data-filter-chips]");
  const resetLabel = resetBtn ? resetBtn.textContent.trim() : "";
  function activeConditions() {
    const list = [];
    if (keywordInput && keywordInput.value.trim()) {
      list.push({ label: `關鍵字：${keywordInput.value.trim()}`, clear: () => { keywordInput.value = ""; } });
    }
    selects.forEach(select => {
      if (!select.value) return;
      const name = (select.getAttribute("aria-label") || "").replace(/^選擇/, "");
      const text = select.options[select.selectedIndex].text;
      list.push({ label: name ? `${name}：${text}` : text, clear: () => { select.value = ""; } });
    });
    return list;
  }
  function renderActive() {
    const list = activeConditions();
    if (resetBtn) {
      resetBtn.disabled = list.length === 0;
      resetBtn.textContent = list.length ? `${resetLabel}（${list.length}）` : resetLabel;
    }
    if (chipsEl) {
      chipsEl.replaceChildren(...list.map(condition => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "filter-chip";
        chip.textContent = condition.label;
        chip.setAttribute("aria-label", `移除條件 ${condition.label}`);
        const x = document.createElement("span");
        x.setAttribute("aria-hidden", "true");
        x.textContent = "×";
        chip.appendChild(x);
        chip.addEventListener("click", () => { condition.clear(); applyFilter(); });
        return chip;
      }));
    }
    if (scope.hasAttribute("data-filter-sync-url")) {
      const next = new URLSearchParams(location.search);
      selects.forEach(select => {
        if (select.value) next.set(select.dataset.filter, select.value); else next.delete(select.dataset.filter);
      });
      if (keywordInput && keywordInput.value.trim()) next.set("q", keywordInput.value.trim()); else next.delete("q");
      const query = next.toString();
      history.replaceState(null, "", location.pathname + (query ? `?${query}` : "") + location.hash);
    }
  }

  if (keywordInput) keywordInput.addEventListener("input", applyFilter);
  selects.forEach(select => select.addEventListener("change", applyFilter));
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      if (keywordInput) keywordInput.value = "";
      selects.forEach(select => { select.value = ""; });
      applyFilter();
    });
  }
  applyFilter();
});

// ---------- 3. 對話框 ----------
document.addEventListener("click", event => {
  const opener = event.target.closest("[data-dialog-open]");
  if (opener) {
    document.getElementById(opener.dataset.dialogOpen)?.showModal();
    return;
  }
  const closer = event.target.closest("[data-dialog-close]");
  if (closer) {
    closer.closest("dialog")?.close();
    return;
  }
  // 點對話框外側（backdrop）關閉
  if (event.target.tagName === "DIALOG") event.target.close();
});

// 網址帶 #對話框id 時自動打開，例如 /contact/#lineDialog
function openDialogFromHash() {
  const dialog = location.hash && document.getElementById(location.hash.slice(1));
  if (dialog && dialog.tagName === "DIALOG" && !dialog.open) dialog.showModal();
}
openDialogFromHash();
window.addEventListener("hashchange", openDialogFromHash);

// 對話框關閉時暫停影片（重設 iframe src）
document.querySelectorAll("dialog").forEach(dialog => {
  dialog.addEventListener("close", () => {
    dialog.querySelectorAll("iframe").forEach(frame => { frame.src = frame.src; });
  });
});

// 未登入時點到會員功能 → 跳出登入提示
const loginDialog = document.querySelector("#loginDialog");
document.querySelectorAll("[data-requires-login]").forEach(button => {
  button.addEventListener("click", event => {
    if (isLoggedIn) return;
    event.preventDefault();
    button.closest("dialog")?.close();
    loginDialog.showModal();
  });
});

// 尚未設定網址的連結（例如 LINE 官方帳號）：提示而不是跳到頁首
document.querySelectorAll('a[aria-disabled="true"]').forEach(link => {
  link.addEventListener("click", event => {
    event.preventDefault();
    showToast("此為專題示意帳號，尚未連結真實 LINE");
  });
});

// 聯絡我們：切換據點地圖（斗六 / 虎尾）
const mapFrame = document.querySelector("#mapFrame");
const mapLink = document.querySelector("#mapLink");
document.querySelectorAll(".map-tab").forEach(tab => {
  tab.addEventListener("click", () => {
    const address = encodeURIComponent(tab.dataset.address);
    const place = encodeURIComponent(tab.dataset.place);
    mapFrame.src = `https://www.google.com/maps?q=${address}&hl=zh-TW&z=16&output=embed`;
    mapLink.href = `https://www.google.com/maps/search/?api=1&query=${place}`;
    document.querySelectorAll(".map-tab").forEach(other => {
      other.classList.toggle("active", other === tab);
      other.setAttribute("aria-selected", String(other === tab));
    });
  });
});

// ---------- 比較功能：師資比較（作業一 Flow 2）、課程方案比較（使用者回饋），最多 3 個並列 ----------
// 頁面上的比較列 <div data-compare-bar> 設定：
//   data-compare-dialog="compareDialog"   比較表所在的對話框 id
//   data-compare-noun="位老師"            提示文字用的量詞
//   data-compare-rows='[{"label":"學生評價","key":"compareRating","num":"compareRating","unit":" / 5.0","best":"max"}, …]'
//       key＝卡片上 data-compare-* 的名稱（顯示文字）；num＋best＝用哪個數字標出最好的那格（max 最大、min 最小）
//   data-compare-same="compareSubject"    （選填）選到的項目這個值不同時，在表格上方提示「僅供參考」
//   data-compare-same-label="科目"
// 卡片：<article data-compare-card="id" data-compare-name="…" data-compare-…="…">，按鈕：<button data-compare-toggle="id">
document.querySelectorAll("[data-compare-bar]").forEach(compareBar => {
  const MAX_COMPARE = 3;
  const noun = compareBar.dataset.compareNoun || "個";
  const rows = JSON.parse(compareBar.dataset.compareRows || "[]");
  const dialog = document.getElementById(compareBar.dataset.compareDialog || "compareDialog");
  let selected = [];
  const cardOf = id => document.querySelector(`[data-compare-card="${id}"]`);

  function renderCompare() {
    document.querySelectorAll("[data-compare-toggle]").forEach(button => {
      const on = selected.includes(button.dataset.compareToggle);
      button.setAttribute("aria-pressed", String(on));
      button.textContent = on ? "已加入比較" : "＋ 加入比較";
    });
    compareBar.querySelector("[data-compare-count]").textContent = selected.length;
    const chips = compareBar.querySelector("[data-compare-chips]");
    chips.replaceChildren(...selected.map(id => {
      const chip = document.createElement("span");
      chip.textContent = cardOf(id).dataset.compareName;
      return chip;
    }));
    compareBar.hidden = selected.length === 0;
    document.body.classList.toggle("has-compare", selected.length > 0);
  }

  document.querySelectorAll("[data-compare-toggle]").forEach(button => {
    button.addEventListener("click", () => {
      const id = button.dataset.compareToggle;
      if (selected.includes(id)) {
        selected = selected.filter(other => other !== id);
      } else if (selected.length >= MAX_COMPARE) {
        showToast(`最多比較 ${MAX_COMPARE} ${noun}，請先移除一個`);
        return;
      } else {
        selected.push(id);
      }
      renderCompare();
    });
  });

  compareBar.querySelector("[data-compare-clear]").addEventListener("click", () => {
    selected = [];
    renderCompare();
  });

  // 「科目不同，僅供參考」提示：附一個按鈕，用關鍵字篩選只顯示同科目的項目
  function renderNote(cards) {
    const note = dialog.querySelector("[data-compare-note]");
    if (!note) return;
    const key = compareBar.dataset.compareSame;
    const values = key ? [...new Set(cards.map(data => data[key]))] : [];
    note.replaceChildren();
    note.hidden = values.length <= 1;
    if (note.hidden) return;
    const text = document.createElement("span");
    text.textContent = `選到的${compareBar.dataset.compareSameLabel || ""}不同（${values.join("、")}），比較僅供參考。`;
    note.appendChild(text);
    const keyword = document.querySelector("[data-filter-keyword]");
    if (!keyword) return;
    values.forEach(value => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-outline btn-xs";
      button.textContent = `只看「${value}」`;
      button.addEventListener("click", () => {
        keyword.value = value;
        keyword.dispatchEvent(new Event("input", { bubbles: true }));
        dialog.close();
        keyword.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      note.appendChild(button);
    });
  }

  // 比較表：用 textContent 建立內容，避免資料中的文字被當成 HTML
  compareBar.querySelector("[data-compare-open]").addEventListener("click", () => {
    if (selected.length < 2) {
      showToast(`請至少選 2 ${noun}再比較`);
      return;
    }
    const cards = selected.map(cardOf).map(card => card.dataset);
    const table = dialog.querySelector("[data-compare-table]");
    const head = document.createElement("thead");
    const headRow = head.insertRow();
    headRow.appendChild(document.createElement("th"));
    cards.forEach(data => {
      const th = document.createElement("th");
      th.textContent = data.compareName;
      headRow.appendChild(th);
    });
    const body = document.createElement("tbody");
    rows.forEach(({ label, key, num, unit = "", best }) => {
      const row = body.insertRow();
      const th = document.createElement("th");
      th.textContent = label;
      row.appendChild(th);
      // 較優數值標色：best = max（評價、上榜數）或 min（費用）；沒有數字的格子不參加
      const numbers = cards.map(data => parseFloat(data[num || key])).filter(n => !Number.isNaN(n));
      const target = !best || numbers.length < 2 ? null : (best === "min" ? Math.min(...numbers) : Math.max(...numbers));
      cards.forEach(data => {
        const cell = row.insertCell();
        const value = data[key] || "—";
        cell.textContent = data[key] ? value + unit : value;
        if (target !== null && parseFloat(data[num || key]) === target) cell.className = "best";
      });
    });
    table.replaceChildren(head, body);
    renderNote(cards);
    dialog.showModal();
  });
});

// 分享：手機用系統分享，電腦則複製網址
document.querySelectorAll("[data-share]").forEach(button => {
  button.addEventListener("click", async () => {
    const shareData = { title: document.title, url: location.href };
    try {
      if (navigator.share) {
        await navigator.share(shareData);
      } else {
        await navigator.clipboard.writeText(location.href);
        showToast("已複製課程連結，可貼給家人或同學");
      }
    } catch (error) {
      // 使用者取消分享時不需處理
    }
  });
});

// ---------- Week 10：榜單圖表（各年度錄取人次，跟著篩選結果變化） ----------
// Chart.js 由 rankings.html 的 extra_head 從 CDN 載入；載入失敗就把圖表區藏起來，不影響其他功能
const rankChartBox = document.querySelector("[data-rank-chart]");
if (rankChartBox) {
  const scope = rankChartBox.closest("[data-filter-scope]");
  const chartType = document.querySelector("#rankChartType");
  const canvas = document.querySelector("#rankChart");
  let rankChart = null;

  function drawRankChart() {
    if (typeof Chart === "undefined") {
      rankChartBox.hidden = true;
      return;
    }
    const counts = {};
    scope.querySelectorAll(".filter-item:not([hidden])").forEach(row => {
      counts[row.dataset.year] = (counts[row.dataset.year] || 0) + 1;
    });
    const years = Object.keys(counts).sort();
    if (rankChart) rankChart.destroy();
    rankChart = new Chart(canvas, {
      type: chartType.value,
      data: {
        labels: years.map(year => `${year} 年度`),
        datasets: [{
          label: "錄取人次",
          data: years.map(year => counts[year]),
          backgroundColor: "#ef8636",
          borderColor: "#2c3f94",
          tension: 0.2,
        }],
      },
      options: {
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
      },
    });
  }

  scope.addEventListener("filter:updated", drawRankChart);
  chartType.addEventListener("change", () => {
    drawRankChart();
    // 圖表形式不是 data-filter 篩選，tracker.js 不會自動記，這裡手動記一筆
    if (window.UITracker) {
      UITracker.track("filter_change", "rank_chart_type", { filter_name: "chart_type", selected_value: chartType.value });
    }
  });
  drawRankChart();
}

// ---------- Week 10：表單驗證練習（只顯示結果，不保存輸入內容，也不真的送出） ----------
// form_invalid／form_validated 由 tracker.js 自動記錄，這裡只負責畫面提示
const demoForm = document.querySelector("#inquiryDemoForm");
if (demoForm) {
  const demoStatus = document.querySelector("#demoFormStatus");

  // invalid 事件不會往上傳遞，要用捕獲階段（第三個參數 true）才收得到
  demoForm.addEventListener("invalid", event => {
    demoStatus.textContent = event.target.validity.valueMissing
      ? "請先填寫 Email。"
      : "Email 格式不正確，請再檢查一次。";
  }, true);

  demoForm.addEventListener("submit", event => {
    event.preventDefault();
    demoStatus.textContent = "格式正確，已通過前端驗證（本練習不會寄信或儲存）。";
  });
}

// ---------- 常見問題（/faq/）：搜尋、用網址 #q-xxx 直接打開、記錄哪些問題被打開 ----------
const faqPage = document.querySelector(".faq-page");
if (faqPage) {
  const items = [...faqPage.querySelectorAll(".faq-item")];
  const groups = [...faqPage.querySelectorAll(".faq-group")];
  const input = document.querySelector("#faqKeyword");
  const count = faqPage.querySelector("[data-faq-count]");
  const empty = faqPage.querySelector("[data-faq-empty]");
  const topics = faqPage.querySelector(".faq-topics");

  input.addEventListener("input", () => {
    const keyword = input.value.trim().toLowerCase();
    let shown = 0;
    items.forEach(item => {
      const match = !keyword || item.textContent.toLowerCase().includes(keyword);
      item.hidden = !match;
      if (match) shown += 1;
      if (keyword && match) item.open = true;          // 有關鍵字時直接展開符合的答案
    });
    groups.forEach(group => {
      group.hidden = !group.querySelector(".faq-item:not([hidden])");
    });
    topics.hidden = Boolean(keyword);
    empty.hidden = shown > 0;
    count.textContent = keyword ? `找到 ${shown} 個相關問題` : "";
    if (!keyword) items.forEach(item => { item.open = false; });
  });

  // 網址帶 #q-xxx（例如從其他頁連過來）就展開那一題並捲過去
  function openFromHash() {
    const target = location.hash && document.getElementById(location.hash.slice(1));
    if (target && target.classList.contains("faq-item")) {
      target.open = true;
      target.scrollIntoView({ block: "start" });
    }
  }
  window.addEventListener("hashchange", openFromHash);
  openFromHash();

  // 記錄「哪些問題被打開」（統計頁的功能排行會顯示）：只記使用者自己點開的，搜尋自動展開、收起都不記
  items.forEach(item => {
    item.querySelector("summary").addEventListener("click", () => {
      if (!item.open && window.UITracker) UITracker.track("button_click", "faq_" + item.id);
    });
  });
}
