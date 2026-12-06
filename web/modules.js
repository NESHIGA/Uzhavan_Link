/* Uzhavan Link Feature Modules: Marketplace CRUD, Orders/Invoices/Payments, Realtime Chat, AI/Disease/Forecast, Map, Profile, IVR */

/* ===== 1. MARKETPLACE CRUD ===== */
let mktTimer = null;
window.debouncedMarketSearch = () => {
  clearTimeout(mktTimer);
  mktTimer = setTimeout(() => window.loadMarketplace(1), 180);
};

window.loadMarketplace = async (page = 1) => {
  state.marketPage = page;
  const q = $('#mkt-q')?.value || '';
  const cat = $('#mkt-cat')?.value || 'all';
  const dist = $('#mkt-dist')?.value || 'all';
  const sort = $('#mkt-sort')?.value || 'newest';
  try {
    const res = await apiFetch(
      `/api/products?q=${encodeURIComponent(q)}&category=${encodeURIComponent(cat)}&district=${encodeURIComponent(dist)}&sort=${encodeURIComponent(sort)}&page=${page}&page_size=6`
    );
    const grid = $('#market-grid');
    if (!res.items.length) {
      grid.innerHTML = `<div class="card"><p class="m">No matching products found. Try clearing filters or add a product.</p></div>`;
    } else {
      grid.innerHTML = res.items
        .map(p => `
          <article class="card interactive">
            ${p.image_url ? `<img src="${p.image_url}" alt="${p.crop}" class="prod-img">` : `<div class="prod-img" aria-hidden="true">${window.AGRI_ART ? window.AGRI_ART.cropPlant(p.crop) : ''}</div>`}
            <div class="row sp">
              <b>${p.crop} (${p.variety})</b>
              <button class="btn sm alt" onclick="toggleWishlist(${p.id})" aria-label="Wishlist">${p.wishlisted ? '❤️' : '🤍'}</button>
            </div>
            <div class="m" style="margin-top:3px">${p.farmer_name} · ${p.district} · Trust ${p.trust_score}</div>
            <div class="row sp" style="margin:8px 0">
              <b style="font-size:18px;color:var(--primary)">₹${p.asking_price}/kg</b>
              <span class="pill">Grade ${p.grade} · ${p.remaining_kg} kg</span>
            </div>
            <div class="row wrap" style="gap:6px">
              <button class="btn sm" style="flex:1" onclick='openProductDetail(${JSON.stringify(p)})'>View & Order</button>
              <button class="btn sm alt" onclick='openEditProductModal(${JSON.stringify(p)})' aria-label="Edit">✏️</button>
              <button class="btn sm alt" onclick="deleteProduct(${p.id})" aria-label="Delete">🗑️</button>
            </div>
          </article>
        `)
        .join('');
    }
    $('#market-pager').innerHTML = `
      <span class="m">Page ${res.page} of ${res.total_pages} (${res.total} listings)</span>
      <div class="row" style="gap:6px">
        <button class="btn sm alt" ${res.page <= 1 ? 'disabled' : ''} onclick="loadMarketplace(${res.page - 1})">← Prev</button>
        <button class="btn sm alt" ${res.page >= res.total_pages ? 'disabled' : ''} onclick="loadMarketplace(${res.page + 1})">Next →</button>
      </div>
    `;
  } catch {}
};

window.toggleWishlist = async id => {
  await apiFetch(`/api/wishlist/${id}`, { method: 'POST' });
  loadMarketplace(state.marketPage);
};

window.openAddProductModal = () => {
  showModal(`
    <div class="row sp" style="margin-bottom:10px"><b>➕ Add Farm Product</b><button class="btn sm alt" onclick="closeModal()">✕</button></div>
    <form style="display:grid;gap:10px" onsubmit="return submitNewProduct(event)">
      <div class="grid-2" style="gap:8px">
        <div><label class="m">Crop Name</label><input class="qi" id="np-crop" placeholder="Tomato" required></div>
        <div><label class="m">Variety</label><input class="qi" id="np-var" value="Nadu Fresh"></div>
      </div>
      <div class="grid-2" style="gap:8px">
        <div><label class="m">Quantity (kg)</label><input class="qi" id="np-qty" type="number" min="1" value="250" required></div>
        <div><label class="m">Price (₹/kg)</label><input class="qi" id="np-price" type="number" step="0.5" min="1" value="24" required></div>
      </div>
      <div class="grid-2" style="gap:8px">
        <div><label class="m">Category</label><select class="qi" id="np-cat"><option>Vegetables</option><option>Spices</option><option>Fruits</option><option>Grains</option></select></div>
        <div><label class="m">Grade</label><select class="qi" id="np-grade"><option value="A">Grade A</option><option value="B">Grade B</option><option value="C">Grade C</option></select></div>
      </div>
      <div><label class="m">District</label><input class="qi" id="np-dist" value="${state.user?.district || 'Coimbatore'}"></div>
      <div><label class="m">Product Image</label><input class="qi" id="np-img" type="file" accept="image/*"></div>
      <div><label class="m">Description</label><textarea class="qi" id="np-desc" rows="2" placeholder="Freshly harvested organic produce..."></textarea></div>
      <button type="submit" class="btn">Publish Product</button>
    </form>
  `);
};

window.submitNewProduct = async e => {
  e.preventDefault();
  const fd = new FormData();
  fd.append('crop', $('#np-crop').value);
  fd.append('variety', $('#np-var').value);
  fd.append('quantity_kg', $('#np-qty').value);
  fd.append('asking_price', $('#np-price').value);
  fd.append('category', $('#np-cat').value);
  fd.append('grade', $('#np-grade').value);
  fd.append('district', $('#np-dist').value);
  fd.append('description', $('#np-desc').value);
  const file = $('#np-img').files?.[0];
  if (file) fd.append('file', file);
  await apiFetch('/api/products', { method: 'POST', body: fd });
  closeModal();
  loadMarketplace(1);
  return false;
};

