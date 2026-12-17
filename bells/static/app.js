'use strict';
const $ = id => document.getElementById(id);
const DAYS = {mon:'Monday',tue:'Tuesday',wed:'Wednesday',thu:'Thursday',fri:'Friday',sat:'Saturday',sun:'Sunday'};
const onBellPC = location.hostname === 'localhost';   // its browser has no sound of its own
let volWant = null, volTimer = 0;   // a volume the person picked that is not saved yet
let S = null, offset = 0, lost = false, view = 'home', draft = null, drawn = '', misses = 0;

// All text goes in as text nodes, so names typed by staff can never become markup.
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k in e && k !== 'list') e[k] = v; else e.setAttribute(k, v);
  }
  e.append(...kids.flat(Infinity).filter(k => k !== null && k !== undefined && k !== false));
  return e;
}
async function api(method, path, body) {
  const raw = body instanceof Blob;
  const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), raw ? 90000 : 8000);
  try {
    const r = await fetch(path, {method, signal: ctl.signal, headers: {'X-Bells': '1'},
      body: body === undefined ? undefined : raw ? body : JSON.stringify(body)});
    const d = await r.json();
    if (!r.ok) throw Object.assign(new Error(d.error), {code: r.status});
    return d;
  } catch (e) {
    if (!e.code) e.message = 'Cannot reach the bell service';
    throw e;
  } finally { clearTimeout(timer); }
}
const clock = t => { const [H, M] = t.split(':').map(Number); return (H % 12 || 12) + ':' + String(M).padStart(2, '0') + (H < 12 ? ' AM' : ' PM'); };
const now = () => new Date(Date.now() + offset);
const hms = d => d.toTimeString().slice(0, 8);

function dialog(title, kids, buttons) {
  const d = $('dialog'), err = h('p', {className: 'failed', role: 'alert'});
  const run = fn => async ev => {
    ev.preventDefault(); err.textContent = '';
    try { await fn(); d.close(); await refresh(); } catch (e) { err.textContent = e.message; }
  };
  const main = buttons && buttons[0];
  d.replaceChildren(h('form', {onsubmit: main ? run(main[1]) : e => e.preventDefault()},
    h('h2', {}, title), kids, err, h('div', {className: 'row end'},
      h('button', {type: 'button', onclick: () => d.close()}, 'Cancel'),
      main && h('button', {className: 'primary'}, main[0]))));
  d.run = run;
  if (!d.open) d.showModal();
}
function desk(fn) { return () => S.desk ? fn() : pin(() => setTimeout(fn)); }
function pin(then) {
  const i = h('input', {type: 'password', inputMode: 'numeric', autocomplete: 'off', required: true});
  dialog('Enter PIN', [h('label', {}, 'PIN', i)], [['Unlock', async () => {
    await api('POST', '/api/login', {pin: i.value}); await refresh(); await then();
  }]]);
  i.focus();
}

function firstPin(then) {
  const box = t => h('input', {type: 'password', inputMode: 'numeric', autocomplete: 'off', required: true, 'aria-label': t});
  const a = box('New PIN'), b = box('Repeat PIN');
  dialog('Create a Settings PIN', [h('p', {}, 'Anyone with this PIN can change the bells. Use 6 to 12 digits.'),
    h('label', {}, 'New PIN', a), h('label', {}, 'Repeat PIN', b)], [['Create PIN', async () => {
    if (a.value !== b.value) throw new Error('The PINs do not match');
    await api('POST', '/api/first-pin', {pin: a.value});
    await api('POST', '/api/login', {pin: a.value}); await refresh(); await then();
  }]]);
  a.focus();
}

