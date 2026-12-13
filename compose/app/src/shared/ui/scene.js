// Silk Road scene for <canvas class="scene"> (split screen) and <canvas class="strip"> (banner): drifting clouds,
// a domed city and a walking camel, drawn in code at low resolution and enlarged to visible pixels.
// The pointer lights up nearby pixels; a click makes the camel hop.
document.addEventListener('DOMContentLoaded', function () {
  var canvas = document.querySelector('canvas.scene, canvas.strip');
  if (!canvas) return;
  var CELL = 4, SKY_EVERY = .15;                          // canvas pixels per cell; seconds between cloud updates
  var still = matchMedia('(prefers-reduced-motion: reduce)');
  var ctx = canvas.getContext('2d');
  function layer() { var c = document.createElement('canvas'); return { el: c, ctx: c.getContext('2d') }; }
  var small = layer(), front = layer(), mesh = layer(), g = small.ctx;
  var cols = 0, rows = 0, scale = 1, sky, back, near, pointer = null, hopAt = -9, time = 0, last = 0, skyAt = -1;

  function rgb(r, gr, b) { return (255 << 24 | b << 16 | gr << 8 | r) >>> 0; }
  var BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map(function (n) { return (n + .5) / 16; });
  var SKY = [rgb(10, 120, 205), rgb(24, 146, 222), rgb(56, 174, 235), rgb(112, 204, 243), rgb(178, 229, 247)];
  var CLOUD = [rgb(186, 212, 226), rgb(232, 241, 246), rgb(255, 255, 255)], SUN = rgb(255, 214, 92), GLOW = rgb(255, 232, 160);
  var WALL = rgb(214, 160, 104), SHADE = rgb(178, 124, 78), DOOR = rgb(110, 66, 44), GOLD = rgb(255, 206, 84);
  var TILE = [rgb(92, 214, 206), rgb(32, 168, 172), rgb(14, 116, 130)];
  var SAND = [[rgb(255, 226, 150), rgb(248, 204, 112)], [rgb(250, 198, 92), rgb(236, 168, 62)], [rgb(228, 146, 48), rgb(196, 108, 34)]];

  // Walk cycle, in camel units (the camel is about 110 units tall). A foot on the ground moves back exactly as
  // fast as the sand does, so it never slides.
  var CYCLE = 1.5, STANCE = .64, STRIDE = 34, SPEED = STRIDE / (STANCE * CYCLE);

  function hash(x, y) { var n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return n - Math.floor(n); }
  function noise(x, y) {
    var ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
    var a = hash(ix, iy), b = hash(ix + 1, iy), c = hash(ix, iy + 1), d = hash(ix + 1, iy + 1);
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
  }
  function offset(i) { return time * SPEED * scale * [.3, 1, 1.9][i]; }
  function dune(i, x) {                                   // height of the sand at screen column x
    var s = x + offset(i);
    return rows * [.66, .77, .9][i] + Math.sin(s * [.03, .023, .033][i] + i * 2) * rows * .03 + Math.sin(s * .009 + i) * rows * .025;
  }
  function block(x, y, w, h, c) {
    for (var j = Math.max(0, y); j < Math.min(rows, y + h); j++)
      for (var i = Math.max(0, x); i < Math.min(cols, x + w); i++) sky.px[j * cols + i] = c;
  }

  function paintSky() {
    var sunX = cols * .2, sunY = rows * .2, sunR = Math.min(cols, rows * 1.4) * .08, f = CELL / 6;
    for (var y = 0; y < rows; y++) for (var x = 0; x < cols; x++) {
      var d = BAYER[(y & 3) * 4 + (x & 3)], c = SKY[Math.min(4, Math.floor(y / (rows * .7) * 4 + d))];
      var r = Math.hypot(x - sunX, y - sunY);
      if (r < sunR) c = SUN; else if (r < sunR * 1.7 && d > .7) c = GLOW;
      if (y < rows * .72) {
        var u = x * .045 * f + time * .05, v = y * .08 * f;
        var cloud = noise(u, v) * .6 + noise(u * 2.3, v * 2.3) * .28 + noise(u * 5, v * 5) * .12 - .56 - Math.max(0, y / rows - .4) * .9;
        if (cloud > 0) c = CLOUD[cloud + d * .06 > .13 ? 2 : cloud + d * .05 > .05 ? 1 : 0];
      }
      sky.px[y * cols + x] = c;
    }
    paintCity();
  }
  function paintCity() {
    var base = Math.round(rows * .69), k = rows / 110;
    [[.6, 7, 11], [.79, 10, 18], [.97, 7, 10]].forEach(function (t) {
      var cx = Math.round(cols * t[0]), r = Math.round(t[1] * k), h = Math.round(t[2] * k), tall = r * 1.4;
      block(cx - r, base - h, r * 2 + 1, h + 9, WALL);
      block(cx + Math.round(r * .4), base - h, r - Math.round(r * .4) + 1, h + 9, SHADE);
      for (var y = 0; y <= tall; y++) {
        var half = r * (1 - Math.pow(y / tall, 2.4));     // pointed dome
        for (var x = -r; x <= r; x++) if (Math.abs(x) <= half) block(cx + x, base - h - y, 1, 1, TILE[x > half * .4 ? 2 : x < -half * .4 ? 0 : 1]);
      }
      block(cx, Math.round(base - h - tall - 3 * k), 1, Math.round(3 * k) + 1, GOLD);
      block(cx - Math.round(r * .3), base - Math.round(h * .6), Math.round(r * .6) + 1, h, DOOR);
    });
    var gap = Math.round(14 * k);
    [-1, 1].forEach(function (side) {
      var w = Math.max(2, Math.round(3 * k)), h = Math.round(34 * k), x = Math.round(cols * .79) + side * gap - (w >> 1);
      block(x, base - h, w, h + 9, WALL); block(x + w - 1, base - h, 1, h + 9, SHADE);
      block(x - 1, base - h, w + 2, Math.max(1, Math.round(2 * k)), TILE[1]);
    });
  }
  function paintDune(px, i) {
    var off = Math.floor(offset(i));
    for (var x = 0; x < cols; x++) {
      var h = dune(i, x), slope = (dune(i, x + 4) - h) * .3;
      for (var y = Math.max(0, Math.round(h)); y < rows; y++)   // the pattern is fixed to the sand, so it does not flicker
        px[y * cols + x] = SAND[i][(y - h) / (rows * .2) + slope > BAYER[(y & 3) * 4 + ((x + off) & 3)] ? 1 : 0];
    }
  }

  // ---- camel: origin at the ground under the body, y up is negative, facing right
  function path(color, points) {
    g.fillStyle = color; g.beginPath(); g.moveTo(points[0][0], points[0][1]);
    points.slice(1).forEach(function (p) {
      if (p.length === 2) g.lineTo(p[0], p[1]); else if (p.length === 4) g.quadraticCurveTo(p[0], p[1], p[2], p[3]);
      else g.bezierCurveTo(p[0], p[1], p[2], p[3], p[4], p[5]);
    });
    g.closePath(); g.fill();
  }
  function taper(color, x1, y1, w1, x2, y2, w2) {         // a limb that gets thinner, with round ends
    var a = Math.atan2(y2 - y1, x2 - x1), s = Math.sin(a), c = Math.cos(a);
    g.fillStyle = color; g.beginPath();
    g.arc(x1, y1, w1, a + Math.PI / 2, a - Math.PI / 2); g.lineTo(x2 + s * w2, y2 - c * w2);
    g.arc(x2, y2, w2, a - Math.PI / 2, a + Math.PI / 2); g.closePath(); g.fill();
  }
  function leg(hipX, hipY, phase, hind, color, hoof, cx, ground, hop) {
    var p = ((time / CYCLE + phase) % 1 + 1) % 1, x, lift = 0;
    if (p < STANCE) x = STRIDE * (.5 - p / STANCE);
    else { var q = (p - STANCE) / (1 - STANCE), e = q * q * (3 - 2 * q); x = STRIDE * (e - .5); lift = Math.sin(q * Math.PI) * 10; }
    x += hipX + (hind ? -2 : 2);
    var y = (dune(1, cx + x * scale) - ground) / scale - lift;
    if (hop) { x += (hipX - x) * .3 + (hind ? -7 : 7) * hop; y -= 5 * hop; }
    // two-bone reach: place the knee so that both bones keep their length
    var L1 = 27, L2 = 29, dx = x - hipX, dy = y - 4 - hipY, dist = Math.min(L1 + L2 - .5, Math.hypot(dx, dy));
    var a = Math.atan2(dy, dx), bend = Math.acos((L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist));
    var ka = a + (hind ? bend : -bend), kx = hipX + Math.cos(ka) * L1, ky = hipY + Math.sin(ka) * L1;
    taper(color, hipX, hipY, hind ? 9 : 7.5, kx, ky, 3.8);
    taper(color, kx, ky, 3.6, x, y - 4, 2.5);
    path(hoof, [[x - 4, y], [x - 4, y - 5, x, y - 5], [x + 5, y - 5, x + 6, y]]);
  }
  function drawCamel() {
    var cx = Math.round(cols * (canvas.className === 'strip' ? .32 : .4)), t = time / CYCLE, s = scale;
    var ground = (dune(1, cx - 26 * s) + dune(1, cx + 22 * s)) / 2, since = time - hopAt;
    var hop = since < .8 ? Math.sin(since / .8 * Math.PI) : 0, beat = t * Math.PI * 4;
    var bob = Math.cos(beat) * 1.1, nod = Math.sin(beat - .9), tail = Math.sin(t * Math.PI * 2);
    var tilt = Math.atan2(dune(1, cx + 22 * s) - dune(1, cx - 26 * s), 48 * s) * .6 + Math.sin(beat + .6) * .012 - hop * .06;

    g.save(); g.translate(cx, ground);
    g.fillStyle = 'rgba(94,46,8,' + (.3 - hop * .15) + ')';
    g.beginPath(); g.ellipse(2 * s, 2 * s, (46 - hop * 10) * s, 4.5 * s, 0, 0, 7); g.fill();
    g.translate(0, -hop * 26 * s); g.scale(s, s);
    var FAR = '#7a3d1a', HOOF = '#4a2410';
    leg(-25, -54 + bob, .5, true, FAR, HOOF, cx, ground, hop);       // far legs, behind the body
    leg(21, -54 + bob, .68, false, FAR, HOOF, cx, ground, hop);

    g.save(); g.translate(0, -56 + bob); g.rotate(tilt); g.translate(0, 56);
    g.strokeStyle = '#8f4a20'; g.lineWidth = 2.6; g.lineCap = 'round';
    g.beginPath(); g.moveTo(-40, -68); g.quadraticCurveTo(-49 - tail * 2, -60, -46 - tail * 5, -44); g.stroke();
    taper('#4f2611', -46 - tail * 5, -46, 2, -46 - tail * 6.5, -37, 2.8);

    var coat = g.createLinearGradient(0, -104, 0, -40);
    coat.addColorStop(0, '#d98a4a'); coat.addColorStop(.5, '#b9642c'); coat.addColorStop(1, '#8a4319');
    var hx = 66 + nod * 1.8, hy = -101 + nod * 1.4 - hop * 3;          // head: swings gently as it walks
    path(coat, [[22, -82], [40, -70, 46, -80, hx - 9, hy - 1], [hx + 4, hy + 7], [60, -62, 50, -48, 26, -50]]);   // neck
    path('#7a3d1a', [[58, -72], [57, -54, 44, -46, 28, -49], [42, -54, 50, -60, 58, -72]]);                        // throat mane
    path(coat, [[-41, -66], [-40, -80, -34, -84, -29, -88], [-25, -107, -15, -108, -10, -90], [-4, -82, 2, -82, 7, -90],
      [12, -108, 22, -107, 27, -86], [38, -80, 40, -62, 32, -52], [22, -42, 8, -42, -6, -44], [-18, -48, -28, -46, -34, -50], [-40, -54, -41, -60, -41, -66]]);
    path('#8f4a20', [[-27, -95], [-23, -108, -15, -108, -11, -95], [-15, -99], [-18, -94], [-22, -99]]);           // shaggy hump tops
    path('#8f4a20', [[10, -95], [13, -108, 21, -108, 25, -95], [21, -99], [18, -94], [14, -99]]);
    path('rgba(255,214,160,.3)', [[-36, -76], [-20, -86, 4, -76], [20, -78, 32, -70], [10, -70, -36, -76]]);      // light on the flank

    path('#128a8c', [[-11, -88], [-2, -81, 8, -88], [11, -60], [0, -56, -13, -60]]);                               // blanket
    path('#ffce54', [[-12.6, -66], [0, -62, 10.4, -66], [11, -62], [0, -58, -13, -62]]);
    path('#ffce54', [[-1.5, -79], [2.5, -74], [-1.5, -69], [-5.5, -74]]);
    for (var i = 0; i < 5; i++) taper('#c2410c', -11 + i * 5.2, -59, .9, -11 + i * 5.2 - Math.sin(beat + i * .5) * 1.4, -53, 1.1);

    g.save(); g.translate(hx, hy); g.rotate(nod * .04 - hop * .12);
    path('#8f4a20', [[-7, -6], [-11, -15, -4, -14], [-2, -10, -2, -6]]);                                           // ears
    path(coat, [[-9, 0], [-9, -10, 2, -11], [10, -10, 18, -5], [24, -3, 22, 3], [20, 8, 12, 7], [4, 9, -2, 8], [-9, 6, -9, 0]]);
    path('#e0a066', [[13, -5], [24, -4, 22, 3], [20, 8, 13, 7], [10, 1, 13, -5]]);                                 // muzzle
    path('#b9642c', [[-4, -6], [-7, -17, 0, -14], [2, -10, 1, -7]]);
    g.strokeStyle = '#5c2c12'; g.lineWidth = 1.2;
    g.beginPath(); g.moveTo(21, 3.5); g.quadraticCurveTo(16, 5, 12, 2.5); g.stroke();
    g.fillStyle = '#3a1a0a'; g.fillRect(19, -2.6, 2, 1.6);
    if (time % 4.2 > 4.05) { g.beginPath(); g.moveTo(2, -3); g.lineTo(7, -3); g.stroke(); }                        // blink
    else {
      g.beginPath(); g.ellipse(4.5, -3.4, 2.5, 2.3, 0, 0, 7); g.fill();
      g.fillStyle = '#fff'; g.fillRect(4.8, -4.8, 1.4, 1.4);
    }
    g.restore(); g.restore();

    leg(-27, -56 + bob, 0, true, '#a95826', HOOF, cx, ground, hop);   // near legs, over the body
    leg(23, -56 + bob, .18, false, '#a95826', HOOF, cx, ground, hop);
    g.restore();
  }

  function draw() {
    if (!cols || !rows) return;
    if (skyAt < 0 || time - skyAt >= SKY_EVERY) { paintSky(); skyAt = time; }
    back.px.set(sky.px); paintDune(back.px, 0); paintDune(back.px, 1);
    g.putImageData(back.img, 0, 0);
    drawCamel();
    near.px.fill(0); paintDune(near.px, 2);
    front.ctx.putImageData(near.img, 0, 0);
    g.drawImage(front.el, 0, 0);
    if (pointer) {
      var light = g.createRadialGradient(pointer.x, pointer.y, 0, pointer.x, pointer.y, 18);
      light.addColorStop(0, 'rgba(255,255,255,.5)'); light.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = light; g.fillRect(pointer.x - 18, pointer.y - 18, 36, 36);
    }
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(small.el, 0, 0, cols * CELL, rows * CELL);
    ctx.drawImage(mesh.el, 0, 0);
  }
  function buffer() { var img = g.createImageData(cols, rows); return { img: img, px: new Uint32Array(img.data.buffer) }; }
  function resize() {
    canvas.width = mesh.el.width = canvas.clientWidth; canvas.height = mesh.el.height = canvas.clientHeight;
    cols = Math.ceil(canvas.width / CELL); rows = Math.ceil(canvas.height / CELL);
    if (!cols || !rows) return;
    small.el.width = front.el.width = cols; small.el.height = front.el.height = rows;
    scale = rows > 90 ? Math.min(rows * .0031, cols * .0042) : rows * .0055;
    sky = buffer(); back = buffer(); near = buffer(); skyAt = -1;
    mesh.ctx.fillStyle = 'rgba(0,30,50,.13)';             // the mesh over the picture
    for (var x = 0; x < cols; x++) mesh.ctx.fillRect(x * CELL, 0, 1, canvas.height);
    for (var y = 0; y < rows; y++) mesh.ctx.fillRect(0, y * CELL, canvas.width, 1);
    draw();
  }
  function tick(now) {                                    // the browser pauses this in background tabs
    if (still.matches) return;
    time += Math.min(now - last, 60) / 1000; last = now; draw();
    requestAnimationFrame(tick);
  }
  canvas.addEventListener('pointermove', function (e) { pointer = { x: e.offsetX / CELL, y: e.offsetY / CELL }; });
  canvas.addEventListener('pointerleave', function () { pointer = null; });
  canvas.addEventListener('click', function () { if (time - hopAt > .8) hopAt = time; });
  still.addEventListener('change', function () { if (!still.matches) requestAnimationFrame(tick); });
  new ResizeObserver(resize).observe(canvas);
  requestAnimationFrame(tick);
});