window.openEditProductModal = p => {
  showModal(`
    <div class="row sp" style="margin-bottom:10px"><b>✏️ Edit ${p.crop}</b><button class="btn sm alt" onclick="closeModal()">✕</button></div>
    <form style="display:grid;gap:10px" onsubmit="return submitEditProduct(event, ${p.id})">
      <div class="grid-2" style="gap:8px">
        <div><label class="m">Crop</label><input class="qi" id="ep-crop" value="${p.crop}" required></div>
        <div><label class="m">Variety</label><input class="qi" id="ep-var" value="${p.variety}"></div>
      </div>
      <div class="grid-2" style="gap:8px">
        <div><label class="m">Quantity (kg)</label><input class="qi" id="ep-qty" type="number" value="${p.remaining_kg}" required></div>
        <div><label class="m">Price (₹/kg)</label><input class="qi" id="ep-price" type="number" step="0.5" value="${p.asking_price}" required></div>
      </div>
      <div><label class="m">District</label><input class="qi" id="ep-dist" value="${p.district}"></div>
      <button type="submit" class="btn">Save Changes</button>
    </form>
  `);
};

window.submitEditProduct = async (e, id) => {
  e.preventDefault();
  await apiFetch(`/api/products/${id}`, {
    method: 'PUT',
    body: JSON.stringify({
      crop: $('#ep-crop').value,
      variety: $('#ep-var').value,
      quantity_kg: +$('#ep-qty').value,
      asking_price: +$('#ep-price').value,
      district: $('#ep-dist').value,
    }),
  });
  closeModal();
  loadMarketplace(state.marketPage);
  return false;
};

window.deleteProduct = async id => {
  await apiFetch(`/api/products/${id}`, { method: 'DELETE' });
  loadMarketplace(state.marketPage);
};

window.openProductDetail = p => {
  showModal(`
    <div class="row sp" style="margin-bottom:10px"><b>${p.crop} · ${p.variety}</b><button class="btn sm alt" onclick="closeModal()">✕</button></div>
    ${p.image_url ? `<img src="${p.image_url}" alt="${p.crop}" class="prod-img" style="height:180px">` : ''}
    <div class="row sp"><span class="pill">Grade ${p.grade}</span><span class="pill">Trust ${p.trust_score}/100</span></div>
    <p class="m" style="margin:8px 0">${p.description || `Harvested by ${p.farmer_name} in ${p.village}, ${p.district}.`}</p>
    <div class="card" style="background:var(--soft);box-shadow:none">
      <div class="row sp"><span>Asking Price</span><b>₹${p.asking_price}/kg</b></div>
      <div class="row sp" style="margin-top:4px"><span>Mandi Fair Range</span><span>₹${p.fair_price_min}–₹${p.fair_price_max}/kg</span></div>
      <div class="row sp" style="margin-top:4px"><span>Available Stock</span><b>${p.remaining_kg} kg</b></div>
    </div>
    <div class="row" style="margin-top:10px;gap:8px">
      <input class="qi" id="ord-qty" type="number" min="10" max="${p.remaining_kg}" value="${Math.min(100, p.remaining_kg)}" style="width:110px">
      <button class="btn" style="flex:1" onclick='placeOrderFromProduct(${JSON.stringify(p)})'>🔒 Place Escrow Order</button>
    </div>
    <button class="btn alt full" style="margin-top:8px" onclick="closeModal();navTo('chat')">💬 Chat with Farmer</button>
  `);
};

window.placeOrderFromProduct = async p => {
  const qty = Math.min(p.remaining_kg, Math.max(1, +$('#ord-qty').value || 50));
  await apiFetch('/api/orders', {
    method: 'POST',
    body: JSON.stringify({
      buyer_id: 1,
      crop: p.crop,
      agreed_price_per_kg: p.asking_price,
      items: [{ listing_id: p.id, farmer_id: p.farmer_id, farmer_name: p.farmer_name, district: p.district, allocated_kg: qty, trust_score: p.trust_score }],
      transport_km: 24,
    }),
  });
  closeModal();
  navTo('orders');
};

