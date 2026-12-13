document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) { if (!confirm(f.dataset.confirm)) e.preventDefault(); });
  });
  document.querySelectorAll('form.upload').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var file = f.querySelector('input[type=file]').files[0], out = f.querySelector('.status');
      if (!file) { out.textContent = 'Choose a file first.'; return; }
      var owner = f.querySelector('select[name=owner]'), x = new XMLHttpRequest();
      x.open('POST', '/upload');
      x.setRequestHeader('X-CSRF', f.dataset.csrf);
      x.setRequestHeader('X-Filename', encodeURIComponent(file.name));
      if (owner) x.setRequestHeader('X-Owner', owner.value);
      x.upload.onprogress = function (ev) {
        if (ev.lengthComputable) out.textContent = 'Uploading ' + Math.round(ev.loaded * 100 / ev.total) + '%';
      };
      x.onload = function () {
        var m;
        try { m = JSON.parse(x.responseText).message; }
        catch (_) { m = x.status === 413 ? 'File too large (max 100 MB).' : x.status === 429 ? 'Too many requests, wait a moment.' : 'Upload failed (' + x.status + ').'; }
        out.textContent = m;
        if (x.status === 200) setTimeout(function () { location.reload(); }, 700);
      };
      x.onerror = function () { out.textContent = 'Network error.'; };
      x.send(file);
    });
  });
});
