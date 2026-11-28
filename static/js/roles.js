(() => {
  const board = document.querySelector('#station-tickets');
  if (!board) return;
  const csrf = document.body.dataset.csrf;
  const node = (tag, value) => { const element = document.createElement(tag); element.textContent = value; return element; };
  async function request(path, method = 'GET', body) {
    const response = await fetch(path, { method, headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: body ? JSON.stringify(body) : undefined });
    const data = response.status === 204 ? null : await response.json();
    if (!response.ok) throw new Error(data.error);
    return data;
  }
  async function render() {
    try {
      const tickets = await request('/api/tickets'); board.replaceChildren();
      if (!tickets.length) { board.textContent = 'No hay comandas pendientes para esta estación.'; return; }
      tickets.forEach((ticket) => {
        const card = document.createElement('article'); card.className = 'station-ticket';
        card.append(node('h3', ticket.visible_number), node('p', `${ticket.quantity} × ${ticket.name}`), node('p', ticket.status));
        const button = node('button', ticket.status === 'pendiente' ? 'Iniciar preparación' : 'Marcar listo');
        button.className = 'button button--primary'; button.type = 'button';
        button.addEventListener('click', async () => { await request(`/api/tickets/${ticket.id}`, 'PATCH', { status: ticket.status === 'pendiente' ? 'en_preparacion' : 'listo' }); render(); });
        card.append(button); board.append(card);
      });
    } catch (error) { board.textContent = error.message; }
  }
  render();
})();
