'use strict';
const $ = id => document.getElementById(id);
let quality, gallery, busy = false, last, timer, progress = 0;
async function api(action, data = {}) {
  const r = await fetch('api', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({action, ...data})});
  if (!r.ok) throw new Error('Нет связи с приложением. Закрой и открой Качалку.');
  const result = await r.json();
  if (result.error) throw new Error(result.error);
  return result;
}
function statusText(message, kind='') {
  document.querySelector('.info').hidden = !message;
  document.body.classList.toggle('has-status', !!message);
  $('status').textContent = message;
  $('status').title = message;
  $('status').className = kind;
  $('show').hidden = !(kind === 'done' && last);
}
function report(err) {
  statusText(err.message || 'Не получилось. Попробуй ещё раз.', 'error');
}
function edit() {
  $('paste').hidden = !!$('url').value;
  $('clear').hidden = !$('paste').hidden;
}
function select(q) {
  quality = q;
  document.querySelectorAll('[data-q]').forEach(b => b.setAttribute('aria-pressed', b.dataset.q === q));
  gallery.close();
  $('bar').style.width = '0%';
  Kachalka.scene(q === 'MP3' ? 'music' : 'idle');
  statusText('');
}
function update(info, reset=false) {
  $('folder').title = 'Открыть папку · ' + info.folder;
  const names = info.folder.split(/[\\/]/).filter(Boolean);
  $('folder').querySelector('span').textContent = names.slice(-2).join(' / ') || info.folder;
  $('choose').title = info.folder;
  gallery.update(info.items, reset);
  last = info.items.find(i => i.latest)?.id;
  if (!last) $('show').hidden = true;
  if (info.warning) statusText(info.warning, 'error');
}
async function refresh(action='files') {
  try {
    const info = await api(action);
    if (info.changed) {
      if ($('shelf').hidden) select(quality);
      else statusText('');
    } else if (last && !busy && !info.items.some(i => i.id === last)) {
      statusText('Файл перенесли или удалили. Обновил список.', 'error');
    }
    update(info, !!info.changed);
  } catch(e) { report(e) }
}
function setBusy(state) {
  busy = state;
  document.body.classList.toggle('busy', state);
  $('go').disabled = $('url').disabled = $('paste').disabled = $('clear').disabled = $('choose').disabled = state;
  document.querySelectorAll('[data-q]').forEach(b => b.disabled = state);
  $('go').querySelector('span').textContent = state ? 'Качаю…' : 'Скачать';
  $('library').disabled = state;
  if (state) {
    gallery.close();
    progress = 0;
    $('bar').style.width = '0%';
    statusText('Ищу видео по ссылке…');
    Kachalka.scene('loading');
  }
}
async function start() {
  if (busy) return;
  const url = $('url').value.trim().match(/https?:\/\/[^\s<>]+/i)?.[0];
  if (!url) {
    statusText('Вставь ссылку, которая начинается с https://', 'error');
    $('url').focus();
    return;
  }
  setBusy(true);
  try {
    await api('start', {url, quality});
    Kachalka.scene(quality === 'MP3' ? 'cocoa' : 'santa');
    poll();
  } catch(e) { setBusy(false); Kachalka.scene('error'); report(e) }
}
async function poll() {
  clearTimeout(timer);
  try {
    const {updates} = await api('progress');
    for (const [kind, data] of updates) {
      if (kind === 'vibe') Kachalka.scene('disco');
      if (kind === 'stage') statusText(data.text);
      if (kind === 'progress') {
        progress = Math.max(progress, data.value);
        $('bar').style.width = Math.round(progress*100) + '%';
        const bits = [Math.round(progress*100) + '%'];
        if (data.speed) bits.push(Kachalka.formatSize(data.speed) + '/с');
        if (data.eta) bits.push('ещё ' + Math.floor(data.eta/60) + ':' + String(data.eta%60).padStart(2,'0'));
        statusText(bits.join(' · '));
      }
      if (kind === 'done') {
        setBusy(false);
        update(data, true);
        $('bar').style.width = '100%';
        Kachalka.scene(data.rick ? 'rick' : 'ready');
        if (!data.rick && last) gallery.show(last, true);
        statusText(data.rick ? 'Ха, тебя зарикроллили! Жми «Скачать» ещё раз.' : 'Готово · ' + data.name, 'done');
        if (!data.rick) { $('url').value = ''; edit() }
      }
      if (kind === 'error') {
        setBusy(false); $('bar').style.width = '0%'; Kachalka.scene('error'); statusText(data.text, 'error');
      }
    }
  } catch(e) { report(e) }
  if (busy) timer = setTimeout(poll, 180);
}
async function init() {
  const info = await api('init');
  Kachalka.setup(info, change => api('settings', change).catch(report),
    {santa: 'animation.gif', cocoa: 'cat.gif', disco: 'vibe.gif', rick: 'rick.gif'});
  const choose = () => refresh('choose');
  const help = $('help');
  document.addEventListener('keydown', e => { if (e.key === 'Escape') help.open = false });
  document.addEventListener('click', e => {
    if (!help.contains(e.target) || e.target.closest('button')) help.open = false;
  });
  gallery = Kachalka.gallery({choose, refresh: () => refresh()});
  $('folder').onclick = () => api('reveal', {id: gallery.current()?.id || last}).catch(report);
  $('show').onclick = () => { if (!gallery.show(last)) refresh() };
  $('choose').onclick = choose;
  $('telegram').onclick = () => api('telegram').catch(report);
  $('mail').onclick = () => api('mail').catch(report);
  $('url').value = info.link;
  $('url').oninput = () => {
    edit();
    if (!busy) select(quality)
  };
  $('clear').onclick = () => { $('url').value = ''; edit(); $('url').focus(); select(quality) };
  $('paste').onclick = async () => {
    try {
      const {link} = await api('clipboard');
      if (link) { $('url').value = link; edit(); select(quality) }
      else statusText('В буфере нет ссылки. Вставь её вручную.', 'error');
    } catch(e) { report(e) }
    $('url').focus();
  };
  document.querySelectorAll('[data-q]').forEach(b => b.onclick = () => {
    select(b.dataset.q); api('settings', {quality}).catch(report);
  });
  $('go').onclick = start;
  $('url').onkeydown = e => { if (e.key === 'Enter') start() };
  window.addEventListener('focus', () => { if (!busy && $('viewer').hidden) refresh() });
  select(info.quality); edit(); update(info);
  if (info.busy) { setBusy(true); Kachalka.scene(quality === 'MP3' ? 'cocoa' : 'santa'); poll() }
  else if (info.autoStart) start();
}
init().catch(report);
