// Comportamentos de tela da versão original que não precisam do servidor:
// aviso que some sozinho, dicas (?), janela de novo perfil, prévias de horário
// no perfil e o cronômetro do jejum de sexta (guardado no navegador).

const FOUR_HOURS_SECONDS = 4 * 60 * 60;

function shiftTime(hhmm, deltaMin) {
  const [hh, mm] = (hhmm || '00:00').split(':').map(Number);
  const total = (((hh || 0) * 60 + (mm || 0) + deltaMin) % 1440 + 1440) % 1440;
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
}

function formatSecondsHMS(totalSec) {
  const s = Math.max(0, Math.floor(totalSec));
  const hh = String(Math.floor(s / 3600)).padStart(2, '0');
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, '0');
  const ss = String(s % 60).padStart(2, '0');
  return `${hh}:${mm}:${ss}`;
}

document.addEventListener('DOMContentLoaded', () => {
  // Avisos: fecham no botão ou sozinhos em 4,5 s
  document.querySelectorAll('[data-toast]').forEach((toast) => {
    setTimeout(() => toast.classList.add('hidden'), 4500);
  });
  document.addEventListener('click', (e) => {
    const close = e.target.closest('[data-toast-close]');
    if (close) close.closest('[data-toast]')?.classList.add('hidden');
  });

  // Dicas (?): abrem no clique (no celular não há hover)
  document.addEventListener('click', (e) => {
    const tipBtn = e.target.closest('.help-tip-btn');
    document.querySelectorAll('.help-tip.open').forEach((el) => {
      if (!tipBtn || !el.contains(tipBtn)) el.classList.remove('open');
    });
    if (tipBtn) tipBtn.parentElement?.classList.toggle('open');
  });

  // Janela de novo perfil
  const modal = document.getElementById('new-profile-modal');
  document.querySelectorAll('[data-open-modal]').forEach((btn) => {
    btn.addEventListener('click', () => {
      modal?.classList.remove('hidden');
      document.getElementById('new-prof-name')?.focus();
    });
  });
  document.querySelectorAll('[data-close-modal]').forEach((btn) => {
    btn.addEventListener('click', () => modal?.classList.add('hidden'));
  });

  // Perfil: horário de parar o café (-7h do sono) e fim do jejum (+4h) ao vivo
  const bedtime = document.getElementById('prof-bedtime');
  const cutoff = document.getElementById('prof-coffee-cutoff-preview');
  bedtime?.addEventListener('input', () => {
    if (cutoff) cutoff.textContent = shiftTime(bedtime.value || '22:30', -420);
  });
  const fastStart = document.getElementById('friday-fast-start');
  fastStart?.addEventListener('input', () => {
    const start = fastStart.value || '08:00';
    const end = shiftTime(start, 240);
    const endEl = document.getElementById('friday-fast-end-profile');
    const pill = document.getElementById('profile-friday-preview-pill');
    if (endEl) endEl.textContent = end;
    if (pill) pill.textContent = `Janela: ${start} → ${end}`;
  });

  // Cronômetro do jejum de 4h (um por perfil, no navegador)
  const widget = document.querySelector('[data-fast-timer]');
  if (widget) {
    const key = `meudiario_fast_timer_${widget.dataset.fastTimer}`;
    const display = widget.querySelector('[data-timer-display]');
    const toggle = widget.querySelector('[data-timer-toggle]');
    const reset = widget.querySelector('[data-timer-reset]');

    const load = () => {
      try {
        const raw = JSON.parse(localStorage.getItem(key) || 'null');
        if (!raw) return { remainingSec: FOUR_HOURS_SECONDS, running: false, lastTickMs: null };
        let remainingSec = Math.max(0, Math.min(FOUR_HOURS_SECONDS, Number(raw.remainingSec) || 0));
        let running = Boolean(raw.running);
        if (running && raw.lastTickMs) {
          remainingSec = Math.max(0, remainingSec - Math.floor((Date.now() - raw.lastTickMs) / 1000));
          if (remainingSec === 0) running = false;
        }
        return { remainingSec, running, lastTickMs: running ? Date.now() : null };
      } catch (_) {
        return { remainingSec: FOUR_HOURS_SECONDS, running: false, lastTickMs: null };
      }
    };
    let timer = load();
    const save = () => localStorage.setItem(key, JSON.stringify(timer));
    const render = () => {
      if (display) display.textContent = `Timer: ${formatSecondsHMS(timer.remainingSec)}`;
      if (toggle) toggle.textContent = timer.running ? 'Pausar' : 'Iniciar 4h';
    };

    toggle?.addEventListener('click', () => {
      timer.running = !timer.running;
      timer.lastTickMs = timer.running ? Date.now() : null;
      save();
      render();
    });
    reset?.addEventListener('click', () => {
      timer = { remainingSec: FOUR_HOURS_SECONDS, running: false, lastTickMs: null };
      save();
      render();
    });
    setInterval(() => {
      if (!timer.running) return;
      timer.remainingSec = Math.max(0, timer.remainingSec - 1);
      timer.lastTickMs = Date.now();
      if (timer.remainingSec === 0) timer.running = false;
      save();
      render();
    }, 1000);
    render();
  }
});
