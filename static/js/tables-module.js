(() => {
  'use strict';
  const page = document.querySelector('.tables-page');
  if (!page) return;
  const role = page.dataset.role;
  const csrf = document.body.dataset.csrf;
  const $ = (selector) => document.querySelector(selector);
  const stateText = { libre: 'Libre', ocupada: 'Ocupada', pagada_presentes: 'Pagada · clientes presentes', pendiente_limpieza: 'Por limpiar' };
  const financeText = { abierta: 'Cuenta abierta', pendiente_cobro: 'Pendiente de cobro', pagada: 'Cuenta pagada' };
  const money = (value) => `Bs ${Number(value || 0).toFixed(2)}`;
  let tables = [], selected = null, zone = 'all';
  const api = async (path, method = 'GET', body) => {
    const response = await fetch(path, { method, headers: body ? { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf } : {}, body: body ? JSON.stringify(body) : undefined });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.error || 'No se pudo completar la operación.');
    return payload;
  };
  const setMessage = (message, type = '') => { const target = $('#tables-message'); target.textContent = message; target.dataset.type = type; };
  const isOperational = () => role === 'ADMIN' || role === 'WAITER';
  const tableZone = (table) => Number(table.label) <= 8 ? 'salon' : 'terraza';
  const actionFor = (table) => {
    if (!table) return null;
    if (table.physical_status === 'pendiente_limpieza') return isOperational() ? ['release', 'Liberar mesa'] : null;
    if (table.physical_status === 'pagada_presentes') return isOperational() ? ['cleaning', 'Marcar limpieza'] : null;
    if (table.account_status) return ['account', table.account_status === 'pendiente_cobro' ? 'Ver cuenta pendiente' : 'Ver cuenta abierta'];
    return ['account', 'Abrir cuenta'];
  };
  const tableButton = (table) => {
    const button = document.createElement('button'); button.type = 'button'; button.className = `floor-table floor-table--${table.physical_status}`;
    button.dataset.id = table.id; button.setAttribute('aria-label', `Mesa ${table.label}: ${stateText[table.physical_status] || table.physical_status}`);
    button.innerHTML = '<span class="floor-chair floor-chair--top"></span><span class="floor-chair floor-chair--right"></span><span class="floor-chair floor-chair--bottom"></span><span class="floor-chair floor-chair--left"></span><b></b><strong></strong>';
    button.querySelector('strong').textContent = table.label;
    if (selected && selected.id === table.id) button.classList.add('is-selected');
    button.onclick = () => { selected = table; render(); };
    return button;
  };
  const renderDetail = () => {
    const target = $('#table-detail'); target.replaceChildren();
    const action = actionFor(selected); const primary = $('#table-primary-action'); primary.disabled = !action; primary.textContent = action ? action[1] : 'Sin acción disponible';
    if (!selected) return target.append(Object.assign(document.createElement('p'), { className: 'empty-state', textContent: 'Selecciona una mesa del plano.' }));
    const title = document.createElement('h2'); title.textContent = `Mesa ${selected.label}`;
    const badge = document.createElement('span'); badge.className = `table-status table-status--${selected.physical_status}`; badge.textContent = stateText[selected.physical_status] || selected.physical_status;
    const list = document.createElement('dl'); list.className = 'table-data';
    [['Estado físico', stateText[selected.physical_status] || selected.physical_status], ['Estado financiero', financeText[selected.financial_status] || 'Sin cuenta activa'], ['Cuenta', selected.account_id ? 'Cuenta activa' : 'Sin cuenta activa'], ['Total actual', selected.account_id ? money(selected.account_total) : '—']].forEach(([label, value]) => { const row = document.createElement('div'); const dt = document.createElement('dt'); const dd = document.createElement('dd'); dt.textContent = label; dd.textContent = value; row.append(dt, dd); list.append(row); });
    target.append(title, badge, list);
    if (selected.account_status === 'pendiente_cobro') { const note = document.createElement('p'); note.className = 'detail-note'; note.textContent = 'La cuenta fue solicitada para cobro; Caja conserva el flujo de pago.'; target.append(note); }
  };
  const render = () => {
    const rooms = { salon: $('#plan-salon'), terraza: $('#plan-terrace') };
    Object.values(rooms).forEach((room) => room.replaceChildren());
    tables.filter((table) => zone === 'all' || tableZone(table) === zone).forEach((table) => rooms[tableZone(table)].append(tableButton(table)));
    document.querySelectorAll('.plan-room').forEach((room) => { room.hidden = zone !== 'all' && room.dataset.room !== zone; });
    renderDetail();
  };
  const refresh = async () => { try { tables = await api('/api/tables'); if (!selected || !tables.some((table) => table.id === selected.id)) selected = tables[0] || null; else selected = tables.find((table) => table.id === selected.id); render(); setMessage('Estado actualizado.'); } catch (error) { setMessage(error.message, 'error'); } };
  const act = async () => {
    const action = actionFor(selected); if (!action || !selected) return;
    try {
      if (action[0] === 'account') {
        const account = await api('/api/accounts', 'POST', { service_mode: 'mesa', table_id: selected.id });
        setMessage(account.reused ? `Mesa ${selected.label}: cuenta existente seleccionada.` : `Mesa ${selected.label}: cuenta abierta.`);
      } else { await api(`/api/tables/${selected.id}/${action[0]}`, 'POST', {}); setMessage(`Mesa ${selected.label}: estado actualizado.`); }
      await refresh();
    } catch (error) { setMessage(error.message, 'error'); }
  };
  $('#table-primary-action').onclick = act; $('#refresh-tables-module').onclick = refresh;
  document.querySelectorAll('[data-zone]').forEach((button) => button.onclick = () => { zone = button.dataset.zone; document.querySelectorAll('[data-zone]').forEach((item) => item.classList.toggle('is-active', item === button)); render(); });
  refresh();
})();