/* ===== 2. ORDERS, AGGREGATOR, NEGOTIATION, INVOICES & PAYMENTS ===== */
window.loadOrdersTab = async () => {
  const [orders, payments] = await Promise.all([apiFetch('/api/orders'), apiFetch('/api/payments')]);
  state.orders = orders;
  evalNegotiation($('#neg-slider').value);

  const stages = ['ESCROW_FUNDED', 'INSPECTION_PASSED', 'IN_TRANSIT', 'DELIVERED', 'UPI_RELEASED'];
  const labels = ['Accepted', 'QC Pass', 'Transit', 'Delivered', 'UPI Paid'];

  $('#orders-container').innerHTML = orders
    .map(o => {
      const idx = stages.indexOf(o.escrow_status);
      const cancelled = o.escrow_status === 'CANCELLED' || o.escrow_status === 'REJECTED';
      return `
        <div class="card">
          <div class="row sp wrap">
            <div>
              <b>${o.batch_code} · ${o.crop} (${o.total_quantity_kg} kg)</b>
              <div class="m">${o.buyer_name} · ₹${o.total_amount.toLocaleString()} @ ₹${o.agreed_price_per_kg}/kg</div>
            </div>
            <span class="pill ${cancelled ? 'bad' : ''}">${o.escrow_status}</span>
          </div>
          ${!cancelled ? `<div class="escrow-bar">${labels.map((lb, i) => `<span class="${i <= idx ? 'done' : ''}">${lb}</span>`).join('')}</div>` : ''}
          <div class="row wrap" style="gap:6px;margin-top:8px">
            <button class="btn sm alt" onclick='openQrModal(${JSON.stringify(o)})'>📱 QR Passport</button>
            <button class="btn sm alt" onclick="openInvoiceModal(${o.id})">🧾 Invoice</button>
            ${!cancelled && o.escrow_status !== 'UPI_RELEASED' ? `<button class="btn sm" onclick="advanceOrderStage(${o.id}, '${o.escrow_status}')">Next Milestone →</button>` : ''}
            ${o.escrow_status === 'ESCROW_FUNDED' ? `<button class="btn sm alt" onclick="transitionOrder(${o.id}, 'CANCEL')">Cancel</button>` : ''}
            ${o.escrow_status === 'UPI_RELEASED' ? `<button class="btn sm y" onclick="openRateModal(${o.id}, ${o.items[0]?.farmer_id || 1})">⭐ Rate Farmer</button>` : ''}
          </div>
        </div>
      `;
    })
    .join('');

  $('#payments-container').innerHTML = payments
    .map(p => `<div class="card" style="box-shadow:none"><div class="row sp"><b>${p.batch_code}</b><span class="pill">${p.status}</span></div><div class="m" style="margin-top:4px">${p.buyer_name || 'Buyer'} · <b>₹${p.amount.toLocaleString()}</b> · ${p.method}</div><div class="m" style="font-size:11px">Ref: ${p.transaction_ref}</div></div>`)
    .join('');
};

window.advanceOrderStage = async (id, curStatus) => {
  const nextAction = {
    ESCROW_FUNDED: 'INSPECT',
    INSPECTION_PASSED: 'TRANSIT',
    IN_TRANSIT: 'DELIVER',
    DELIVERED: 'RELEASE_PAYMENT',
  }[curStatus] || 'INSPECT';
  await transitionOrder(id, nextAction);
};

window.transitionOrder = async (id, action) => {
  await apiFetch(`/api/orders/${id}/status`, {
    method: 'POST',
    body: JSON.stringify({ action, reason: action === 'CANCEL' ? 'Cancelled by user' : '' }),
  });
  loadOrdersTab();
};

window.openInvoiceModal = async id => {
  const inv = await apiFetch(`/api/orders/${id}/invoice`);
  showModal(`
    <div class="row sp" style="margin-bottom:10px"><b>🧾 ${inv.invoice_number}</b><button class="btn sm alt" onclick="closeModal()">✕</button></div>
    <div class="card" style="box-shadow:none;background:var(--soft)">
      <div class="row sp"><span>Buyer</span><b>${inv.buyer_name} (${inv.buyer_district})</b></div>
      <div class="row sp" style="margin-top:4px"><span>Crop & Qty</span><b>${inv.crop} · ${inv.quantity_kg} kg</b></div>
      <div class="row sp" style="margin-top:4px"><span>Unit Price</span><b>₹${inv.unit_price_inr}/kg</b></div>
      <div class="row sp" style="margin-top:4px"><span>Produce Subtotal</span><b>₹${inv.subtotal_inr.toLocaleString()}</b></div>
      <div class="row sp" style="margin-top:4px"><span>Logistics Est.</span><b>₹${inv.logistics_estimate_inr.toLocaleString()}</b></div>
      <div class="row sp" style="margin-top:4px"><span>AgriOS Fee</span><b>₹0 (Direct)</b></div>
      <hr style="border:0;border-top:1px solid var(--line);margin:8px 0">
      <div class="row sp"><b style="font-size:16px">Grand Total</b><b style="font-size:18px;color:var(--primary)">₹${inv.grand_total_inr.toLocaleString()}</b></div>
    </div>
    <div class="m" style="margin-top:8px">Payment Ref: <b>${inv.transaction_ref}</b> (${inv.payment_status})</div>
    <button class="btn full" style="margin-top:10px" onclick="window.print()">🖨️ Print Invoice</button>
  `);
};

window.openQrModal = o => {
  const svg = window.renderQrSvg ? window.renderQrSvg(JSON.stringify({ batch: o.batch_code, crop: o.crop, kg: o.total_quantity_kg, status: o.escrow_status }), 176, '#1E7E34') : '';
  showModal(`
    <div class="row sp"><b>📱 Farm-to-Fork QR Passport</b><button class="btn sm alt" onclick="closeModal()">✕</button></div>
    <div style="text-align:center;margin-top:8px"><span class="pill">${o.batch_code}</span><div class="m">${o.crop} · ${o.total_quantity_kg} kg</div></div>
    <div style="display:flex;justify-content:center;padding:12px;background:#fff;border-radius:16px;margin:10px 0">${svg}</div>
    ${(o.items || []).map(it => `<div class="card" style="box-shadow:none;background:var(--soft);padding:8px;margin-bottom:6px"><div class="row sp"><b>${it.farmer_name}</b><span class="pill">Trust ${it.trust_score}</span></div><div class="m">${it.district} · ${it.qty_kg} kg</div></div>`).join('')}
  `);
};

