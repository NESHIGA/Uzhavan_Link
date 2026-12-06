/* Uzhavan Link Nature OS Controller: 12-Lang Engine, Time-of-Day Sky, PWA Offline Sync, Ripples, JWT/Firebase Auth, Living Home */

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];

const state = {
  token: localStorage.getItem('uzl_jwt') || sessionStorage.getItem('uzl_jwt') || '',
  user: null,
  lang: localStorage.getItem('uzl_lang') || 'en',
  dark: localStorage.getItem('uzl_dark') === '1',
  publicConfig: { db_backend: 'sqlite', firebase_enabled: false, google_maps_enabled: false, agmarknet_live_enabled: false },
  authMode: 'login',
  regRole: 'farmer',
  farmers: [],
  buyers: [],
  orders: [],
  marketPage: 1,
  activePeerId: null,
  chatWs: null,
  fbConfirmation: null,
};

/* Material 3 Touch Ripple */
document.addEventListener('pointerdown', e => {
  const target = e.target.closest('.btn, .nav-pill, .icon-pill, .chip, .lang-tile');
  if (!target) return;
  const rect = target.getBoundingClientRect();
  const size = Math.max(rect.width, rect.height);
  const wave = document.createElement('span');
  wave.className = 'ripple-wave';
  wave.style.width = wave.style.height = `${size}px`;
  wave.style.left = `${e.clientX - rect.left - size / 2}px`;
  wave.style.top = `${e.clientY - rect.top - size / 2}px`;
  target.appendChild(wave);
  setTimeout(() => wave.remove(), 620);
});

/* Time-of-Day Living Sky Theme */
function applyTimeOfDay() {
  const h = new Date().getHours();
  const tod = h >= 5 && h < 12 ? 'morning' : h >= 12 && h < 17 ? 'afternoon' : h >= 17 && h < 20 ? 'evening' : 'night';
  document.body.dataset.tod = tod;
  if (tod === 'night' && localStorage.getItem('uzl_dark') === null) {
    applyTheme(true);
  }
}

function applyTheme(dark) {
  state.dark = !!dark;
  document.documentElement.dataset.theme = state.dark ? 'dark' : 'light';
  localStorage.setItem('uzl_dark', state.dark ? '1' : '0');
  const tb = $('#theme-btn');
  if (tb) tb.textContent = state.dark ? '☀️' : '🌙';
  const cb = $('#set-dark');
  if (cb) cb.checked = state.dark;
}
window.toggleTheme = force => applyTheme(typeof force === 'boolean' ? force : !state.dark);

/* Custom SVG Icons & Thulir AI Character */
window.setThulirMood = function (mood = 'idle', label) {
  if (!window.renderThulirCharacter) return;
  const stage = $('#thulir-stage');
  if (stage) stage.innerHTML = window.renderThulirCharacter(mood, 66);
  const fabChar = $('#fab-thulir-char');
  if (fabChar) fabChar.innerHTML = window.renderThulirCharacter(mood, 38);
  const lbl = $('#thulir-mood-label');
  if (lbl) lbl.textContent = label || `Living Leaf · ${mood.charAt(0).toUpperCase() + mood.slice(1)}`;
};

function hydrateArtworkAndLangControls() {
  if (window.AGRI_ICONS) {
    $$('.ic-slot').forEach(el => {
      const k = el.dataset.ic;
      if (window.AGRI_ICONS[k]) el.innerHTML = window.AGRI_ICONS[k];
    });
    if ($('#auth-logo-mark')) $('#auth-logo-mark').innerHTML = window.AGRI_ICONS.leaf;
    if ($('#top-logo-mark')) $('#top-logo-mark').innerHTML = window.AGRI_ICONS.leaf;
  }
  if (window.AGRI_ART) {
    if ($('#auth-art-slot')) $('#auth-art-slot').innerHTML = window.AGRI_ART.authValley;
    if ($('#doc-art-slot')) $('#doc-art-slot').innerHTML = window.AGRI_ART.doctorHero;
    if ($('#weather-sky-slot')) $('#weather-sky-slot').innerHTML = window.AGRI_ART.weatherScene(false, 31);
  }
  if (window.UZHAVAN_LANGS) {
    const opts = window.UZHAVAN_LANGS.map(l => `<option value="${l.key}">${l.native} (${l.eng})</option>`).join('');
    ['#auth-lang-sel', '#top-lang-sel', '#ai-lang'].forEach(sel => {
      const el = $(sel);
      if (el) el.innerHTML = sel === '#ai-lang' ? window.UZHAVAN_LANGS.map(l => `<option value="${l.apiName}">${l.native} (${l.eng})</option>`).join('') : opts;
    });
    const grid = $('#lang-gate-grid');
    if (grid) {
      grid.innerHTML = window.UZHAVAN_LANGS
        .map(l => `<button class="lang-tile ${l.key === state.lang ? 'on' : ''}" onclick="chooseInitialLang('${l.key}')"><b>${l.native}</b><span>${l.eng}</span></button>`)
        .join('');
    }
  }
  window.setThulirMood('idle');
}

