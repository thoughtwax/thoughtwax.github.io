// /photos: masonry grid, infinite scroll, source filter and lightbox.
// The page already holds the first 30 tiles; everything else comes from /photos/photos.json.
(function () {
  var grid = document.querySelector('.ph-grid');
  if (!grid) return;

  var BATCH = 30;
  var NAMES = { instagram: 'Instagram', flickr: 'Flickr' };
  var all = [];        // every photo, newest first (from the JSON)
  var list = [];       // the photos shown under the current filter
  var shown = 0;       // how many of `list` are in the grid
  var activeFilter = '';
  var cols = [], heights = [];
  var sentinel = document.createElement('div');
  sentinel.className = 'ph-more';

  // ----- Grid -----

  function columnCount() {
    var w = window.innerWidth;
    if (w >= 1200) return 3;
    if (w >= 600) return 2;
    return 1;
  }

  function tile(p) {
    var a = document.createElement('a');
    a.className = 'ph-tile';
    a.href = p.u;
    a.dataset.src = p.v;
    a.style.aspectRatio = p.w + ' / ' + p.h;
    if (p.c) a.style.background = p.c;
    var img = document.createElement('img');
    img.src = p.t; img.width = p.w; img.height = p.h; img.alt = p.a;
    img.loading = 'lazy'; img.decoding = 'async';
    a.appendChild(img);
    if (NAMES[p.v]) {
      var b = document.createElement('span');
      b.className = 'ph-badge';
      b.textContent = NAMES[p.v];
      a.appendChild(b);
    }
    return a;
  }

  function place(p) {
    // Shortest column first, so the order still reads newest-first across the top.
    var i = 0;
    for (var c = 1; c < heights.length; c++) if (heights[c] < heights[i] - 0.01) i = c;
    var el = p.el || (p.el = tile(p));
    el.dataset.i = list.indexOf(p);
    cols[i].appendChild(el);
    heights[i] += p.h / p.w;
  }

  function layout() {
    var n = columnCount();
    grid.classList.add('is-masonry');
    grid.textContent = '';
    cols = []; heights = [];
    for (var c = 0; c < n; c++) {
      var col = document.createElement('div');
      col.className = 'ph-col';
      grid.appendChild(col);
      cols.push(col); heights.push(0);
    }
    var upTo = Math.max(shown, BATCH);
    shown = 0;
    more(upTo);
    grid.after(sentinel);
  }

  function more(count) {
    var end = Math.min(list.length, shown + (count || BATCH));
    for (; shown < end; shown++) place(list[shown]);
  }

  // ----- Filter (#instagram, #flickr, #here) -----

  function currentFilter() {
    var h = location.hash.slice(1);
    return (h === 'instagram' || h === 'flickr' || h === 'here') ? h : '';
  }

  function applyFilter() {
    var f = activeFilter = currentFilter();
    list = f ? all.filter(function (p) { return p.v === f; }) : all.slice();
    document.querySelectorAll('.ph-filter a').forEach(function (a) {
      a.setAttribute('aria-current', a.dataset.src === f ? 'true' : 'false');
    });
    shown = 0;
    layout();
  }

  // ----- Lightbox -----

  var lb = document.querySelector('.ph-lb');
  var lbImg = lb.querySelector('.ph-stage img');
  var lbInfo = lb.querySelector('.ph-info');
  var prevBtn = lb.querySelector('.ph-lb-prev');
  var nextBtn = lb.querySelector('.ph-lb-next');
  var at = -1, pushed = false, lastFocus = null;

  function show(i) {
    var p = list[i];
    if (!p) return;
    at = i;
    // Thumb first (already cached), then the big one when it arrives.
    lbImg.src = p.t; lbImg.alt = p.a;
    lbImg.width = p.w; lbImg.height = p.h;
    lbImg.style.background = p.c || '';
    if (p.s !== p.t) {
      var big = new Image();
      big.onload = function () { if (at === i) lbImg.src = p.s; };
      big.src = p.s;
    }
    lbInfo.innerHTML = p.i;
    prevBtn.disabled = i === 0;
    nextBtn.disabled = i === list.length - 1;
    if (list[i + 1]) (new Image()).src = list[i + 1].s;
    lb.scrollTop = 0;
  }

  function open(i, fromHistory) {
    lastFocus = document.activeElement;
    lb.hidden = false;
    document.body.classList.add('has-lb');
    requestAnimationFrame(function () { lb.classList.add('is-open'); });
    show(i);
    if (!fromHistory) { history.pushState({ ph: i }, '', list[i].u); pushed = true; }
    lb.querySelector('.ph-lb-close').focus({ preventScroll: true });
  }

  function step(d) {
    var i = at + d;
    if (i < 0 || i >= list.length) return;
    if (i >= shown) more(i - shown + BATCH);
    show(i);
    history.replaceState({ ph: i }, '', list[i].u);
  }

  function close(fromHistory) {
    if (lb.hidden) return;
    lb.classList.remove('is-open');
    lb.hidden = true;
    document.body.classList.remove('has-lb');
    var el = list[at] && list[at].el;
    if (!fromHistory) {
      if (pushed) history.back();
      else history.replaceState(null, '', '/photos/' + location.hash);
    }
    pushed = false;
    if (el) { el.scrollIntoView({ block: 'nearest' }); el.focus({ preventScroll: true }); }
    else if (lastFocus) lastFocus.focus();
  }

  grid.addEventListener('click', function (e) {
    var a = e.target.closest('.ph-tile');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey || !all.length) return;
    e.preventDefault();
    open(+a.dataset.i);
  });
  lb.querySelector('.ph-lb-close').addEventListener('click', function () { close(); });
  prevBtn.addEventListener('click', function () { step(-1); });
  nextBtn.addEventListener('click', function () { step(1); });
  lb.querySelector('.ph-stage').addEventListener('click', function (e) {
    if (e.target === e.currentTarget) close();   // click the margin around the photo
  });
  document.addEventListener('keydown', function (e) {
    if (lb.hidden) return;
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowLeft') step(-1);
    else if (e.key === 'ArrowRight') step(1);
  });

  // Swipe sideways on a phone for the next or previous photo.
  var tx = 0, ty = 0;
  lb.addEventListener('touchstart', function (e) { tx = e.touches[0].clientX; ty = e.touches[0].clientY; }, { passive: true });
  lb.addEventListener('touchend', function (e) {
    var dx = e.changedTouches[0].clientX - tx, dy = e.changedTouches[0].clientY - ty;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.5) step(dx < 0 ? 1 : -1);
  }, { passive: true });

  window.addEventListener('popstate', function (e) {
    var i = list.findIndex(function (p) { return p.u === location.pathname; });
    if (i >= 0) { if (lb.hidden) { open(i, true); } else show(i); }
    else { close(true); if (currentFilter() !== activeFilter) applyFilter(); }
  });

  document.querySelectorAll('.ph-filter a').forEach(function (a) {
    a.addEventListener('click', function (e) {
      if (!all.length) return;
      e.preventDefault();
      history.pushState(null, '', '/photos/' + (a.dataset.src ? '#' + a.dataset.src : ''));
      applyFilter();
    });
  });
  window.addEventListener('hashchange', function () { if (lb.hidden) applyFilter(); });

  // ----- Start -----

  var resizeTimer, lastCols = columnCount();
  window.addEventListener('resize', function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      if (columnCount() !== lastCols) { lastCols = columnCount(); layout(); }
    }, 150);
  });

  new IntersectionObserver(function (entries) {
    if (entries[0].isIntersecting && shown < list.length) more();
  }, { rootMargin: '1200px 0px' }).observe(sentinel);

  fetch(grid.dataset.json).then(function (r) { return r.json(); }).then(function (data) {
    all = data;
    // Reuse the tiles already on the page, so their images don't load twice.
    grid.querySelectorAll('.ph-tile').forEach(function (el, i) { if (all[i]) all[i].el = el; });
    applyFilter();
  });
})();
