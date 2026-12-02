// =========================================================
// feedback.js － 意見回饋表單（Week11）
// 把「有幫助／沒幫助」與意見，用 fetch 以 JSON 送到 /api/feedback/（Django 存進 Feedback 資料表）。
// 學號、姓名、組別、本次操作的功能必填；這些只送到 /api/feedback/，不會寫進操作紀錄。
// 送出成功後顯示「回饋紀錄」收據（#feedback-receipt），可截圖作為互訪佐證。
// 流程：檢查必填 → 帶 CSRF token 送出 → 成功才清空表單、失敗保留輸入 → 顯示結果與回饋編號。
// 這支只負責「意見」；操作紀錄仍由 tracker.js 負責。
// =========================================================
document.addEventListener("DOMContentLoaded", function () {
  const form = document.getElementById("feedback-form");
  if (!form) return;
  const button = document.getElementById("feedback-submit");
  const message = document.getElementById("feedback-message");
  let sending = false;

  // 頁面代碼：與 tracker.js 相同規則（網址第一段；榜單統一成 rankings；詳情頁加 _detail）
  function currentPageId() {
    const path = location.pathname.replace(/^\/|\/$/g, "");
    if (!path) return "home";
    const parts = path.split("/");
    const name = parts[0] === "ranking" ? "rankings" : parts[0];
    return parts.length > 1 ? name + "_detail" : name;
  }

  // 送出成功後，把這次回饋整理成一張「回饋紀錄」，方便截圖當互訪佐證
  const receipt = document.getElementById("feedback-receipt");
  function showReceipt(result, sent) {
    if (!receipt) return;
    const fill = (key, text) => { receipt.querySelector(`[data-receipt="${key}"]`).textContent = text; };
    fill("id", "#" + result.id);
    fill("created_at", result.created_at || "");
    fill("who", `第 ${String(sent.groupNo).padStart(2, "0")} 組　${sent.studentId}　${sent.name}`);
    fill("features", (result.features || []).join("、"));
    fill("rating", sent.rating === "like" ? "👍 有幫助" : "👎 沒幫助");
    fill("comment", sent.comment);
    receipt.hidden = false;
    receipt.focus({ preventScroll: true });
    receipt.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    if (sending) return;

    const studentId = form.elements.student_id.value.trim().toUpperCase();
    const name = form.elements.name.value.trim();
    const groupNo = Number(form.elements.group_no.value);
    const features = [...form.querySelectorAll('input[name="features"]:checked')].map(input => input.value);
    const rating = form.querySelector('input[name="rating"]:checked');
    const comment = form.elements.comment.value.trim();
    if (!studentId) { message.textContent = "請填寫學號。"; form.elements.student_id.focus(); return; }
    if (!/^[A-Z][A-Z0-9]{8}$/.test(studentId)) {   // 9 碼、第一碼是英文字母（與後端相同）
      message.textContent = "學號格式不符（需為 9 碼，第一碼為英文字母，例如 B11317000）。";
      form.elements.student_id.focus();
      return;
    }
    if (!name) { message.textContent = "請填寫姓名。"; form.elements.name.focus(); return; }
    if (!Number.isInteger(groupNo) || groupNo < 1 || groupNo > 99) {
      message.textContent = "請填寫組別（1～99 的數字）。";
      form.elements.group_no.focus();
      return;
    }
    if (!features.length) {
      message.textContent = "請至少勾選一個本次操作的功能。";
      form.querySelector('input[name="features"]').focus();
      return;
    }
    if (!rating) { message.textContent = "請先選擇「有幫助」或「沒幫助」。"; return; }
    if (!comment) { message.textContent = "請填寫意見。"; form.elements.comment.focus(); return; }

    const token = form.querySelector('[name="csrfmiddlewaretoken"]').value;

    sending = true;                       // 送出中：停用按鈕，避免連按送出兩次
    button.disabled = true;
    message.textContent = "送出中…";

    try {
      const response = await fetch(form.dataset.apiUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": token },
        body: JSON.stringify({
          student_id: studentId, name: name, group_no: groupNo,
          page_id: currentPageId(), rating: rating.value, comment: comment, features: features,
        }),
      });
      if (response.status === 403) throw new Error("驗證失敗，請重新整理頁面再試。");

      const result = await response.json();
      if (!response.ok || !result.success) throw new Error(result.message || "送出失敗，請稍後再試。");

      message.textContent = result.message + " 回饋編號：" + result.id;
      showReceipt(result, { studentId, name, groupNo, rating: rating.value, comment });
      // 成功才清空意見與評價；學號、姓名、組別保留，同一個人下次回饋不用再打。失敗會保留全部輸入
      form.querySelectorAll('input[name="rating"], input[name="features"]').forEach(input => { input.checked = false; });
      form.elements.comment.value = "";
      if (window.UITracker) UITracker.track("feedback_submit", "feedback-form", { rating: rating.value });
    } catch (error) {
      message.textContent = "未能確認送出成功：" + error.message;
    } finally {
      sending = false;
      button.disabled = false;
    }
  });
});
