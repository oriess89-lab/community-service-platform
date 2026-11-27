"use strict";
const menuButton = document.querySelector("[data-menu-toggle]");
menuButton?.addEventListener("click", () => {
  const expanded = menuButton.getAttribute("aria-expanded") !== "true";
  menuButton.setAttribute("aria-expanded", String(expanded));
  document.querySelector("[data-menu]")?.classList.toggle("open", expanded);
});
// Storage is an optional convenience: unavailable storage must not prevent booking.
const draftStorage = {
  get(key) { try { return JSON.parse(sessionStorage.getItem(key) || "null"); } catch { return null; } },
  set(key, value) { try { sessionStorage.setItem(key, JSON.stringify(value)); } catch {} },
  remove(key) { try { sessionStorage.removeItem(key); } catch {} }
};
document.querySelectorAll("form:not([data-booking-form])").forEach(form => {
  form.addEventListener("submit", event => {
    if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) { event.preventDefault(); return; }
    if (form.dataset.busy) { event.preventDefault(); return; }
    if (form.hasAttribute("data-logout")) {
      try { Object.keys(sessionStorage).filter(k => k.startsWith("booking:")).forEach(k => sessionStorage.removeItem(k)); } catch {}
    }
    form.dataset.busy = "1";
    form.querySelectorAll('button[type="submit"]').forEach(button => {
      button.disabled = true; button.textContent = "正在提交…";
    });
  });
});
const bookingForm = document.querySelector("[data-booking-form]");
if (bookingForm) {
  const names = ["request_key", "name", "phone", "notes"];
  const storageKey = `booking:${bookingForm.dataset.user}:${bookingForm.elements.service_id.value}:${bookingForm.elements.slot_id.value}`;
  if (bookingForm.dataset.fresh === "1") draftStorage.remove(storageKey);
  const saved = draftStorage.get(storageKey);
  if (saved) names.forEach(name => { if (typeof saved[name] === "string") bookingForm.elements[name].value = saved[name]; });
  const save = () => draftStorage.set(storageKey, Object.fromEntries(names.map(name => [name, bookingForm.elements[name].value])));
  bookingForm.addEventListener("input", save);
  save();
  const feedback = bookingForm.querySelector("[data-booking-feedback]");
  const submit = bookingForm.querySelector('button[type="submit"]');
  let busy = false;
  bookingForm.addEventListener("submit", async event => {
    event.preventDefault();
    if (busy) return;
    busy = true; save();
    feedback.textContent = "正在提交，请稍候…";
    feedback.className = "booking-feedback notice";
    bookingForm.querySelectorAll("[data-error-for]").forEach(node => node.textContent = "");
    const body = new FormData(bookingForm);
    submit.disabled = true; submit.textContent = "正在提交…";
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(bookingForm.action, {method: "POST", body, credentials: "same-origin", signal: controller.signal,
        headers: {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}});
      const result = await response.json();
      if (response.ok && result.ok) { draftStorage.remove(storageKey); window.location.assign(result.redirect); return; }
      feedback.textContent = result.message || "提交未完成，请刷新后检查信息。";
      feedback.className = "booking-feedback notice notice-warning";
      Object.entries(result.errors || {}).forEach(([name, errors]) => {
        const node = [...bookingForm.querySelectorAll("[data-error-for]")].find(item => item.dataset.errorFor === name);
        if (node) node.textContent = errors.join(" ");
      });
    } catch {
      feedback.textContent = "网络连接中断或响应超时。请先查询本次提交结果，再使用当前信息重试。";
      feedback.className = "booking-feedback notice notice-warning";
    } finally {
      clearTimeout(timeout); busy = false; submit.disabled = false; submit.textContent = "确认提交预约";
    }
  });
  bookingForm.querySelector("[data-query-result]").addEventListener("click", async () => {
    const node = bookingForm.querySelector("[data-query-feedback]");
    node.textContent = "正在查询…";
    try {
      const response = await fetch(`${bookingForm.dataset.resultUrl}?request_key=${encodeURIComponent(bookingForm.elements.request_key.value)}`,
        {credentials: "same-origin", headers: {"Accept": "application/json"}});
      const result = await response.json();
      if (!response.ok) { node.textContent = result.message || "请重新登录后查询。"; return; }
      node.textContent = result.found ? "已找到本次预约，未重复创建。 " : "暂未查到本次提交结果，可保留当前信息重试。";
      if (result.found) {
        const link = document.createElement("a"); link.href = result.url; link.textContent = "查看预约结果 →"; node.append(link);
        draftStorage.remove(storageKey);
      }
    } catch { node.textContent = "查询暂未完成，请检查网络后重试。"; }
  });
}
