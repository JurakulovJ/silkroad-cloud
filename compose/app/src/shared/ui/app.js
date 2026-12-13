document.addEventListener('DOMContentLoaded', function () {
  var MAX = 100 * 1024 * 1024;

  function size(n) { return n < 1048576 ? Math.max(1, Math.round(n / 1024)) + ' KB' : (n / 1048576).toFixed(1) + ' MB'; }
  function close(d) {                                     // play the closing animation first
    if (!d.open || d.classList.contains('closing')) return;
    d.classList.add('closing');
    setTimeout(function () { d.classList.remove('closing'); d.close(); }, 160);
  }

  // Windows: [data-open=id] opens a <dialog>; [data-close], Escape or a click outside closes it.
  document.querySelectorAll('[data-open]').forEach(function (b) {
    b.addEventListener('click', function () { document.getElementById(b.dataset.open).showModal(); });
  });
  document.addEventListener('mousedown', function (e) { if (e.target.matches('dialog')) close(e.target); });
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-close]');
    if (b) close(b.closest('dialog'));
  });

  // A ripple where a button was pressed.
  document.addEventListener('pointerdown', function (e) {
    var b = e.target.closest('button, .btn');
    if (!b || b.disabled) return;
    var r = b.getBoundingClientRect(), dot = document.createElement('i');
    dot.className = 'ripple';
    dot.style.left = e.clientX - r.left + 'px'; dot.style.top = e.clientY - r.top + 'px';
    b.appendChild(dot);
    setTimeout(function () { dot.remove(); }, 600);
  });

  // Ask before deleting, in a window that matches the portal.
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      if (f.dataset.sure) return;
      e.preventDefault();
      var d = document.createElement('dialog');
      d.className = 'modal small';
      d.innerHTML = '<h2>Are you sure?</h2><p class="filename"></p><div class="actions"><button type="button" class="light" data-close>Cancel</button><button type="button" class="danger">Delete</button></div>';
      d.querySelector('p').textContent = f.dataset.confirm;
      d.querySelector('.danger').addEventListener('click', function () { f.dataset.sure = 1; close(d); f.requestSubmit(); });
      d.addEventListener('close', function () { d.remove(); });
      document.body.appendChild(d);
      d.showModal();
    });
  });

  // A spinner on the pressed button while the next page loads; this also stops double clicks.
  document.querySelectorAll('form:not(.upload)').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      if (e.defaultPrevented) return;
      var b = e.submitter || f.querySelector('button');
      if (b) { b.classList.add('busy'); b.disabled = true; }
    });
  });
  window.addEventListener('pageshow', function (e) {      // coming back with the Back button
    if (e.persisted) document.querySelectorAll('.busy').forEach(function (b) { b.classList.remove('busy'); b.disabled = false; });
  });

  document.querySelectorAll('.filters select').forEach(function (s) {
    s.addEventListener('change', function () { s.form.requestSubmit(); });
  });

  document.querySelectorAll('form.upload').forEach(function (f) {
    var input = f.elements.file, title = f.elements.title, drop = f.querySelector('.drop'), out = f.querySelector('.status'),
        bar = f.querySelector('progress'), button = f.querySelector('button:not([type=button])'), auto = '', request = null;
    function say(text, bad) { out.textContent = text; out.classList.toggle('bad', !!bad); }

    input.addEventListener('change', function () {
      var file = input.files[0], big = file && file.size > MAX;
      drop.classList.toggle('has', !!file);
      drop.querySelector('b').textContent = file ? file.name : 'Drop a file here, or click to choose';
      drop.querySelector('.muted').textContent = file ? size(file.size) + ' - click to change' : 'Max 100 MB per file';
      input.setCustomValidity(big ? 'This file is larger than 100 MB.' : '');
      say(big ? 'This file is larger than 100 MB.' : '', big);
      if (file && (!title.value || title.value === auto))   // suggest a title, but keep one the user typed
        title.value = auto = file.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').slice(0, title.maxLength);
    });
    ['dragenter', 'dragover'].forEach(function (n) { drop.addEventListener(n, function () { drop.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (n) { drop.addEventListener(n, function () { drop.classList.remove('over'); }); });
    f.closest('dialog').addEventListener('close', function () { if (request) request.abort(); });

    f.addEventListener('submit', function (e) {
      e.preventDefault();
      if (request) return;                                // a second click must not upload the file twice
      var file = input.files[0], x = request = new XMLHttpRequest();
      function stop(text) { request = null; button.disabled = false; button.classList.remove('busy'); bar.hidden = true; say(text, true); }
      button.disabled = true; button.classList.add('busy'); bar.value = 0; bar.hidden = false; say('Starting...');
      x.open('POST', '/upload');
      x.setRequestHeader('X-CSRF', f.dataset.csrf);
      x.setRequestHeader('X-Filename', encodeURIComponent(file.name));
      [['X-Title', 'title'], ['X-Kind', 'kind'], ['X-Course', 'course'], ['X-Description', 'description'], ['X-Owner', 'owner']].forEach(function (h) {
        if (f.elements[h[1]]) x.setRequestHeader(h[0], encodeURIComponent(f.elements[h[1]].value));
      });
      x.upload.onprogress = function (ev) {
        if (!ev.lengthComputable) return;
        bar.value = ev.loaded * 100 / ev.total;
        say(ev.loaded < ev.total ? 'Uploading ' + Math.round(bar.value) + '%' : 'Saving...');
      };
      x.onload = function () {
        var m;
        try { m = JSON.parse(x.responseText).message; }
        catch (_) { m = x.status === 413 ? 'File too large (max 100 MB).' : x.status === 429 ? 'Too many requests, wait a moment.' : 'Upload failed (' + x.status + ').'; }
        if (x.status !== 200) return stop(m);
        button.classList.remove('busy'); button.classList.add('done'); say(m);
        setTimeout(function () { location.reload(); }, 900);
      };
      x.onerror = function () { stop('Network error.'); };
      x.onabort = function () { stop('Upload cancelled.'); };
      x.send(file);
    });
  });
});
