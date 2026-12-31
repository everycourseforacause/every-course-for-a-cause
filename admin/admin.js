/* Trip desk: edits data/clubs.json and data/chapter.json in the site's repository.
   Saving makes a commit; the site rebuilds itself from that a minute or two later. */
(function () {
  'use strict';

  var cfg = window.DESK;
  var API = 'https://api.github.com/repos/' + cfg.repo + '/contents/';
  var STORE = 'ecfc-desk-key';
  // On your own machine (python -m http.server) the key "demo" opens the desk without saving anything.
  var local = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);

  var $ = function (s) { return document.querySelector(s); };
  var key = null, demo = false;
  var clubs = [], clubsSha = null, chapter = null, chapterSha = null;
  var current = null;

  var signin = $('#signin'), desk = $('#desk'), editor = $('#editor'), notice = $('#notice');

  /* ---------- talking to the repository ---------- */
  function decode(b64) {
    var bin = atob(b64.replace(/\s/g, ''));
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder().decode(bytes);
  }
  function encode(text) {
    var bytes = new TextEncoder().encode(text), bin = '';
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin);
  }
  function call(path, opts) {
    opts = opts || {};
    opts.headers = { Authorization: 'Bearer ' + key, Accept: 'application/vnd.github+json' };
    return fetch(path, opts).then(function (r) {
      if (r.ok) return r.json();
      var e = new Error(r.status === 401 ? 'That key wasn’t accepted.' :
        r.status === 403 || r.status === 404 ? 'That key can’t reach the site’s files.' :
        r.status === 409 || r.status === 422 ? 'conflict' : 'Something went wrong (' + r.status + ').');
      e.status = r.status;
      throw e;
    });
  }
  function read(path) {
    if (demo) {
      return fetch('../' + path, { cache: 'no-store' }).then(function (r) { return r.json(); })
        .then(function (data) { return { data: data, sha: 'demo' }; });
    }
    return call(API + path + '?ref=' + cfg.branch + '&t=' + Date.now()).then(function (f) {
      return { data: JSON.parse(decode(f.content)), sha: f.sha };
    });
  }
  function write(path, text, sha, message) {
    if (demo) return Promise.resolve({ content: { sha: 'demo' } });
    return call(API + path, {
      method: 'PUT',
      body: JSON.stringify({ message: message, content: encode(text), sha: sha, branch: cfg.branch })
    });
  }
  // one club per line, so each save shows up as a one-line change
  function clubsText() { return '[\n' + clubs.map(function (c) { return JSON.stringify(c); }).join(',\n') + '\n]\n'; }

  /* ---------- messages ---------- */
  function say(text, bad) {
    notice.textContent = text;
    notice.classList.toggle('bad', !!bad);
    notice.hidden = !text;
  }
  var SAVED = demo ? '' : 'Saved. The website updates in about two minutes.';

  /* ---------- sign in ---------- */
  function open() {
    return Promise.all([read(cfg.clubs), read(cfg.chapter)]).then(function (got) {
      clubs = got[0].data; clubsSha = got[0].sha;
      chapter = got[1].data; chapterSha = got[1].sha;
      signin.hidden = true;
      desk.hidden = false;
      $('#signout').hidden = false;
      SAVED = demo ? 'Practice mode: nothing was saved.' : 'Saved. The website updates in about two minutes.';
      drawList();
      fillFund();
    });
  }
  signin.addEventListener('submit', function (e) {
    e.preventDefault();
    var msg = $('#signin-msg');
    key = $('#key').value.trim();
    demo = local && key === 'demo';
    msg.textContent = 'Checking…';
    open().then(function () {
      if (!demo && $('#remember').checked) localStorage.setItem(STORE, key);
      $('#key').value = '';
    }).catch(function (err) {
      key = null;
      msg.textContent = err.message === 'conflict' ? 'Something went wrong. Try again.' : err.message;
    });
  });
  $('#signout').addEventListener('click', function () {
    localStorage.removeItem(STORE);
    location.reload();
  });

  /* ---------- the course list ---------- */
  var find = $('#find'), show = $('#show'), list = $('#courses');
  function drawList() {
    var q = find.value.trim().toLowerCase(), want = show.value, played = 0;
    list.textContent = '';
    clubs.slice().sort(function (x, y) { return x.name.localeCompare(y.name); }).forEach(function (c) {
      if (c.played) played++;
      if (want === 'todo' && c.played) return;
      if (want === 'done' && !c.played) return;
      if (q && (c.name + ' ' + c.town + ' ' + c.district).toLowerCase().indexOf(q) < 0) return;
      var li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button';
      b.innerHTML = '<span class="pin ' + (c.played ? 'done' : 'todo') + '"></span><span><b></b><small></small></span><span class="state"></span>';
      b.querySelector('b').textContent = c.name;
      b.querySelector('small').textContent = c.town + ' · ' + c.district;
      b.querySelector('.state').textContent = c.played ? 'Played' + (c.kiwis ? ' · ' + c.kiwis + ' kiwis' : '') : '';
      b.addEventListener('click', function () { edit(c); });
      li.appendChild(b);
      list.appendChild(li);
    });
    $('#n-played').textContent = played;
    $('#n-total').textContent = clubs.length;
  }
  find.addEventListener('input', drawList);
  show.addEventListener('change', drawList);

  /* ---------- one course ---------- */
  function edit(c) {
    current = c;
    $('#e-name').textContent = c.name;
    $('#e-where').textContent = c.town + ' · ' + c.district;
    $('#e-played').value = c.played || '';
    $('#e-score').value = c.score || '';
    // a rating between the halves, such as 4.6, gets its own choice so saving doesn't lose it
    var k = $('#e-kiwis'), own = k.querySelector('.own');
    if (own) own.remove();
    k.value = c.kiwis ? String(c.kiwis) : '';
    if (c.kiwis && k.value !== String(c.kiwis)) {
      own = new Option(String(c.kiwis));
      own.className = 'own';
      k.add(own);
      k.value = String(c.kiwis);
    }
    $('#e-video').value = c.video || '';
    $('#e-insta').value = c.instagram || '';
    $('#e-tiktok').value = c.tiktok || '';
    var m = c.match || {};
    $('#e-m-with').value = m.with || '';
    $('#e-m-result').value = m.result || 'won';
    $('#e-m-by').value = m.by || 'them';
    $('#e-m-gift').value = m.gift == null ? '' : m.gift;
    $('#e-note').value = c.note || '';
    $('#e-holes').value = c.holes || '';
    $('#e-site').value = c.website || '';
    $('#e-view').href = '../' + c.district.toLowerCase() + '/' + c.id + '/';
    googleBox();
    say('');
    desk.hidden = true;
    editor.hidden = false;
    window.scrollTo(0, 0);
  }
  // ---------- post the review on Google too ----------
  // Google has no way for another site to post a review, so this copies the story and opens the
  // club's own "Write a review" box on Google: pick the stars, paste, add photos, post.
  function googleBox() {
    var c = current, box = $('#e-google');
    var played = $('#e-played').value, note = $('#e-note').value.trim();
    box.hidden = !(c && c.place && played);
    if (box.hidden) return;
    var k = Number($('#e-kiwis').value);
    var stars = !k ? 'your stars' : (k % 1 ? Math.floor(k) + ' or ' + Math.ceil(k) + ' stars (it’s ' + k + ' kiwis here)'
                                          : k + (k === 1 ? ' star' : ' stars') + ' (your Kiwi rating)');
    $('#e-google-how').textContent = 'Copies the story, your score and the match, then opens ' + c.name + '’s “Write a review” on Google. ' +
      'Sign in if it asks, give it ' + stars + ', paste the story, add your photos and post.';
    $('#e-google-btn').disabled = !note;
    $('#e-google-msg').textContent = note ? '' : 'Write the story above first.';
  }
  $('#e-m-result').addEventListener('change', function () {
    $('#e-m-by').value = { won: 'them', lost: 'me', halved: 'both' }[this.value];
  });

  // what goes in the Google review: the story, then the score and the match
  function googleText() {
    var lines = [$('#e-note').value.trim()];
    var score = $('#e-score').value.trim();
    if (score) lines.push('Shot ' + score + '.');
    var who = $('#e-m-with').value.trim();
    if (who) {
      var r = $('#e-m-result').value, gift = $('#e-m-gift').value, by = $('#e-m-by').value;
      var line = r === 'won' ? 'Played a match against ' + who + ' and won.'
               : r === 'lost' ? 'Played a match against ' + who + ' and lost.'
               : 'Played a match against ' + who + ': all square.';
      if (gift) line += ' ' + (by === 'me' ? 'I gave $' : by === 'both' ? 'We each gave $' : who + ' gave $') + gift + ' to BetterMan.';
      lines.push(line);
    }
    return lines.join('\n\n');
  }

  ['#e-played', '#e-kiwis', '#e-note'].forEach(function (id) {
    $(id).addEventListener('input', googleBox);
    $(id).addEventListener('change', googleBox);
  });
  $('#e-google-btn').addEventListener('click', function () {
    var note = googleText(), msg = $('#e-google-msg');
    var done = function () { msg.textContent = 'Copied. In Google’s box, press and hold, then Paste.'; };
    var fail = function () { msg.textContent = 'Couldn’t copy by itself: select the story above and copy it.'; };
    // copy while this page still has focus, then open Google inside the same tap so it isn't blocked as a pop-up
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(note).then(done, fail);
    else fail();
    window.open('https://search.google.com/local/writereview?placeid=' + encodeURIComponent(current.place), '_blank', 'noopener');
  });

  function closeEditor() {
    editor.hidden = true;
    desk.hidden = false;
    drawList();
    window.scrollTo(0, 0);
  }
  $('#back').addEventListener('click', closeEditor);
  $('#e-today').addEventListener('click', function () {
    var d = new Date();
    $('#e-played').value = d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
  });

  editor.addEventListener('submit', function (e) {
    e.preventDefault();
    var c = current, before = JSON.stringify(c), btn = $('#e-save');
    var val = function (id) { return $(id).value.trim() || null; };
    c.played = val('#e-played');
    c.score = val('#e-score');
    c.kiwis = $('#e-kiwis').value ? Number($('#e-kiwis').value) : null;
    c.video = val('#e-video');
    c.instagram = val('#e-insta');
    c.tiktok = val('#e-tiktok');
    c.match = val('#e-m-with') ? {
      with: val('#e-m-with'), result: $('#e-m-result').value, by: $('#e-m-by').value,
      gift: $('#e-m-gift').value === '' ? null : Number($('#e-m-gift').value)
    } : null;
    c.note = val('#e-note');
    c.holes = $('#e-holes').value ? Number($('#e-holes').value) : null;
    c.website = val('#e-site');
    if (JSON.stringify(c) === before) { closeEditor(); return; }

    btn.disabled = true;
    btn.textContent = 'Saving…';
    write(cfg.clubs, clubsText(), clubsSha, 'Update ' + c.name).then(function (res) {
      clubsSha = res.content.sha;
      closeEditor();
      say(c.name + ': ' + SAVED);
    }).catch(function (err) {
      Object.assign(c, JSON.parse(before));
      closeEditor();
      if (err.message === 'conflict') {
        // someone (or another device) saved since this page loaded: fetch the latest and ask for a retry
        read(cfg.clubs).then(function (got) { clubs = got.data; clubsSha = got.sha; drawList(); });
        say('The course list changed since you opened this page, so that save didn’t go through. It’s refreshed now. Please make the change again.', true);
      } else {
        say(err.message + ' Nothing was saved.', true);
      }
    }).then(function () {
      btn.disabled = false;
      btn.textContent = 'Save course';
    });
  });

  /* ---------- fundraising ---------- */
  var fund = $('#tab-fund');
  function fillFund() {
    var f = chapter.fundraiser || {};
    $('#f-page').value = f.page || '';
    $('#f-widget').value = f.widget || '';
    $('#f-raised').value = f.raised == null ? '' : f.raised;
    $('#f-goal').value = f.goal == null ? '' : f.goal;
  }
  fund.addEventListener('submit', function (e) {
    e.preventDefault();
    var before = JSON.stringify(chapter.fundraiser);
    var num = function (id) { return $(id).value === '' ? null : Number($(id).value); };
    var raised = num('#f-raised');
    chapter.fundraiser = {
      page: $('#f-page').value.trim() || null,
      widget: $('#f-widget').value.trim() || null,
      goal: num('#f-goal'),
      raised: raised,
      as_of: raised == null ? null : new Date().toLocaleDateString('en-NZ', { day: 'numeric', month: 'long', year: 'numeric' })
    };
    write(cfg.chapter, JSON.stringify(chapter, null, 2) + '\n', chapterSha, 'Update fundraising').then(function (res) {
      chapterSha = res.content.sha;
      say('Fundraising: ' + SAVED);
    }).catch(function (err) {
      chapter.fundraiser = JSON.parse(before);
      say((err.message === 'conflict' ? 'The settings changed since you opened this page. Reload and try again.' : err.message) + ' Nothing was saved.', true);
    });
  });

  /* ---------- tabs ---------- */
  document.querySelectorAll('.tabs button').forEach(function (b) {
    b.addEventListener('click', function () {
      document.querySelectorAll('.tabs button').forEach(function (x) { x.classList.toggle('on', x === b); });
      $('#tab-courses').hidden = b.dataset.tab !== 'courses';
      fund.hidden = b.dataset.tab !== 'fund';
      say('');
    });
  });

  /* ---------- start ---------- */
  key = localStorage.getItem(STORE);
  if (key) {
    open().catch(function () { key = null; localStorage.removeItem(STORE); signin.hidden = false; });
  } else {
    signin.hidden = false;
  }
})();