async function soundCheck() {
  const au = await api('GET', '/api/audio'), names = (await api('GET', '/api/config')).sounds;
  if (!au.devices.length) return dialog('Sound check', [h('p', {className: 'failed'}, 'No sound card was found. Plug one in, then try again.')], [['Try again', async () => { setTimeout(act(soundCheck)); }]]);
  const sound = names.includes('chime') ? 'chime' : names[0], say = h('p', {className: 'soft', role: 'status'}, 'Press Play test sound and listen.');
  const card = h('select', {onchange: () => { $('heard').disabled = true; }}, au.devices.map(d => h('option', {value: d.id}, d.name)));
  if (au.devices.some(d => d.id === au.device)) card.value = au.device;
  const level = h('input', {type: 'range', min: 10, max: 100, step: 5, value: au.volume || 40, oninput: () => { pct.textContent = level.value + '%'; }});
  const pct = h('span', {}, level.value + '%');
  const buttons = [];
  const play = async () => {
    buttons.forEach(b => { b.disabled = true; }); card.disabled = true; $('heard').disabled = true; say.textContent = 'Playing…';
    try {
      await api('POST', '/api/volume', {volume: +level.value});
      await api('POST', '/api/sound/test?name=' + encodeURIComponent(sound) + '&device=' + encodeURIComponent(card.value));
      do { await new Promise(r => setTimeout(r, 400)); } while ((await api('GET', '/api/status')).playing);
      const last = (await api('GET', '/api/log')).rows.find(r => r.label === 'Sound test');
      if (last && last.status === 'failed') say.textContent = 'This sound card did not play: ' + last.detail;
      else { say.textContent = 'Did you hear it? If not, check the cable and volume, or try the next sound card.'; if ($('heard')) $('heard').disabled = false; }
    } catch (e) { say.textContent = e.message; }
    buttons.forEach(b => { b.disabled = false; }); card.disabled = false;
  };
  buttons.push(h('button', {type: 'button', onclick: play}, 'Play test sound'));
  if (au.devices.length > 1) buttons.push(h('button', {type: 'button', onclick: () => { card.selectedIndex = (card.selectedIndex + 1) % au.devices.length; play(); }}, 'Try the next one'));
  dialog('Sound check', [h('p', {}, 'Find the sound card that reaches your speakers. If the PA is connected, the test plays over the whole school.'),
    h('label', {}, 'Sound card', card), h('label', {}, 'Volume', h('div', {className: 'row'}, h('div', {className: 'grow'}, level), pct)),
    h('div', {className: 'row'}, buttons), say], [['I heard it, use this one', async () => {
    await api('POST', '/api/audio', {device: card.value, volume: +level.value});
    if (draft) { draft.audio.device = card.value; draft.audio.volume = +level.value; drawSettings(); }
  }]]);
  const ok = $('dialog').querySelector('.primary'); ok.id = 'heard'; ok.disabled = true;
}
const startSoundCheck = () => S.authed ? act(soundCheck)() : S.needs_pin && S.desk ? firstPin(loadSettings) : pin(() => setTimeout(act(soundCheck)));

function setVolume(v) {
  volWant = v = Math.max(10, Math.min(100, v)); showVolume(); clearTimeout(volTimer);
  volTimer = setTimeout(async () => {
    try { await api('POST', '/api/volume', {volume: v}); await refresh(); }
    catch (e) { if (e.code === 401) pin(() => setVolume(v)); else alert(e.message); }
    if (volWant === v) { volWant = null; showVolume(); }
  }, 400);
}
function showVolume() {
  const v = volWant ?? S.volume;
  if (!$('vol')) return;
  $('vol').value = v ?? 50; $('voltext').textContent = v === null ? 'Not set' : v + '%';
  $('quieter').disabled = v !== null && v <= 10; $('louder').disabled = v === 100;
}
const volumeBar = () => {
  const step = n => () => setVolume((volWant ?? S.volume ?? 50) + n);
  return h('div', {className: 'volume'}, h('span', {}, 'Volume'),
    h('button', {id: 'quieter', 'aria-label': 'Quieter', onclick: step(-5)}, '−'),
    h('input', {id: 'vol', type: 'range', min: 10, max: 100, step: 5, 'aria-label': 'Bell volume', oninput: e => setVolume(+e.target.value)}),
    h('button', {id: 'louder', 'aria-label': 'Louder', onclick: step(5)}, '+'), h('strong', {id: 'voltext'}));
};

const ringNow = () => dialog('Ring the bell now?', [h('p', {}, 'This plays over the whole PA right away.')],
  [['Ring now', () => api('POST', '/api/ring')]]);
const mute = () => dialog(S.muted ? 'Turn bells back on?' : 'Mute bells for today?',
  [h('p', {}, S.muted ? 'Remaining bells today will ring on schedule.' : 'No scheduled bells will ring for the rest of today. They come back on their own tomorrow.')],
  [[S.muted ? 'Turn bells on' : 'Mute today', () => api('POST', '/api/mute', {muted: !S.muted})]]);
