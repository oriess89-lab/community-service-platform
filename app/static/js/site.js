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
document.querySelectorAll('form:not([data-booking-form]):not([data-form="register"])').forEach(form => {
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

// Registration keeps secrets only in the user's current password input elements.
// It never serializes them into storage, cookies, HTML attributes or error messages.
const registerForm = document.querySelector('[data-form="register"]');
if (registerForm) {
  registerForm.noValidate = true;
  const fields = ['username', 'password', 'confirm_password', 'email', 'phone'];
  const touched = new Set();
  const feedback = registerForm.querySelector('[data-register-feedback]');
  const button = registerForm.querySelector('button[type="submit"]');
  let submitting = false;
  function errorFor(name) {
    const value = registerForm.elements[name].value;
    const text = name === 'password' || name === 'confirm_password' ? value : value.trim();
    if (!text) return '此项不能为空。';
    if (name === 'username') {
      if (text.length < 3 || text.length > 20) return '用户名长度为3—20个字符。';
      if (!/^[A-Za-z0-9_]+$/.test(text)) return '用户名只允许英文字母、数字和下划线。';
    }
    if (name === 'password') {
      if (Array.from(value).length < 8 || Array.from(value).length > 32) return '密码长度为8—32个字符。';
      if (!/[A-Za-z]/.test(value) || !/[0-9]/.test(value)) return '密码至少包含一个字母和一个数字。';
    }
    if (name === 'confirm_password' && value !== registerForm.elements.password.value) return '两次输入的密码不一致。';
    if (name === 'email' && (text.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text))) return '请输入有效的邮箱地址。';
    if (name === 'phone' && !/^1[3-9][0-9]{9}$/.test(text)) return '请输入有效的中国大陆11位手机号。';
    return '';
  }
  function showError(name, text) {
    const input = registerForm.elements[name];
    const node = registerForm.querySelector(`[data-error-for="${name}"]`);
    node.id = `${name}-errors`;
    node.textContent = text;
    input.setAttribute('aria-describedby', node.id);
    input.setAttribute('aria-invalid', String(Boolean(text)));
  }
  function validate(name) { const error = errorFor(name); showError(name, error); return !error; }
  fields.forEach(name => {
    const input = registerForm.elements[name];
    input.addEventListener('blur', () => { touched.add(name); validate(name); });
    input.addEventListener('input', () => {
      if (touched.has(name)) validate(name);
      if (name === 'password' && touched.has('confirm_password')) validate('confirm_password');
    });
  });
  registerForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (submitting) return;
    const checks = fields.map(name => { touched.add(name); return validate(name); });
    if (checks.includes(false)) {
      feedback.textContent = '请先检查标出的字段，当前输入仍保留在此页面。';
      registerForm.elements[fields[checks.indexOf(false)]].focus();
      return;
    }
    const body = new FormData(registerForm);
    submitting = true; button.disabled = true; button.textContent = '正在注册…'; feedback.textContent = '正在提交，请稍候…';
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(registerForm.action, {method:'POST',body,credentials:'same-origin',signal:controller.signal,
        headers:{'Accept':'application/json','X-Requested-With':'XMLHttpRequest'}});
      const result = await response.json();
      if (response.ok && result.ok) {
        registerForm.elements.password.value = ''; registerForm.elements.confirm_password.value = '';
        window.location.assign(result.redirect); return;
      }
      feedback.textContent = result.message || '注册暂未完成，请检查信息。';
      Object.entries(result.errors || {}).forEach(([name, errors]) => { if (fields.includes(name)) showError(name, errors.join(' ')); });
    } catch {
      feedback.textContent = '网络暂不可用，尚无法确认注册结果。请稍后尝试登录或检查账号，避免重复提交。';
    } finally {
      clearTimeout(timeout); submitting = false; button.disabled = false; button.textContent = '注册账号';
    }
  });
}
