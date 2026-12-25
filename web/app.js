(() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const NF0 = new Intl.NumberFormat('ar-EG', { maximumFractionDigits: 0 });
  const NF1 = new Intl.NumberFormat('ar-EG', { maximumFractionDigits: 1 });
  const fmt = (n, d = 0) => (n === null || n === undefined || Number.isNaN(n) ? '—' : (d ? NF1 : NF0).format(n));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const STATUS_AR = { out: 'النور قطع', back: 'النور رجع' };
  const timeAgo = (iso) => {
    const m = Math.floor(Math.max(0, Date.now() - new Date(iso).getTime()) / 60000);
    if (m < 1) return 'دلوقتي';
    if (m < 60) return `من ${fmt(m)} دقيقة`;
    const h = Math.floor(m / 60);
    return h < 24 ? `من ${fmt(h)} ساعة` : `من ${fmt(Math.floor(h / 24))} يوم`;
  };
  const fmtDuration = (min) => {
    if (min === null || min === undefined) return '—';
    if (min < 1) return 'أقل من دقيقة';
    if (min < 60) return `${fmt(Math.round(min))} دقيقة`;
    if (min < 1440) {
      const h = Math.floor(min / 60), m = Math.round(min % 60);
      return `${fmt(h)} ساعة` + (m ? ` و${fmt(m)} دقيقة` : '');
    }
    const d = Math.floor(min / 1440), h = Math.round((min % 1440) / 60);
    return `${fmt(d)} يوم` + (h ? ` و${fmt(h)} ساعة` : '');
  };

  const state = { stats: null, hours: 24, map: null, markers: null, addingMode: false, point: null, pendingStatus: 'out', source: 'gps', hoverTimer: null };

  function toast(msg) {
    const el = $('#toast'); el.textContent = msg; el.hidden = false;
    clearTimeout(toast._t); toast._t = setTimeout(() => { el.hidden = true; }, 3500);
  }
  function openModal() { $('#reportModal').hidden = false; document.body.classList.add('modal-open'); }
  function closeModal() { $('#reportModal').hidden = true; document.body.classList.remove('modal-open'); state.point = null; }
  function stopAdding() {
    state.addingMode = false; $('#addHint').hidden = true;
    if (state.map) state.map.getContainer().style.cursor = '';
    if (state.stats) $('#mapEmpty').hidden = state.stats.hotspots.length > 0;
  }
  function startAdding(status = 'out') {
    closeModal(); state.addingMode = true; state.pendingStatus = status; state.source = 'map';
    $('#mapEmpty').hidden = true; $('#addHint').hidden = false;
    if (state.map) state.map.getContainer().style.cursor = 'crosshair';
    $('#map').scrollIntoView({ behavior: 'smooth', block: 'start' });
    if (!state.map) toast('الخريطة مش محمّلة — جرّب refresh');
  }

  function initMap() {
    if (!window.L) {
      $('#mapCanvas').innerHTML = '<div style="display:grid;place-items:center;height:100%;color:#9d96ad;font-size:13px;padding:24px;text-align:center">الخريطة محتاجة اتصال بالنت لتحميل Leaflet.</div>';
      return;
    }
    state.map = L.map('mapCanvas', { scrollWheelZoom: false, zoomControl: true }).setView([26.7, 30.2], 6);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors', maxZoom: 17,
    }).addTo(state.map);
    state.markers = L.layerGroup().addTo(state.map);
    state.map.zoomControl.setPosition('bottomleft');
    state.map.on('click', e => {
      if (!state.addingMode) return;
      stopAdding();
      openReport({ lat: e.latlng.lat, lng: e.latlng.lng }, state.pendingStatus, 'map');
    });
  }

  function renderMap(stats) {
    if (!state.map || !state.markers) return;
    state.markers.clearLayers();
    $('#mapEmpty').hidden = stats.hotspots.length > 0;
    stats.hotspots.forEach(h => {
      const active = h.active;
      const radius = 7 + Math.min(18, Math.sqrt(h.count) * 4.2);
      const m = L.circleMarker([h.lat, h.lon], {
        radius, fillColor: active ? '#ffb347' : '#59d39b', color: '#fff8ea', weight: 2.2, opacity: .95, fillOpacity: .86,
      });
      const dur = h.duration_min !== null && h.duration_min !== undefined ? fmtDuration(h.duration_min) : '—';
      const note = h.note ? `<br><span style="color:#888">${esc(h.note)}</span>` : '';
      m.bindPopup(`<strong>قرب ${esc(h.governorate_ar)}</strong>الحالة: ${active ? 'النور قاطع' : 'النور رجع'}<br>المدة: ${dur}<br>بلاغات: ${fmt(h.count)} · آخر بلاغ: ${timeAgo(h.last_ts)}${note}`);
      m.addTo(state.markers);
    });
  }

  function renderActive(stats) {
    const el = $('#activeList');
    const active = stats.hotspots.filter(h => h.active).slice(0, 6);
    if (!active.length) { el.innerHTML = '<p class="muted">مفيش انقطاعات حالية.</p>'; return; }
    el.innerHTML = active.map(h => `
      <div class="active-item">
        <div><strong>قرب ${esc(h.governorate_ar)}</strong><small>${fmt(h.count)} بلاغ · من ${timeAgo(h.out_since || h.last_ts)}</small></div>
        <b>${fmtDuration(h.duration_min)}</b>
      </div>`).join('');
  }

  function renderAll(stats) {
    $('#heroActive').textContent = fmt(stats.active_count);
    $('#heroAvg').textContent = stats.avg_duration_min === null ? '—' : fmt(stats.avg_duration_min);
    $('#heroOut').textContent = fmt(stats.total - stats.restored_events);
    $('#heroBack').textContent = fmt(stats.restored_events);
    $('#statActive').textContent = fmt(stats.active_count);
    $('#statAvg').textContent = stats.avg_duration_min === null ? '—' : fmt(stats.avg_duration_min);
    $('#statTotal').textContent = fmt(stats.total);
    $('#statGovs').textContent = fmt(stats.by_governorate.length);
    $('#mapUpdated').textContent = `آخر تحديث ${new Intl.DateTimeFormat('ar-EG', { hour: '2-digit', minute: '2-digit' }).format(new Date(stats.generated_at))}`;

    renderMap(stats);
    renderActive(stats);

    const feed = $('#recentFeed');
    if (!stats.recent.length) feed.innerHTML = '<p class="muted">مفيش بلاغات لسه.</p>';
    else feed.innerHTML = stats.recent.map(r => `
      <div class="feed-item">
        <div class="feed-meta"><strong>قرب ${esc(r.governorate_ar)}</strong><small>${r.source === 'gps' ? 'موقعي' : 'من الخريطة'} · ${timeAgo(r.ts)}</small></div>
        <span class="feed-badge ${r.status}">${STATUS_AR[r.status]}</span>
      </div>`).join('');

    const body = $('#hotBody');
    if (!stats.hotspots.length) body.innerHTML = '<tr><td colspan="6" class="empty-cell">لسه مفيش بلاغات كفاية.</td></tr>';
    else body.innerHTML = stats.hotspots.slice(0, 12).map((h, i) => `
      <tr>
        <td class="rank-num">${fmt(i + 1)}</td>
        <td class="rank-name">قرب ${esc(h.governorate_ar)}<small>${fmt(h.count)} بلاغ في المنطقة</small></td>
        <td><span class="badge ${h.active ? 'out' : 'back'}">${h.active ? 'قاطع' : 'رجع'}</span></td>
        <td>${fmtDuration(h.duration_min)}</td>
        <td>${fmt(h.count)}</td>
        <td>${timeAgo(h.last_ts)}</td>
      </tr>`).join('');
  }

  async function loadStats() {
    try {
      const res = await fetch(`/api/stats?hours=${state.hours}`, { cache: 'no-store' });
      if (!res.ok) throw new Error('stats');
      state.stats = await res.json();
      renderAll(state.stats);
    } catch (e) { toast('مش قادر أحمّل البلاغات دلوقتي'); }
  }

  function openReport(pt, status = 'out', source = 'gps') {
    state.point = { lat: pt.lat, lng: pt.lng }; state.source = source;
    $('#reportCoord').textContent = `${Number(pt.lat).toFixed(5)}, ${Number(pt.lng).toFixed(5)}`;
    $('#reportNote').value = '';
    const radio = document.querySelector(`input[name=status][value="${status}"]`);
    if (radio) radio.checked = true;
    openModal();
    setTimeout(() => $('#reportSubmit').focus(), 60);
  }
  function useGps(status) {
    if (!navigator.geolocation) { toast('المتصفح مش بيدعم تحديد الموقع — اختار من الخريطة'); startAdding(status); return; }
    state.source = 'gps';
    navigator.geolocation.getCurrentPosition(
      p => openReport({ lat: p.coords.latitude, lng: p.coords.longitude }, status, 'gps'),
      () => { toast('معرفناش نحدد موقعك — اختار من الخريطة'); startAdding(status); },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 }
    );
  }
  async function submitReport(ev) {
    ev.preventDefault();
    if (!state.point) return;
    const status = (document.querySelector('input[name=status]:checked') || {}).value || 'out';
    const btn = $('#reportSubmit'); btn.disabled = true; btn.textContent = 'بنحفظ…';
    const pt = { ...state.point };
    try {
      const res = await fetch('/api/events', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lat: pt.lat, lon: pt.lng, status, source: state.source || 'map', note: $('#reportNote').value.trim() || null }),
      });
      if (!res.ok) throw new Error('submit');
      closeModal(); toast('تم — البلاغ ظهر على الخريطة');
      if (state.map) state.map.setView([pt.lat, pt.lng], 14);
      await loadStats();
    } catch (e) { toast('مش قادر أحفظ البلاغ — جرّب تاني'); }
    finally { btn.disabled = false; btn.textContent = 'احفظ البلاغ'; }
  }

  $('#reportOut').addEventListener('click', () => useGps('out'));
  $('#reportBack').addEventListener('click', () => useGps('back'));
  $$('[data-report="out"]').forEach(b => b.addEventListener('click', () => useGps('out')));
  $$('[data-pick]').forEach(b => b.addEventListener('click', () => startAdding('out')));
  $$('[data-close-report]').forEach(b => b.addEventListener('click', closeModal));
  $('#reportForm').addEventListener('submit', submitReport);
  $('#hoursSelect').addEventListener('change', e => { state.hours = Number(e.target.value) || 24; loadStats(); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { if (!$('#reportModal').hidden) closeModal(); else stopAdding(); }
  });
  $('#year').textContent = new Date().getFullYear();
  initMap();
  loadStats();
})();