function getLangObj(key) {
  return (window.UZHAVAN_LANGS || []).find(l => l.key === key) || { key: 'en', bcp: 'en-IN', apiName: 'English', native: 'English' };
}

window.selectLanguage = key => {
  const obj = getLangObj(key);
  state.lang = obj.key;
  localStorage.setItem('uzl_lang', obj.key);
  localStorage.setItem('uzl_lang_chosen', '1');
  document.documentElement.lang = obj.key;

  $$('[data-t]').forEach(el => {
    el.textContent = window.tText(obj.key, el.dataset.t);
  });
  const srch = $('#global-search');
  if (srch) srch.placeholder = window.tText(obj.key, 'search_ph');
  if ($('#auth-lang-sel')) $('#auth-lang-sel').value = obj.key;
  if ($('#top-lang-sel')) $('#top-lang-sel').value = obj.key;
  if ($('#ai-lang')) $('#ai-lang').value = obj.apiName;

  if (state.user) {
    document.title = `${window.tText(obj.key, 'brand')} — Nature OS`;
    renderEmotionalGreeting();
  }
};

window.chooseInitialLang = key => {
  window.selectLanguage(key);
  $('#lang-gate').classList.add('hide');
  $('#auth-view').classList.remove('hide');
};

window.syncThulirLang = apiName => {
  const obj = (window.UZHAVAN_LANGS || []).find(l => l.apiName === apiName);
  if (obj) window.selectLanguage(obj.key);
};

/* Offline Sync Queue + Network Fetch */
function getOfflineQueue() {
  try { return JSON.parse(localStorage.getItem('uzl_offline_q') || '[]'); } catch { return []; }
}
function updateOfflineBadge() {
  const q = getOfflineQueue();
  const pill = $('#offline-pill');
  if (!pill) return;
  if (!navigator.onLine || q.length > 0) {
    pill.textContent = navigator.onLine ? `Syncing ${q.length}...` : `Offline · ${q.length} queued`;
    pill.classList.remove('hide');
  } else {
    pill.classList.add('hide');
  }
}
window.queueOfflineAction = (url, method, body) => {
  const q = getOfflineQueue();
  q.push({ url, method, body });
  localStorage.setItem('uzl_offline_q', JSON.stringify(q));
  updateOfflineBadge();
};
window.flushOfflineQueue = async () => {
  if (!navigator.onLine) return;
  const q = getOfflineQueue();
  if (!q.length) return;
  localStorage.setItem('uzl_offline_q', '[]');
  for (const item of q) {
    try { await apiFetch(item.url, { method: item.method, body: item.body }); } catch {}
  }
  updateOfflineBadge();
};
window.addEventListener('online', () => { updateOfflineBadge(); window.flushOfflineQueue(); });
window.addEventListener('offline', updateOfflineBadge);

