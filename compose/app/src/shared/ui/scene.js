// Pixel-art Silk Road scene for <canvas class="scene">: drifting clouds, a domed city and a walking camel.
// Everything is drawn in code (no image files). The pointer lights up nearby pixels; a click makes the camel hop.
document.addEventListener('DOMContentLoaded', function () {
  var canvas = document.querySelector('canvas.scene');
  if (!canvas) return;
  var CELL = 6, FRAME = 1000 / 12;
  var still = matchMedia('(prefers-reduced-motion: reduce)');
  var ctx = canvas.getContext('2d'), small = document.createElement('canvas'), sctx = small.getContext('2d');
  var cols, rows, img, pointer = null, hopAt = -9, time = 0, last = 0;
  var BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
  var SKY = [[10, 120, 205], [24, 146, 222], [56, 174, 235], [112, 204, 243], [178, 229, 247]];
  var SAND = [[[255, 226, 150], [248, 204, 112]], [[250, 198, 92], [236, 168, 62]], [[228, 146, 48], [196, 108, 34]]];
  var INK = { o: [178, 62, 18], l: [222, 98, 38], d: [92, 26, 10], s: [18, 148, 150], y: [255, 206, 84], w: [255, 250, 240] };
  var CAMEL = [
    '...................d.d..',
    '...................ooo..',
    '..................oowdo.',
    '..................oooooo',
    '.....ll.....ll....oooodo',
    '....llll...llll...ooo...',
    '...loooossssoool..oo....',
    '..looooosyysoooolooo....',
    '..oooooossssooooooo.....',
    '.dooooooyyyyoooooo......',
    '.d.oooooossooooooo......',
    'd..oooooooooooooo.......',
    '...dooooooooooood.......'
  ];

  function hash(x, y) { var n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return n - Math.floor(n); }
  function noise(x, y) {
    var ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
    var a = hash(ix, iy), b = hash(ix + 1, iy), c = hash(ix, iy + 1), d = hash(ix + 1, iy + 1);
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
  }
  function dither(x, y) { return (BAYER[(y & 3) * 4 + (x & 3)] + .5) / 16; }
  function dune(i, x) {
    var s = x + time * [1, 3, 7][i];
    return rows * [.66, .77, .9][i] + Math.sin(s * [.045, .035, .05][i] + i * 2) * rows * .03 + Math.sin(s * .013 + i) * rows * .025;
  }
  function put(x, y, c) {
    x = Math.round(x); y = Math.round(y);
    if (x < 0 || y < 0 || x >= cols || y >= rows) return;
    var p = (y * cols + x) * 4, glow = 0;
    if (pointer) glow = Math.max(0, 1 - Math.hypot(x - pointer.x, y - pointer.y) / 11) * .55;
    for (var k = 0; k < 3; k++) img.data[p + k] = c[k] + (255 - c[k]) * glow;
    img.data[p + 3] = 255;
  }
  function block(x, y, w, h, c) { for (var j = 0; j < h; j++) for (var i = 0; i < w; i++) put(x + i, y + j, c); }

  function drawSky() {
    var sunX = cols * .2, sunY = rows * .17, sunR = Math.min(cols, rows) * .08;
    for (var y = 0; y < rows; y++) for (var x = 0; x < cols; x++) {
      var d = dither(x, y), c = SKY[Math.min(4, Math.floor(y / (rows * .7) * 4 + d))];
      var r = Math.hypot(x - sunX, y - sunY);
      if (r < sunR) c = [255, 214, 92]; else if (r < sunR * 1.7 && d > .7) c = [255, 232, 160];
      var u = x * .045 + time * .05, v = y * .08;
      var n = noise(u, v) * .6 + noise(u * 2.3, v * 2.3) * .28 + noise(u * 5, v * 5) * .12;
      var cloud = n - .56 - Math.max(0, y / rows - .4) * .9;
      if (cloud > 0) c = cloud + d * .06 > .13 ? [255, 255, 255] : cloud + d * .05 > .05 ? [232, 241, 246] : [186, 212, 226];
      put(x, y, c);
    }
  }
  function drawCity() {
    var base = Math.round(rows * .69), k = Math.max(.5, rows / 110), wall = [214, 160, 104], shade = [178, 124, 78];
    [[.6, 7, 11], [.79, 10, 18], [.97, 7, 10]].forEach(function (t) {
      var cx = Math.round(cols * t[0]), r = Math.round(t[1] * k), h = Math.round(t[2] * k);
      block(cx - r, base - h, r * 2 + 1, h + 4, wall);
      block(cx + Math.round(r * .4), base - h, Math.round(r * .6) + 1, h + 4, shade);
      for (var y = 0; y <= r * 1.4; y++) for (var x = -r; x <= r; x++)
        if (Math.abs(x) <= r * (1 - Math.pow(y / (r * 1.4), 2.4)))     // pointed dome
          put(cx + x, base - h - y, x > r * .35 ? [14, 116, 130] : x < -r * .4 ? [92, 214, 206] : [32, 168, 172]);
      block(cx, base - h - Math.round(r * 1.4) - 3, 1, 4, INK.y);
      block(cx - Math.round(r * .3), base - Math.round(h * .65), Math.round(r * .6) + 1, h, [110, 66, 44]);
    });
    [.675, .885].forEach(function (u) {
      var x = Math.round(cols * u), w = Math.max(2, Math.round(3 * k)), h = Math.round(34 * k);
      block(x, base - h, w, h + 4, wall); block(x + w - 1, base - h, 1, h + 4, shade);
      block(x - 1, base - h, w + 2, 2, [32, 168, 172]);
    });
  }
  function drawDune(i) {
    for (var x = 0; x < cols; x++) {
      var top = Math.round(dune(i, x)), slope = dune(i, x + 3) - dune(i, x);
      for (var y = Math.max(0, top); y < rows; y++)
        put(x, y, SAND[i][(y - top) / (rows * .2) + slope * .35 > dither(x, y) ? 1 : 0]);
    }
  }
  function drawCamel() {
    var s = rows > 80 ? 2 : 1, left = Math.round(cols * .42 - 12 * s), ground = dune(1, left + 10 * s) + 3 * s;
    var since = time - hopAt, hop = since < .7 ? Math.sin(since / .7 * Math.PI) * 9 * s : 0;
    var top = Math.round(ground - 19 * s - hop), blink = time % 4 > 3.8;
    [[4, 0], [7, Math.PI], [12, Math.PI], [15, 0]].forEach(function (leg, n) {
      for (var j = 0; j < 7; j++) {
        var swing = Math.round(Math.sin(time * 5 + leg[1]) * j * .3);
        block(left + (leg[0] + swing) * s, top + (12 + j) * s, 2 * s, s, j === 6 ? INK.d : n % 2 ? INK.d : INK.o);
      }
    });
    CAMEL.forEach(function (row, j) {
      for (var i = 0; i < row.length; i++) {
        var c = INK[row[i]];
        if (!c) continue;
        if (blink && row[i] === 'w') c = INK.d;
        block(left + i * s, top + j * s, s, s, c);
      }
    });
  }
  function draw() {
    if (!cols || !rows) return;
    drawSky(); drawCity(); drawDune(0); drawDune(1); drawCamel(); drawDune(2);
    sctx.putImageData(img, 0, 0);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(small, 0, 0, cols * CELL, rows * CELL);
    ctx.fillStyle = 'rgba(0,30,50,.2)';                   // the mesh over the picture
    for (var x = 0; x < cols; x++) ctx.fillRect(x * CELL, 0, 1, canvas.height);
    for (var y = 0; y < rows; y++) ctx.fillRect(0, y * CELL, canvas.width, 1);
  }
  function resize() {
    canvas.width = canvas.clientWidth; canvas.height = canvas.clientHeight;
    cols = small.width = Math.ceil(canvas.width / CELL); rows = small.height = Math.ceil(canvas.height / CELL);
    if (!cols || !rows) return;
    img = sctx.createImageData(cols, rows);
    draw();
  }
  function tick(now) {                                    // the browser pauses this in background tabs
    if (still.matches) return;
    if (now - last >= FRAME) { time += Math.min(now - last, 200) / 1000; last = now; draw(); }
    requestAnimationFrame(tick);
  }
  canvas.addEventListener('pointermove', function (e) { pointer = { x: e.offsetX / CELL, y: e.offsetY / CELL }; });
  canvas.addEventListener('pointerleave', function () { pointer = null; });
  canvas.addEventListener('click', function () { hopAt = time; });
  still.addEventListener('change', function () { if (!still.matches) requestAnimationFrame(tick); });
  new ResizeObserver(resize).observe(canvas);
  requestAnimationFrame(tick);
});