window.openRateModal = (orderId, farmerId) => {
  showModal(`
    <div class="row sp" style="margin-bottom:10px"><b>⭐ Rate Farmer Delivery</b><button class="btn sm alt" onclick="closeModal()">✕</button></div>
    <form style="display:grid;gap:10px" onsubmit="return submitRating(event, ${orderId}, ${farmerId})">
      <select class="qi" id="rate-stars"><option value="5">⭐⭐⭐⭐⭐ (5/5 Excellent)</option><option value="4">⭐⭐⭐⭐ (4/5 Good)</option><option value="3">⭐⭐⭐ (3/5 Fair)</option></select>
      <textarea class="qi" id="rate-review" rows="2" placeholder="Fresh quality and on-time delivery..."></textarea>
      <button type="submit" class="btn">Submit Rating & Update Trust Score</button>
    </form>
  `);
};

window.submitRating = async (e, orderId, farmerId) => {
  e.preventDefault();
  await apiFetch('/api/ratings', {
    method: 'POST',
    body: JSON.stringify({ order_id: orderId, farmer_id: farmerId, stars: +$('#rate-stars').value, review: $('#rate-review').value }),
  });
  closeModal();
  loadDashboardData();
  return false;
};

let lastAgg = null;
window.runAggregator = async () => {
  const res = await apiFetch('/api/procurement/match', {
    method: 'POST',
    body: JSON.stringify({ crop: $('#agg-crop').value, target_qty_kg: +$('#agg-qty').value || 500, buyer_id: 1, min_grade: 'B' }),
  });
  lastAgg = res;
  $('#agg-output').innerHTML = res.selected_farms.length
    ? `<div class="m">Matched <b>${res.allocated_qty_kg} kg</b> (${res.fulfillment_pct}%) across <b>${res.farms_combined}</b> farms @ ₹${res.blended_price_per_kg}/kg</div>
       <div class="chips">${res.selected_farms.map(f => `<span class="pill">${f.farmer_name.split(' ')[0]} · ${f.allocated_kg}kg (${f.distance_km}km)</span>`).join('')}</div>
       <button class="btn y sm full" onclick="lockAggOrder()">🔒 Lock Aggregated Escrow Order</button>`
    : '<p class="m">No matching stock available.</p>';
};

window.lockAggOrder = async () => {
  if (!lastAgg || !lastAgg.selected_farms.length) return;
  await apiFetch('/api/orders', {
    method: 'POST',
    body: JSON.stringify({ buyer_id: 1, crop: lastAgg.crop, agreed_price_per_kg: lastAgg.blended_price_per_kg, items: lastAgg.selected_farms, transport_km: lastAgg.max_route_distance_km || 25 }),
  });
  loadOrdersTab();
};

window.evalNegotiation = async val => {
  $('#neg-price-lbl').textContent = `₹${Number(val).toFixed(1)}`;
  try {
    const ev = await apiFetch('/api/negotiation/evaluate', {
      method: 'POST',
      body: JSON.stringify({ crop: $('#agg-crop')?.value || 'Tomato', grade: 'A', offered_price: +val, distance_km: 20, quantity_kg: 250 }),
    });
    $('#neg-output').innerHTML = `
      <div class="row sp m" style="font-size:11px"><span>Floor ₹${ev.mandi_range.min}</span><span>Fair Mid ₹${ev.mandi_range.fair_mid}</span><span>Ceiling ₹${ev.mandi_range.max}</span></div>
      <div style="font-weight:700;font-size:13px;margin-top:4px;color:${ev.verdict === 'EXPLOITATIVE_LOW' ? 'var(--error)' : 'var(--primary)'}">${ev.verdict_label}</div>
      <p class="m">${ev.reasoning}</p>
    `;
  } catch {}
};

/* ===== 3. REALTIME WEBSOCKET CHAT ===== */
window.initChatWebSocket = () => {
  if (!state.user || state.chatWs) return;
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  try {
    const ws = new WebSocket(`${proto}://${location.host}/ws/chat/${state.user.id}`);
    ws.onmessage = ev => {
      const msg = JSON.parse(ev.data);
      if (msg.type === 'message' && state.activePeerId === msg.data.sender_id) {
        openPeerChat(state.activePeerId);
      } else if (msg.type === 'typing' && state.activePeerId === msg.from_id) {
        $('#chat-typing').textContent = msg.is_typing ? 'Typing...' : '';
      } else if (msg.type === 'seen' && state.activePeerId === msg.by_id) {
        openPeerChat(state.activePeerId);
      }
    };
    state.chatWs = ws;
  } catch {}
};

window.loadChatTab = async () => {
  const peers = await apiFetch('/api/chats/conversations');
  $('#chat-peers').innerHTML = peers
    .map(p => `
      <button class="card" style="text-align:left;cursor:pointer;box-shadow:none;background:${state.activePeerId === p.peer_id ? 'var(--soft)' : 'var(--surface)'}" onclick="openPeerChat(${p.peer_id}, '${p.peer_name.replace(/'/g, '')}')">
        <div class="row sp"><b>${p.peer_name}</b>${p.unread_count ? `<span class="badge">${p.unread_count}</span>` : ''}</div>
        <div class="m" style="font-size:11px">${p.peer_role} · ${p.district}</div>
        <div class="m" style="font-size:12px;margin-top:3px">${p.last_message}</div>
      </button>
    `)
    .join('');
  if (!state.activePeerId && peers[0]) openPeerChat(peers[0].peer_id, peers[0].peer_name);
};