async function apiFetch(url, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (!(opts.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (state.token) headers['Authorization'] = `Bearer ${state.token}`;
  const res = await fetch(url, { ...opts, headers });
  if (res.status === 401 && state.token && !url.includes('/auth/')) {
    logout();
    throw new Error('Session expired. Please log in again.');
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try { detail = (await res.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
  return res.json();
}

function showModal(html) {
  $('#modal-body').innerHTML = html;
  $('#modal-root').classList.remove('hide');
}
function closeModal() {
  $('#modal-root').classList.add('hide');
  $('#modal-body').innerHTML = '';
}
window.closeModal = closeModal;
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    closeModal();
    $('#search-pop')?.classList.add('hide');
  }
});

function talk(text, langOverride) {
  if (!window.speechSynthesis) return;
  try {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    const obj = langOverride
      ? (window.UZHAVAN_LANGS || []).find(l => l.apiName.toLowerCase() === langOverride.toLowerCase()) || getLangObj(state.lang)
      : getLangObj(state.lang);
    u.lang = obj.bcp;
    u.rate = 0.96;
    u.onstart = () => window.setThulirMood('speaking', 'Speaking...');
    u.onend = () => window.setThulirMood('smiling', 'Happy to help 🌱');
    speechSynthesis.speak(u);
  } catch {}
}

/* ===== AUTHENTICATION (JWT + FIREBASE OTP) ===== */
window.setAuthTab = tab => {
  state.authMode = tab;
  $('#tab-jwt-login').classList.toggle('on', tab === 'login');
  $('#tab-jwt-reg').classList.toggle('on', tab === 'register');
  $('#tab-fb-otp').classList.toggle('on', tab === 'firebase');
  $('#auth-form').classList.toggle('hide', tab === 'firebase');
  $('#firebase-form').classList.toggle('hide', tab !== 'firebase');
  $('#reg-fields').classList.toggle('hide', tab !== 'register');
  $('#auth-msg').textContent = '';
};

window.pickRole = role => {
  state.regRole = role;
  $$('#role-seg button').forEach(b => b.classList.toggle('on', b.dataset.role === role));
};

window.handleAuthSubmit = async e => {
  e.preventDefault();
  const msg = $('#auth-msg');
  msg.textContent = '';
  const phone = $('#auth-phone').value.replace(/\D/g, '');
  const password = $('#auth-pass').value;
  const remember = $('#auth-remember').checked;
  const btn = $('#auth-submit-btn');
  btn.disabled = true;
  try {
    const res = state.authMode === 'register'
      ? await apiFetch('/api/auth/register', {
          method: 'POST',
          body: JSON.stringify({
            phone,
            name: $('#auth-name').value.trim(),
            password,
            role: state.regRole,
            email: $('#auth-email').value.trim(),
            district: $('#auth-district').value.trim() || 'Coimbatore',
          }),
        })
      : await apiFetch('/api/auth/login', {
          method: 'POST',
          body: JSON.stringify({ phone, password }),
        });
    state.token = res.access_token;
    state.user = res.user;
    if (remember) localStorage.setItem('uzl_jwt', res.access_token);
    else sessionStorage.setItem('uzl_jwt', res.access_token);
    enterDashboard();
  } catch (err) {
    msg.textContent = err.message;
  } finally {
    btn.disabled = false;
  }
  return false;
};

async function initFirebaseClientIfEnabled() {
  const statusEl = $('#fb-status-text');
  if (!state.publicConfig.firebase_enabled || !state.publicConfig.firebase_config) {
    if (statusEl) statusEl.innerHTML = 'Firebase SMS OTP activates automatically when <code>FIREBASE_*</code> and <code>GOOGLE_APPLICATION_CREDENTIALS</code> are set in <code>.env</code>.';
    return;
  }
  statusEl.textContent = 'Firebase Phone Auth active. Real SMS OTP will be sent to your phone.';
  if (!window.firebase) {
    await Promise.all([
      loadScript('https://www.gstatic.com/firebasejs/10.12.2/firebase-app-compat.js'),
      loadScript('https://www.gstatic.com/firebasejs/10.12.2/firebase-auth-compat.js'),
    ]);
    window.firebase.initializeApp(state.publicConfig.firebase_config);
  }
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = src;
    s.onload = resolve;
    s.onerror = reject;
    document.head.appendChild(s);
  });
}

window.sendFirebaseOtp = async () => {
  const errEl = $('#fb-err');
  errEl.textContent = '';
  if (!state.publicConfig.firebase_enabled || !window.firebase) {
    errEl.textContent = 'Configure Firebase credentials in .env to send real SMS OTPs.';
    return;
  }
  const phone = $('#fb-cc').value + $('#fb-phone').value.replace(/\D/g, '');
  if ($('#fb-phone').value.replace(/\D/g, '').length < 10) {
    errEl.textContent = 'Enter a valid 10-digit mobile number.';
    return;
  }
  try {
    if (!window.recaptchaVerifier) {
      window.recaptchaVerifier = new window.firebase.auth.RecaptchaVerifier('recaptcha-container', { size: 'invisible' });
    }
    state.fbConfirmation = await window.firebase.auth().signInWithPhoneNumber(phone, window.recaptchaVerifier);
    $('#fb-otp-step').classList.remove('hide');
  } catch (err) {
    errEl.textContent = err.message || 'Failed to send Firebase OTP.';
  }
};