function change() {
  const pick = (id, name, text) => h('button', {type: 'button', onclick: ev => $('dialog').run(() => api('POST', '/api/today', {day_type: id}))(ev)},
    name, h('div', {className: 'soft'}, text));
  const left = t => { const n = t.bells.filter(b => b.time > hms(now())).length; return n + (n === 1 ? ' bell' : ' bells') + ' left today'; };
  dialog('Change today’s schedule', [h('p', {className: 'soft'}, 'Only today changes. Tomorrow follows the calendar.'),
    S.day_types.map(t => pick(t.id, t.name, left(t))), pick('', 'No bells', 'Nothing rings for the rest of today'),
    S.day.changed && pick(null, 'Back to normal', 'Follow the calendar again')]);
}

function home() {
  const t = hms(now()), next = S.day.bells.find(b => b.time > t && !b.status);
  const said = {rang: 'Rang', ringing: 'Ringing', muted: 'Muted', missed: 'Missed', failed: 'Failed', stopped: 'Stopped'};
  return h('div', {className: 'home'},
    h('section', {className: 'left'},
      h('div', {className: 'top'}, h('h1', {style: 'font-size:1.4rem'}, S.school),
        h('button', {onclick: openSettings}, 'Settings')),
      h('div', {}, h('div', {className: 'clock', id: 'clock'}),
        h('p', {className: 'soft'}, now().toLocaleDateString(undefined, {weekday: 'long', month: 'long', day: 'numeric'}))),
      h('div', {className: 'next'}, S.playing ? [h('span', {}, 'Ringing now'), h('strong', {}, S.playing.label)]
        : S.muted ? [h('span', {}, 'Bells are'), h('strong', {}, 'Muted for today')]
        : next ? [h('span', {}, 'Next bell'), h('strong', {}, clock(next.time) + '  ' + next.label), h('span', {className: 'count', id: 'count', 'data-at': next.time})]
        : [h('span', {}, 'Next bell'), h('strong', {}, 'No more bells today')]),
      volumeBar(),
      h('div', {className: 'actions'},
        S.playing ? h('button', {className: 'danger', onclick: desk(act(() => api('POST', '/api/stop')))}, 'Stop sound')
          : h('button', {className: 'primary', onclick: desk(ringNow)}, 'Ring now'),
        h('button', {onclick: desk(change)}, 'Change today'),
        h('button', {onclick: desk(mute)}, S.muted ? 'Turn bells on' : 'Mute today'))),
    h('section', {className: 'card'}, h('h2', {}, S.day.name), h('p', {className: 'soft'}, S.day.reason),
      S.day.bells.length ? h('ol', {className: 'bells'}, S.day.bells.map(b =>
        h('li', {className: b === next && !S.muted ? 'upnext' : b.time <= t ? 'past' : ''},
          h('time', {}, clock(b.time)), h('span', {}, b.label),
          h('span', {className: b.status || ''}, said[b.status] || ''))))
        : h('p', {style: 'margin-top:1rem'}, 'No bells are scheduled today.')));
}
const act = fn => async () => { try { await fn(); await refresh(); } catch (e) { alert(e.message); } };

function render() {
  const bad = lost ? ['This screen lost contact with the bell service. Bells may not be ringing.'] : S ? S.problems : [];
  const key = JSON.stringify([bad, S && S.update_failed, S && S.configured, S && S.sound_check]);
  if ($('alerts').dataset.key !== key) {
    $('alerts').dataset.key = key;
    $('alerts').replaceChildren(...bad.map(p => h('div', {}, p)),
      ...(S && S.update_failed ? [h('div', {className: 'warn'}, S.update_failed)] : []),
      ...(S && S.sound_check ? [h('div', {className: 'warn'}, 'Nobody has confirmed that sound reaches the speakers. ',
        h('button', {onclick: () => startSoundCheck()}, 'Run sound check'))] : []),
      ...(S && !S.configured ? [h('div', {className: 'warn'}, 'No bells will ring yet. Open Settings and choose a schedule for each weekday.')] : []));
  }
  if (view !== 'home' || !S) return;
  const next = S.day.bells.find(b => b.time > hms(now()) && !b.status);
  const sig = JSON.stringify([S.day, S.muted, S.playing, S.school, S.desk, next, now().toDateString()]);
  if (sig !== drawn) { drawn = sig; $('app').replaceChildren(home()); }
  if (volWant === null) showVolume();
  $('clock').textContent = now().toLocaleTimeString([], {hour: 'numeric', minute: '2-digit', second: '2-digit'});
  const c = $('count');
  if (c) {
    const [H, M, s] = c.dataset.at.split(':').map(Number), n = now();
    const left = Math.max(0, H * 3600 + M * 60 + s - n.getHours() * 3600 - n.getMinutes() * 60 - n.getSeconds());
    const hr = Math.floor(left / 3600), m = Math.floor(left % 3600 / 60);
    c.textContent = 'in ' + (hr ? hr + ' hr ' + m + ' min' : m ? m + ' min ' + left % 60 + ' sec' : left + ' sec');
  }
}
async function refresh() {
  try {
    S = await api('GET', '/api/status'); offset = new Date(S.now) - Date.now(); lost = false; misses = 0;
  } catch (e) { if (++misses >= 3) lost = true; }
  render();
}

