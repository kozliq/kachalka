/* Общая часть приложения на компьютере и телефоне. */
const Kachalka = (() => {
  const byId = id => document.getElementById(id);
  const shapes = {
    grid: '<rect x="3" y="3" width="7" height="10" rx="1.7"/><rect x="14" y="3" width="7" height="6" rx="1.7"/><rect x="3" y="17" width="7" height="4" rx="1.7"/><rect x="14" y="13" width="7" height="8" rx="1.7"/>',
    more: '<g fill="currentColor" stroke="none"><circle cx="4.5" cy="12" r="1.65"/><circle cx="12" cy="12" r="1.65"/><circle cx="19.5" cy="12" r="1.65"/></g>',
    folder: '<path d="M3 18V6a2 2 0 0 1 2-2h4l2.4 3H19a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 10h18"/>',
    paste: '<rect x="8" y="3" width="8" height="4" rx="1.5"/><path d="M8 5H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    download: '<path d="M12 3.5v13m-5.5-5L12 17l5.5-5.5M5 21h14"/>',
    play: '<path fill="currentColor" stroke="none" d="M6 5q0-2.8 2.5-1.4l11 6.7q2.5 1.7 0 3.4l-11 6.7Q6 21.8 6 19z"/>',
    pause: '<path d="M8 5v14m8-14v14" stroke-width="3.6"/>',
    note: '<path d="M9 17V6l11-3v12M9 10l11-3"/><ellipse cx="6" cy="17.5" rx="3" ry="2.5"/><ellipse cx="17" cy="15.5" rx="3" ry="2.5"/>',
    search: '<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
    refresh: '<path d="M20 10a8 8 0 1 0-.8 6M20 5v5h-5"/>',
    left: '<path d="m15 6-6 6 6 6"/>',
    photo: '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="2"/><path d="m5 21 10-10 6 6"/>',
  };
  const svg = name => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + shapes[name] + '</svg>';
  const icon = name => '<i data-icon="' + name + '">' + svg(name) + '</i>';
  const formatSize = n => !n ? '' : n >= 1048576 ? (n/1048576).toFixed(1).replace('.', ',') + ' МБ' : Math.ceil(n/1024) + ' КБ';
  const date = new Date();
  const winterTime = date.getMonth() === 11 || (date.getMonth() === 0 && date.getDate() <= 14);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  function decorations() {
    // Проволока между логотипом и меню. Шарики круглые при любой ширине окна.
    const brand = document.querySelector('.brand');
    const string = document.createElement('div');
    string.className = 'garland';
    string.setAttribute('aria-hidden', 'true');
    brand.after(string);
    function wire() {
      const w = Math.round(string.getBoundingClientRect().width);
      if (w < 10) return;
      const n = Math.max(1, Math.round(w / 135)), span = w/n;
      const colors = ['#fa7360','#ffd87e','#60d9ac','#93cfff','#ffb676'];
      let parts = '';
      for (let k=0; k<n; k++) {
        const height = Math.min(34, span*.32);
        parts += `<path class="wire" d="M${k*span} -2q${span/2} ${height} ${span} 0"/>`;
        const lights = Math.max(2,Math.round(span / 28));
        for (let j=0; j<lights; j++) {
          const t = (j+.5)/lights, x = (k+t)*span, y = 2*height*t*(1-t)-2;
          const i = k*lights+j, color = colors[i%colors.length];
          parts += `<g transform="translate(${x} ${y}) rotate(${(t-.5)*53})">
            <path d="M0 0v5" stroke="#718094" stroke-width="2.5"/>
            <g class="lamp" style="--offset:${-(i%7)*.53}s">
              <ellipse cy="7" rx="3" ry="4.3" fill="${color}" style="filter:drop-shadow(0 1px 5px ${color}a3)"/>
              <ellipse cx="-.7" cy="6.5" rx=".8" ry="1.75" fill="#fff9dc"/>
            </g></g>`;
        }
      }
      string.innerHTML = '<svg aria-hidden="true">' + parts + '</svg>';
    }
    const scene = document.querySelector('.scene');
    new ResizeObserver(wire).observe(string);
    new ResizeObserver(() => {
      scene.style.setProperty('--height', scene.clientHeight + 'px');
    }).observe(scene);
    const snow = document.createElement('div');
    snow.id = 'snowfall';
    snow.setAttribute('aria-hidden','true');
    for (let i=0; i<40; i++) {
      const dot = document.createElement('b'), big = i%12 === 0;
      if (big) { dot.textContent = '❅'; dot.className = 'flake' }
      dot.style.cssText = `left:${(i*41.7)%100}%;opacity:${.2+i%4*.1};--diameter:${2+i%3}px;
        --speed:${6+i%7}s;--delay:-${(i*2.35)%(6+i%7)}s;font-size:${12+i%7}px`;
      snow.append(dot);
    }
    document.querySelector('.scene').append(snow);
  }
  let prefs, paths, current, save;
  function setMotion(value) {
    prefs.motion = value;
    document.documentElement.classList.toggle('no-motion', !value);
    const button = byId('motion');
    button.innerHTML = icon(value ? 'pause' : 'play');
    button.title = value ? 'Остановить анимацию' : 'Включить анимацию';
    button.setAttribute('aria-label', button.title);
    if (current) scene(current);
  }
  function setup(options, persist, sources) {
    paths = sources;
    save = persist;
    prefs = {motion: options.motion !== false && !reduced.matches};
    document.querySelectorAll('[data-icon]').forEach(i => i.innerHTML = svg(i.dataset.icon));
    document.documentElement.classList.toggle('winter', winterTime);
    if (winterTime) decorations();
    byId('motion').onclick = () => {
      setMotion(!prefs.motion);
      save({motion: prefs.motion});
    };
    setMotion(prefs.motion);
    scene('idle');
  }
  const descriptions = {
    santa: 'Санта на летящих санях бросает файлы с видео в трубы домов',
    cocoa: 'Кот в наушниках и снеговик в какао',
    disco: 'Кот за пультом и танцующие снеговики',
  };
  function scene(key) {
    current = key;
    const img = byId('anim'), hint = byId('hint');
    const idle = ['idle','music','ready','error','loading'].includes(key);
    img.closest('figure').classList.toggle('idle',idle);
    let src = '';
    if (idle) {
      if (winterTime) src = 'winter/valley.png';
      hint.textContent = key === 'loading' ? 'Проверяю ссылку…' : key === 'error' ? 'Не получилось скачать' : key === 'ready'
        ? 'Готово ✓' : key === 'music'
        ? 'Вставь ссылку —\nи котик включит музыку'
        : 'Вставь ссылку —\nи ' + (winterTime ? 'Санта полетит за видео' : 'челик побежит за файлами');
    } else if (winterTime && descriptions[key]) {
      src = 'winter/' + key + (prefs.motion ? '.gif' : '.png');
    } else if (prefs.motion) {
      src = paths[key] || paths.santa;
    } else {
      hint.textContent = key === 'rick' ? '♪' : 'Качаю…';
    }
    hint.hidden = (!!src && !idle) || (winterTime && (key === 'idle' || key === 'music'));
    byId('motion').hidden = !winterTime && idle;
    img.hidden = !src;
    if (!src) img.removeAttribute('src');
    else if (img.getAttribute('src') !== src) img.src = src;
    img.alt = idle ? '' : winterTime && descriptions[key] ? descriptions[key] : 'Анимация Качалки';
  }

  function gallery(options) {
    const shelf = byId('shelf'), viewer = byId('viewer'), figure = byId('anim').closest('figure');
    const toggle = byId('library');
    shelf.innerHTML = `
      <div class="search">${icon('search')}
        <input id="query" type="search" aria-label="Найти в загрузках" placeholder="Поиск по названию или формату" autocomplete="off" spellcheck="false">
        <button type="button" id="reset" aria-label="Сбросить поиск" hidden>${icon('close')}</button>
        <span id="total" aria-live="polite"></span>
        <button type="button" id="refresh" title="Обновить список" aria-label="Обновить список">${icon('refresh')}</button>
      </div>
      <div class="mosaic" id="mosaic"></div>
      <div class="empty" id="empty" hidden>
        <h3 id="empty-title"></h3><span id="empty-text"></span>
        <button id="empty-action"></button>
      </div>`;
    viewer.innerHTML = `
      <div id="screen"></div>
      <div class="viewer-head"><h2 id="playing"></h2>
      <button id="dismiss" aria-label="Закрыть просмотр" title="Закрыть (Esc)">${icon('close')}</button></div>`;
    const query = byId('query'), grid = byId('mosaic'), screen = byId('screen');
    let all = [], selected, fromShelf = false, batch = 25, filtered = [];
    function stop() {
      screen.querySelectorAll('audio,video').forEach(el => { el.pause(); el.removeAttribute('src'); el.load() });
      screen.replaceChildren();
      viewer.classList.remove('playing');
    }
    function display(target) {
      if (target !== viewer) stop();
      for (const el of [shelf,viewer,figure]) el.hidden = el !== target;
      const back = target === shelf || (target === viewer && fromShelf);
      document.body.classList.toggle('browsing', back);
      document.querySelector('.brand').hidden = back;
      document.querySelector('.library-title').hidden = !back;
      toggle.innerHTML = back ? icon('left') + 'Назад' : icon('grid') + 'Загрузки';
      toggle.setAttribute('aria-expanded', String(back));
      toggle.title = target === shelf ? 'К загрузке' : back ? 'К списку файлов' : 'Поиск по скачанным файлам';
      options.display?.(target.id, target === viewer ? selected : null);
      if (target === shelf) {
        render();
        if (matchMedia('(hover: hover)').matches) { query.focus(); query.select() }
      }
    }
    function openShelf() {
      if (toggle.disabled) return;
      display(shelf);
      options.refresh();
    }
    toggle.onclick = () => {
      if (!shelf.hidden) display(figure);
      else if (!viewer.hidden && fromShelf) display(shelf);
      else openShelf();
    };
    byId('dismiss').onclick = () => display(fromShelf ? shelf : figure);
    function play(item, preview=false, group=null) {
      if (viewer.hidden) fromShelf = !shelf.hidden;
      selected = item;
      stop();
      display(viewer);
      byId('playing').textContent = item.title;
      byId('playing').title = item.name || item.title;
      screen.classList.toggle('audio', !!item.audio);
      if (item.audio) {
        const note = document.createElement('span');
        note.className = 'record';
        note.setAttribute('aria-hidden', 'true');
        note.innerHTML = icon('note');
        screen.append(note);
      }
      if (item.cover && (item.audio || (preview && !item.photo))) {
        const cover = new Image();
        cover.alt = '';
        cover.decoding = 'sync';
        cover.className = item.audio ? 'art' : 'poster-art';
        cover.onerror = () => cover.remove();
        cover.onload = () => {
          if (cover.isConnected) screen.querySelector('.record')?.remove();
        };
        cover.src = item.cover;
        screen.append(cover);
      }
      if (preview && !item.photo) {
        // Отдельная кнопка сразу показывает обложку даже в WebKit.
        // Файл открываем только по нажатию — это важно и для больших видео на телефоне.
        const button = document.createElement('button');
        button.id = 'poster';
        button.setAttribute('aria-label', (item.audio ? 'Слушать ' : 'Смотреть ') + item.title);
        button.innerHTML = icon('play');
        button.onclick = () => play(item, false, group);
        screen.append(button);
        options.select?.(item, group);
        return;
      }
      const el = document.createElement(item.audio ? 'audio' : item.photo ? 'img' : 'video');
      el.onerror = () => {
        if (!el.isConnected || !el.getAttribute('src')) return;
        const text = document.createElement('p');
        text.textContent = options.recent ? 'Ссылка устарела или файл недоступен.'
          : 'Не получилось открыть. Проверь файл в папке.';
        screen.replaceChildren(text);
      };
      if (!item.photo) {
        el.controls = true; el.playsInline = true; el.preload = 'metadata';
        if (item.cover && !item.audio) el.poster = item.cover;
        el.onplay = () => viewer.classList.add('playing');
        el.onpause = () => viewer.classList.remove('playing');
      } else el.alt = item.title;
      screen.append(el);
      el.src = item.src;
      if (!item.photo) el.play().catch(() => {});
      options.select?.(item,group);
    }
    function show(id, preview=false) {
      const item = all.find(t => t.id === id);
      if (!item) return false;
      if (!viewer.hidden && item.id === selected?.id && !preview) {
        const poster = byId('poster');
        if (poster) { poster.click(); return true }
        const el = screen.querySelector('audio, video');
        if (el) { el.play().catch(() => {}); return true }
      }
      play(item,preview);
      return true;
    }
    function tile(item) {
      const b = document.createElement('button');
      b.className = 'tile' + (item.audio ? ' music' : '');
      b.title = item.title;
      b.setAttribute('aria-label', (item.audio ? 'Слушать ' : 'Открыть ') + item.title);
      const type = item.audio ? 'note' : item.photo ? 'photo' : 'play';
      b.innerHTML = '<span class="fallback">' + svg(type) + '</span><span class="title"></span>';
      const label = b.querySelector('.title');
      if (item.audio || item.photo) label.innerHTML = icon(type);
      const title = document.createElement('span');
      title.textContent = item.title;
      label.append(title);
      if (item.cover) {
        const img = new Image();
        img.className = 'cover';
        img.alt = '';
        img.loading = 'lazy';
        img.decoding = 'async';
        img.onload = () => b.querySelector('.fallback')?.remove();
        img.onerror = () => img.remove();
        img.src = item.cover;
        b.append(img);
      }
      b.onclick = () => play(item,false,filtered);
      return b;
    }
    const normal = s => s.normalize('NFC').toLowerCase().replace(/ё/g, 'е').trim();
    function render() {
      if (shelf.hidden) return;
      const terms = normal(query.value).split(/\s+/);
      filtered = all.filter(t => terms.every(word => t.search.includes(word)));
      byId('total').textContent = query.value ? filtered.length + ' из ' + all.length : '';
      byId('empty').hidden = !!filtered.length;
      byId('reset').hidden = !query.value;
      grid.dataset.count = String(filtered.length);
      grid.replaceChildren(...filtered.slice(0,batch).map(tile));
      if (!filtered.length) {
        const searching = Boolean(query.value);
        byId('empty-title').textContent = searching ? 'Ничего не нашлось' : 'Пока нет загрузок';
        byId('empty-text').textContent = searching ? 'Попробуй часть названия или формат.' :
          options.recent ? 'Здесь будут файлы за последние два часа.' : 'В этой папке пока нет видео и музыки.';
        const action = byId('empty-action');
        action.hidden = !searching && !options.choose;
        action.textContent = searching ? 'Сбросить поиск' : 'Выбрать папку';
        action.onclick = searching ? reset : options.choose;
      }
    }
    grid.onscroll = () => {
      if (batch < filtered.length && grid.scrollTop + grid.clientHeight >= grid.scrollHeight - 80) {
        grid.append(...filtered.slice(batch,batch+24).map(tile));
        batch += 24;
      }
    };
    function reset() { query.value = ''; batch = 25; grid.scrollTop = 0; render() }
    query.oninput = () => { batch = 25; grid.scrollTop = 0; render() };
    byId('reset').onclick = () => { reset(); query.focus() };
    byId('refresh').onclick = options.refresh;
    document.addEventListener('keydown', e => {
      if ((e.metaKey || e.ctrlKey) && (e.code === 'KeyF' || e.key.toLowerCase() === 'f')) {
        e.preventDefault(); openShelf();
      } else if (e.key === 'Escape') {
        if (!viewer.hidden) byId('dismiss').click();
        else if (!shelf.hidden) {
          e.preventDefault();
          if (query.value) reset(); else display(figure);
        }
      }
    });
    return {
      update(items, clear=false) {
        all = items.map(i => ({...i, search: normal([i.title, i.name, i.audio ? 'звук музыка' : i.photo ? 'фото' : 'видео'].join(' '))}));
        if (clear) reset(); else render();
      },
      show, play, open: openShelf, close() { display(figure) },
      current() { return viewer.hidden ? null : selected },
    };
  }
  return {setup, gallery, scene, formatSize, icon};
})();
