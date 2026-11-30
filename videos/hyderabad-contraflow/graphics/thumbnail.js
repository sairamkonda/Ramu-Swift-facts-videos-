// Thumbnail / cover (1080x1920) for the contra-flow reel, drawn with the helpers in graphics.html.
// thumbnail.mjs loads graphics.html, adds this file, then calls window.drawThumb(avatarImg, badgeImg).
// Key content stays inside y 240-1680 so Instagram's 3:4 grid crop keeps it.

// like chip() in graphics.html, with a Telugu fallback font
function teChip(text, y) {
  ctx.save(); ctx.font = '800 36px Inter, NotoTe'; ctx.letterSpacing = '3px';
  const w = ctx.measureText(text).width + 70, x = W / 2 - w / 2;
  ctx.shadowColor = 'rgba(0,0,0,0.35)'; ctx.shadowBlur = 16; ctx.shadowOffsetY = 4;
  ctx.fillStyle = C.yellow; rr(x, y, w, 68, 34); ctx.fill(); ctx.shadowColor = 'transparent';
  ctx.fillStyle = C.navy; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(text, W / 2 + 2, y + 36);
  ctx.restore();
}

function headline(s, y, size, fill, maxW = 980) {
  ctx.save(); ctx.font = `${size}px InterDisp, NotoTe`; ctx.letterSpacing = '0px';
  const w = ctx.measureText(s).width;
  if (w > maxW) { size = Math.floor(size * maxW / w); ctx.font = `${size}px InterDisp, NotoTe`; }
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
  ctx.shadowColor = 'rgba(0,0,0,0.55)'; ctx.shadowBlur = 30; ctx.shadowOffsetY = 10;
  ctx.lineWidth = size * 0.12; ctx.strokeStyle = '#06101f'; ctx.strokeText(s, W / 2, y);
  ctx.shadowColor = 'transparent'; ctx.fillStyle = fill; ctx.fillText(s, W / 2, y);
  ctx.restore();
}

window.drawThumb = (avatar, badge) => {
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1;
  bg();

  // avatar: head and shoulders in the lower half, top edge faded into the background
  const aw = W, ah = avatar.height * W / avatar.width, ay = 780;
  ctx.drawImage(avatar, 0, ay, aw, ah);
  const f = ctx.createLinearGradient(0, ay, 0, ay + 260);
  f.addColorStop(0, '#0d1c3a'); f.addColorStop(1, 'rgba(13,28,58,0)');
  ctx.fillStyle = f; ctx.fillRect(0, ay - 2, W, 262);
  const b = ctx.createLinearGradient(0, 1500, 0, H);
  b.addColorStop(0, 'rgba(11,25,50,0)'); b.addColorStop(1, 'rgba(11,25,50,0.85)');
  ctx.fillStyle = b; ctx.fillRect(0, 1500, W, H - 1500);

  // road strip: jammed cars one way, the bus flying the other way in its own lane
  const y0 = 700;
  ctx.fillStyle = C.road; ctx.fillRect(0, y0, W, 170);
  ctx.fillStyle = C.yellow; ctx.fillRect(0, y0 + 84, W, 8);
  ctx.fillStyle = 'rgba(34,224,122,0.30)'; ctx.fillRect(0, y0 + 92, W, 78);
  for (let i = 0; i < 9; i++) car(i * 128 + 40, y0 + 42, 44, 88, CAR_COLS[i % CAR_COLS.length], 'left', 1);
  bus(600, y0 + 131, 66, 290, 'right', 1);

  // text
  teChip('IT EMPLOYEES కి GOOD NEWS', 268);
  headline('FREE BUS', 450, 230, C.green);
  headline('WRONG ROUTE లో!', 608, 120, C.yellow);

  // bottom facts
  pill('NO TRAFFIC · 20 MIN SAVED', W / 2, 1590, 44, C.white, C.navy);

  // channel badge, top left (outside the grid crop, visible on the full cover)
  if (badge) ctx.drawImage(badge, 36, 90, badge.width * 0.9, badge.height * 0.9);
};