window.openPeerChat = async (peerId, peerName) => {
  state.activePeerId = peerId;
  if (peerName) $('#chat-active-peer').textContent = peerName;
  const msgs = await apiFetch(`/api/chats/${peerId}`);
  const myId = state.user?.id || 1;
  const box = $('#chat-messages');
  box.innerHTML = msgs
    .map(m => {
      const me = m.sender_id === myId;
      return `<div class="bubble ${me ? 'me' : 'them'}">${m.image_url ? `<img src="${m.image_url}" alt="Shared" style="max-width:180px;border-radius:10px;display:block;margin-bottom:4px">` : ''}${m.message}<div style="font-size:10px;opacity:0.75;margin-top:2px;text-align:right">${m.created_at.slice(11, 16)} ${me ? (m.seen ? '✓✓' : '✓') : ''}</div></div>`;
    })
    .join('');
  box.scrollTop = box.scrollHeight;
};

window.sendChatText = async () => {
  const inp = $('#chat-input');
  if (!inp.value.trim() || !state.activePeerId) return;
  await apiFetch('/api/chats/send', { method: 'POST', body: JSON.stringify({ receiver_id: state.activePeerId, message: inp.value.trim() }) });
  inp.value = '';
  openPeerChat(state.activePeerId);
};

window.sendChatImage = async file => {
  if (!file || !state.activePeerId) return;
  const fd = new FormData();
  fd.append('file', file);
  const up = await apiFetch('/api/chats/upload-image', { method: 'POST', body: fd });
  await apiFetch('/api/chats/send', { method: 'POST', body: JSON.stringify({ receiver_id: state.activePeerId, message: 'Shared photo', image_url: up.image_url }) });
  openPeerChat(state.activePeerId);
};

window.sendTypingSignal = () => {
  if (state.chatWs && state.chatWs.readyState === 1 && state.activePeerId) {
    state.chatWs.send(JSON.stringify({ type: 'typing', to_id: state.activePeerId, is_typing: true }));
  }
};

/* ===== 4. AI ASSISTANT, DISEASE CV & FORECAST ===== */
window.loadAiTab = async () => {
  window.setThulirMood('idle', 'Idle · Ready to listen 🌱');
  loadForecast('Tomato');
  const hist = await apiFetch('/api/companion/history');
  const box = $('#ai-chat-box');
  box.innerHTML = hist.length
    ? [...hist].reverse().map(h => `<div class="bubble me">${h.user_message}</div><div class="bubble them"><b>${h.intent}</b><br>${h.assistant_reply}</div>`).join('')
    : `<div class="bubble them">${window.tText(state.lang, 'thulir_intro')}</div>`;
  box.scrollTop = box.scrollHeight;
};

window.askAi = async preset => {
  const inp = $('#ai-input');
  const msg = (preset || inp.value).trim();
  if (!msg) return;
  if (!preset) inp.value = '';
  const lang = $('#ai-lang').value || 'English';
  const box = $('#ai-chat-box');
  box.innerHTML += `<div class="bubble me">${msg}</div>`;
  window.setThulirMood('thinking', 'Thinking...');
  try {
    const res = await apiFetch('/api/companion/chat', { method: 'POST', body: JSON.stringify({ message: msg, language: lang }) });
    box.innerHTML += `<div class="bubble them"><b>${res.intent}</b><br>${res.reply}</div>`;
    box.scrollTop = box.scrollHeight;
    window.setThulirMood('smiling', 'Answered 🌱');
    talk(res.reply, lang);
  } catch (err) {
    window.setThulirMood('idle', 'Idle');
    box.innerHTML += `<div class="bubble them">${err.message}</div>`;
  }
};

window.voiceAskAi = () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    window.setThulirMood('smiling', 'Type below or use Chrome/Edge mic');
    return;
  }
  const obj = (window.UZHAVAN_LANGS || []).find(l => l.apiName === $('#ai-lang').value) || { bcp: 'en-IN' };
  const rec = new SR();
  rec.lang = obj.bcp;
  window.setThulirMood('listening', 'Listening to your voice...');
  rec.onresult = e => {
    const t = e.results?.[0]?.[0]?.transcript;
    if (t) askAi(t);
  };
  rec.onerror = () => window.setThulirMood('idle');
  rec.onend = () => {};
  rec.start();
};

window.analyzeDiseaseFile = async file => {
  if (!file) return;
  const fd = new FormData();
  fd.append('file', file);
  fd.append('crop', 'Tomato');
  const res = await apiFetch('/api/disease/diagnose-image', { method: 'POST', body: fd });
  renderDiseaseResult(res);
};

window.testSampleLeaf = variant => {
  const c = document.createElement('canvas');
  c.width = c.height = 160;
  const x = c.getContext('2d');
  x.fillStyle = variant === 'chlorosis' ? '#C7B83C' : '#2E7D32';
  x.fillRect(0, 0, 160, 160);
  if (variant === 'early_blight') {
    for (let i = 0; i < 28; i++) { x.fillStyle = '#4E342E'; x.beginPath(); x.arc(20 + ((i * 29) % 120), 20 + ((i * 37) % 120), 9, 0, Math.PI * 2); x.fill(); }
  } else if (variant === 'chlorosis') {
    for (let i = 0; i < 16; i++) { x.fillStyle = '#E5C63B'; x.beginPath(); x.arc(20 + ((i * 31) % 120), 20 + ((i * 41) % 120), 10, 0, Math.PI * 2); x.fill(); }
  }
  c.toBlob(blob => blob && analyzeDiseaseFile(new File([blob], 'sample.png', { type: 'image/png' })), 'image/png');
};

window.analyzeDiseaseVoice = async () => {
  const txt = $('#dx-voice-in').value.trim();
  if (!txt) return;
  const res = await apiFetch('/api/disease/diagnose-voice', { method: 'POST', body: JSON.stringify({ symptoms_text: txt, crop: 'Tomato', language: $('#ai-lang').value }) });
  renderDiseaseResult(res);
};

