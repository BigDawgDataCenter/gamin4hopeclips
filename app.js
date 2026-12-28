/* Fills the clip wall from clips.json (kept current by .github/workflows/refresh-clips.yml), plays a clip in place,
   and marks the day's next drop. Without this script the page still shows two clips, as plain links. */
(function () {
  'use strict';
  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const STEP = 8;                    // clips on the wall at first, and added by each press of "Show more clips"
  const wall = $('#wall'), more = $('#more'), lead = $('#lead-clip'), best = $('#best-clip');
  const wide = matchMedia('(min-width: 960px)');   // same width as in site.css: the newest clip sits in the hero there
  let clips = [], shown = STEP, now = null;

  const esc = s => String(s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const ytId = s => /^[\w-]{11}$/.test(s || '') ? s : '';
  const pic = (id, name) => 'https://i.ytimg.com/vi_webp/' + id + '/' + name + '.webp';
  const jpg = (id, name) => 'https://i.ytimg.com/vi/' + id + '/' + name + '.jpg';

  function when(iso) {
    const d = new Date(iso);
    if (isNaN(d)) return '';
    const day = x => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
    const ago = Math.round((day(new Date()) - day(d)) / 86400000);
    return ago === 0 ? 'Today' : ago === 1 ? 'Yesterday' : d.toLocaleDateString([], { month: 'short', day: 'numeric' });
  }

  // Shorts are upright. "oar2" is YouTube's picture in the clip's own shape; where a clip has none, swapPic() below
  // falls back to the JPEG of that same picture, then to the standard one, whose middle holds the upright frame.
  // A Best of the Week is a wide video. The WebP files are the same pictures at a smaller weight.
  function card(c) {
    const full = c.kind === 'best', tag = c === newest() ? 'Newest' : '';
    return '<article class="clip' + (full ? ' wide' : '') + '">' +
      '<a class="shot" href="https://www.youtube.com/' + (full ? 'watch?v=' : 'shorts/') + c.id + '" data-play="' + c.id + '" target="_blank" rel="noopener" aria-label="Play: ' + esc(c.title) + '">' +
      '<img alt="" loading="lazy" data-id="' + c.id + '" src="' + pic(c.id, full ? 'maxresdefault' : 'oar2') + '">' +
      (tag ? '<span class="tag">' + tag + '</span>' : '') +
      '<span class="go"><svg aria-hidden="true"><use href="#i-play"/></svg></span></a>' +
      '<h3>' + esc(c.title) + '</h3>' +
      '<p class="meta">' + esc([c.game, when(c.date)].filter(Boolean).join(' · ')) + '</p></article>';
  }

  const shorts = () => clips.filter(c => c.kind !== 'best');
  const newest = () => shorts()[0];
  // The hero already shows the newest clip on a wide screen, so the wall starts with the one before it.
  const onWall = () => wide.matches && shorts().length > 4 ? shorts().slice(1) : shorts();

  function draw() {
    if (!clips.length) return;       // nothing to show yet: keep the clips written into the page
    now = null;
    if (newest()) {
      wall.innerHTML = onWall().slice(0, shown).map(card).join('');
      lead.innerHTML = card(newest());
      lead.hidden = false;
    }
    more.hidden = onWall().length <= shown;
    const week = clips.find(c => c.kind === 'best');
    $('#best').hidden = !week;
    best.innerHTML = week ? card(week) : '';
  }
  wide.addEventListener('change', draw);

  // A clip with no picture in that shape answers with YouTube's small grey stand-in, or not at all.
  function swapPic(e) {
    const img = e.target;
    if (img.tagName !== 'IMG' || !img.dataset.id || img.dataset.fell === 'hq') return;
    if (e.type === 'load' && img.naturalWidth > 200) return;
    const id = img.dataset.id;
    const widePic = !!img.closest('.wide');
    if (img.dataset.fell !== 'jpg') {
      img.dataset.fell = 'jpg';
      img.src = jpg(id, widePic ? 'maxresdefault' : 'oar2');
      return;
    }
    img.dataset.fell = 'hq';
    img.src = jpg(id, 'hqdefault');
  }
  [wall, lead, best].forEach(el => { el.addEventListener('load', swapPic, true); el.addEventListener('error', swapPic, true); });

  // One clip plays at a time, in its own card. The video is only asked for once someone presses play, and from
  // YouTube's privacy-enhanced address. On a phone the playing clip takes the whole row (site.css).
  function stop() {
    if (!now) return;
    now.box.replaceWith(now.link);
    now.clip.classList.remove('playing');
    now = null;
  }
  document.addEventListener('click', e => {
    const link = e.target.closest('[data-play]');
    if (!link || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    stop();
    const clip = link.closest('.clip'), box = document.createElement('div'), f = document.createElement('iframe');
    box.className = 'shot';
    f.title = link.getAttribute('aria-label').replace(/^Play: /, '');
    f.allow = 'autoplay; encrypted-media; fullscreen; picture-in-picture';
    f.allowFullscreen = true;
    f.referrerPolicy = 'strict-origin-when-cross-origin';
    f.src = 'https://www.youtube-nocookie.com/embed/' + link.dataset.play + '?autoplay=1&playsinline=1&rel=0';
    box.appendChild(f);
    link.replaceWith(box);
    clip.classList.add('playing');
    now = { clip, box, link };
    const r = box.getBoundingClientRect();
    if (r.top < 0 || r.bottom > innerHeight) box.scrollIntoView({ block: 'center' });
  });

  more.addEventListener('click', () => {
    const from = shown;
    shown += STEP;
    wall.insertAdjacentHTML('beforeend', onWall().slice(from, shown).map(card).join(''));
    more.hidden = onWall().length <= shown;
    const next = $$('.clip .shot', wall)[from];
    if (next) next.focus({ preventScroll: true });
  });

  // The day's next drop, on Eastern time.
  function drops() {
    const h = +new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hour: 'numeric', hourCycle: 'h23' }).format(new Date());
    const slots = $$('#drops [data-hour]'), next = slots.find(li => h < +li.dataset.hour) || slots[0];
    slots.forEach(li => {
      li.classList.toggle('next', li === next);
      $('span', li).textContent = li === next ? 'Next clip' : 'New clip';
    });
  }
  drops();
  setInterval(drops, 60000);

  fetch('clips.json?v=' + Math.floor(Date.now() / 600000)).then(r => r.ok ? r.json() : {}).catch(() => ({}))
    .then(d => {
      clips = (d.clips || []).filter(c => ytId(c.id)).sort((a, b) => String(b.date).localeCompare(String(a.date)));
      draw();
    });
})();
