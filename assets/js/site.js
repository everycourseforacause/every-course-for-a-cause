(function () {
  'use strict';

  var $ = function (sel, el) { return (el || document).querySelector(sel); };
  var $$ = function (sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); };

  // mobile menu
  var toggle = $('.nav-toggle');
  var nav = $('#nav');
  if (toggle && nav) {
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open);
    });
    nav.addEventListener('click', function (e) {
      if (e.target.tagName === 'A') {
        nav.classList.remove('open');
        toggle.setAttribute('aria-expanded', 'false');
      }
    });
  }

  // sections ease in as they come up the page; nothing is hidden unless this runs
  if ('IntersectionObserver' in window && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        en.target.classList.add('in');
        seen.unobserve(en.target);
      });
    }, { rootMargin: '0px 0px -8% 0px' });
    $$('.section-head, .board .split > *, .board.member .wrap > *, .statement, .signoff, .ledger > div, ' +
       '.district-rows > li, .match-grid > *, .questions > h2, .district-table > *, .club-page .split > *').forEach(function (el) {
      var i = Array.prototype.indexOf.call(el.parentNode.children, el);
      el.classList.add('reveal');
      el.style.transitionDelay = Math.min(i, 5) * 70 + 'ms';
      seen.observe(el);
    });
  }

  // the campervan drives along its road as the page scrolls: at the left when the road comes
  // into view, at the right by the time it slides under the masthead
  // The kiwi on the band above the map does the same the other way, right to left, hopping as it goes.
  var riders = [];
  document.querySelectorAll('.road').forEach(function (road) {
    var r = $('.van, .hopper', road);
    if (r) riders.push({ road: road, el: r, hop: r.classList.contains('hopper') });
  });
  if (riders.length && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    riders.forEach(function (x) { x.road.classList.add('rolling'); });
    var queued = false;
    var drive = function () {
      queued = false;
      var head = $('.masthead');
      riders.forEach(function (x) {
        var road = x.road;
        var top = road.getBoundingClientRect().top + window.scrollY;
        var from = Math.max(0, top + road.offsetHeight - window.innerHeight);
        var to = top - (head ? head.offsetHeight : 0);
        var p = to > from ? Math.min(1, Math.max(0, (window.scrollY - from) / (to - from))) : 0;
        var cs = getComputedStyle(road);
        var room = road.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - x.el.getBoundingClientRect().width;
        if (x.hop) {
          // seven hops across the band: up and down with the scroll, leaning into each jump
          var phase = p * 7 * Math.PI;
          var up = Math.abs(Math.sin(phase)) * 18;
          var lean = Math.cos(phase) * (Math.sin(phase) < 0 ? -8 : 8);
          x.el.style.transform = 'translate(' + (-(p * room)).toFixed(1) + 'px,' + (-up).toFixed(1) + 'px) rotate(' + lean.toFixed(1) + 'deg)';
        } else {
          x.el.style.transform = 'translateX(' + (p * room).toFixed(1) + 'px)';
        }
      });
    };
    var askDrive = function () { if (!queued) { queued = true; requestAnimationFrame(drive); } };
    window.addEventListener('scroll', askDrive, { passive: true });
    window.addEventListener('resize', askDrive);
    drive();
  }

  // the skip link moves focus as well as the view (and still works on the 404 page, which sets a base URL)
  var skip = $('.skip');
  var main = $('#main');
  if (skip && main) {
    skip.addEventListener('click', function (e) {
      e.preventDefault();
      main.tabIndex = -1;
      main.focus();
      main.scrollIntoView();
    });
  }

  /* ---------- maps: the explorer on the home page and the small maps on district and club pages ---------- */
  var phone = window.matchMedia('(max-width: 900px)');
  var small = phone.matches;
  var aerial = true;        // which base map is showing; pins need a light ring over imagery
  var far = false;          // zoomed out too far for course numbers
  var NUMBERS_FROM = 9;     // the zoom level the numbers show from

  function el(tag, text, cls) {
    var n = document.createElement(tag);
    if (text) n.textContent = text;
    if (cls) n.className = cls;
    return n;
  }

  // the chosen club stays white: it gets bigger and takes a navy ring
  function markerStyle(c, on) {
    if (pending[c.id]) c = { p: null, o: null };
    return {
      radius: on ? 13 : (c.o && !far ? 10 : (small ? 4.5 : 6)),
      weight: on ? 4 : (small ? 1.5 : 2),
      color: on ? '#10233f' : (c.p ? (aerial ? '#fff' : '#1d5b3a') : '#142339'),
      fillColor: on ? '#fff' : (c.p ? '#1d5b3a' : '#f9faf6'),
      opacity: 1,
      fillOpacity: 1
    };
  }

  // The trip so far: a line from course to course in the order played, and each played course's number
  // (1 to 151) on its pin. Both come from window.CLUBS, so they grow on their own after each round.
  // With animate, nothing shows until play() is called: then the line runs from course 1 onwards and
  // each pin turns green and takes its number as the line reaches it. restyle(c) repaints one club's pin.
  var pending = {};         // played clubs the animated line hasn't reached yet: drawn as still to play
  function drawRoute(map, clubs, animate, restyle) {
    var done = clubs.filter(function (c) { return c.o; }).sort(function (a, b) { return a.o - b.o; });
    var labels = {};
    // legs[i] runs from course i to course i+1, along the roads when the build found them (c.r)
    var legs = done.slice(1).map(function (c, i) {
      return [done[i].ll].concat(c.r || [], [c.ll]).map(function (p) { return L.latLng(p); });
    });
    var pts = legs.length ? [legs[0][0]] : done.map(function (c) { return L.latLng(c.ll); });
    legs.forEach(function (l) { pts = pts.concat(l.slice(1)); });
    // how far along a leg each of its points is, 0 to 1, so the line can draw out at an even pace
    var along = legs.map(function (l) {
      var d = [0];
      for (var j = 1; j < l.length; j++) d.push(d[j - 1] + l[j - 1].distanceTo(l[j]));
      var total = d[d.length - 1] || 1;
      return d.map(function (x) { return x / total; });
    });
    // the line from the first course to fraction f of leg i
    function partial(i, f) {
      var out = [legs[0][0]];
      for (var j = 0; j < i; j++) out = out.concat(legs[j].slice(1));
      var l = legs[i], a = along[i], k = 1;
      while (k < l.length - 1 && a[k] < f) k++;
      out = out.concat(l.slice(1, k));
      var s = (f - a[k - 1]) / ((a[k] - a[k - 1]) || 1);
      out.push(L.latLng(l[k - 1].lat + (l[k].lat - l[k - 1].lat) * s, l[k - 1].lng + (l[k].lng - l[k - 1].lng) * s));
      return out;
    }
    var under = L.polyline([], { color: '#10233f', weight: 6, opacity: 0.55, interactive: false }).addTo(map);
    var over = L.polyline([], { color: '#e4b23a', weight: 3, opacity: 1, dashArray: '8 6', interactive: false }).addTo(map);
    var reached = 0;
    function line(list) { under.setLatLngs(list); over.setLatLngs(list); }
    function reach(i, pop) {
      var c = done[i];
      var w = c.o > 99 ? 26 : 20;
      delete pending[c.id];
      labels[c.id] = L.marker(c.ll, {
        interactive: false, keyboard: false,
        icon: L.divIcon({ className: 'route-num', html: '<span' + (pop ? ' class="pop"' : '') + '>' + c.o + '</span>',
                          iconSize: [w, 20], iconAnchor: [w / 2, 10] })
      }).addTo(map);
      if (restyle) restyle(c);
    }
    function all() { line(pts); while (reached < done.length) reach(reached++, false); }
    if (!animate || !done.length) { all(); return { labels: labels, play: function () {} }; }

    done.forEach(function (c) { pending[c.id] = true; });
    var started = false;
    function play() {
      if (started) return;
      started = true;
      // about 7 seconds for the whole trip, but never so fast a leg can't be seen or so slow it drags
      var leg = Math.max(90, Math.min(700, 7000 / done.length));
      var t0 = null;
      reach(reached++, true);
      if (done.length === 1) return;
      function frame(t) {
        if (t0 === null) t0 = t;
        var k = (t - t0) / leg;
        var i = Math.floor(k);
        if (i >= done.length - 1) { line(pts); while (reached < done.length) reach(reached++, true); return; }
        line(partial(i, k - i));
        while (reached <= i) reach(reached++, true);
        requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame);
    }
    return { labels: labels, play: play };
  }

  function loadLeaflet(root, ready, failed) {
    var css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = root + 'assets/vendor/leaflet/leaflet.css';
    document.head.appendChild(css);
    var js = document.createElement('script');
    js.src = root + 'assets/vendor/leaflet/leaflet.js';
    js.onload = ready;
    js.onerror = failed;
    document.head.appendChild(js);
  }

  // restyle() is called when someone switches between the satellite view and the street map
  function makeMap(box, restyle) {
    var touch = L.Browser.mobile;
    box.textContent = '';
    // On a phone a one-finger drag should scroll the page, not the map, until the map is tapped.
    var map = L.map(box, { scrollWheelZoom: false, dragging: !touch, zoomSnap: 0.25, minZoom: 5, maxZoom: 19 });
    var esri = 'https://server.arcgisonline.com/ArcGIS/rest/services/';
    var imagery = L.layerGroup([
      L.tileLayer(esri + 'World_Imagery/MapServer/tile/{z}/{y}/{x}', {
        maxZoom: 19,
        attribution: 'Imagery &copy; Esri, Maxar, Earthstar Geographics'
      }),
      L.tileLayer(esri + 'Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}', { maxZoom: 19 })
    ]).addTo(map);
    var streets = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      className: 'street-tiles',
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    });
    L.control.layers({ 'Satellite': imagery, 'Map': streets }, null, { collapsed: false, position: 'topright' }).addTo(map);
    map.on('baselayerchange', function (e) {
      if ((e.layer === imagery) === aerial) return;   // fires once on load for the layer already showing
      aerial = !aerial;
      restyle();
    });
    map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
    // Zoomed out, the course numbers pile up on each other, so they hide and played pins go back to
    // dot size (still green, with the route line). They come back a few steps in.
    function farCheck() {
      var now = map.getZoom() < NUMBERS_FROM;
      if (now === far) return;
      far = now;
      box.classList.toggle('route-far', far);
      setTimeout(restyle, 0);   // after Leaflet has finished placing the pins at the new zoom
    }
    map.on('zoomend', farCheck);
    map.whenReady(farCheck);

    var hint = null;
    if (touch) {
      hint = el('p', 'Tap the map to move it', 'map-hint');
      box.parentNode.appendChild(hint);
    }
    map.on('click', function () {
      map.scrollWheelZoom.enable();
      map.dragging.enable();
      if (hint) { hint.remove(); hint = null; }
    });
    // Rest the pointer on the map and the scroll wheel zooms it; passing over it while scrolling the page doesn't.
    var dwell = null;
    // (mousemove, not mouseenter: the pointer is often already over the map when it finishes loading)
    box.addEventListener('mousemove', function () {
      if (dwell || map.scrollWheelZoom.enabled()) return;
      dwell = setTimeout(function () { map.scrollWheelZoom.enable(); }, 250);
    });
    box.addEventListener('mouseleave', function () { clearTimeout(dwell); dwell = null; map.scrollWheelZoom.disable(); });
    return map;
  }

  // District and club pages: the same satellite map, framed on that district or zoomed in on that course.
  var mini = $('#mini-map');
  if (mini && window.CLUBS) {
    loadLeaflet(mini.dataset.root, function () {
      var here = mini.dataset.club;
      var district = mini.dataset.district;
      var pins = [];
      var frame = [];
      var style = function (c) {
        var s = markerStyle(c, c.id === here);
        if (district && c.d !== district) { s.opacity = 0.5; s.fillOpacity = 0.5; }
        return s;
      };
      var m = makeMap(mini, function () { pins.forEach(function (p) { p.pin.setStyle(style(p.c)); }); });
      var mine = null;
      drawRoute(m, window.CLUBS, false);
      window.CLUBS.forEach(function (c) {
        var pin = L.circleMarker(c.ll, style(c));
        pin.bindTooltip((c.o ? c.o + '. ' : '') + c.n, { direction: 'top', offset: [0, -10] });
        if (c.id === here) mine = pin;
        else pin.on('click', function () { location.href = mini.dataset.root + c.u; });
        pin.addTo(m);
        pins.push({ c: c, pin: pin });
        if (c.d === district) frame.push(c.ll);
      });
      if (mine) { m.setView(mine.getLatLng(), 17); mine.bringToFront(); }
      else m.fitBounds(L.latLngBounds(frame).pad(0.06));
    }, function () {
      mini.textContent = '';
      mini.appendChild(el('p', 'The map couldn’t load. Each club still has a directions link.', 'map-wait'));
    });
  }

  var list = $('#club-list');
  var heroMap = $('.hero-map');

  // everything below is for the home page
  if (!list || !window.CLUBS) return;

  var clubs = window.CLUBS;

  // links that arrive from another page should land straight on the section, not glide to it
  function jump(sel) { $(sel).scrollIntoView({ behavior: 'instant' }); }
  var byId = {};
  clubs.forEach(function (c) { byId[c.id] = c; });

  /* ---------- match card ---------- */
  var mClub = $('#m-club');
  var mName = $('#m-name');
  var mReach = $('#m-reach');
  var mHcp = $('#m-hcp');
  var mWhen = $('#m-when');
  var mPreview = $('#m-preview');
  var mStatus = $('#m-status');
  var pickList = $('#m-club-list');
  var picked = null;     // the club chosen from the list, or null
  var shown = [];        // the clubs in the open list
  var active = -1;       // the highlighted row

  // fold case and macrons, so "wanaka" finds Wānaka
  function fold(s) { return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim(); }
  clubs.forEach(function (c) { c._n = fold(c.n); c._t = fold(c.t || ''); c._d = fold(c.d || ''); });
  function exact(v) { var f = fold(v); return clubs.filter(function (c) { return c._n === f; })[0] || null; }

  function findClubs(v) {
    var f = fold(v);
    if (!f) return [];
    var words = f.split(/\s+/);
    var hits = clubs.filter(function (c) {
      var hay = c._n + ' ' + c._t + ' ' + c._d;
      return words.every(function (w) { return hay.indexOf(w) !== -1; });
    });
    function rank(c) {
      if (c._n.indexOf(f) === 0) return 0;                    // name starts with it
      if (c._t.indexOf(f) === 0) return 1;                    // town starts with it
      if ((' ' + c._n).indexOf(' ' + words[0]) !== -1) return 2;
      return 3;
    }
    return hits.sort(function (a, b) { return rank(a) - rank(b) || a.n.localeCompare(b.n); }).slice(0, 8);
  }

  function closePick() {
    pickList.hidden = true;
    mClub.setAttribute('aria-expanded', 'false');
    mClub.removeAttribute('aria-activedescendant');
    active = -1;
  }
  function highlight(i) {
    active = i;
    $$('li', pickList).forEach(function (li, j) { li.setAttribute('aria-selected', j === i ? 'true' : 'false'); });
    if (i >= 0) {
      mClub.setAttribute('aria-activedescendant', 'm-opt-' + i);
      $('#m-opt-' + i).scrollIntoView({ block: 'nearest' });
    }
  }
  function openPick() {
    shown = findClubs(mClub.value);
    pickList.textContent = '';
    if (!mClub.value.trim() || (picked && picked.n === mClub.value)) { closePick(); return; }
    if (!shown.length) {
      var none = el('li', 'No South Island club matches that. Check the spelling, or if your club is missing, email me and I’ll add it.', 'club-pick-none');
      none.setAttribute('role', 'presentation');
      pickList.appendChild(none);
    }
    shown.forEach(function (c, i) {
      var li = el('li', '', 'club-pick-opt');
      li.id = 'm-opt-' + i;
      li.setAttribute('role', 'option');
      li.appendChild(el('b', c.n));
      li.appendChild(el('span', [c.t, c.d, c.h ? c.h + ' holes' : ''].filter(Boolean).join(' · ')));
      li.addEventListener('mousedown', function (e) { e.preventDefault(); choose(c); });
      pickList.appendChild(li);
    });
    pickList.hidden = false;
    mClub.setAttribute('aria-expanded', 'true');
    highlight(shown.length ? 0 : -1);
  }
  /* ---------- the weeks Cody is in the picked club's district ---------- */
  var mWindow = $('#m-window');
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function day(s) { return new Date(s + 'T00:00:00Z'); }
  function dm(d) { return d.getUTCDate() + ' ' + MON[d.getUTCMonth()]; }
  function span(a, b) {     // "22 – 28 Feb 2027", "27 Dec 2026 – 2 Jan 2027"
    var y = ' ' + b.getUTCFullYear();
    if (a.getUTCFullYear() !== b.getUTCFullYear()) return dm(a) + ' ' + a.getUTCFullYear() + ' – ' + dm(b) + y;
    if (a.getUTCMonth() === b.getUTCMonth()) return a.getUTCDate() + ' – ' + dm(b) + y;
    return dm(a) + ' – ' + dm(b) + y;
  }
  function legsFor(c) { return (window.ROUTE || []).filter(function (l) { return l.d === c.d; }); }
  function setWeeks(c) {
    mWhen.textContent = '';
    if (!c) {
      mWhen.appendChild(new Option('Pick your club first', ''));
      mWhen.disabled = true;
      mWindow.hidden = true;
      return;
    }
    var legs = legsFor(c);
    var today = new Date(); today = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
    var spans = legs.map(function (l) { return span(day(l.f), day(l.t)); });
    var inArea = spans.length > 1 ? spans.slice(0, -1).join(', ') + ' and ' + spans[spans.length - 1] : spans[0];
    mWindow.hidden = false;
    if (!legs.length) {
      mWindow.textContent = 'The dates for ' + c.d + ' aren’t set yet. Tell me when suits you and I’ll fit it in.';
      mWhen.appendChild(new Option('Any time', 'any time'));
      mWhen.disabled = false;
      return;
    }
    mWindow.textContent = 'I’m in ' + c.d + (legs.length > 1 ? ' ' + legs.length + ' times: ' : ' ') + inArea +
      '. Pick a week ' + (legs.length > 1 ? 'in one of those visits' : 'in that window') + '. The dates may move a little with the weather.';
    mWhen.appendChild(new Option('Any time I’m in ' + c.d, 'any time I’m in ' + c.d + ' (' + inArea + ')'));
    legs.forEach(function (l, n) {
      var group = legs.length > 1 ? document.createElement('optgroup') : mWhen;
      if (legs.length > 1) { group.label = (['First', 'Second', 'Third', 'Fourth'][n] || 'Next') + ' visit: ' + spans[n]; mWhen.appendChild(group); }
      var end = day(l.t);
      for (var a = day(l.f); a <= end; a = new Date(a.getTime() + 7 * 864e5)) {
        var b = new Date(Math.min(a.getTime() + 6 * 864e5, end.getTime()));
        // a stub of two days or less at the end of a visit joins the week before it
        if ((end - b) / 864e5 <= 2) { b = end; a.next = true; }
        if (b.getTime() < today) continue;                 // weeks already gone
        var label = span(a, b);
        group.appendChild(new Option(label, 'the week of ' + label));
        if (a.next) break;
      }
    });
    mWhen.disabled = false;
  }

  function choose(c) {
    picked = c;
    mClub.value = c.n;
    mClub.classList.add('ok');
    setWeeks(c);
    closePick();
    mStatus.textContent = mStatusDefault;
    refreshMatch();
  }
  mClub.addEventListener('input', function () {
    var was = picked;
    picked = exact(mClub.value);
    mClub.classList.toggle('ok', !!picked);
    if (picked !== was) setWeeks(picked);
    openPick();
  });
  mClub.addEventListener('focus', function () { if (!picked) openPick(); });
  mClub.addEventListener('blur', function () {
    closePick();
    var c = exact(mClub.value);
    if (c) choose(c);
  });
  mClub.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      if (pickList.hidden) openPick();
      if (!shown.length) return;
      e.preventDefault();
      var n = shown.length;
      highlight(e.key === 'ArrowDown' ? (active + 1) % n : (active - 1 + n) % n);
    } else if (e.key === 'Enter' && !pickList.hidden && active >= 0) {
      e.preventDefault();
      choose(shown[active]);
    } else if (e.key === 'Escape' && !pickList.hidden) {
      e.preventDefault();
      closePick();
    }
  });

  // the card only goes out once a club has been picked from the list
  function needClub() {
    if (!mName.value.trim()) {
      mStatus.textContent = 'Add your name first, so I know who the match is with.';
      mName.focus();
      return true;
    }
    if (picked) return false;
    mStatus.textContent = mClub.value.trim()
      ? 'Pick your club from the list as you type. If it isn’t there, email me and I’ll add it.'
      : 'Add your home club first, so I know where the match is.';
    mClub.focus();
    return true;
  }
  var mStatusDefault = mStatus.textContent;

  function matchMessage() {
    var name = mName.value.trim();
    var parts = [name ? 'Hi Cody, I’m ' + name + ' and I’d like a match for Every Course for a Cause.' : 'Hi Cody, I’d like a match for Every Course for a Cause.'];
    if (mClub.value.trim()) parts.push('Home club: ' + mClub.value.trim() + '.');
    if (mHcp.value.trim()) parts.push('Handicap: ' + mHcp.value.trim() + '.');
    if (mWhen.value.trim()) parts.push('I’m free: ' + mWhen.value.trim() + '.');
    if (mReach.value.trim()) parts.push('You can reach me on ' + mReach.value.trim() + '.');
    if (name) parts.push('Thanks, ' + name);
    return parts.join(' ');
  }
  function matchSubject() {
    var name = mName.value.trim();
    return 'A match for Every Course for a Cause' + (name ? ' from ' + name : '');
  }
  var mMail = $('#m-mail');
  var mailTo = mMail ? mMail.href.split('?')[0] : '';
  function refreshMatch() {
    mPreview.textContent = matchMessage();
    if (mMail) mMail.href = mailTo + '?subject=' + encodeURIComponent(matchSubject()) + '&body=' + encodeURIComponent(matchMessage());
  }
  refreshMatch();
  [mName, mClub, mHcp, mWhen, mReach].forEach(function (i) { i.addEventListener('input', refreshMatch); });
  mWhen.addEventListener('change', refreshMatch);
  if (mMail) mMail.addEventListener('click', function (e) { if (needClub()) e.preventDefault(); });

  $('#match-card').addEventListener('submit', function (e) {
    e.preventDefault();
    if (needClub()) return;
    var text = matchMessage();
    var done = function () { mStatus.textContent = 'Copied. Open Instagram messages and paste it in.'; };
    var failed = function () { mStatus.textContent = 'Couldn’t copy automatically. Select the message above and copy it.'; };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, failed);
    } else {
      failed();
    }
  });

  /* ---------- club list and filters ---------- */
  var items = $$('li', list);
  var q = $('#q');
  var fDistrict = $('#f-district');
  var fState = $('#f-state');
  var count = $('#count');
  var countWord = $('#count-word');
  var clear = $('#clear');
  var card = $('#club-card');
  var box = $('#leaflet');
  var dots = {};
  $$('.hero-map .dot[data-id]').forEach(function (d) { dots[d.dataset.id] = d; });

  var map = null;
  var markers = {};
  var labels = {};
  var selected = null;
  var empty = null;
  var wanted = null;
  var loading = false;

  function fold(s) {
    return s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  }

  function visibleIds() {
    var words = fold(q.value.trim()).split(/\s+/).filter(Boolean);
    var d = fDistrict.value;
    var s = fState.value;
    var ids = [];
    items.forEach(function (li) {
      var ok = (!d || li.dataset.district === d) &&
               (!s || li.dataset.state === s) &&
               words.every(function (w) { return li.dataset.find.indexOf(w) !== -1; });
      li.hidden = !ok;
      if (ok) ids.push(li.dataset.id);
    });
    return ids;
  }

  function applyFilters(fit) {
    var ids = visibleIds();
    count.textContent = ids.length;
    countWord.textContent = ids.length === 1 ? 'club' : 'clubs';
    clear.hidden = !(q.value || fDistrict.value || fState.value);
    if (fit) list.scrollTop = 0;

    if (!ids.length) {
      if (!empty) {
        empty = document.createElement('li');
        empty.className = 'empty';
        list.appendChild(empty);
      }
      empty.textContent = fState.value === 'done' && !clubs.some(function (c) { return c.p; })
        ? 'Nothing played yet. The first round is on 27 December 2026.'
        : 'No club matches that. Try a town name, or clear the filters.';
    } else if (empty) {
      empty.remove();
      empty = null;
    }

    if (map) {
      var shown = {};
      var pts = [];
      ids.forEach(function (id) { shown[id] = true; });
      Object.keys(markers).forEach(function (id) {
        var m = markers[id];
        var n = labels[id];
        if (shown[id]) { if (!map.hasLayer(m)) m.addTo(map); if (n && !map.hasLayer(n)) n.addTo(map); pts.push(m.getLatLng()); }
        else { if (map.hasLayer(m)) map.removeLayer(m); if (n && map.hasLayer(n)) map.removeLayer(n); }
      });
      if (fit && pts.length) map.fitBounds(L.latLngBounds(pts).pad(0.08), { maxZoom: 12 });
    }
  }

  var mapSide = card.parentNode;

  function niceDate(iso) {
    var d = new Date(iso + 'T12:00:00');
    return d.toLocaleDateString('en-NZ', { day: 'numeric', month: 'long', year: 'numeric' });
  }

  function showCard(c) {
    card.textContent = '';
    var close = el('button', '×', 'close');
    close.type = 'button';
    close.setAttribute('aria-label', 'Close club details');
    close.addEventListener('click', function () { select(null); });

    var meta = c.t + ' · ' + c.d + ' district' + (c.h ? ' · ' + c.h + ' holes' : '');
    var title = el('h3');
    var page = el('a', c.n);
    page.href = c.u;
    title.appendChild(page);
    var status = el('p', '', 'status');
    status.appendChild(el('span', c.o ? String(c.o) : '', 'pin ' + (c.p ? 'done' : 'todo') + (c.o ? ' num' : '')));
    var line = 'Still to play · not yet rated';
    if (c.p) {
      line = (c.o ? 'Course ' + c.o + ' · played ' : 'Played ') + niceDate(c.p);
      if (c.s) line += ' · shot ' + c.s;
      line += c.k ? ' · ' + c.k + ' kiwis out of 5' : ' · rating to come';
    }
    status.appendChild(document.createTextNode(line));
    var matchLine = c.m ? el('p', 'Match: ' + c.m, 'match-line') : null;

    var links = el('p', '', 'links');
    var dir = el('a', 'Directions', 'btn');
    dir.href = 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(c.n + ', ' + c.t + ', New Zealand') + (c.g ? '&query_place_id=' + c.g : '');
    dir.rel = 'noopener';
    links.appendChild(dir);
    if (c.v || c.ig || c.tt) {
      [[c.v, 'YouTube', 'btn btn-flag'], [c.ig, 'Instagram', 'btn'], [c.tt, 'TikTok', 'btn']].forEach(function (f) {
        if (!f[0]) return;
        var a = el('a', f[1], f[2]);
        a.href = f[0];
        a.rel = 'noopener';
        links.appendChild(a);
      });
    } else if (!c.p) {
      // drops the club into the match card further up the page
      var play = el('a', 'Play me here', 'btn btn-flag');
      play.href = '#match=' + c.id;
      links.appendChild(play);
    }
    var more = el('a', 'Club page', 'btn');
    more.href = c.u;
    links.appendChild(more);

    card.appendChild(close);
    card.classList.toggle('has-photo', !!c.ph);
    if (c.ph) {
      var pic = el('a', '', 'photo');
      pic.href = c.u;
      var img = el('img');
      img.src = c.ph;
      img.alt = '';
      pic.appendChild(img);
      card.appendChild(pic);
    }
    card.appendChild(title);
    card.appendChild(el('p', meta));
    card.appendChild(status);
    if (matchLine) card.appendChild(matchLine);
    if (c.note) card.appendChild(el('p', c.note));
    card.appendChild(links);
    card.hidden = false;
  }

  function select(id, opts) {
    opts = opts || {};
    if (selected) {
      var was = $('li[data-id="' + selected + '"]', list);
      if (was) was.classList.remove('on');
      if (dots[selected]) dots[selected].classList.remove('on');
      if (markers[selected]) markers[selected].setStyle(markerStyle(byId[selected], false));
    }
    selected = id && byId[id] ? id : null;
    if (!selected) { card.hidden = true; return; }

    var c = byId[selected];
    var li = $('li[data-id="' + selected + '"]', list);
    if (li) {
      if (li.hidden) { q.value = ''; fDistrict.value = ''; fState.value = ''; applyFilters(false); }
      li.classList.add('on');
      if (opts.scrollList) list.scrollTop = li.offsetTop - list.offsetTop - 60;
    }
    // On a phone the map sits above the list, so a club picked from the list opens right under its row.
    if (li && opts.fromList && phone.matches) {
      li.appendChild(card);
      list.scrollTop = li.offsetTop - list.offsetTop;
    } else if (card.parentNode !== mapSide) {
      mapSide.appendChild(card);
    }
    if (dots[selected]) dots[selected].classList.add('on');
    if (markers[selected]) {
      markers[selected].setStyle(markerStyle(c, true)).bringToFront();
      // land at the zoom Google Maps opens a golf course at, so the whole course fills the map
      map.flyTo(c.ll, 17, { animate: true, duration: 1.2 });
    }
    showCard(c);
  }

  q.addEventListener('input', function () { applyFilters(true); });
  fDistrict.addEventListener('change', function () { applyFilters(true); });
  fState.addEventListener('change', function () { applyFilters(true); });
  $('.filters').addEventListener('submit', function (e) { e.preventDefault(); });
  clear.addEventListener('click', function () {
    q.value = ''; fDistrict.value = ''; fState.value = '';
    applyFilters(true);
    q.focus();
  });
  // Each row is a real link to the club's page. A plain click opens the club on the map instead.
  list.addEventListener('click', function (e) {
    if (e.target.closest('.club-card')) return;
    var li = e.target.closest('li[data-id]');
    if (!li || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    select(li.dataset.id, { fromList: true });
  });

  // the dot map in the hero jumps to the same club on the real map
  if (heroMap) heroMap.addEventListener('click', function (e) {
    var id = e.target.dataset && e.target.dataset.id;
    if (!id) return;
    wanted = id;
    loadMap();
    jump('#map');
  });

  /* ---------- the Leaflet map, fetched only once someone gets near it ---------- */
  function loadMap() {
    if (map) {
      if (wanted) { select(wanted, { scrollList: true }); wanted = null; }
      return;
    }
    if (loading) return;
    loading = true;
    loadLeaflet('', startMap, function () {
      wait.textContent = 'The map couldn’t load. The club list still works, and every club page has a directions link.';
    });
  }

  function startMap() {
    map = makeMap(box, function () {
      clubs.forEach(function (c) {
        if (markers[c.id]) markers[c.id].setStyle(markerStyle(c, c.id === selected));
      });
    });

    var still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    var route = drawRoute(map, clubs, !still, function (c) {
      if (markers[c.id]) markers[c.id].setStyle(markerStyle(c, c.id === selected));
    });
    labels = route.labels;
    clubs.forEach(function (c) {
      var m = L.circleMarker(c.ll, markerStyle(c, false));
      m.bindTooltip((c.o ? c.o + '. ' : '') + c.n, { direction: 'top', offset: [0, -10] });
      m.on('click', function (e) {
        L.DomEvent.stopPropagation(e);
        select(c.id, { scrollList: true, pan: false });
      });
      markers[c.id] = m.addTo(map);
    });

    // A button under + and −: close the club and fly back out to the whole island.
    var island = L.latLngBounds(clubs.map(function (c) { return c.ll; })).pad(0.08);
    var Reset = L.Control.extend({
      options: { position: 'topleft' },
      onAdd: function () {
        var bar = L.DomUtil.create('div', 'leaflet-bar map-reset');
        var b = L.DomUtil.create('a', '', bar);
        b.href = '#map';
        b.setAttribute('role', 'button');
        b.title = 'Show the whole South Island';
        b.setAttribute('aria-label', 'Show the whole South Island');
        b.innerHTML = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 8V3h5M17 8V3h-5M3 12v5h5M17 12v5h-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square"/></svg><span>Whole island</span>';
        L.DomEvent.disableClickPropagation(bar);
        L.DomEvent.on(b, 'click', function (e) {
          L.DomEvent.preventDefault(e);
          select(null);
          map.flyToBounds(island, { maxZoom: 12, duration: 1.2 });
        });
        return bar;
      }
    });
    map.addControl(new Reset());
    applyFilters(true);
    // run the route once the map is properly in view
    if ('IntersectionObserver' in window) {
      var watch = new IntersectionObserver(function (entries) {
        if (!entries[0].isIntersecting) return;
        watch.disconnect();
        setTimeout(route.play, 400);
      }, { threshold: 0.5 });
      watch.observe(box);
    } else route.play();
    if (wanted) {
      select(wanted, { scrollList: true });
      wanted = null;
      jump('#map');
    }
  }

  // Links into this page: #district=otago filters the map, #club=wanaka opens a club on it,
  // #match=wanaka puts the club on the match card.
  function readHash() {
    var m = /^#(district|club|match)=([a-z0-9-]+)$/.exec(location.hash);
    if (!m) return false;
    if (m[1] === 'match') {
      if (byId[m[2]]) choose(byId[m[2]]);
      jump('#match');
      return false;
    }
    if (m[1] === 'district' && $('option[value="' + m[2] + '"]', fDistrict)) {
      q.value = ''; fState.value = ''; fDistrict.value = m[2];
      select(null);
    }
    if (m[1] === 'club' && byId[m[2]]) wanted = m[2];
    jump('#map');
    return true;
  }
  var wait = el('p', 'Loading the map…', 'map-wait');
  box.textContent = '';
  box.appendChild(wait);
  var forMap = readHash();
  applyFilters(false);
  window.addEventListener('hashchange', function () {
    if (!readHash()) return;
    applyFilters(true);
    loadMap();
  });

  if (forMap || location.hash === '#map' || !('IntersectionObserver' in window)) {
    loadMap();
  } else {
    var io = new IntersectionObserver(function (entries) {
      if (entries.some(function (en) { return en.isIntersecting; })) { io.disconnect(); loadMap(); }
    }, { rootMargin: '600px' });
    io.observe(box);
  }
})();

// The route on the home page: mark legs already done and the one under way today. Done here rather than
// in build.py, because the pages are only rebuilt when the data changes.
(function () {
  var legs = document.querySelectorAll('.route-rows li[data-from]');
  if (!legs.length) return;
  var d = new Date();
  var today = d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
  Array.prototype.forEach.call(legs, function (li) {
    if (li.getAttribute('data-to') < today) li.classList.add('done');
    else if (li.getAttribute('data-from') <= today && !li.classList.contains('r-break')) li.classList.add('now');
  });
})();