function renderDiseaseResult(d) {
  const box = $('#dx-result');
  box.classList.remove('hide');
  box.innerHTML = `
    <div class="row sp"><b>${d.disease}</b><span class="pill">${d.confidence}% · ${d.severity}</span></div>
    <p class="m" style="margin-top:6px">${d.description || d.symptoms}</p>
    <p style="font-size:12px;margin-top:6px">🌿 <b>Organic:</b> ${d.organic_treatment}</p>
    <p style="font-size:12px;margin-top:4px">🧪 <b>Chemical:</b> ${d.chemical_treatment}</p>
    <p style="font-size:12px;margin-top:4px">🛡️ <b>Prevention:</b> ${d.prevention_tips || 'Maintain weekly scouting & drip irrigation.'}</p>
  `;
}

window.loadForecast = async (crop, btn) => {
  if (btn) {
    $$('#forecast-crops .chip').forEach(c => c.classList.remove('on'));
    btn.classList.add('on');
  }
  const fc = await apiFetch(`/api/market/live?crop=${encodeURIComponent(crop)}`);
  const hist = fc.history.map(h => h.modal_price);
  const pred = fc.forecast.map(f => f.predicted_modal);
  const all = [...hist, ...pred];
  const mn = Math.min(...all) - 2, mx = Math.max(...all) + 2;
  const X = i => 40 + i * (570 / Math.max(1, all.length - 1));
  const Y = v => 170 - ((v - mn) / Math.max(0.1, mx - mn)) * 140;
  const pts = hist.map((v, i) => `${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(' ');
  const fp = [hist[hist.length - 1], ...pred].map((v, i) => `${X(hist.length - 1 + i).toFixed(1)},${Y(v).toFixed(1)}`).join(' ');
  $('#forecast-svg').innerHTML = `
    <line x1="40" y1="170" x2="610" y2="170" stroke="var(--line)"/>
    <text x="4" y="${Y(mx - 1)}" fill="var(--mute)" font-size="11">₹${Math.round(mx - 1)}</text>
    <text x="4" y="${Y(mn + 1)}" fill="var(--mute)" font-size="11">₹${Math.round(mn + 1)}</text>
    <polyline fill="none" stroke="var(--primary)" stroke-width="3" points="${pts}"/>
    <polyline fill="none" stroke="#FBC02D" stroke-width="3" stroke-dasharray="6 4" points="${fp}"/>
    <circle cx="${X(hist.length - 1)}" cy="${Y(hist[hist.length - 1])}" r="5" fill="var(--primary)"/>
    <text x="${X(hist.length - 1) - 16}" y="190" fill="var(--mute)" font-size="11">Today</text>
  `;
  $('#forecast-adv').innerHTML = `<b>${fc.recommended_action}</b> · ${fc.advisory_reason} (${fc.agmarknet_live ? 'AGMARKNET Live' : 'DB Benchmark'})`;
};

/* ===== 5. MAP (GOOGLE MAPS IF CONFIGURED, ELSE REAL HAVERSINE CORRIDOR VIEW) ===== */
window.loadMapTab = async () => {
  const box = $('#map-panel');
  const [farmers, buyers] = await Promise.all([apiFetch('/api/farmers'), apiFetch('/api/buyers')]);
  if (state.publicConfig.google_maps_enabled && state.publicConfig.google_maps_api_key) {
    box.innerHTML = `<div id="gmap-canvas" style="width:100%;height:420px;border-radius:16px"></div>`;
    if (!window.google?.maps) {
      await loadScript(`https://maps.googleapis.com/maps/api/js?key=${state.publicConfig.google_maps_api_key}`);
    }
    const map = new window.google.maps.Map($('#gmap-canvas'), { center: { lat: 11.0, lng: 77.2 }, zoom: 8 });
    farmers.forEach(f => new window.google.maps.Marker({ position: { lat: f.lat, lng: f.lng }, map, title: `${f.name} (${f.trust_score})` }));
    buyers.forEach(b => new window.google.maps.Marker({ position: { lat: b.lat, lng: b.lng }, map, title: b.name }));
    return;
  }

  box.innerHTML = `
    <div class="card" style="background:var(--soft);box-shadow:none;margin-bottom:12px">
      <b>Google Maps Integration Ready</b>
      <p class="m" style="margin-top:4px">Set <code>GOOGLE_MAPS_API_KEY</code> in <code>.env</code> to render interactive Google Maps & turn-by-turn route navigation automatically.</p>
    </div>
    <div class="grid-2">
      <div>
        <b>🌾 Verified Farmer Coordinates</b>
        ${farmers.map(f => `<div class="card" style="box-shadow:none;margin-top:8px"><div class="row sp"><b>${f.name}</b><span class="pill">${f.trust_score}/100</span></div><div class="m">${f.village}, ${f.district} · ${f.lat.toFixed(3)}°N, ${f.lng.toFixed(3)}°E</div></div>`).join('')}
      </div>
      <div>
        <b>🏢 Verified Bulk Buyer Hubs</b>
        ${buyers.map(b => `<div class="card" style="box-shadow:none;margin-top:8px"><div class="row sp"><b>${b.name}</b><span class="pill warn">${b.category}</span></div><div class="m">${b.district}, ${b.state} · ${b.lat.toFixed(3)}°N, ${b.lng.toFixed(3)}°E</div></div>`).join('')}
      </div>
    </div>
  `;
};