window.verifyFirebaseOtp = async () => {
  const errEl = $('#fb-err');
  errEl.textContent = '';
  if (!state.fbConfirmation) return (errEl.textContent = 'Request an OTP first.');
  try {
    const cred = await state.fbConfirmation.confirm($('#fb-otp-code').value.trim());
    const idToken = await cred.user.getIdToken();
    const res = await apiFetch('/api/auth/firebase-login', { method: 'POST', body: JSON.stringify({ id_token: idToken, role: state.regRole }) });
    state.token = res.access_token;
    state.user = res.user;
    localStorage.setItem('uzl_jwt', res.access_token);
    enterDashboard();
  } catch (err) {
    errEl.textContent = err.message || 'Invalid or expired OTP.';
  }
};

window.logout = () => {
  state.token = '';
  state.user = null;
  localStorage.removeItem('uzl_jwt');
  sessionStorage.removeItem('uzl_jwt');
  if (state.chatWs) { try { state.chatWs.close(); } catch {} state.chatWs = null; }
  $('#app-shell').classList.add('hide');
  $('#auth-view').classList.remove('hide');
};

/* ===== NAVIGATION & LIVING NATURE OS HOME ===== */
window.navTo = tab => {
  $$('.page-sec').forEach(s => s.classList.toggle('on', s.id === `sec-${tab}`));
  $$('[data-nav]').forEach(b => b.classList.toggle('on', b.dataset.nav === tab));
  window.scrollTo({ top: 0, behavior: 'smooth' });
  if (tab === 'market') window.loadMarketplace?.(1);
  if (tab === 'orders') window.loadOrdersTab?.();
  if (tab === 'chat') window.loadChatTab?.();
  if (tab === 'ai') window.loadAiTab?.();
  if (tab === 'map') window.loadMapTab?.();
  if (tab === 'profile') window.loadProfileTab?.();
  if (tab === 'admin') window.loadAdminTab?.();
};

function renderEmotionalGreeting() {
  if (!state.user) return;
  const h = new Date().getHours();
  const key = h >= 5 && h < 12 ? 'greet_morning' : h >= 12 && h < 17 ? 'greet_afternoon' : h >= 17 && h < 20 ? 'greet_evening' : 'greet_night';
  const greeting = window.tText(state.lang, key);
  const firstName = (state.user.name || 'Farmer').split(' ')[0];
  $('#dash-role-pill').textContent = state.user.role === 'admin' ? 'AGRIOS ADMIN' : state.user.role === 'buyer' ? 'VERIFIED BUYER' : 'NATURE AGRIOS';
  $('#dash-greeting').textContent = `${greeting}, ${firstName} 🌱`;
  $('#dash-sub').textContent = `${state.user.village || 'Pollachi'}, ${state.user.district || 'Coimbatore'} · ${state.user.crop_details || 'Tomato, Onion'}`;
}

async function enterDashboard() {
  $('#lang-gate').classList.add('hide');
  $('#auth-view').classList.add('hide');
  $('#app-shell').classList.remove('hide');
  if (state.user && typeof state.user.dark_mode === 'boolean' && localStorage.getItem('uzl_dark') === null) {
    applyTheme(state.user.dark_mode);
  }
  window.selectLanguage(state.lang);
  renderEmotionalGreeting();
  await Promise.all([loadDashboardData(), loadWeather(), loadNotifications(), window.initChatWebSocket?.(), window.flushOfflineQueue()]);
}

