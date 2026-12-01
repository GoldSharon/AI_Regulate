const stops = Array.from(document.querySelectorAll('#stops article'));
const jump = document.querySelector('#jump');
const previous = document.querySelector('#previous');
const next = document.querySelector('#next');

for (const [index, stop] of stops.entries()) {
  const number = String(index + 1).padStart(2, '0');
  jump.add(new Option(`${number} · ${stop.dataset.label}`, stop.id));
  stop.querySelector('.eyebrow').prepend(`${number} / ${String(stops.length).padStart(2, '0')}　·　`);
}

function renderStop() {
  const index = Math.max(0, stops.findIndex(stop => `#${stop.id}` === location.hash));
  for (const [position, stop] of stops.entries()) stop.hidden = position !== index;
  jump.selectedIndex = index;
  previous.disabled = index === 0;
  next.disabled = index === stops.length - 1;
  document.title = `${stops[index].dataset.label} · Clausework Lab judge tour`;
}

jump.addEventListener('change', () => { location.hash = jump.value; });
previous.addEventListener('click', () => { location.hash = stops[jump.selectedIndex - 1].id; });
next.addEventListener('click', () => { location.hash = stops[jump.selectedIndex + 1].id; });
window.addEventListener('hashchange', renderStop);
document.querySelector('.controls').hidden = false;
renderStop();