/* ===== 6. PROFILE CRUD & SETTINGS ===== */
window.loadProfileTab = async () => {
  try {
    const u = await apiFetch('/api/profile');
    state.user = u;
    $('#prof-role-badge').textContent = u.role.toUpperCase();
    $('#prof-avatar').src = u.photo_url || 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80"><rect width="80" height="80" fill="#E8F3E6"/><text x="50%" y="56%" font-size="34" text-anchor="middle">🌱</text></svg>');
    $('#prof-name').value = u.name || '';
    $('#prof-phone').value = u.phone || '';
    $('#prof-email').value = u.email || '';
    $('#prof-village').value = u.village || '';
    $('#prof-district').value = u.district || '';
    $('#prof-state').value = u.state || '';
    $('#prof-acres').value = u.farm_size_acres ?? 3.5;
    $('#prof-exp').value = u.experience_years ?? 5;
    $('#prof-crops').value = u.crop_details || '';
    $('#prof-langs').value = (u.languages || ['English']).join(', ');
    $('#set-dark').checked = !!u.dark_mode;
    $('#set-notif').checked = !!u.notifications_enabled;
    $('#set-priv').checked = !!u.privacy_public;
  } catch {}
  $('#sys-status').innerHTML = `
    Database Backend: <b>${state.publicConfig.db_backend.toUpperCase()}</b><br>
    Firebase SMS OTP: <b>${state.publicConfig.firebase_enabled ? 'ACTIVE' : 'Standby (set FIREBASE_* in .env)'}</b><br>
    Google Maps SDK: <b>${state.publicConfig.google_maps_enabled ? 'ACTIVE' : 'Standby (set GOOGLE_MAPS_API_KEY in .env)'}</b><br>
    AGMARKNET Live: <b>${state.publicConfig.agmarknet_live_enabled ? 'ACTIVE' : 'Standby (set DATA_GOV_API_KEY in .env)'}</b>
  `;
};

window.saveProfile = async e => {
  e.preventDefault();
  const bodyObj = {
    name: $('#prof-name').value.trim(),
    email: $('#prof-email').value.trim(),
    village: $('#prof-village').value.trim(),
    district: $('#prof-district').value.trim(),
    state: $('#prof-state').value.trim(),
    farm_size_acres: +$('#prof-acres').value || 0,
    experience_years: +$('#prof-exp').value || 0,
    crop_details: $('#prof-crops').value.trim(),
    languages: $('#prof-langs').value.split(',').map(s => s.trim()).filter(Boolean),
  };
  if (!navigator.onLine) {
    window.queueOfflineAction('/api/profile', 'PUT', JSON.stringify(bodyObj));
    $('#prof-msg').textContent = 'Offline: saved to sync queue!';
    return false;
  }
  const updated = await apiFetch('/api/profile', { method: 'PUT', body: JSON.stringify(bodyObj) });
  state.user = updated;
  renderEmotionalGreeting();
  $('#prof-msg').textContent = 'Profile saved to database!';
  return false;
};

window.uploadProfilePhoto = async file => {
  if (!file) return;
  const fd = new FormData();
  fd.append('file', file);
  const res = await apiFetch('/api/profile/photo', { method: 'POST', body: fd });
  $('#prof-avatar').src = res.photo_url;
  state.user = res.user;
};

window.saveSettingsPrefs = async () => {
  await apiFetch('/api/profile', {
    method: 'PUT',
    body: JSON.stringify({
      dark_mode: $('#set-dark').checked,
      notifications_enabled: $('#set-notif').checked,
      privacy_public: $('#set-priv').checked,
    }),
  });
};

/* ===== 7. VOICE LISTING & 1800 FEATURE PHONE IVR MODALS ===== */
window.openVoiceModal = () => {
  showModal(`
    <div class="row sp" style="margin-bottom:10px"><b>🎙️ Voice-to-Listing Engine</b><button class="btn sm alt" onclick="closeModal()">✕</button></div>
    <p class="m">Speak or tap a Tamil/Hindi/English sample to create a structured marketplace listing.</p>
    <div class="chips">
      <button class="chip" onclick="runVoiceParse('பொள்ளாச்சியில் 250 கிலோ முதல் தரம் தக்காளி தயார்', 'Tamil')">தமிழ் (தக்காளி)</button>
      <button class="chip" onclick="runVoiceParse('250 kg Grade A Tomato in Pollachi', 'English')">English (Tomato)</button>
      <button class="chip" onclick="runVoiceParse('400 किलो ग्रेड A प्याज नासिक', 'Hindi')">हिन्दी (प्याज)</button>
    </div>
    <div class="row" style="gap:8px;margin-top:8px">
      <input class="qi" id="v-in" placeholder="Speak or type harvest details...">
      <button class="btn sm" onclick="runVoiceParse($('#v-in').value, state.lang==='ta'?'Tamil':'English')">Parse</button>
    </div>
    <div id="v-out" style="margin-top:10px"></div>
  `);
};

window.runVoiceParse = async (text, lang) => {
  if (!text.trim()) return;
  $('#v-in').value = text;
  const p = await apiFetch('/api/voice/parse-listing', {
    method: 'POST',
    body: JSON.stringify({ transcript: text, language: lang, default_district: state.user?.district || 'Coimbatore' }),
  });
  talk(p.voice_confirmation, lang);
  $('#v-out').innerHTML = `
    <div class="card" style="box-shadow:none;background:var(--soft)">
      <b>${p.crop} · ${p.quantity_kg} kg (Grade ${p.grade})</b>
      <div class="m">${p.district} · Fair Benchmark ₹${p.fair_price_min}–₹${p.fair_price_max}/kg</div>
      <p style="font-size:12px;margin-top:4px">${p.voice_confirmation}</p>
      <button class="btn sm full" style="margin-top:8px" onclick='publishVoiceParsed(${JSON.stringify(p)}, ${JSON.stringify(text)})'>Publish to Marketplace</button>
    </div>
  `;
};