async function loadDashboardData() {
  try {
    const [analytics, snap, calls, announcements, farmers, buyers, tomatoFc] = await Promise.all([
      apiFetch('/api/farmer/analytics'),
      apiFetch('/api/market/snapshot'),
      apiFetch('/api/proactive/calls'),
      apiFetch('/api/announcements'),
      apiFetch('/api/farmers'),
      apiFetch('/api/buyers'),
      apiFetch('/api/market/forecast?crop=Tomato'),
    ]);
    state.farmers = farmers;
    state.buyers = buyers;
    const primaryCrop = (state.user?.crop_details || 'Tomato').split(',')[0].trim() || 'Tomato';
    const plantSvg = window.AGRI_ART ? window.AGRI_ART.cropPlant(primaryCrop) : '';

    $('#home-story-trio').innerHTML = `
      <div class="card interactive row" style="gap:14px">
        ${plantSvg}
        <div>
          <span class="pill">${window.tText(state.lang, 'current_crop')}</span>
          <div style="font-size:20px;font-weight:800;margin-top:4px">${primaryCrop}</div>
          <div class="m">${analytics.available_stock_kg} kg · ${analytics.active_products} lots</div>
          <button class="btn sm alt" style="margin-top:8px" onclick="navTo('market')">View →</button>
        </div>
      </div>
      <div class="card interactive row" style="gap:14px">
        <div class="ring" style="--p:${analytics.trust_score}"><span>${analytics.trust_score}</span></div>
        <div>
          <span class="pill sun">${window.tText(state.lang, 'today_earning')}</span>
          <div style="font-size:22px;font-weight:800;color:var(--primary);margin-top:4px">₹${analytics.total_income_inr.toLocaleString()}</div>
          <div class="m">${analytics.trust_tier} · ${analytics.avg_rating}⭐</div>
        </div>
      </div>
      <div class="card interactive" style="display:flex;flex-direction:column;justify-content:space-between">
        <div class="row sp"><span class="pill sky">${window.tText(state.lang, 'nearby_demand')}</span><span class="m" style="font-weight:700">${buyers.length} Buyers</span></div>
        <div style="font-size:17px;font-weight:800;margin-top:6px">${buyers[0]?.name || 'Coimbatore Fresh Mart'}</div>
        <div class="m">${buyers[0]?.district || 'Coimbatore'} · Direct Escrow</div>
        <button class="btn sm" style="margin-top:10px" onclick="navTo('orders')">Match & Negotiate →</button>
      </div>
    `;

    const hist = tomatoFc.history.map(h => h.modal_price);
    const pred = tomatoFc.forecast.map(f => f.predicted_modal);
    const all = [...hist, ...pred];
    const mn = Math.min(...all) - 1.5, mx = Math.max(...all) + 1.5;
    const X = i => 18 + i * (324 / Math.max(1, all.length - 1));
    const Y = v => 96 - ((v - mn) / Math.max(0.1, mx - mn)) * 74;
    const linePts = all.map((v, i) => `${i === 0 ? 'M' : 'L'}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(' ');
    const areaPts = `${linePts} L${X(all.length - 1).toFixed(1)},104 L18,104 Z`;
    $('#home-trend-svg').innerHTML = `
      <defs><linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#81C784" stop-opacity="0.45"/><stop offset="100%" stop-color="#81C784" stop-opacity="0"/></linearGradient></defs>
      <path d="${areaPts}" fill="url(#trendFill)"/>
      <path d="${linePts}" fill="none" stroke="var(--primary)" stroke-width="3" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="0"><animate attributeName="stroke-dashoffset" from="1" to="0" dur="1.2s" fill="freeze"/></path>
      <circle cx="${X(hist.length - 1)}" cy="${Y(hist[hist.length - 1])}" r="5" fill="var(--primary)" stroke="#fff" stroke-width="2"/>
      <text x="18" y="114" fill="var(--mute)" font-size="10">14D History</text>
      <text x="275" y="114" fill="var(--primary)" font-size="10" font-weight="700">7D AI Trend</text>
    `;

    $('#home-prices').innerHTML = snap.slice(0, 3).map(m => `<div class="row sp" style="padding:7px 0;border-bottom:1px solid var(--line)"><b>${m.crop}</b><div class="row"><b>₹${m.current_modal_price}/kg</b><span class="pill ${m.recommended_action.includes('HOLD') ? 'sun' : ''}">${m.recommended_action.includes('HOLD') ? 'HOLD' : 'SELL'}</span></div></div>`).join('');
    $('#home-calls').innerHTML = calls.slice(0, 3).map(c => `<div class="card" style="box-shadow:none;background:var(--bg);padding:12px"><div class="row sp"><b>${c.title}</b><button class="btn sm alt" onclick='talk(${JSON.stringify(c.message_native)}, ${JSON.stringify(c.language)})'>🔊</button></div><p class="m" style="margin-top:4px">${c.message_native}</p></div>`).join('');
    $('#home-announcements').innerHTML = announcements.map(a => `<div class="card" style="box-shadow:none;background:var(--bg);padding:12px"><span class="pill">${a.category}</span><div style="font-weight:700;font-size:13px;margin-top:5px">${a.title}</div><div class="m">${a.body}</div></div>`).join('');
    $('#home-nearby').innerHTML = `<div class="m" style="margin-top:8px">Network: <b>${farmers.length} Farmers</b> · <b>${buyers.length} Buyers</b> <button class="btn sm alt" style="margin-left:6px" onclick="navTo('map')">Map</button></div>`;
    loadSchemes();
  } catch {}
}

window.loadWeather = async () => {
  const dist = state.user?.district || 'Coimbatore';
  const strip = $('#weather-strip-card');
  const chips = $('#weather-summary-chips');
  try {
    const w = await apiFetch(`/api/weather?district=${encodeURIComponent(dist)}`);
    if (!w.current) return (strip.innerHTML = `<p class="m">${w.error || 'Weather offline.'}</p>`);
    const isRain = w.current.rain_mm > 0 || (w.forecast_7d?.[0]?.rain_prob ?? 0) >= 50;
    if (window.AGRI_ART && $('#weather-sky-slot')) $('#weather-sky-slot').innerHTML = window.AGRI_ART.weatherScene(isRain, Math.round(w.current.temperature_c));
    chips.innerHTML = `<span class="pill sun">${w.current.condition} · ${w.current.temperature_c}°C</span><span class="pill sky">Humidity ${w.current.humidity_pct}%</span><span class="pill">Wind ${w.current.wind_kmh} km/h</span><span class="pill">${w.live ? 'Live Open-Meteo' : 'Cached'}</span>`;
    strip.innerHTML = `<div class="row sp wrap"><div><b>Nature's Care Note · ${w.district}</b><p class="m" style="margin-top:4px">${w.farming_advice}</p></div></div><div class="chips" style="margin-top:10px">${(w.forecast_7d || []).slice(0, 7).map(d => `<span class="pill">${d.date.slice(5)}: ${Math.round(d.temp_min)}–${Math.round(d.temp_max)}°C · ${d.rain_prob}% rain</span>`).join('')}</div>`;
  } catch (err) {
    strip.innerHTML = `<p class="m">Weather error: ${err.message}</p>`;
  }
};

window.loadSchemes = async () => {
  const acres = +$('#home-acres').value || 3.5;
  $('#home-acres-lbl').textContent = acres;
  try {
    const res = await apiFetch('/api/schemes/check', { method: 'POST', body: JSON.stringify({ land_acres: acres, has_irrigation: true, crop: 'Tomato', trust_score: 97 }) });
    $('#home-schemes').innerHTML = res.slice(0, 4).map(s => `<div class="card" style="box-shadow:none;background:var(--bg);padding:12px;border-left:4px solid ${s.eligible ? 'var(--primary)' : 'var(--error)'}"><div class="row sp"><b>${s.name}</b><span class="pill ${s.eligible ? '' : 'bad'}">${s.eligible ? 'Eligible' : 'Ineligible'}</span></div><p class="m" style="margin-top:4px">${s.benefit_summary}</p></div>`).join('');
  } catch {}
};

window.triggerProactive = async () => {
  const obj = getLangObj(state.lang);
  const created = await apiFetch('/api/proactive/trigger', { method: 'POST', body: JSON.stringify({ farmer_id: 1, trigger_type: 'WEATHER_ALERT', language: obj.apiName }) });
  talk(created.message_native, created.language);
  loadDashboardData();
};

/* ===== NOTIFICATIONS & GLOBAL SEARCH ===== */
async function loadNotifications() {
  try {
    const res = await apiFetch('/api/notifications');
    $('#notif-badge').textContent = res.unread_count;
    return res.items;
  } catch { return []; }
}

window.toggleNotifications = async () => {
  const items = await loadNotifications();
  showModal(`<div class="row sp" style="margin-bottom:12px"><b>Notifications</b><div class="row" style="gap:6px"><button class="btn sm alt" onclick="markAllNotifsRead()">Mark all read</button><button class="btn sm alt" onclick="closeModal()">✕</button></div></div><div style="display:grid;gap:8px">${items.length ? items.map(n => `<div class="card" style="box-shadow:none;background:${n.is_read ? 'var(--bg)' : 'var(--soft)'}"><div class="row sp"><span class="pill">${n.category}</span><span class="m" style="font-size:11px">${n.created_at.slice(0, 16)}</span></div><b style="display:block;margin-top:4px">${n.title}</b><p class="m">${n.body}</p></div>`).join('') : '<p class="m">All caught up.</p>'}</div>`);
};

window.markAllNotifsRead = async () => {
  await apiFetch('/api/notifications/read-all', { method: 'POST' });
  await loadNotifications();
  closeModal();
};

let searchTimer = null;
window.onGlobalSearch = q => {
  clearTimeout(searchTimer);
  const pop = $('#search-pop');
  if (!q.trim()) return pop.classList.add('hide');
  searchTimer = setTimeout(async () => {
    try {
      const res = await apiFetch(`/api/search?q=${encodeURIComponent(q.trim())}`);
      const sections = [];
      if (res.products.length) sections.push(`<b>Products</b>` + res.products.map(p => `<div class="row sp" style="padding:6px 0;cursor:pointer" onclick="navTo('market');$('#search-pop').classList.add('hide')"><span>${p.crop} (${p.district})</span><b>₹${p.asking_price}/kg</b></div>`).join(''));
      if (res.farmers.length) sections.push(`<b>Farmers</b>` + res.farmers.map(f => `<div class="row sp" style="padding:6px 0;cursor:pointer" onclick="navTo('map');$('#search-pop').classList.add('hide')"><span>${f.name} · ${f.district}</span><span class="pill">${f.trust_score}</span></div>`).join(''));
      if (res.schemes.length) sections.push(`<b>Schemes</b>` + res.schemes.map(s => `<div style="padding:5px 0;cursor:pointer" onclick="navTo('home');$('#search-pop').classList.add('hide')"><b>${s.name}</b></div>`).join(''));
      if (res.diseases.length) sections.push(`<b>Diseases</b>` + res.diseases.map(d => `<div style="padding:5px 0;cursor:pointer" onclick="navTo('ai');$('#search-pop').classList.add('hide')"><b>${d.name}</b></div>`).join(''));
      if (res.market_prices.length) sections.push(`<b>Market Prices</b>` + res.market_prices.slice(0, 3).map(m => `<div class="row sp" style="padding:5px 0"><span>${m.crop} · ${m.district}</span><b>₹${m.modal_price}/kg</b></div>`).join(''));
      pop.innerHTML = sections.length ? sections.join('<hr style="border:0;border-top:1px solid var(--line);margin:6px 0">') : '<p class="m">No matches found.</p>';
      pop.classList.remove('hide');
    } catch {}
  }, 200);
};

/* ===== BOOTSTRAP ===== */
async function boot() {
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  }
  applyTimeOfDay();
  applyTheme(state.dark);
  hydrateArtworkAndLangControls();
  window.selectLanguage(state.lang);
  updateOfflineBadge();

  try { state.publicConfig = await apiFetch('/api/config/public'); } catch {}
  initFirebaseClientIfEnabled();

  let authenticated = false;
  if (state.token) {
    try {
      const me = await apiFetch('/api/auth/me');
      state.user = me.user;
      authenticated = true;
    } catch {
      state.token = '';
      localStorage.removeItem('uzl_jwt');
      sessionStorage.removeItem('uzl_jwt');
    }
  }

  setTimeout(() => {
    const splash = $('#intro-splash');
    if (splash) {
      splash.classList.add('fade-out');
      setTimeout(() => splash.remove(), 750);
    }
    if (authenticated) {
      enterDashboard();
    } else if (!localStorage.getItem('uzl_lang_chosen')) {
      $('#lang-gate').classList.remove('hide');
    } else {
      $('#auth-view').classList.remove('hide');
    }
  }, 2800);
}

boot();