// Settings
const openSettings = () => S.authed ? act(loadSettings)() : S.needs_pin && S.desk ? firstPin(loadSettings) : pin(loadSettings);
async function loadSettings() {
  const r = await api('GET', '/api/config'), log = await api('GET', '/api/log'), audio = await api('GET', '/api/audio'), update = await api('GET', '/api/update');
  draft = {...r, audio, update, log: log.rows, dirty: false}; view = 'settings'; drawSettings();
  if (S.sound_check) setTimeout(act(soundCheck));   // after the PIN dialog has closed
}
function leave() {
  if (draft.dirty && !confirm('Leave without saving your changes?')) return;
  view = 'home'; drawn = ''; draft = null; api('POST', '/api/logout').catch(() => {}).then(refresh);
}
function dirty() { draft.dirty = true; const b = $('save'); if (b) { b.disabled = false; b.textContent = 'Save changes'; } }
async function save() {
  const msg = $('msg');
  try {
    const r = await api('PUT', '/api/config', {config: draft.config, version: draft.version});
    draft.version = r.version; draft.dirty = false; $('save').disabled = true; $('save').textContent = 'Saved'; msg.textContent = '';
  } catch (e) {
    msg.textContent = e.message;
    if (e.code === 401) pin(save);
  }
}
let watching = false;
async function watchUpdate() {
  if (watching) return;
  watching = true;
  const was = S.version, box = t => { if ($('upmsg')) $('upmsg').textContent = t; };
  try {
    for (;;) {
      await new Promise(r => setTimeout(r, 1500));
      if (S.version !== was) return location.reload();       // the new version is running: load its page
      if (!draft) { if (!lost && !(S && S.authed)) return; continue; }
      try { draft.update = await api('GET', '/api/update'); }
      catch (e) { if (e.code === 401) return location.reload(); box('Restarting the bell service…'); continue; }   // 401: it restarted
      if (!draft.update.busy) return drawUpdates();
      box(draft.update.message + '…');
    }
  } finally { watching = false; }
}
function drawUpdates() {
  const u = draft && draft.update, el = $('updates');
  if (!u || !el) return;
  const go = action => async () => {
    try { await api('POST', '/api/update', {action}); u.busy = true; u.message = 'Starting'; drawUpdates(); }
    catch (e) { alert(e.message); }
  };
  el.replaceChildren(h('div', {className: 'stack'}, h('h2', {}, 'Updates'), h('p', {}, 'This is version ' + u.current + '.'),
    !u.supported ? h('p', {className: 'soft'}, 'Updates are not set up on this computer.') : [
      h('p', {id: 'upmsg', role: 'status', className: u.state === 'failed' ? 'failed' : 'soft'},
        u.busy ? u.message + '…' : u.message || 'This looks online and on any USB stick with an update file on it.'),
      u.state === 'ready' && !u.busy && u.notes && h('p', {}, u.notes),
      h('div', {className: 'row'},
        h('button', {disabled: u.busy, onclick: go('check')}, 'Check for updates'),
        u.state === 'ready' && h('button', {className: 'primary', disabled: u.busy, onclick: () => {
          if (draft.dirty) return alert('Save your schedule changes first.');
          if (confirm('Install version ' + u.version + '? It waits for a gap between bells, then the screen restarts. If the new version does not work, the old one comes back by itself.')) go('install')();
        }}, 'Install ' + u.version))]));
  if (u.busy) watchUpdate();
}
function drawSettings() {
  const c = draft.config, types = Object.entries(c.day_types);
  const redo = fn => () => { fn(); draft.dirty = true; const y = scrollY; drawSettings(); scrollTo(0, y); };
  const field = (o, k, props) => h('input', {value: o[k], oninput: e => { o[k] = e.target.value; dirty(); }, ...props});
  const select = (o, k, opts, props) => {
    const s = h('select', {onchange: e => { o[k] = e.target.value || null; dirty(); }, ...props}, opts.map(([v, t]) => h('option', {value: v}, t)));
    s.value = o[k] || ''; return s;
  };
  const typeOpts = [['', 'No bells'], ...types.map(([id, t]) => [id, t.name])];
  const soundOpts = draft.sounds.map(s => [s, s]);
  const sched = ([id, t]) => h('section', {className: 'card stack'},
    h('div', {className: 'row'}, field(t, 'name', {className: 'grow', 'aria-label': 'Schedule name'}),
      h('button', {className: 'danger', onclick: () => {
        if (Object.values(c.week).includes(id) || c.calendar.some(e => e.day_type === id)) return alert('A weekday or calendar entry still uses this schedule.');
        if (confirm('Delete ' + t.name + '?')) redo(() => delete c.day_types[id])();
      }}, 'Delete schedule')),
    t.bells.map((b, i) => h('div', {className: 'row'},
      field(b, 'time', {type: 'time', step: 1, 'aria-label': 'Bell time'}),
      field(b, 'label', {className: 'grow', 'aria-label': 'Bell label'}),
      select(b, 'sound', soundOpts, {'aria-label': 'Bell sound'}),
      h('button', {'aria-label': 'Remove ' + b.label, onclick: redo(() => t.bells.splice(i, 1))}, 'Remove'))),
    h('div', {}, h('button', {onclick: redo(() => t.bells.push({time: '12:00:00', label: 'New bell', sound: c.ring_sound}))}, 'Add bell')));
  const name = h('input', {placeholder: 'Sound name', 'aria-label': 'Sound name'});
  const file = h('input', {type: 'file', accept: 'audio/*', 'aria-label': 'Sound file'});
  const p1 = h('input', {type: 'password', inputMode: 'numeric', autocomplete: 'off', placeholder: '6 to 12 digits', 'aria-label': 'New PIN'});
  const reloadSounds = async () => { draft.sounds = (await api('GET', '/api/config')).sounds; drawSettings(); };
  const au = draft.audio, vol = h('input', {type: 'range', min: 0, max: 100, step: 5, value: au.volume ?? 50, 'aria-label': 'Volume',
    oninput: () => { volText.textContent = vol.value + '%'; }, onchange: () => tryIt(async () => {
      await api('POST', '/api/audio', {volume: +vol.value}); au.volume = +vol.value; })()});
  const volText = h('span', {}, au.volume === null ? 'Not set' : au.volume + '%');
  const card = h('select', {'aria-label': 'Sound card', onchange: () => card.value && tryIt(async () => {
    await api('POST', '/api/audio', {device: card.value}); au.device = card.value; })()},
    au.devices.some(d => d.id === au.device) ? [] : h('option', {value: ''}, 'Choose a sound card'),
    au.devices.map(d => h('option', {value: d.id}, d.name)));
  if (au.devices.some(d => d.id === au.device)) card.value = au.device;
  const tryIt = fn => async () => { try { await fn(); } catch (e) { alert(e.message); } };

  $('app').replaceChildren(h('div', {className: 'settings'},
    h('div', {className: 'bar'}, h('button', {onclick: leave}, 'Back to bells'), h('h1', {className: 'grow', style: 'font-size:1.4rem'}, 'Settings'),
      h('span', {id: 'msg', className: 'failed', role: 'alert'}),
      h('button', {id: 'save', className: 'primary', disabled: !draft.dirty, onclick: save}, 'Save changes')),
    h('section', {className: 'card stack'}, h('h2', {}, 'Normal week'),
      h('div', {className: 'week'}, Object.entries(DAYS).map(([d, n]) => h('label', {}, n, select(c.week, d, typeOpts))))),
    h('h2', {}, 'Schedules'), types.map(sched),
    h('div', {}, h('button', {onclick: redo(() => { c.day_types['s' + Date.now().toString(36)] = {name: 'New schedule', bells: []}; })}, 'Add schedule')),
    h('section', {className: 'card stack'}, h('h2', {}, 'Holidays and special days'),
      h('p', {className: 'soft'}, 'These replace the normal week on the dates you choose.'),
      c.calendar.map((e, i) => h('div', {className: 'row'},
        field(e, 'start', {type: 'date', 'aria-label': 'First day'}), 'to', field(e, 'end', {type: 'date', 'aria-label': 'Last day'}),
        field(e, 'note', {className: 'grow', 'aria-label': 'Reason'}), select(e, 'day_type', typeOpts, {'aria-label': 'Schedule'}),
        h('button', {'aria-label': 'Remove ' + e.note, onclick: redo(() => c.calendar.splice(i, 1))}, 'Remove'))),
      h('div', {}, h('button', {onclick: redo(() => { const d = S.now.slice(0, 10); c.calendar.push({start: d, end: d, note: 'No school', day_type: null}); })}, 'Add dates'))),
    h('section', {className: 'card stack'}, h('h2', {}, 'Sound output'),
      h('p', {className: 'soft'}, 'Changes here apply right away. Start low, then use Test on PA below.'),
      h('div', {}, h('button', {onclick: act(soundCheck)}, 'Run sound check')),
      au.devices.length ? h('label', {}, 'Sound card', card) : h('p', {className: 'failed'}, 'No sound card found. Plug one in, then reopen Settings.'),
      h('label', {}, 'Volume', h('div', {className: 'row'}, h('div', {className: 'grow'}, vol), volText))),
    h('section', {className: 'card stack'}, h('h2', {}, 'Sounds'),
      h('p', {className: 'soft'}, 'Test on PA plays over the whole school.'),
      draft.sounds.map(s => h('div', {className: 'row'}, h('span', {className: 'grow'}, s),
        !onBellPC && h('button', {onclick: () => new Audio('/api/sound?name=' + encodeURIComponent(s)).play().catch(e => alert(e.message))}, 'Listen here'),
        h('button', {onclick: () => confirm('Play ' + s + ' over the PA now?') && tryIt(() => api('POST', '/api/sound/test?name=' + encodeURIComponent(s)))()}, 'Test on PA'),
        h('button', {onclick: () => { if (confirm('Use ' + s + ' for every bell in every schedule?')) redo(() => { types.forEach(([, t]) => t.bells.forEach(b => { b.sound = s; })); c.ring_sound = s; })(); }}, 'Use for all bells'),
        h('button', {className: 'danger', onclick: () => confirm('Delete ' + s + '?') && tryIt(async () => { await api('DELETE', '/api/sound?name=' + encodeURIComponent(s)); await reloadSounds(); })()}, 'Delete'))),
      h('div', {className: 'row'}, name, file, h('button', {onclick: tryIt(async () => {
        if (!file.files[0]) throw new Error('Choose a sound file first');
        await api('POST', '/api/sound?name=' + encodeURIComponent(name.value || file.files[0].name.replace(/\.[^.]+$/, '')), file.files[0]);
        await reloadSounds();
      })}, 'Upload')),
      h('label', {}, 'Sound for Ring now', select(c, 'ring_sound', soundOpts))),
    h('section', {className: 'card stack'}, h('h2', {}, 'General'),
      h('label', {}, 'School name', field(c, 'school', {})),
      h('div', {className: 'row'}, p1, h('button', {onclick: tryIt(async () => {
        if (draft.dirty) throw new Error('Save your schedule changes first');
        await api('POST', '/api/pin', {pin: p1.value}); alert('PIN changed. Sign in again to keep editing.'); leave();
      })}, 'Change PIN'))),
    h('section', {className: 'card stack', id: 'updates'}),
    h('section', {className: 'card stack'}, h('h2', {}, 'History'), h('div', {className: 'scroll'}, h('table', {},
      draft.log.map(r => h('tr', {}, h('td', {}, r.day), h('td', {}, clock(r.at)), h('td', {}, r.label),
        h('td', {className: r.status}, r.status + (r.detail ? ': ' + r.detail : '')))))))));
  drawUpdates();
}
addEventListener('beforeunload', e => { if (draft && draft.dirty) e.preventDefault(); });
refresh(); setInterval(refresh, 2000); setInterval(render, 250);
