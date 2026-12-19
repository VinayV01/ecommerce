// Header menus: one open at a time, closed by an outside click or Escape.
const menus = document.querySelectorAll('details.pop');
document.addEventListener('click', (e) => {
  menus.forEach((m) => { if (!m.contains(e.target)) m.open = false; });
});
menus.forEach((m) => {
  m.addEventListener('toggle', () => {
    if (m.open) menus.forEach((other) => { if (other !== m) other.open = false; });
  });
  m.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && m.open) { m.open = false; m.querySelector('summary').focus(); }
  });
});

// Lift the sticky header off the page once content scrolls under it.
const header = document.querySelector('.site-header');
const lift = () => header.classList.toggle('scrolled', scrollY > 8);
addEventListener('scroll', lift, { passive: true });
lift();

// Stop double submits, which would add an item or create an order twice.
document.addEventListener('submit', (e) => {
  if (e.target.method !== 'post') return;
  if (e.target.dataset.confirm && !confirm(e.target.dataset.confirm)) { e.preventDefault(); return; }
  if (e.target.dataset.sent) { e.preventDefault(); return; }
  e.target.dataset.sent = '1';
});
// Pages restored with the Back button must accept submits again.
window.addEventListener('pageshow', () => {
  document.querySelectorAll('form[data-sent]').forEach((f) => delete f.dataset.sent);
});