window.publishVoiceParsed = async (p, raw) => {
  await apiFetch('/api/listings', {
    method: 'POST',
    body: JSON.stringify({
      farmer_id: 1,
      crop: p.crop,
      variety: p.variety,
      quantity_kg: p.quantity_kg,
      grade: p.grade,
      asking_price: p.asking_price,
      district: p.district,
      channel: 'app',
      language: p.language,
      voice_transcript: raw,
    }),
  });
  closeModal();
  navTo('market');
};

window.openIvrModal = () => {
  const keys = [['1', 'Sell'], ['2', 'Rates'], ['3', 'Rain'], ['4', 'Doctor'], ['5', 'Scheme'], ['6', 'MNO'], ['7', 'PQRS'], ['8', 'TUV'], ['9', 'WXYZ'], ['*', '+'], ['0', 'Menu'], ['#', 'End']];
  showModal(`
    <div class="row sp" style="margin-bottom:8px"><b>📞 1800 Feature Phone IVR</b><button class="btn sm alt" onclick="closeModal()">✕</button></div>
    <div class="fphone">
      <div class="fphone-lcd">
        <div class="row sp" style="font-size:10px;border-bottom:1px solid #0002;padding-bottom:3px"><span>📶 2G GSM</span><span>1800-425-AGRI</span><span>🔋 94%</span></div>
        <b id="ivr-m-title" style="display:block;margin-top:6px">Uzhavan Link Toll-Free IVR</b>
        <p id="ivr-m-text" style="margin-top:4px">Press 1: Sell Crop | 2: Mandi Price | 3: Weather | 4: Crop Doctor | 5: Schemes</p>
      </div>
      <div class="fphone-keys">${keys.map(k => `<button onclick="ivrKeyPress('${k[0]}')">${k[0]}<small>${k[1]}</small></button>`).join('')}</div>
    </div>
  `);
  ivrKeyPress('0');
};

window.ivrKeyPress = async key => {
  const res = await apiFetch('/api/ivr/turn', {
    method: 'POST',
    body: JSON.stringify({ dtmf: key, language: state.lang === 'ta' ? 'Tamil' : 'English', farmer_id: 1 }),
  });
  $('#ivr-m-title').textContent = res.screen_title;
  $('#ivr-m-text').textContent = state.lang === 'ta' ? res.ivr_audio_text : res.ivr_english_gloss;
  talk(res.ivr_audio_text, state.lang === 'ta' ? 'Tamil' : 'English');
};

/* ===== 8. ADMIN CONSOLE: ROLE MANAGEMENT, AUDIT LOGS & ERROR MONITOR ===== */
window.loadAdminTab = async () => {
  try {
    const [ov, users, audits, errs] = await Promise.all([
      apiFetch('/api/admin/overview'),
      apiFetch('/api/admin/users'),
      apiFetch('/api/admin/audit-logs'),
      apiFetch('/api/admin/errors'),
    ]);
    $('#admin-kpis').innerHTML = [
      [ov.users, 'Users'],
      [ov.active_listings, 'Active Listings'],
      [ov.orders, 'Escrow Orders'],
      [ov.audit_events, `Audit Logs (${ov.db_backend.toUpperCase()})`],
    ].map(([v, l]) => `<div class="card"><b style="font-size:22px;color:var(--primary)">${v}</b><div class="m">${l}</div></div>`).join('');

    const isAdmin = state.user?.role === 'admin';
    $('#admin-users').innerHTML = users.map(u => `
      <div class="card" style="box-shadow:none;background:var(--bg);padding:10px">
        <div class="row sp wrap">
          <div><b>${u.name}</b><div class="m" style="font-size:11px">${u.phone} · ${u.district}</div></div>
          ${isAdmin
            ? `<select class="qi" style="width:110px;padding:5px 8px;font-size:12px" onchange="changeUserRole(${u.id}, this.value)">
                 <option value="farmer" ${u.role === 'farmer' ? 'selected' : ''}>farmer</option>
                 <option value="buyer" ${u.role === 'buyer' ? 'selected' : ''}>buyer</option>
                 <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>admin</option>
               </select>`
            : `<span class="pill">${u.role}</span>`}
        </div>
      </div>
    `).join('');

    $('#admin-audits').innerHTML = audits.length
      ? audits.map(a => `<div class="card" style="box-shadow:none;background:var(--bg);padding:9px"><div class="row sp"><span class="pill">${a.action}</span><span class="m" style="font-size:11px">${a.created_at.slice(0, 19)}</span></div><div style="font-size:12px;margin-top:4px"><b>${a.actor}</b> → ${a.resource}</div><div class="m" style="font-size:11px">${a.details}</div></div>`).join('')
      : '<p class="m">No audit events recorded yet.</p>';

    $('#admin-errors').innerHTML = errs.length
      ? errs.map(e => `<div class="card" style="box-shadow:none;background:var(--bg);padding:9px;margin-bottom:6px"><span class="pill bad">${e.error_type}</span> <b>${e.method} ${e.path}</b><div class="m">${e.message} (${e.created_at})</div></div>`).join('')
      : '<p class="m">Zero runtime server errors recorded.</p>';
  } catch (err) {
    $('#admin-kpis').innerHTML = `<div class="card"><p class="m">${err.message}</p></div>`;
  }
};

window.changeUserRole = async (uid, role) => {
  await apiFetch(`/api/admin/users/${uid}/role`, { method: 'PUT', body: JSON.stringify({ role }) });
  loadAdminTab();
};
