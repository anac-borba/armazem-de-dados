for (const g of document.querySelectorAll('.interativo')) {
  const dica = Object.assign(document.createElement('div'), { className: 'dica', hidden: true });
  g.append(dica);
  const svg = g.querySelector('svg'), escala = () => svg.getBoundingClientRect().width / svg.viewBox.baseVal.width;
  const mostrar = (x, y, texto) => {
    dica.textContent = texto; dica.hidden = false;
    dica.style.left = Math.max(0, Math.min(g.clientWidth - dica.offsetWidth, x - dica.offsetWidth / 2)) + 'px';
    dica.style.top = (y - dica.offsetHeight - 12 < 0 ? y + 14 : y - dica.offsetHeight - 12) + 'px';
  };
  if (g.dataset.pontos) {
    const pontos = g.dataset.pontos.split('|').map((p) => p.split(';')).map(([x, y, d, v]) => ({ x: +x, y: +y, d, v }));
    const mira = Object.assign(document.createElement('div'), { className: 'mira', hidden: true }), bola = Object.assign(document.createElement('div'), { className: 'bola', hidden: true });
    g.append(mira, bola); g.tabIndex = 0; g.setAttribute('role', 'group'); g.setAttribute('aria-label', 'Use as setas para ver cada dia');
    dica.setAttribute('role', 'status');
    let i = pontos.length - 1;
    const ir = (n) => {
      i = Math.max(0, Math.min(pontos.length - 1, n));
      const p = pontos[i], k = escala();
      mira.style.left = bola.style.left = p.x * k + 'px'; bola.style.top = p.y * k + 'px'; mira.hidden = bola.hidden = false;
      mostrar(p.x * k, p.y * k, p.d + '\n' + p.v);
    };
    const sair = () => { mira.hidden = bola.hidden = dica.hidden = true; };
    g.addEventListener('pointermove', (e) => { const x = (e.clientX - g.getBoundingClientRect().left) / escala(); ir(pontos.reduce((m, p, n) => (Math.abs(p.x - x) < Math.abs(pontos[m].x - x) ? n : m), 0)); });
    g.addEventListener('pointerleave', sair); g.addEventListener('blur', sair); g.addEventListener('focus', () => ir(i));
    g.addEventListener('keydown', (e) => { const passo = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (passo) { e.preventDefault(); ir(i + passo); } if (e.key === 'Escape') sair(); });
  } else {
    for (const alvo of g.querySelectorAll('[data-dica]')) {
      const abrir = () => { const c = alvo.querySelector('.coluna').getBoundingClientRect(), b = g.getBoundingClientRect(); mostrar(c.left - b.left + c.width / 2, c.top - b.top, alvo.dataset.dica); };
      alvo.addEventListener('pointerenter', abrir); alvo.addEventListener('focus', abrir);
      alvo.addEventListener('pointerleave', () => (dica.hidden = true)); alvo.addEventListener('blur', () => (dica.hidden = true));
    }
  }
}
