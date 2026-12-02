/* Плавание — Telegram Mini App для тренеров и клиентов. */
(() => {
  'use strict';

  // ------------------------------------------------------------ helpers
  const $ = (sel, root = document) => root.querySelector(sel);
  const view = document.getElementById('view');
  const topbar = document.getElementById('topbar');
  const tabbar = document.getElementById('tabbar');
  const sheetRoot = document.getElementById('sheet-root');
  const toastEl = document.getElementById('toast');

  const pad = (n) => String(n).padStart(2, '0');
  const toIso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const todayIso = () => toIso(new Date());
  const parseIso = (s) => {
    const [y, m, d] = s.split('-').map(Number);
    return new Date(y, m - 1, d);
  };
  const addDays = (iso, n) => {
    const d = parseIso(iso);
    d.setDate(d.getDate() + n);
    return toIso(d);
  };

  const MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля',
    'августа', 'сентября', 'октября', 'ноября', 'декабря'];
  const MONTHS_SHORT = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];
  const MONTHS_NOM = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль',
    'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'];
  const WEEKDAYS = ['вс', 'пн', 'вт', 'ср', 'чт', 'пт', 'сб'];
  const WEEKDAYS_FULL = ['воскресенье', 'понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота'];

  const fmtDateLong = (iso) => {
    const d = parseIso(iso);
    const tail = iso === todayIso() ? ' · сегодня' : (iso === addDays(todayIso(), 1) ? ' · завтра' : '');
    return `${d.getDate()} ${MONTHS[d.getMonth()]}${tail}`;
  };
  const fmtDayTitle = (iso) => {
    const d = parseIso(iso);
    return `${d.getDate()} ${MONTHS[d.getMonth()]}`;
  };
  const fmtDaySub = (iso) => {
    const d = parseIso(iso);
    if (iso === todayIso()) return `${WEEKDAYS_FULL[d.getDay()]} · сегодня`;
    if (iso === addDays(todayIso(), -1)) return `${WEEKDAYS_FULL[d.getDay()]} · вчера`;
    if (iso === addDays(todayIso(), 1)) return `${WEEKDAYS_FULL[d.getDay()]} · завтра`;
    return WEEKDAYS_FULL[d.getDay()];
  };
  const fmtDateShort = (iso) => {
    const d = parseIso(iso);
    return `${d.getDate()} ${MONTHS_SHORT[d.getMonth()]}`;
  };
  const fmtDateNumeric = (iso) => {
    const d = parseIso(iso);
    return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()}`;
  };
  const money = (v) => `${new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 }).format(Number(v) || 0)} ₽`;
  const METHOD = { cash: 'наличные', card: 'перевод на карту' };
  const methodText = (m) => METHOD[m] || 'способ не указан';
  const fmtMinutes = (m) => {
    m = Number(m) || 0;
    const h = Math.floor(m / 60);
    const mm = m % 60;
    if (!h) return `${mm} мин`;
    return mm ? `${h} ч ${mm} мин` : `${h} ч`;
  };
  const plural = (n, forms) => {
    const a = Math.abs(n) % 100;
    const b = a % 10;
    if (a > 10 && a < 20) return forms[2];
    if (b > 1 && b < 5) return forms[1];
    if (b === 1) return forms[0];
    return forms[2];
  };
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  const ICONS = {
    cal: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18"/></svg>',
    users: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="9" cy="8" r="3.2"/><path d="M3.6 20c.5-3.4 2.7-5.1 5.4-5.1s4.9 1.7 5.4 5.1"/><path d="M16 5.4a3.1 3.1 0 0 1 0 5.4M17.6 20c-.2-2.3-.8-3.9-1.8-5 2.8-.3 4.7 1.3 5.2 5"/></svg>',
    wallet: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="3" y="6" width="18" height="13" rx="3"/><path d="M3 10.5h18M16 15h2"/></svg>',
    user: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="8" r="3.4"/><path d="M5 20c.7-3.7 3.4-5.6 7-5.6s6.3 1.9 7 5.6"/></svg>',
    back: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>',
    plus: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
    left: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 6l-6 6 6 6"/></svg>',
    right: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 6l6 6-6 6"/></svg>',
    tag: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20.6 13.4 11 3.8H4v7l9.6 9.6a2 2 0 0 0 2.8 0l4.2-4.2a2 2 0 0 0 0-2.8z"/><circle cx="7.5" cy="7.5" r="1"/></svg>',
    shield: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v5.5c0 4.2-2.9 7.4-7 9-4.1-1.6-7-4.8-7-9V6l7-3z"/><path d="M9.4 12l1.9 1.9 3.3-3.6"/></svg>',
    qr: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3zM20 14v3M14 20h3M20 20h1"/></svg>',
  };

  // ------------------------------------------------------------ api
  const state = {
    me: null,
    role: null,
    tgId: new URLSearchParams(location.search).get('as') || localStorage.getItem('swim_tg') || '1001',
    clean: new URLSearchParams(location.search).has('clean'),
    devMode: false,
    devUsers: null,
    date: todayIso(),
    dayData: null,
    clientsCache: null,
    rates: null,
    adminTab: 'summary',
    month: todayIso().slice(0, 7),
  };

  async function api(path, { method = 'GET', body } = {}) {
    const headers = { 'Content-Type': 'application/json' };
    const initData = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.initData;
    if (initData) headers.Authorization = `tma ${initData}`;
    else headers['X-Debug-Tg'] = state.tgId;
    const res = await fetch(`/api${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      let info = null;
      try {
        const data = await res.json();
        if (typeof data.detail === 'string') {
          detail = data.detail;
        } else if (data.detail && typeof data.detail === 'object') {
          info = data.detail;
          detail = data.detail.code || JSON.stringify(data.detail);
        } else {
          detail = JSON.stringify(data.detail || data);
        }
      } catch (e) { /* ignore */ }
      const err = new Error(detail);
      err.status = res.status;
      err.info = info;
      throw err;
    }
    return res.json();
  }

  function toast(message) {
    toastEl.textContent = message;
    toastEl.classList.add('show');
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => toastEl.classList.remove('show'), 2200);
  }

  // ------------------------------------------------------------ sheets
  function openSheet(html) {
    sheetRoot.innerHTML = `<div class="sheet-backdrop" data-act="close-sheet"></div>
      <div class="sheet"><div class="grab"></div>${html}</div>`;
    sheetRoot.hidden = false;
    document.body.style.overflow = 'hidden';
  }

  function closeSheet() {
    sheetRoot.hidden = true;
    sheetRoot.innerHTML = '';
    document.body.style.overflow = '';
  }

  // ------------------------------------------------------------ chrome
  function setTopbar(title, sub, right = '') {
    document.title = state.role === 'client'
      ? 'Свими | Мои тренировки'
      : (title === 'Свими · Админка' ? 'Свими — админка' : 'Свими — журнал тренера');
    const switcher = state.devMode && !state.clean
      ? `<select id="whoami" title="Демо-пользователь">${devOptions()}</select>`
      : '';
    const onAdminScreen = (location.hash || '').startsWith('#/admin');
    const owner = state.me && state.me.role === 'coach' && state.me.coach && state.me.coach.is_owner;
    const adminBtn = owner && !onAdminScreen
      ? `<button class="icon-btn" data-act="admin" title="Админка">${ICONS.shield}</button>`
      : '';
    topbar.innerHTML = `
      <div style="min-width:0">
        <h1>${esc(title)}</h1>
        ${sub ? `<span class="sub">${esc(sub)}</span>` : ''}
      </div>
      <div class="row" style="gap:8px">${adminBtn}${right}${switcher}</div>`;
  }

  function devOptions() {
    if (!state.devUsers) return '';
    const option = (tg, label) =>
      `<option value="${tg}" ${String(tg) === String(state.tgId) ? 'selected' : ''}>${esc(label)}</option>`;
    const coaches = state.devUsers.coaches
      .map((c) => option(c.tg_id, `Т · ${c.name.split(' ')[0]}`)).join('');
    const clients = state.devUsers.clients.filter((c) => c.tg_id)
      .map((c) => option(c.tg_id, `К · ${c.name.split(' ')[0]}`)).join('');
    return `<optgroup label="Тренеры">${coaches}</optgroup><optgroup label="Клиенты">${clients}</optgroup>`;
  }

  function setTabs(active) {
    tabbar.style.display = '';
    const tab = (href, icon, label, key) =>
      `<a href="${href}" class="${active === key ? 'active' : ''}"><span class="ic">${icon}</span>${label}</a>`;
    if (state.role === 'client') {
      tabbar.innerHTML = tab('#/me', ICONS.cal, 'Мои занятия', 'me') + tab('#/profile', ICONS.user, 'Профиль', 'profile');
    } else {
      tabbar.innerHTML = tab('#/day', ICONS.cal, 'Сегодня', 'day')
        + tab('#/clients', ICONS.users, 'Клиенты', 'clients')
        + tab('#/payments', ICONS.wallet, 'Оплаты', 'payments')
        + tab('#/rates', ICONS.tag, 'Цены', 'rates');
    }
  }

  // ------------------------------------------------------------ routing
  function parseHash() {
    const raw = (location.hash || '').replace(/^#\/?/, '');
    const [name, param] = raw.split('/');
    return { name: name || (state.role === 'client' ? 'me' : 'day'), param };
  }

  async function render() {
    const { name, param } = parseHash();
    try {
      if (state.role === 'client') {
        if (name === 'profile') return renderProfile();
        return renderClientHome();
      }
      if (name === 'clients') return renderClients();
      if (name === 'client') return renderClientCard(Number(param));
      if (name === 'payments') return renderPayments();
      if (name === 'rates') return renderRates();
      if (name === 'admin') return renderAdmin(param);
      if (name === 'profile') return renderProfile();
      return renderDay();
    } catch (err) {
      renderError(err);
    }
  }

  function renderError(err) {
    const info = err.info || {};
    const notRegistered = err.status === 403 && /not_registered/.test(err.message);
    const botLink = info.bot_username ? `https://t.me/${esc(info.bot_username)}` : '';
    const canBootstrap = notRegistered && info.can_bootstrap && botLink;

    if (canBootstrap) {
      view.innerHTML = `<div class="card" style="margin-top:20px">
        <h2 style="margin-top:0">Вы первый на этом сервере</h2>
        <p class="muted small">
          Аккаунт ещё не создан. Откройте бота и нажмите <b>Start</b> — журнал создастся
          автоматически, вы станете владельцем. После этого вернитесь сюда.
        </p>
        <a class="btn btn-primary btn-block" href="${botLink}">Открыть бота</a>
        <button class="btn btn-block" style="margin-top:8px" data-act="reload">Я нажал Start</button>
      </div>`;
      return;
    }

    view.innerHTML = `<div class="card" style="margin-top:20px">
      <h2 style="margin-top:0">Не получилось загрузить</h2>
      <p class="muted small">${esc(notRegistered
        ? 'Этот Telegram-аккаунт ещё не привязан ни к одному тренеру или клиенту. Попросите тренера добавить вас по вашему Telegram ID.'
        : err.message)}</p>
      ${notRegistered && botLink ? `<a class="btn btn-block" href="${botLink}">Открыть бота</a>` : ''}
      <button class="btn btn-primary btn-block" style="margin-top:8px" data-act="reload">Повторить</button>
    </div>`;
  }

  // ------------------------------------------------------------ coach: day
  async function renderDay() {
    setTopbar('Сегодня', 'расписание дня', `<button class="icon-btn" data-act="add" title="Добавить">${ICONS.plus}</button>`);
    setTabs('day');
    view.innerHTML = '<div class="skeleton">Загружаем расписание…</div>';
    const data = await api(`/coach/day?date=${state.date}`);
    state.dayData = data;
    const t = data.totals;
    setTopbar('Сегодня', `${t.count} ${plural(t.count, ['занятие', 'занятия', 'занятий'])} · ${fmtMinutes(t.minutes)}`,
      `<button class="icon-btn" data-act="add" title="Добавить">${ICONS.plus}</button>`);

    const noClients = state.me.clients_count === 0;
    const lessons = data.lessons.length
      ? data.lessons.map(lessonCard).join('')
      : `<div class="card empty">${noClients
          ? 'Сначала добавьте клиента<br><span class="small">Потом запишете его на тренировку.</span>'
            + '<button class="btn btn-primary btn-sm" style="margin-top:12px" data-act="new-client">Добавить клиента</button>'
          : 'На этот день занятий нет.<br><span class="small">Нажмите + справа сверху, чтобы добавить тренировку.</span>'}</div>`;

    view.innerHTML = `
      ${dateBar()}
      <div class="stats">
        <div class="stat"><div class="label">Занятий</div><div class="value">${t.count} <small>· ${fmtMinutes(t.minutes)}</small></div>
          ${t.span_from ? `<div class="small muted" style="margin-top:2px">с ${t.span_from} до ${t.span_to}</div>` : ''}</div>
        <div class="stat"><div class="label">Оплачено</div><div class="value" style="color:var(--green)">${money(t.collected)}</div></div>
        <div class="stat"><div class="label">Ждём оплату</div><div class="value" style="color:${t.to_collect > 0 ? 'var(--amber)' : 'var(--muted)'}">${money(t.to_collect)}</div></div>
        <div class="stat"><div class="label">Запланировано</div><div class="value">${money(t.planned_sum)}</div></div>
      </div>
      <div class="section-title"><span>Расписание</span><a href="#/day" data-act="new-lesson">+ тренировка</a></div>
      ${lessons}
    `;
  }

  function dateBar() {
    const start = addDays(state.date, -3);
    const days = Array.from({ length: 7 }, (_, i) => addDays(start, i));
    const strip = days.map((iso) => {
      const d = parseIso(iso);
      const cls = [iso === state.date ? 'active' : '', iso === todayIso() ? 'today' : ''].join(' ').trim();
      return `<button class="${cls}" data-act="pick-date" data-date="${iso}">
        <span>${WEEKDAYS[d.getDay()]}</span><b>${d.getDate()}</b></button>`;
    }).join('');
    return `<div class="datebar">
      <div class="nav">
        <button class="icon-btn" data-act="shift-date" data-delta="-1" title="Предыдущий день">${ICONS.left}</button>
        <div class="title">${fmtDayTitle(state.date)}<small>${fmtDaySub(state.date)}</small></div>
        <button class="icon-btn" data-act="shift-date" data-delta="1" title="Следующий день">${ICONS.right}</button>
      </div>
      <div class="week">${strip}</div>
    </div>`;
  }

  function confirmChip(lesson) {
    if (lesson.confirm === 'confirmed') return '<span class="chip ok">✓ подтвердил</span>';
    if (lesson.confirm === 'declined') return '<span class="chip bad">✕ не сможет</span>';
    if (lesson.confirm === 'pending') return '<span class="chip warn">ждёт ответа</span>';
    return '';
  }

  function lessonCard(lesson) {
    const cls = [lesson.status === 'done' ? 'done' : '', lesson.status === 'cancelled' ? 'cancelled' : '',
      lesson.kind === 'single' ? 'single-kind' : ''].join(' ').trim();
    const balance = lesson.client.balance;
    const balCls = balance > 3 ? '' : balance > 0 ? 'warn' : 'bad';
    const amount = lesson.amount > 0
      ? `<span class="amount ${lesson.paid ? 'paid' : 'unpaid'}">${money(lesson.amount)}</span>`
      : '<span class="chip">без оплаты</span>';
    const payTick = lesson.status === 'done' && lesson.amount > 0
      ? `<button class="tick pay ${lesson.paid ? 'on' : 'off'}" data-act="toggle-paid" data-id="${lesson.id}">
           <span class="dot"></span>${lesson.paid ? 'Оплачено' : 'Не оплачено'}</button>`
      : '';
    return `<div class="lesson ${cls}" data-act="open-lesson" data-id="${lesson.id}">
      <div class="lesson-time"><b>${lesson.start}</b><span>${lesson.end}</span></div>
      <div class="lesson-body">
        <div class="lesson-top">
          <span class="name">${esc(lesson.client.name)}</span>
          ${amount}
        </div>
        <div class="lesson-meta">
          <span class="chip">${lesson.duration} мин</span>
          ${lesson.kind === 'single'
            ? '<span class="chip accent">разовое</span>'
            : `<span class="chip ${balCls}">осталось ${balance}</span>`}
          ${confirmChip(lesson)}
        </div>
        <div class="lesson-actions">
          <button class="tick ${lesson.status === 'done' ? 'on' : ''}" data-act="toggle-done" data-id="${lesson.id}">
            <span class="dot"></span>${lesson.status === 'done' ? 'Проведено' : 'Отметить проведённой'}</button>
          ${payTick}
        </div>
      </div>
    </div>`;
  }

  // ------------------------------------------------------------ coach: clients
  async function renderClients() {
    setTopbar('Клиенты', `${state.me.clients_count} ${plural(state.me.clients_count, ['человек', 'человека', 'человек'])}`,
      `<button class="icon-btn" data-act="new-client" title="Новый клиент">${ICONS.plus}</button>`);
    setTabs('clients');
    view.innerHTML = '<div class="skeleton">Загружаем клиентов…</div>';
    const data = await api('/coach/clients');
    state.clientsCache = data.clients;
    if (!data.clients.length) {
      view.innerHTML = `
        <div class="card empty" style="margin-top:14px">
          Клиентов пока нет<br>
          <span class="small">Добавьте первого: имя и телефон — достаточно.</span>
          <button class="btn btn-primary btn-sm" style="margin-top:12px" data-act="new-client">Добавить клиента</button>
        </div>`;
      return;
    }
    view.innerHTML = `
      <div class="field" style="margin-top:8px">
        <input id="client-search" placeholder="Поиск по имени или телефону" autocomplete="off">
      </div>
      <div id="client-list">${clientsListHtml(data.clients)}</div>`;
    const input = document.getElementById('client-search');
    input.addEventListener('input', () => {
      const q = input.value.trim().toLowerCase();
      const filtered = data.clients.filter((c) =>
        c.name.toLowerCase().includes(q) || (c.phone || '').toLowerCase().includes(q));
      document.getElementById('client-list').innerHTML = clientsListHtml(filtered);
    });
  }

  function clientsListHtml(clients) {
    if (!clients.length) return '<div class="card empty">Никого не найдено</div>';
    return `<div class="list">${clients.map(clientRow).join('')}</div>`;
  }

  function clientRow(c) {
    const initials = c.name.split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
    const balCls = c.balance > 3 ? '' : c.balance > 0 ? 'low' : 'zero';
    const next = c.next_at
      ? `следующая ${fmtDateShort(c.next_at.slice(0, 10))}, ${c.next_at.slice(11, 16)}`
      : 'нет запланированных';
    const debt = c.debt > 0 ? ` · <span style="color:var(--red)">долг ${money(c.debt)}</span>` : '';
    return `<div class="list-item" data-act="open-client" data-id="${c.id}" style="cursor:pointer">
      <div class="avatar">${esc(initials)}</div>
      <div class="grow">
        <div class="n">${esc(c.name)}</div>
        <div class="m">${next}${debt}</div>
      </div>
      <div class="balance-pill ${balCls}">${c.balance}</div>
    </div>`;
  }

  // ------------------------------------------------------------ coach: client card
  async function renderClientCard(id) {
    setTabs('clients');
    view.innerHTML = '<div class="skeleton">Загружаем карточку…</div>';
    const data = await api(`/coach/clients/${id}`);
    const c = data.client;
    setTopbar(c.name, c.phone || 'клиент', `<button class="icon-btn" data-act="back" title="Назад">${ICONS.back}</button>`);

    const lessons = data.lessons.length ? data.lessons.map((l) => {
      const status = l.status === 'done' ? '<span class="chip ok">проведено</span>'
        : l.status === 'cancelled' ? '<span class="chip">отменено</span>' : '<span class="chip accent">план</span>';
      const pay = l.amount > 0
        ? (l.paid ? `<span style="color:var(--green)">${money(l.amount)}</span>` : `<span style="color:var(--amber)">${money(l.amount)}</span>`)
        : '<span class="muted">—</span>';
      return `<div class="list-item">
        <div class="grow"><div class="t">${fmtDateShort(l.date)} · ${l.start}–${l.end}</div>
          <div class="s">${l.duration} мин${l.kind === 'single' ? ' · разовое' : ''}</div></div>
        <div style="text-align:right">${status}<div class="small mono" style="margin-top:3px">${pay}</div></div>
      </div>`;
    }).join('') : '<div class="empty">Занятий пока не было</div>';

    const packages = data.packages.length ? data.packages.map((p) => `
      <div class="list-item">
        <div class="grow"><div class="t">${p.lessons_total} ${plural(p.lessons_total, ['занятие', 'занятия', 'занятий'])}</div>
          <div class="s">куплен ${fmtDateNumeric(p.purchased_at)}</div></div>
        <div class="right">${p.price > 0 ? money(p.price) : '—'}</div>
      </div>`).join('') : '<div class="empty">Абонементов нет</div>';

    const payments = data.payments.length ? `<div class="list">${data.payments.map((p) => `
      <div class="list-item">
        <div class="grow"><div class="t">${money(p.amount)}</div><div class="s">${fmtDateNumeric(p.paid_at)} · ${methodText(p.method)}${p.note && p.note !== 'оплата занятия' ? ` · ${esc(p.note)}` : ''}</div></div>
      </div>`).join('')}</div>` : '<div class="card empty">Оплат нет</div>';

    const balCls = c.balance > 3 ? '' : c.balance > 0 ? 'low' : 'zero';
    const heroWarn = c.balance <= 0 ? 'warn' : '';

    view.innerHTML = `
      <div class="hero ${heroWarn}">
        <div class="label">Остаток занятий</div>
        <div class="big">${c.balance} <span>${plural(c.balance, ['тренировка', 'тренировки', 'тренировок'])}</span></div>
        <div class="hint">${c.debt > 0 ? `Долг ${money(c.debt)}` : 'Долга нет'} · проведено ${data.totals.done}</div>
      </div>
      <div class="row" style="gap:8px">
        <button class="btn btn-primary btn-sm grow" data-act="new-payment" data-client="${c.id}" data-debt="${c.debt}">Оплата</button>
        <button class="btn btn-sm grow" data-act="add-package" data-id="${c.id}">+ Абонемент</button>
        <button class="btn btn-sm grow" data-act="new-lesson" data-client="${c.id}">Записать</button>
      </div>
      ${c.tg_id
        ? `<div class="small muted" style="margin:10px 4px 0">Telegram привязан · ${c.tg_id}</div>`
        : `<button class="btn btn-sm btn-block" style="margin-top:10px" data-act="invite-client" data-id="${c.id}">Пригласить клиента в бот</button>`}
      <div class="section-title"><span>Занятия</span></div>
      <div class="list">${lessons}</div>
      <div class="section-title"><span>Абонементы</span></div>
      <div class="list">${packages}</div>
      <div class="section-title"><span>Оплаты</span></div>
      <div class="list">${payments}</div>
      <div style="height:8px"></div>
      <div class="row" style="gap:8px">
        <a class="btn btn-sm grow" href="tel:${esc(c.phone || '')}">Позвонить</a>
        <button class="btn btn-sm grow" data-act="edit-client" data-id="${c.id}" data-name="${esc(c.name)}" data-phone="${esc(c.phone || '')}">Изменить</button>
        <button class="btn btn-sm" data-act="adjust" data-id="${c.id}">±</button>
      </div>
    `;
  }

  // ------------------------------------------------------------ coach: rates
  async function renderRates() {
    setTabs('rates');
    setTopbar('Цены', 'стоимость по длительности',
      `<button class="icon-btn" data-act="new-rate" title="Добавить цену">${ICONS.plus}</button>`);
    view.innerHTML = '<div class="skeleton">Загружаем цены…</div>';
    const data = await api('/coach/rates');
    state.rates = data.rates;

    const rows = data.rates.length ? data.rates.map((r) => `
      <div class="list-item" data-act="edit-rate" data-id="${r.id}" style="cursor:pointer">
        <div class="avatar" style="background:var(--water-100);color:var(--water-700)">${r.duration}</div>
        <div class="grow">
          <div class="t">${r.duration} минут</div>
          <div class="s">≈ ${Math.round(r.price / r.duration)} ₽ за минуту</div>
        </div>
        <div class="right">${money(r.price)}</div>
      </div>`).join('') : '<div class="card empty">Цен пока нет<br><span class="small">Добавьте первую кнопкой «+»</span></div>';

    view.innerHTML = `
      <div class="list" style="margin-top:14px">${rows}</div>
      <div class="small muted" style="margin:10px 4px 0">
        Сумма подставляется в форму тренировки, когда выбираете длительность. Нажмите на строку, чтобы изменить или удалить.
      </div>
    `;
  }

  function openRateSheet(rate) {
    openSheet(`
      <h2>${rate ? `${rate.duration} минут` : 'Новая цена'}</h2>
      <form data-form="rate" data-id="${rate ? rate.id : ''}">
        <div class="field-row">
          <div class="field"><label>Длительность</label>
            <input type="number" name="duration" min="5" max="600" step="5"
              value="${rate ? rate.duration : 45}" ${rate ? 'disabled' : ''} required></div>
          <div class="field"><label>Стоимость, ₽</label>
            <input type="number" name="price" min="0" step="50"
              value="${rate ? rate.price : ''}" placeholder="1500" required></div>
        </div>
        <div class="sheet-actions">
          <button class="btn btn-primary">Сохранить</button>
          ${rate
            ? '<button type="button" class="btn btn-danger" data-act="delete-rate" data-id="' + rate.id + '">Удалить</button>'
            : '<button type="button" class="btn" data-act="close-sheet">Отмена</button>'}
        </div>
      </form>`);
  }

  async function ensureRates() {
    if (state.rates) return;
    const data = await api('/coach/rates');
    state.rates = data.rates;
  }

  // ------------------------------------------------------------ admin (владелец сервиса)
  const ADMIN_TABS = [
    ['summary', 'Сводка'],
    ['coaches', 'Тренеры'],
    ['clients', 'Клиенты'],
    ['invites', 'Приглашения'],
  ];

  function monthSwitcher() {
    const [year, month] = state.month.split('-').map(Number);
    return `<div class="datebar" style="margin:12px 0 2px"><div class="nav">
      <button class="icon-btn" data-act="shift-month" data-delta="-1" aria-label="Предыдущий месяц">${ICONS.left}</button>
      <div class="title">${MONTHS_NOM[month - 1]} ${year}</div>
      <button class="icon-btn" data-act="shift-month" data-delta="1" aria-label="Следующий месяц">${ICONS.right}</button>
    </div></div>`;
  }

  function adminCoachRow(c) {
    const initials = c.name.split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
    const lessons = `${c.lessons_month} ${plural(c.lessons_month, ['занятие', 'занятия', 'занятий'])}`;
    return `<div class="list-item">
      <div class="avatar">${esc(initials)}</div>
      <div class="grow">
        <div class="n">${esc(c.name)}${c.is_owner ? ' <span class="small muted">· владелец</span>' : ''}</div>
        <div class="m">${c.username ? '@' + esc(c.username) + ' · ' : ''}${c.clients} ${plural(c.clients, ['клиент', 'клиента', 'клиентов'])} · ${lessons}</div>
      </div>
      <div class="right">${money(c.revenue_month)}</div>
    </div>`;
  }

  async function adminSummary() {
    const [overview, coaches] = await Promise.all([
      api(`/admin/overview?month=${state.month}`),
      api(`/admin/coaches?month=${state.month}`),
    ]);
    const top = coaches.coaches.slice().sort((a, b) => b.revenue_month - a.revenue_month).slice(0, 3);
    const monthName = MONTHS_NOM[Number(state.month.slice(5, 7)) - 1];
    return `
      ${monthSwitcher()}
      <div class="hero" style="margin-top:12px">
        <div class="label">Заработок за ${monthName}</div>
        <div class="big">${money(overview.revenue_month)}</div>
        <div class="hint">${overview.lessons_month} ${plural(overview.lessons_month, ['занятие', 'занятия', 'занятий'])} · ${overview.active_coaches} ${plural(overview.active_coaches, ['активный тренер', 'активных тренера', 'активных тренеров'])}</div>
      </div>
      <div class="stats">
        <div class="stat"><div class="label">Тренеры</div><div class="value">${overview.coaches}</div></div>
        <div class="stat"><div class="label">Клиенты</div><div class="value">${overview.clients}</div></div>
        <div class="stat"><div class="label">Занятия за месяц</div><div class="value">${overview.lessons_month}</div></div>
        <div class="stat"><div class="label">Приглашения</div><div class="value">${overview.pending_invites} <small>активных</small></div></div>
      </div>
      <div class="section-title"><span>Заработок по тренерам</span><a href="#" data-act="admin-tab" data-tab="coaches">все</a></div>
      <div class="list">${top.map(adminCoachRow).join('') || '<div class="empty">Нет данных</div>'}</div>
    `;
  }

  async function adminCoaches() {
    const data = await api(`/admin/coaches?month=${state.month}`);
    return `
      ${monthSwitcher()}
      <div class="section-title"><span>Тренеры · ${data.coaches.length}</span></div>
      <div class="list">${data.coaches.map(adminCoachRow).join('')}</div>
      <div class="small muted" style="margin:10px 4px 0">
        Занятия — проведённые за месяц. Заработок — все поступления за месяц, включая абонементы.
      </div>
    `;
  }

  async function adminClients() {
    const data = await api('/admin/clients');
    const rows = data.clients.map((c) => {
      const initials = c.name.split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
      const balCls = c.balance > 3 ? '' : c.balance > 0 ? 'low' : 'zero';
      const phone = `<span style="white-space:nowrap">${esc(c.phone || 'без телефона')}</span>`;
      const telegram = `<span style="white-space:nowrap">${c.tg_id ? 'tg ' + c.tg_id : 'без Telegram'}</span>`;
      return `<div class="list-item">
        <div class="avatar">${esc(initials)}</div>
        <div class="grow">
          <div class="n">${esc(c.name)}</div>
          <div class="m">${esc(c.coach_name)}</div>
          <div class="m">${phone} · ${telegram}</div>
        </div>
        <div style="text-align:right;flex:none;align-self:flex-start;margin-top:2px">
          <div class="balance-num ${balCls}">${c.balance}</div>
          <div class="small muted" style="margin-top:2px;white-space:nowrap">${c.debt > 0 ? 'долг ' + money(c.debt) : 'без долга'}</div>
        </div>
      </div>`;
    }).join('');
    return `
      <div class="section-title" style="margin-top:14px"><span>Все клиенты · ${data.clients.length}</span></div>
      <div class="list">${rows || '<div class="empty">Клиентов нет</div>'}</div>
      <div class="small muted" style="margin:10px 4px 0">Слева баланс занятий, под ним долг.</div>
    `;
  }

  async function adminInvites() {
    const data = await api('/admin/invites');
    const rows = data.invites.map((i) => `
      <div class="list-item" data-act="invite-qr" data-id="${i.id}" style="cursor:pointer">
        <div class="avatar">${ICONS.qr}</div>
        <div class="grow">
          <div class="t">${esc(i.note || 'Приглашение')}</div>
          <div class="s">${String(i.created_at).slice(0, 10)} · ${i.used_at ? 'использовано' : 'не использовано'}</div>
        </div>
        <div class="right">${i.used_at ? '✓' : '→'}</div>
      </div>`).join('');
    return `
      <div class="section-title" style="margin-top:14px"><span>Все приглашения · ${data.invites.length}</span></div>
      <div class="list">${rows || '<div class="empty">Пока никого не приглашали</div>'}</div>
      <div class="small muted" style="margin:10px 4px 0">
        QR ведёт в бота: человек сканирует, бот создаёт ему кабинет тренера. Ссылка одноразовая.
      </div>
    `;
  }

  async function renderAdmin(tab) {
    if (ADMIN_TABS.some(([key]) => key === tab)) state.adminTab = tab;
    if (!state.adminTab) state.adminTab = 'summary';
    tabbar.style.display = 'none';
    const action = state.adminTab === 'invites'
      ? `<button class="icon-btn" data-act="new-invite" title="Пригласить тренера">${ICONS.plus}</button>`
      : '';
    setTopbar('Свими · Админка', 'владелец сервиса',
      `${action}<button class="icon-btn" data-act="admin-back" title="Назад">${ICONS.back}</button>`);
    view.innerHTML = '<div class="skeleton">Загружаем данные…</div>';
    const tabsHtml = `<div class="tabs">${ADMIN_TABS.map(([key, label]) =>
      `<button class="${state.adminTab === key ? 'active' : ''}" data-act="admin-tab" data-tab="${key}">${label}</button>`).join('')}</div>`;
    try {
      let content = '';
      if (state.adminTab === 'coaches') content = await adminCoaches();
      else if (state.adminTab === 'clients') content = await adminClients();
      else if (state.adminTab === 'invites') content = await adminInvites();
      else content = await adminSummary();
      view.innerHTML = tabsHtml + content;
    } catch (err) {
      renderError(err);
    }
  }

  function showInviteSheet({ link, qr, id, usedAt }) {
    openSheet(`
      <h2>Приглашение тренера</h2>
      <div style="text-align:center;margin:2px 0 14px">
        ${qr ? `<img src="${qr}" alt="QR-код" style="width:200px;height:200px;border-radius:12px;background:#fff">` : ''}
        <div class="small muted" style="margin-top:8px">${qr ? 'Наведите камеру Telegram на код' : 'Ссылка появится, когда бот запустится'}</div>
      </div>
      <div class="field"><label>Ссылка</label>
        <input id="invite-link" value="${esc(link || '')}" readonly style="font-size:12px"></div>
      ${link ? `<button class="btn btn-primary btn-block" data-act="copy-link" data-link="${esc(link)}">Скопировать ссылку</button>` : ''}
      ${id && !usedAt ? `<button class="btn btn-danger btn-block" style="margin-top:8px" data-act="delete-invite" data-id="${id}">Удалить приглашение</button>` : ''}
    `);
  }

  async function createInvite() {
    try {
      const res = await api('/admin/invites', { method: 'POST', body: {} });
      showInviteSheet({ link: res.link, qr: res.qr, id: res.id });
    } catch (err) {
      toast(`Ошибка: ${err.message}`);
    }
  }

  async function showInviteQr(id) {
    try {
      const data = await api(`/admin/invites/${id}/qr`);
      showInviteSheet({ link: data.link, qr: data.qr, id });
    } catch (err) {
      if (/bot_username_unknown/.test(err.message)) {
        showInviteSheet({ link: null, qr: null, id });
      } else {
        toast(`Ошибка: ${err.message}`);
      }
    }
  }

  async function deleteInvite(id) {
    if (!confirm('Удалить приглашение?')) return;
    try {
      await api(`/admin/invites/${id}`, { method: 'DELETE' });
      closeSheet();
      toast('Приглашение удалено');
      await renderAdmin();
    } catch (err) {
      toast(`Ошибка: ${err.message}`);
    }
  }

  async function copyLink(link) {
    try {
      await navigator.clipboard.writeText(link);
      toast('Ссылка скопирована');
    } catch (err) {
      const input = document.getElementById('invite-link');
      if (input) {
        input.select();
        document.execCommand('copy');
        toast('Ссылка скопирована');
      } else {
        toast('Не удалось скопировать');
      }
    }
  }

  // ------------------------------------------------------------ coach: payments
  async function renderPayments() {
    setTopbar('Оплаты', 'поступления за месяц', `<button class="icon-btn" data-act="new-payment" title="Добавить оплату">${ICONS.plus}</button>`);
    setTabs('payments');
    view.innerHTML = '<div class="skeleton">Считаем оплаты…</div>';
    const data = await api(`/coach/payments?month=${state.month}`);
    const [year, month] = state.month.split('-').map(Number);
    const rows = data.payments.length ? `<div class="list">${data.payments.map((p) => `
      <div class="list-item">
        <div class="grow"><div class="t">${esc(p.client_name)}</div>
          <div class="s">${fmtDateNumeric(p.paid_at)} · ${methodText(p.method)}${p.note && p.note !== 'оплата занятия' ? ` · ${esc(p.note)}` : ''}</div></div>
        <div class="right" style="color:var(--green)">+${money(p.amount)}</div>
      </div>`).join('')}</div>` : '<div class="card empty">За этот месяц оплат нет</div>';

    view.innerHTML = `
      <div class="hero" style="margin-top:12px">
        <div class="label">Поступило за ${MONTHS_NOM[month - 1]}</div>
        <div class="big">${money(data.total)}</div>
        <div class="hint">${data.payments.length} ${plural(data.payments.length, ['платёж', 'платежа', 'платежей'])}</div>
      </div>
      <div class="datebar" style="margin-bottom:10px"><div class="nav">
        <button class="icon-btn" data-act="shift-month" data-delta="-1">${ICONS.left}</button>
        <div class="title">${MONTHS_NOM[month - 1]} ${year}</div>
        <button class="icon-btn" data-act="shift-month" data-delta="1">${ICONS.right}</button>
      </div></div>
      ${rows}
    `;
  }

  // ------------------------------------------------------------ client home
  async function renderClientHome() {
    setTabs('me');
    view.innerHTML = '<div class="skeleton">Загружаем ваши тренировки…</div>';
    const data = await api('/client/me');
    const c = data.client;
    setTopbar('Мои занятия', `тренер ${data.coach.name}`);

    const next = data.next_lesson;
    const nextHtml = next ? `
      <div class="card">
        <div class="row between">
          <div>
            <div class="small muted">Ближайшая тренировка</div>
            <div style="font-size:18px;font-weight:700;margin-top:2px">${fmtDateLong(next.date)}</div>
            <div class="mono muted">${next.start}–${next.end} · ${next.duration} мин</div>
          </div>
          <div class="chip accent">${next.kind === 'single' ? 'разовое' : 'абонемент'}</div>
        </div>
        ${next.confirm === 'confirmed'
          ? '<div class="chip ok" style="margin-top:10px">✓ вы подтвердили</div>'
          : next.confirm === 'declined'
            ? '<div class="chip bad" style="margin-top:10px">✕ вы отметили, что не сможете</div>'
            : `<div class="row" style="gap:8px;margin-top:10px">
                 <button class="btn btn-primary btn-sm grow" data-act="confirm" data-id="${next.id}" data-status="confirmed">Приду</button>
                 <button class="btn btn-sm grow" data-act="confirm" data-id="${next.id}" data-status="declined">Не смогу</button>
               </div>`}
      </div>` : '<div class="card empty">Ближайших тренировок нет</div>';

    const history = data.lessons.length ? data.lessons.map((l) => {
      const status = l.status === 'done' ? '<span class="chip ok">была</span>'
        : l.status === 'cancelled' ? '<span class="chip">отменена</span>' : '<span class="chip accent">план</span>';
      return `<div class="list-item">
        <div class="grow"><div class="t">${fmtDateShort(l.date)} · ${l.start}–${l.end}</div>
          <div class="s">${l.duration} мин${l.amount > 0 ? ` · ${money(l.amount)}` : ''}${l.paid ? ' · оплачено' : ''}</div></div>
        ${status}
      </div>`;
    }).join('') : '<div class="empty">История пуста</div>';

    const heroCls = c.balance > 0 ? '' : 'warn';
    view.innerHTML = `
      <div class="hero ${heroCls}">
        <div class="label">Осталось тренировок</div>
        <div class="big">${c.balance}</div>
        <div class="hint">${c.debt > 0 ? `К оплате ${money(c.debt)}` : 'Все занятия оплачены'}</div>
      </div>
      <div class="section-title"><span>Дальше</span></div>
      ${nextHtml}
      <div class="section-title"><span>Связаться</span></div>
      <a class="btn btn-block" href="${data.coach.username ? `https://t.me/${esc(data.coach.username)}` : `tel:${esc(data.coach.phone || '')}`}">
        Написать тренеру · ${esc(data.coach.name.split(' ')[0])}
      </a>
      <div class="section-title"><span>Занятия</span></div>
      <div class="list">${history}</div>
    `;
  }

  // ------------------------------------------------------------ profile
  function renderProfile() {
    setTabs('profile');
    if (state.role === 'client') {
      const c = state.me.client;
      const coach = state.me.coach;
      setTopbar('Профиль', c.name);
      view.innerHTML = `
        <div class="card">
          <div class="row"><div class="avatar">${esc(c.name.slice(0, 1))}</div>
            <div class="grow"><div class="t" style="font-weight:650">${esc(c.name)}</div>
              <div class="small muted">${esc(c.phone || 'телефон не указан')}</div></div></div>
        </div>
        <div class="card">
          <div class="section-title" style="margin-top:0"><span>Тренер</span></div>
          <div class="row between"><div><div style="font-weight:650">${esc(coach.name)}</div>
            <div class="small muted">${esc(coach.phone || '')}</div></div>
            <a class="btn btn-sm" href="${coach.username ? `https://t.me/${esc(coach.username)}` : `tel:${esc(coach.phone || '')}`}">Написать</a></div>
        </div>
        <div class="card small muted">
          Остаток занятий: <b style="color:var(--ink)">${c.balance}</b> · долг: <b style="color:${c.debt > 0 ? 'var(--red)' : 'var(--ink)'}">${money(c.debt)}</b>
        </div>`;
      return;
    }
    setTopbar('Профиль', state.me.coach.name);
    view.innerHTML = `
      <div class="card">
        <div class="row"><div class="avatar">${esc(state.me.coach.name.slice(0, 1))}</div>
          <div class="grow"><div style="font-weight:650">${esc(state.me.coach.name)}</div>
            <div class="small muted">@${esc(state.me.coach.username || '—')} · ${esc(state.me.coach.phone || '')}</div></div></div>
      </div>
      <div class="card small muted">
        Клиентов: <b style="color:var(--ink)">${state.me.clients_count}</b><br><br>
        Это демо-режим в браузере. В Telegram приложение открывается по кнопке бота и авторизуется через Telegram автоматически.
      </div>`;
  }

  // ------------------------------------------------------------ sheets: lesson
  function durationOptions(current) {
    const base = (state.rates && state.rates.length)
      ? state.rates.map((r) => r.duration)
      : [30, 45, 60, 90];
    const list = [...new Set([...base, current])].sort((a, b) => a - b);
    return list.map((d) =>
      `<option value="${d}" ${d === current ? 'selected' : ''}>${d} мин</option>`).join('');
  }

  function lessonSheet(lesson) {
    const kind = lesson ? lesson.kind : 'package';
    const amount = lesson ? lesson.amount : 0;
    const note = lesson ? (lesson.note || '') : '';
    const date = lesson ? lesson.date : state.date;
    const start = lesson ? lesson.start : '12:00';
    const duration = lesson ? lesson.duration : 60;
    const title = lesson ? esc(lesson.client.name) : 'Новая тренировка';
    const statusButtons = lesson && lesson.status !== 'cancelled' ? `
      <div class="row" style="margin-top:8px">
        <button type="button" class="btn btn-sm grow" data-act="set-status" data-id="${lesson.id}" data-status="${lesson.status === 'done' ? 'planned' : 'done'}">
          ${lesson.status === 'done' ? 'Вернуть в план' : 'Проведена'}</button>
        <button type="button" class="btn btn-sm grow" data-act="set-status" data-id="${lesson.id}" data-status="cancelled">Отменить</button>
      </div>` : '';
    const cancelRestore = lesson && lesson.status === 'cancelled'
      ? `<button type="button" class="btn btn-sm btn-block" style="margin-top:8px" data-act="set-status" data-id="${lesson.id}" data-status="planned">Вернуть в план</button>`
      : '';

    openSheet(`
      <h2>${title}</h2>
      <form data-form="lesson" data-id="${lesson ? lesson.id : ''}">
        ${lesson ? '' : `
        <div class="field"><label>Клиент</label>
          <select name="client_id" required>${clientOptions(lesson)}</select></div>`}
        <div class="field-row">
          <div class="field"><label>Дата</label><input type="date" name="date" value="${date}" required></div>
          <div class="field"><label>Начало</label><input type="time" name="start" value="${start}" required></div>
        </div>
        <div class="field-row">
          <div class="field"><label>Длительность</label>
            <select name="duration">${durationOptions(duration)}</select></div>
          <div class="field"><label>Сумма, ₽</label>
            <input type="number" name="amount" min="0" step="50" value="${amount || ''}" placeholder="0"></div>
        </div>
        <div class="field"><label>Формат</label>
          <div class="seg">
            <label><input type="radio" name="kind" value="package" ${kind === 'package' ? 'checked' : ''}><span>Абонемент</span></label>
            <label><input type="radio" name="kind" value="single" ${kind === 'single' ? 'checked' : ''}><span>Разовое</span></label>
          </div>
        </div>
        <div class="field"><label>Заметка</label>
          <input name="note" value="${esc(note)}" placeholder="например, оплатит в следующий раз"></div>
        ${lesson ? `<div class="field"><label>Оплата</label>
          <label class="tick ${lesson.paid ? 'on' : ''}" style="padding:8px 12px">
            <input type="checkbox" name="paid" ${lesson.paid ? 'checked' : ''}> Оплачено</label></div>
        <div class="field"><label>Способ оплаты</label>
          <div class="seg">
            <label><input type="radio" name="method" value="cash" ${lesson.method !== 'card' ? 'checked' : ''}><span>Наличные</span></label>
            <label><input type="radio" name="method" value="card" ${lesson.method === 'card' ? 'checked' : ''}><span>Перевод на карту</span></label>
          </div></div>` : ''}
        <div class="sheet-actions">
          <button type="submit" class="btn btn-primary">Сохранить</button>
          ${lesson ? '<button type="button" class="btn btn-danger" data-act="delete-lesson" data-id="' + lesson.id + '">Удалить</button>' : '<button type="button" class="btn" data-act="close-sheet">Отмена</button>'}
        </div>
      </form>
      ${statusButtons}${cancelRestore}
    `);

    if (!lesson) {
      const form = sheetRoot.querySelector('form[data-form="lesson"]');
      const select = form.querySelector('[name="duration"]');
      const amountInput = form.querySelector('[name="amount"]');
      const applyRate = () => {
        const rate = (state.rates || []).find((r) => r.duration === Number(select.value));
        if (rate && rate.price > 0) amountInput.value = rate.price;
      };
      select.addEventListener('change', applyRate);
      applyRate();
    }
  }

  function clientOptions(selectedId) {
    const clients = state.clientsCache || [];
    return clients.map((c) =>
      `<option value="${c.id}" ${String(c.id) === String(selectedId) ? 'selected' : ''}>${esc(c.name)} · осталось ${c.balance}</option>`).join('');
  }

  async function openLessonSheet(id) {
    const lesson = state.dayData && state.dayData.lessons.find((l) => l.id === id);
    if (!lesson) {
      toast('Не нашли занятие, обновите экран');
      return;
    }
    lessonSheet(lesson);
  }

  async function openNewLessonSheet(clientId) {
    if (!state.clientsCache) {
      const data = await api('/coach/clients');
      state.clientsCache = data.clients;
    }
    if (!state.clientsCache.length) {
      toast('Сначала добавьте клиента');
      return;
    }
    await ensureRates();
    lessonSheet(null);
    if (clientId) {
      const select = sheetRoot.querySelector('select[name="client_id"]');
      if (select) select.value = String(clientId);
    }
  }

  // ------------------------------------------------------------ sheets: client
  function openPaymentSheet({ clientId = null, lesson = null, suggested = 0 } = {}) {
    const clients = state.clientsCache || [];
    const amount = lesson ? (lesson.amount || '') : (suggested > 0 ? suggested : '');
    const paidAt = lesson ? lesson.date : todayIso();
    const clientField = clientId ? '' : `
      <div class="field"><label>Клиент</label>
        <select name="client_id" required>
          ${clients.map((c) => `<option value="${c.id}">${esc(c.name)} · осталось ${c.balance}</option>`).join('')}
        </select></div>`;

    openSheet(`
      <h2>Оплата</h2>
      <form data-form="payment" data-client="${clientId || ''}" data-lesson="${lesson ? lesson.id : ''}">
        ${clientField}
        <div class="field-row">
          <div class="field"><label>Сумма, ₽</label>
            <input type="number" name="amount" min="1" step="1" value="${amount}" required></div>
          <div class="field"><label>Дата</label>
            <input type="date" name="paid_at" value="${paidAt}"></div>
        </div>
        <div class="field"><label>Способ</label>
          <div class="seg">
            <label><input type="radio" name="method" value="cash" checked><span>Наличные</span></label>
            <label><input type="radio" name="method" value="card"><span>Перевод на карту</span></label>
          </div>
        </div>
        <div class="field"><label>Комментарий</label>
          <input name="note" placeholder="необязательно"></div>
        <div class="sheet-actions">
          <button class="btn btn-primary">Добавить</button>
          <button type="button" class="btn" data-act="close-sheet">Отмена</button>
        </div>
      </form>`);
  }

  async function openNewPayment(clientId, suggested = 0) {
    if (!state.clientsCache) {
      const data = await api('/coach/clients');
      state.clientsCache = data.clients;
    }
    if (!state.clientsCache.length) {
      toast('Сначала добавьте клиента');
      return;
    }
    openPaymentSheet({ clientId: clientId || null, suggested });
  }

  function openAddSheet() {
    openSheet(`
      <h2>Добавить</h2>
      <div class="menu">
        <button type="button" class="menu-item" data-act="new-lesson">
          <span class="mic">${ICONS.cal}</span>
          <span class="grow">
            <span class="mt">Тренировка</span>
            <span class="ms">Записать клиента на день</span>
          </span>
          <span class="mchev">${ICONS.right}</span>
        </button>
        <button type="button" class="menu-item" data-act="new-payment">
          <span class="mic">${ICONS.wallet}</span>
          <span class="grow">
            <span class="mt">Оплата</span>
            <span class="ms">Наличные или перевод на карту</span>
          </span>
          <span class="mchev">${ICONS.right}</span>
        </button>
        <button type="button" class="menu-item" data-act="new-client">
          <span class="mic">${ICONS.user}</span>
          <span class="grow">
            <span class="mt">Клиент</span>
            <span class="ms">Новый человек в журнале</span>
          </span>
          <span class="mchev">${ICONS.right}</span>
        </button>
      </div>
      <button type="button" class="btn btn-block" data-act="close-sheet">Отмена</button>
    `);
  }

  async function openClientInvite(clientId) {
    try {
      const res = await api(`/coach/clients/${clientId}/invite`, { method: 'POST', body: {} });
      if (!res.link) {
        toast('Запустите бота, чтобы появилась ссылка');
        return;
      }
      openSheet(`
        <h2>Пригласить клиента</h2>
        <div style="text-align:center;margin:2px 0 14px">
          <img src="${res.qr}" alt="QR-код" style="width:200px;height:200px;border-radius:12px;background:#fff">
          <div class="small muted" style="margin-top:8px">Клиент сканирует код и попадает в бот</div>
        </div>
        <div class="field"><label>Ссылка</label>
          <input id="invite-link" value="${esc(res.link)}" readonly style="font-size:12px"></div>
        <button class="btn btn-primary btn-block" data-act="copy-link" data-link="${esc(res.link)}">Скопировать ссылку</button>
        <div class="small muted" style="margin-top:10px">
          После привязки клиент увидит остаток занятий и сможет подтверждать тренировки.
        </div>
      `);
    } catch (err) {
      toast(err.message.includes('client_linked')
        ? 'Клиент уже привязан к Telegram'
        : `Ошибка: ${err.message}`);
    }
  }

  function openClientSheet() {
    openSheet(`
      <h2>Новый клиент</h2>
      <form data-form="client">
        <div class="field"><label>Имя</label><input name="name" required placeholder="Иван Петров"></div>
        <div class="field"><label>Телефон</label><input name="phone" placeholder="+7 999 000-00-00"></div>
        <div class="field"><label>Telegram ID (необязательно)</label>
          <input name="tg_id" inputmode="numeric" placeholder="например, 123456789"></div>
        <div class="field"><label>Заметка</label><input name="note" placeholder="цель занятий"></div>
        <div class="sheet-actions">
          <button class="btn btn-primary">Добавить</button>
          <button type="button" class="btn" data-act="close-sheet">Отмена</button>
        </div>
      </form>`);
  }

  function openPackageSheet(clientId) {
    openSheet(`
      <h2>Абонемент</h2>
      <form data-form="package" data-id="${clientId}">
        <div class="field-row">
          <div class="field"><label>Занятий</label><input type="number" name="lessons_total" min="1" value="8" required></div>
          <div class="field"><label>Стоимость, ₽</label><input type="number" name="price" min="0" step="100" value="" placeholder="0"></div>
        </div>
        <div class="field"><label>Дата покупки</label><input type="date" name="purchased_at" value="${todayIso()}"></div>
        <div class="field"><label>Заметка</label><input name="note" placeholder="оплата переводом"></div>
        <div class="sheet-actions">
          <button class="btn btn-primary">Добавить</button>
          <button type="button" class="btn" data-act="close-sheet">Отмена</button>
        </div>
      </form>`);
  }

  function openAdjustSheet(clientId) {
    openSheet(`
      <h2>Корректировка остатка</h2>
      <form data-form="adjust" data-id="${clientId}">
        <div class="field"><label>Сколько занятий (минус — списать)</label>
          <input type="number" name="delta" value="1" required></div>
        <div class="field"><label>Причина</label><input name="comment" placeholder="например, перенос"></div>
        <div class="sheet-actions">
          <button class="btn btn-primary">Применить</button>
          <button type="button" class="btn" data-act="close-sheet">Отмена</button>
        </div>
      </form>`);
  }

  function openEditClientSheet(id, name, phone) {
    openSheet(`
      <h2>Данные клиента</h2>
      <form data-form="edit-client" data-id="${id}">
        <div class="field"><label>Имя</label><input name="name" value="${name}" required></div>
        <div class="field"><label>Телефон</label><input name="phone" value="${phone}"></div>
        <div class="sheet-actions">
          <button class="btn btn-primary">Сохранить</button>
          <button type="button" class="btn" data-act="close-sheet">Отмена</button>
        </div>
      </form>`);
  }

  // ------------------------------------------------------------ mutations
  async function toggleDone(id) {
    const lesson = state.dayData.lessons.find((l) => l.id === id);
    const next = lesson.status === 'done' ? 'planned' : 'done';
    await api(`/coach/lessons/${id}`, { method: 'PATCH', body: { status: next } });
    if (next === 'done' && lesson.kind === 'package') {
      const after = state.dayData.lessons.find((l) => l.id === id);
      if (after && after.client.balance <= 0) toast('Внимание: абонемент закончился');
    }
    await render();
  }

  async function togglePaid(id) {
    const lesson = state.dayData.lessons.find((l) => l.id === id);
    if (lesson.paid) {
      await api(`/coach/lessons/${id}`, { method: 'PATCH', body: { paid: false } });
      await render();
      return;
    }
    openPaymentSheet({ clientId: lesson.client.id, lesson });
  }

  // ------------------------------------------------------------ events
  document.addEventListener('click', async (event) => {
    const el = event.target.closest('[data-act]');
    if (!el) return;
    if (el.tagName === 'A' && el.getAttribute('href') === '#') event.preventDefault();
    const act = el.dataset.act;
    const id = Number(el.dataset.id || 0);
    try {
      switch (act) {
        case 'close-sheet': closeSheet(); break;
        case 'add': openAddSheet(); break;
        case 'reload': await boot(true); break;
        case 'new-lesson': await openNewLessonSheet(Number(el.dataset.client || 0)); break;
        case 'open-lesson': await openLessonSheet(id); break;
        case 'toggle-done': await toggleDone(id); break;
        case 'toggle-paid': await togglePaid(id); break;
        case 'pick-date': state.date = el.dataset.date; await render(); break;
        case 'shift-date': state.date = addDays(state.date, Number(el.dataset.delta)); await render(); break;
        case 'shift-month': state.month = shiftMonth(state.month, Number(el.dataset.delta)); await render(); break;
        case 'new-client': openClientSheet(); break;
        case 'open-client': location.hash = `#/client/${id}`; break;
        case 'back': history.back(); break;
        case 'add-package': openPackageSheet(id); break;
        case 'new-payment': await openNewPayment(Number(el.dataset.client || 0), Number(el.dataset.debt || 0)); break;
        case 'new-rate': openRateSheet(null); break;
        case 'invite-client': await openClientInvite(id); break;
        case 'edit-rate': {
          const rate = (state.rates || []).find((r) => r.id === id);
          if (rate) openRateSheet(rate);
          break;
        }
        case 'delete-rate': {
          if (!confirm('Удалить эту цену?')) return;
          await api(`/coach/rates/${id}`, { method: 'DELETE' });
          state.rates = null;
          closeSheet();
          toast('Цена удалена');
          await render();
          break;
        }
        case 'admin': location.hash = '#/admin'; break;
        case 'admin-back': location.hash = '#/day'; break;
        case 'admin-tab': await renderAdmin(el.dataset.tab); break;
        case 'new-invite': await createInvite(); break;
        case 'invite-qr': await showInviteQr(id); break;
        case 'copy-link': await copyLink(el.dataset.link); break;
        case 'delete-invite': await deleteInvite(id); break;
        case 'adjust': openAdjustSheet(id); break;
        case 'edit-client': openEditClientSheet(id, el.dataset.name, el.dataset.phone); break;
        case 'confirm': {
          await api(`/client/lessons/${id}/confirm`, { method: 'POST', body: { status: el.dataset.status } });
          toast(el.dataset.status === 'confirmed' ? 'Отлично, тренер знает' : 'Тренер получил ваш ответ');
          await render();
          break;
        }
        case 'set-status': {
          await api(`/coach/lessons/${id}`, { method: 'PATCH', body: { status: el.dataset.status } });
          closeSheet();
          toast('Готово');
          await render();
          break;
        }
        case 'delete-lesson': {
          if (!confirm('Удалить занятие?')) return;
          await api(`/coach/lessons/${id}`, { method: 'DELETE' });
          closeSheet();
          toast('Занятие удалено');
          await render();
          break;
        }
        default: break;
      }
    } catch (err) {
      toast(`Ошибка: ${err.message}`);
    }
  });

  document.addEventListener('change', async (event) => {
    if (event.target.id !== 'whoami') return;
    state.tgId = event.target.value;
    localStorage.setItem('swim_tg', state.tgId);
    try {
      state.me = await api('/me');
      state.role = state.me.role;
      state.clientsCache = null;
      location.hash = state.role === 'client' ? '#/me' : '#/day';
      await render();
    } catch (err) {
      toast(`Ошибка: ${err.message}`);
    }
  });

  document.addEventListener('submit', async (event) => {
    const form = event.target.closest('form[data-form]');
    if (!form) return;
    event.preventDefault();
    const fd = new FormData(form);
    const kind = form.dataset.form;
    const id = Number(form.dataset.id || 0);
    try {
      if (kind === 'lesson') {
        const payload = {
          date: fd.get('date'),
          start: fd.get('start'),
          duration: Number(fd.get('duration')),
          kind: fd.get('kind'),
          amount: Number(fd.get('amount') || 0),
          note: fd.get('note') || '',
        };
        if (id) {
          payload.paid = fd.get('paid') === 'on';
          payload.method = fd.get('method') || undefined;
          await api(`/coach/lessons/${id}`, { method: 'PATCH', body: payload });
          toast('Занятие обновлено');
        } else {
          payload.client_id = Number(fd.get('client_id'));
          await api('/coach/lessons', { method: 'POST', body: payload });
          state.date = payload.date;
          toast('Тренировка добавлена');
        }
        closeSheet();
        await render();
      } else if (kind === 'client') {
        const payload = {
          name: String(fd.get('name')).trim(),
          phone: fd.get('phone') || null,
          note: fd.get('note') || null,
        };
        const tg = String(fd.get('tg_id') || '').trim();
        if (tg) payload.tg_id = Number(tg);
        const created = await api('/coach/clients', { method: 'POST', body: payload });
        state.clientsCache = null;
        state.me.clients_count += 1;
        closeSheet();
        toast('Клиент добавлен');
        await render();
        location.hash = `#/client/${created.id}`;
      } else if (kind === 'package') {
        await api(`/coach/clients/${id}/packages`, {
          method: 'POST',
          body: {
            lessons_total: Number(fd.get('lessons_total')),
            price: Number(fd.get('price') || 0),
            purchased_at: fd.get('purchased_at') || undefined,
            note: fd.get('note') || null,
          },
        });
        closeSheet();
        toast('Абонемент добавлен');
        await render();
      } else if (kind === 'payment') {
        const lessonId = Number(form.dataset.lesson || 0);
        const body = {
          client_id: Number(form.dataset.client || fd.get('client_id')),
          amount: Number(fd.get('amount')),
          method: fd.get('method') || 'cash',
          paid_at: fd.get('paid_at') || undefined,
          note: fd.get('note') || null,
        };
        if (lessonId) body.lesson_id = lessonId;
        const res = await api('/coach/payments', { method: 'POST', body });
        closeSheet();
        toast(res.credit > 0
          ? `Оплата добавлена, аванс ${money(res.credit)}`
          : 'Оплата добавлена');
        await render();
      } else if (kind === 'rate') {
        const price = Number(fd.get('price'));
        if (id) {
          await api(`/coach/rates/${id}`, { method: 'PATCH', body: { price } });
          toast('Цена обновлена');
        } else {
          await api('/coach/rates', {
            method: 'POST',
            body: { duration: Number(fd.get('duration')), price },
          });
          toast('Цена добавлена');
        }
        state.rates = null;
        closeSheet();
        await render();
      } else if (kind === 'adjust') {
        await api(`/coach/clients/${id}/adjust`, {
          method: 'POST',
          body: { delta: Number(fd.get('delta')), comment: fd.get('comment') || null },
        });
        closeSheet();
        toast('Остаток обновлён');
        await render();
      } else if (kind === 'edit-client') {
        await api(`/coach/clients/${id}`, {
          method: 'PATCH',
          body: { name: String(fd.get('name')).trim(), phone: fd.get('phone') || '' },
        });
        closeSheet();
        toast('Сохранено');
        await render();
      }
    } catch (err) {
      toast(`Ошибка: ${err.message}`);
    }
  });

  // ------------------------------------------------------------ boot
  function shiftMonth(month, delta) {
    const [y, m] = month.split('-').map(Number);
    const d = new Date(y, m - 1 + delta, 1);
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
  }

  async function boot(reload) {
    const tg = window.Telegram && window.Telegram.WebApp;
    if (tg) {
      try { tg.ready(); tg.expand(); } catch (e) { /* ignore */ }
    }
    try {
      state.me = await api('/me');
    } catch (err) {
      if (err.status === 401) {
        view.innerHTML = `<div class="card" style="margin-top:20px"><h2 style="margin-top:0">Откройте через Telegram</h2>
          <p class="muted small">Приложение авторизуется через Telegram. Если вы разработчик — запустите сервер и откройте демо-режим.</p>
          <button class="btn btn-primary btn-block" data-act="reload">Повторить</button></div>`;
        return;
      }
      renderError(err);
      return;
    }
    state.role = state.me.role;
    state.devMode = !!state.me.dev_mode;
    if (state.devMode) {
      try { state.devUsers = await api('/dev/users'); } catch (e) { state.devUsers = null; }
    }
    if (state.role === 'coach') {
      try {
        const data = await api('/coach/clients');
        state.clientsCache = data.clients;
      } catch (e) { /* ignore */ }
    }
    if (!location.hash) {
      location.hash = state.role === 'client' ? '#/me' : '#/day';
    }
    if (reload) await render();
  }

  window.addEventListener('hashchange', () => { render().catch(renderError); });
  window.addEventListener('scroll', () => {
    topbar.classList.toggle('scrolled', window.scrollY > 4);
  }, { passive: true });

  boot().then(() => render()).catch(renderError);
})();
