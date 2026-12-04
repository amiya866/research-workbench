/* Weekly report presentation editing. Source workbooks and chart series remain unchanged. */
(function () {
  'use strict';
  const storageKey = 'tin-weekly-text-edits-v2:' + location.pathname;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(storageKey) || '{}') || {}; } catch (_) {}
  const selector = '#reportWrap .tone,#reportWrap .note,#reportWrap .lead,#reportWrap .cap,#reportWrap .stats,#reportWrap td,#reportWrap .verdict .t,#reportWrap .verdict .d,#reportWrap .verdict p';
  const nodes = [...document.querySelectorAll(selector)].filter(node => !node.closest('#rawDataPanel') && !node.querySelector('td'));
  let timer = 0;
  function persist() {
    const values = {};
    nodes.forEach(node => { if (node.dataset.editOriginal !== node.innerHTML) values[node.dataset.editKey] = node.innerHTML; });
    try { localStorage.setItem(storageKey, JSON.stringify(values)); } catch (_) {}
  }
  // 内容寻址键：原文字指纹 + 位置序号，结构变动后旧存档不会错注到别的元素
  function contentKey(node, index) {
    const t = (node.textContent || '').replace(/\s+/g, '').slice(0, 48);
    let h = 5381;
    for (let i = 0; i < t.length; i++) { h = ((h << 5) + h + t.charCodeAt(i)) >>> 0; }
    return 'w48e-' + index + '-' + h.toString(36);
  }
  nodes.forEach((node, index) => {
    const key = node.dataset.editKey || contentKey(node, index);
    node.dataset.editKey = key;
    node.dataset.editOriginal = node.innerHTML;
    if (Object.prototype.hasOwnProperty.call(saved, key)) {
      const origLen = (node.textContent || '').length;
      const savedLen = (saved[key].replace(/<[^>]*>/g, '') || '').length;
      // 长度比例护栏：防止异常存档把大段内容注入小单元格
      if (savedLen <= origLen * 4 + 200) node.innerHTML = saved[key];
    }
    node.contentEditable = 'true';
    node.spellcheck = false;
    node.setAttribute('title', '可直接编辑；内容自动保存在本机浏览器');
    node.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(persist, 250); });
    node.addEventListener('blur', persist);
  });
  // 一键清除本机文字修改（排版被本地修改搞乱时使用）
  window.__resetWeeklyTextEdits = function () {
    try { localStorage.removeItem(storageKey); } catch (_) {}
    location.reload();
  };
  function addResetBtn() {
    if (document.getElementById('weeklyEditReset')) return;
    const b = document.createElement('button');
    b.id = 'weeklyEditReset';
    b.textContent = '清除本机文字修改';
    b.title = '撤销你在本机上对周报文字的所有改动并恢复原版';
    b.style.cssText = 'position:fixed;left:10px;bottom:10px;z-index:9999;padding:5px 10px;font-size:11px;border:1px solid #999;border-radius:5px;background:rgba(250,250,250,.92);color:#666;cursor:pointer;opacity:.55';
    b.onmouseenter = () => { b.style.opacity = '1'; };
    b.onmouseleave = () => { b.style.opacity = '.55'; };
    b.onclick = () => { if (confirm('确定清除本机全部文字修改并恢复原版排版？')) window.__resetWeeklyTextEdits(); };
    document.body.appendChild(b);
  }
  if (document.body) addResetBtn(); else document.addEventListener('DOMContentLoaded', addResetBtn);
})();
