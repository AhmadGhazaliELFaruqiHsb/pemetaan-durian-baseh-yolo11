/* Dunia 3D Baseh: terrain, sungai, rumah, pohon, langit, kabut. Semua deterministik (tanpa Math.random). */
'use strict';
const T3 = THREE;
const warna = (h) => new T3.Color(h).convertSRGBToLinear();
const jepit = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const halus = (a, b, x) => { x = jepit((x - a) / (b - a)); return x * x * (3 - 2 * x); };
const camp = (a, b, t) => a + (b - a) * t;
function acak(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const hash2 = (i, j) => { let h = Math.imul(i, 374761393) + Math.imul(j, 668265263) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
function derau(x, y) { const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v); return camp(camp(hash2(i, j), hash2(i + 1, j), a), camp(hash2(i, j + 1), hash2(i + 1, j + 1), a), b); }
const fbm = (x, y) => derau(x, y) * .53 + derau(x * 2.1 + 7, y * 2.1) * .27 + derau(x * 4.3, y * 4.3 + 3) * .2;

/* ---------- cahaya dan kabut (dipakai bersama lewat uniform global) ---------- */
const MATAHARI = new T3.Vector3(.93, .18, .30).normalize();
const UK = { // kabut
  uMatahari: { value: MATAHARI }, uJauh: { value: 2.6e-5 }, uTebal: { value: 4.5e-4 }, uTurun: { value: 1 / 48 },
  uDasar: { value: 262 }, uLereng: { value: .092 }, uPutih: { value: 0 },
};
const GLSL_LANGIT = `
uniform vec3 uMatahari; uniform float uPutih;
vec3 warnaLangit(vec3 d){
  float y=max(d.y,0.); float s=max(dot(normalize(d),uMatahari),0.);
  vec3 atas=vec3(.11,.19,.31), tengah=vec3(.38,.44,.49), bawah=vec3(.86,.66,.47);
  vec3 c=mix(bawah,tengah,smoothstep(0.,.16,y)); c=mix(c,atas,smoothstep(.10,.62,y));
  float barat=1.-smoothstep(-.6,.7,dot(normalize(d.xz+1e-5),normalize(uMatahari.xz)));
  c=mix(c,c*vec3(.62,.80,1.02),barat*.8);
  c+=vec3(1.5,.82,.36)*(pow(s,9.)*.30+pow(s,60.)*.55);
  return c;
}`;
const GLSL_KABUT = GLSL_LANGIT + `
uniform float uJauh,uTebal,uTurun,uDasar,uLereng;
vec3 pakaiKabut(vec3 c, vec3 w, vec3 kam){
  vec3 v=w-kam; float d=length(v); vec3 r=v/max(d,.001);
  float g0=kam.y-(uDasar-uLereng*kam.z), k=r.y-uLereng*r.z;
  float a=exp(-clamp(g0*uTurun,-1.2,30.)), q=k*d*uTurun;
  float tebal=uTebal*a*d*(abs(q)>.001?(1.-exp(-clamp(q,-6.,40.)))/q:1.);
  float f=1.-exp(-(uJauh*d+min(tebal,.12+.28*(1.-smoothstep(60.,600.,kam.y-uDasar)))));
  vec3 fc=warnaLangit(normalize(vec3(r.x,max(r.y,.0)+.05,r.z))); float fl=dot(fc,vec3(.3,.6,.1)); fc=mix(vec3(fl),fc,.75)*min(1.,.44/max(fl,.01));
  return mix(mix(c,fc,f),vec3(1.05,1.08,1.1),uPutih);
}`;
T3.ShaderChunk.fog_pars_vertex = 'varying vec3 vKabutW;';
T3.ShaderChunk.fog_vertex = 'vKabutW = transpose(mat3(viewMatrix))*mvPosition.xyz + cameraPosition;';
T3.ShaderChunk.fog_pars_fragment = 'varying vec3 vKabutW;\n' + GLSL_KABUT;
T3.ShaderChunk.fog_fragment = 'gl_FragColor.rgb = pakaiKabut(clamp(gl_FragColor.rgb,vec3(0.),vec3(6.)), vKabutW, cameraPosition);';
function berkabut(m, ubah) { m.fog = true; m.onBeforeCompile = (s) => { Object.assign(s.uniforms, UK); if (ubah) ubah(s); }; if (ubah) m.customProgramCacheKey = () => ubah.toString(); return m; }

const D = {}; // data
async function muat() {
  const j = (n) => fetch('/outputs/video/data/' + n).then((r) => r.json());
  [D.terrain, D.osm, D.misi] = await Promise.all([j('terrain.json'), j('osm.json'), j('misi.json')]);
}

/* ---------- tinggi tanah ---------- */
const cr = (a, b, c, d, t) => b + .5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)));
function bikubik(g, x, z) {
  const u = jepit((x - g.x0) / g.dx, 0, g.nx - 1.001), v = jepit((z - g.z0) / g.dz, 0, g.nz - 1.001), i = Math.floor(u), j = Math.floor(v);
  const p = (a, b) => g.h[jepit(b, 0, g.nz - 1) * g.nx + jepit(a, 0, g.nx - 1)], b = [];
  for (let k = -1; k < 3; k++) b.push(cr(p(i - 1, j + k), p(i, j + k), p(i + 1, j + k), p(i + 2, j + k), u - i));
  return cr(b[0], b[1], b[2], b[3], v - j);
}
const P = { x0: -1190, x1: 1270, z0: -11340, z1: 1725, s: 8 }; // petak desa
P.nx = Math.round((P.x1 - P.x0) / P.s) + 1; P.nz = Math.round((P.z1 - P.z0) / P.s) + 1;
let TH, SUNGAI;
function tinggi(x, z) {
  if (x > P.x0 && x < P.x1 && z > P.z0 && z < P.z1) {
    const u = (x - P.x0) / P.s, v = (z - P.z0) / P.s, i = Math.min(Math.floor(u), P.nx - 2), j = Math.min(Math.floor(v), P.nz - 2), a = u - i, b = v - j, k = j * P.nx + i;
    return (TH[k] * (1 - a) + TH[k + 1] * a) * (1 - b) + (TH[k + P.nx] * (1 - a) + TH[k + P.nx + 1] * a) * b;
  }
  return bikubik(D.terrain.latar, x, z);
}
function rapatkan(p, langkah) { const o = []; for (let i = 0; i < p.length - 1; i++) { const [ax, az] = p[i], [bx, bz] = p[i + 1], n = Math.max(1, Math.ceil(Math.hypot(bx - ax, bz - az) / langkah)); for (let k = 0; k < n; k++) o.push([camp(ax, bx, k / n), camp(az, bz, k / n)]); } o.push(p[p.length - 1]); return o; }
function haluskanGaris(p, n) { let q = p; for (let k = 0; k < n; k++) q = q.map((a, i) => i === 0 || i === q.length - 1 ? a : [(q[i - 1][0] + 2 * a[0] + q[i + 1][0]) / 4, (q[i - 1][1] + 2 * a[1] + q[i + 1][1]) / 4]); return q; }
function bobotDem() { // 1 = DEM desa sah, 0 = pakai latar; nilai tepi yang berulang per baris dianggap kosong
  const g = D.terrain.desa, n = g.nx * g.nz, ks = new Uint8Array(n);
  for (let j = 0; j < g.nz; j++) { const o = j * g.nx; let a = 0, b = g.nx - 1; while (a < g.nx - 1 && g.h[o + a + 1] === g.h[o]) a++; while (b > 0 && g.h[o + b - 1] === g.h[o + g.nx - 1]) b--; for (let i = 0; i < g.nx; i++) if ((a > 0 && i <= a) || (b < g.nx - 1 && i >= b)) ks[o + i] = 1; }
  const w = new Float32Array(n), r = 7; for (let j = 0; j < g.nz; j++) for (let i = 0; i < g.nx; i++) { let d = r; for (let y = -r; y <= r; y++) for (let x = -r; x <= r; x++) { const a = i + x, b = j + y; if (a < 0 || b < 0 || a >= g.nx || b >= g.nz || ks[b * g.nx + a]) d = Math.min(d, Math.hypot(x, y)); } w[j * g.nx + i] = halus(1.2, r, d); }
  return { ...g, h: w };
}
function siapkanTinggi() {
  const BB = bobotDem();
  TH = new Float32Array(P.nx * P.nz);
  for (let j = 0; j < P.nz; j++) for (let i = 0; i < P.nx; i++) {
    const x = P.x0 + i * P.s, z = P.z0 + j * P.s, w = jepit(bikubik(BB, x, z)) * halus(0, 120, Math.min(x - P.x0, P.x1 - x, z - P.z0, P.z1 - z)), l = bikubik(D.terrain.latar, x, z);
    TH[j * P.nx + i] = w > 0 ? camp(l, bikubik(D.terrain.desa, x, z), w) : l;
  }
  // Sungai Logawa: muka air dibuat menurun terus ke selatan, lalu tanah di sekitarnya dicekungkan
  const s = D.osm.sungai.find((q) => q.n === 'Logawa'); let g = rapatkan(s.p, 12); if (g[0][1] > g[g.length - 1][1]) g.reverse();
  g = haluskanGaris(g, 10); let air = Infinity;
  const y = g.map(([x, z]) => Math.min(tinggi(x, z), tinggi(x + 24, z), tinggi(x - 24, z))).map((h) => (air = Math.min(air, h)));
  for (let k = 0; k < 40; k++) for (let i = 1; i < y.length - 1; i++) y[i] = (y[i - 1] + 2 * y[i] + y[i + 1]) / 4;
  SUNGAI = g.map((a, i) => [a[0], a[1], y[i] - 1.2]);
  const jarak = new Float32Array(TH.length).fill(1e9), muka = new Float32Array(TH.length);
  for (const [x, z, h] of SUNGAI) { const ci = Math.round((x - P.x0) / P.s), cj = Math.round((z - P.z0) / P.s); for (let j = cj - 8; j <= cj + 8; j++) for (let i = ci - 8; i <= ci + 8; i++) { if (i < 0 || j < 0 || i >= P.nx || j >= P.nz) continue; const d = Math.hypot(P.x0 + i * P.s - x, P.z0 + j * P.s - z), k = j * P.nx + i; if (d < jarak[k]) { jarak[k] = d; muka[k] = h; } } }
  for (let k = 0; k < TH.length; k++) if (jarak[k] < 64) TH[k] = Math.min(TH[k], camp(muka[k] - 2.2, TH[k], halus(9, 60, jarak[k])));
}

/* ---------- peta tutupan lahan: dilukis ke kanvas dari data ---------- */
const PETA = { m: 2 };
function lukisPeta() {
  const w = Math.round((P.x1 - P.x0) / PETA.m), h = Math.round((P.z1 - P.z0) / PETA.m);
  const buat = () => { const c = document.createElement('canvas'); c.width = w; c.height = h; const k = c.getContext('2d', { willReadFrequently: true }); k.scale(1 / PETA.m, 1 / PETA.m); k.translate(-P.x0, -P.z0); k.lineJoin = k.lineCap = 'round'; return [c, k]; };
  const garis = (k, p) => { k.beginPath(); p.forEach((a, i) => i ? k.lineTo(a[0], a[1]) : k.moveTo(a[0], a[1])); };
  // topeng: R = larangan pohon, G = sawah, B = dekat rumah
  const [mc, mk] = buat(); mk.fillStyle = '#000'; mk.fillRect(P.x0, P.z0, 9e3, 2e4); mk.globalCompositeOperation = 'lighter';
  mk.strokeStyle = mk.fillStyle = '#0000ff'; mk.lineWidth = 34; for (const b of D.osm.bangunan) { garis(mk, b); mk.closePath(); mk.stroke(); }
  mk.strokeStyle = mk.fillStyle = '#ff0000'; mk.lineWidth = 7; for (const b of D.osm.bangunan) { garis(mk, b); mk.closePath(); mk.fill(); mk.stroke(); }
  for (const j of D.osm.jalan) { mk.lineWidth = lebarJalan(j.k) + 5; garis(mk, j.p); mk.stroke(); }
  mk.lineWidth = 64; garis(mk, SUNGAI); mk.stroke();
  mk.fillStyle = '#00ff00'; for (const s of D.misi.sawah) { garis(mk, s); mk.closePath(); mk.fill(); }
  PETA.w = w; PETA.h = h; PETA.topeng = mk.getImageData(0, 0, w, h).data;
  // warna tanah
  const [c, k] = buat(); const im = k.createImageData(w, h);
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const x = P.x0 + i * PETA.m, z = P.z0 + j * PETA.m, q = (j * w + i) * 4, n = fbm(x / 60, z / 60), n2 = derau(x / 9, z / 9);
    let r = 52 + n * 34 + n2 * 12, g = 72 + n * 38 + n2 * 14, b = 34 + n * 14;
    const rumah = PETA.topeng[q + 2] / 255; r += rumah * 38; g += rumah * 22; b += rumah * 20;
    if (PETA.topeng[q + 1]) { // sawah berteras mengikuti kontur
      const t = tinggi(x, z) / 1.6 + derau(x / 40, z / 40) * .7, f = t - Math.floor(t), petak = hash2(Math.floor(t), Math.floor((x + z * .4) / 34 + hash2(Math.floor(t), 5) * 3));
      const px = ((x + z * .4) / 34 + hash2(Math.floor(t), 5) * 3) % 1;
      if (f < .14 || Math.abs(px) < .05) { r = 74; g = 104; b = 40; } else if (petak < .42) { r = 118; g = 128; b = 118; } else { r = 96 + petak * 40; g = 142 + petak * 26; b = 52; }
    }
    im.data[q] = r; im.data[q + 1] = g; im.data[q + 2] = b; im.data[q + 3] = 255;
  }
  k.putImageData(im, 0, 0);
  for (const j of D.osm.jalan) { garis(k, j.p); k.strokeStyle = 'rgba(120,108,88,.8)'; k.lineWidth = lebarJalan(j.k) + 2.5; k.stroke(); }
  const t = new T3.CanvasTexture(c); t.encoding = T3.sRGBEncoding; t.anisotropy = 16; t.flipY = false; return t;
}
const lebarJalan = (k) => ({ secondary: 6.5, tertiary: 5.5, unclassified: 4.5, residential: 3.6 }[k] || 2.4);
function topeng(x, z) { const i = Math.floor((x - P.x0) / PETA.m), j = Math.floor((z - P.z0) / PETA.m); if (i < 0 || j < 0 || i >= PETA.w || j >= PETA.h) return [0, 0, 0]; const q = (j * PETA.w + i) * 4, a = PETA.topeng; return [a[q], a[q + 1], a[q + 2]]; }

/* ---------- mesh terrain ---------- */
const DERAU_GLSL = `float hN(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x);}
float dN(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hN(i),hN(i+vec2(1,0)),f.x),mix(hN(i+vec2(0,1)),hN(i+vec2(1,1)),f.x),f.y);}`;
function buatTerrain(scene) {
  const petak = (nx, nz, f, idx) => { const p = new Float32Array(nx * nz * 3), uv = new Float32Array(nx * nz * 2); for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) { const q = f(i, j), k = j * nx + i; p.set(q, k * 3); uv[k * 2] = (q[0] - P.x0) / (P.x1 - P.x0); uv[k * 2 + 1] = (q[2] - P.z0) / (P.z1 - P.z0); } const I = []; for (let j = 0; j < nz - 1; j++) for (let i = 0; i < nx - 1; i++) { if (idx && !idx(i, j)) continue; const a = j * nx + i; I.push(a, a + nx, a + 1, a + 1, a + nx, a + nx + 1); } const g = new T3.BufferGeometry(); g.setAttribute('position', new T3.BufferAttribute(p, 3)); g.setAttribute('uv', new T3.BufferAttribute(uv, 2)); g.setIndex(I); g.computeVertexNormals(); return g; };
  const m = berkabut(new T3.MeshLambertMaterial({ map: lukisPeta() }), (s) => { s.fragmentShader = s.fragmentShader.replace('void main() {', DERAU_GLSL + '\nvoid main() {').replace('#include <map_fragment>', '#include <map_fragment>\n float n1=dN(vKabutW.xz*1.7)*.5+dN(vKabutW.xz*.45)*.5; diffuseColor.rgb*=.72+.56*n1;'); });
  const L = 260; // dipecah supaya bisa disaring kamera
  for (let a = 0; a < P.nz - 1; a += L) { const n = Math.min(L, P.nz - 1 - a) + 1; const o = new T3.Mesh(petak(P.nx, n, (i, j) => [P.x0 + i * P.s, TH[(a + j) * P.nx + i], P.z0 + (a + j) * P.s]), m); o.receiveShadow = true; scene.add(o); }
  // latar: gunung di sekeliling
  const G = D.terrain.latar, n = 300, x0 = G.x0 + 10, z0 = G.z0 + 10, dx = (G.dx * (G.nx - 1) - 20) / (n - 1), dz = (G.dz * (G.nz - 1) - 20) / (n - 1);
  const lm = berkabut(new T3.MeshLambertMaterial({ color: 0xffffff }), (s) => { s.fragmentShader = s.fragmentShader.replace('void main() {', DERAU_GLSL + '\nvoid main() {/*latar*/').replace('#include <map_fragment>', ' float q=dN(vKabutW.xz*.004)*.5+dN(vKabutW.xz*.02)*.3+dN(vKabutW.xz*.11)*.2; diffuseColor.rgb=mix(vec3(.026,.050,.016),vec3(.066,.112,.034),q);'); });
  const lg = petak(n, n, (i, j) => { const x = x0 + i * dx, z = z0 + j * dz; const dalam = Math.min(x - P.x0, P.x1 - x, z - P.z0, P.z1 - z); return [x, bikubik(G, x, z) + 9 * (fbm(x / 170, z / 170) - .5) * halus(0, 400, -dalam) - 1.5 - (dalam > 0 ? 40 : 0), z]; },
    (i, j) => { const x = x0 + (i + .5) * dx, z = z0 + (j + .5) * dz; return !(x > P.x0 + 110 && x < P.x1 - 110 && z > P.z0 + 110 && z < P.z1 - 110); });
  scene.add(new T3.Mesh(lg, lm));
}

/* ---------- pita yang mengikuti garis (sungai, jalan, garis cahaya) ---------- */
function pita(p, lebar, y) { const n = p.length, v = new Float32Array(n * 6), uv = new Float32Array(n * 4), I = []; let s = 0; for (let i = 0; i < n; i++) { const a = p[Math.max(0, i - 1)], b = p[Math.min(n - 1, i + 1)]; let tx = b[0] - a[0], tz = b[1] - a[1]; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l; if (i) s += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); for (const [k, d] of [[0, -1], [1, 1]]) { const x = p[i][0] - tz * d * lebar / 2, z = p[i][1] + tx * d * lebar / 2; v.set([x, y(x, z, p[i]), z], i * 6 + k * 3); uv.set([s, k], i * 4 + k * 2); } if (i < n - 1) { const q = i * 2; I.push(q, q + 1, q + 2, q + 1, q + 3, q + 2); } } const g = new T3.BufferGeometry(); g.setAttribute('position', new T3.BufferAttribute(v, 3)); g.setAttribute('uv', new T3.BufferAttribute(uv, 2)); g.setIndex(I); g.computeVertexNormals(); g.userData.panjang = s; return g; }
const UW = { value: 0 };
function buatAirJalan(scene) {
  const air = new T3.ShaderMaterial({ side: T3.DoubleSide, uniforms: { ...UK, uW: UW }, vertexShader: 'varying vec3 w; void main(){vec4 p=modelMatrix*vec4(position,1.);w=p.xyz;gl_Position=projectionMatrix*viewMatrix*p;}',
    fragmentShader: 'varying vec3 w; uniform float uW;' + DERAU_GLSL + GLSL_KABUT + `void main(){vec2 q=w.xz; float e=.35; vec2 a=vec2(q.x*1.5,q.y*1.0+uW*2.2);
      float h=dN(a)+.5*dN(a*2.3+uW), hx=dN(a+vec2(e,0.))+.5*dN((a+vec2(e,0.))*2.3+uW), hz=dN(a+vec2(0.,e))+.5*dN((a+vec2(0.,e))*2.3+uW);
      vec3 n=normalize(vec3((h-hx)*.10,1.,(h-hz)*.10)), v=normalize(w-cameraPosition), r=reflect(v,n); r.y=abs(r.y);
      float f=.05+.95*pow(1.-max(dot(-v,n),0.),4.); vec3 c=mix(vec3(.040,.062,.046),warnaLangit(r)*.8,f*.8+.10);
      c+=vec3(.5)*smoothstep(1.2,1.42,h)*.22; gl_FragColor=vec4(pakaiKabut(c,w,cameraPosition),1.);}` });
  scene.add(new T3.Mesh(pita(SUNGAI, 19, (x, z, p) => p[2] + .35), air));
  const aspal = berkabut(new T3.MeshLambertMaterial({ color: warna('#857a68'), side: T3.DoubleSide, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }), (s) => { s.fragmentShader = s.fragmentShader.replace('void main() {', DERAU_GLSL + '\nvoid main() {/*aspal*/').replace('#include <map_fragment>', '#include <map_fragment>\n diffuseColor.rgb*=.66+.28*dN(vKabutW.xz*.8)+.34*dN(vKabutW.xz*5.3+3.)*(.5+.5*dN(vKabutW.xz*13.));'); });
  const beton = berkabut(new T3.MeshLambertMaterial({ color: warna('#a09a8c'), side: T3.DoubleSide, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }));
  for (const j of D.osm.jalan) { const p = rapatkan(j.p, 5).filter((a) => a[0] > P.x0 + 10 && a[0] < P.x1 - 10 && a[1] > P.z0 && a[1] < P.z1 - 10); if (p.length < 2) continue; const m = new T3.Mesh(pita(p, lebarJalan(j.k), (x, z, c) => Math.max(tinggi(x, z), tinggi(c[0], c[1])) + .28), /tertiary|secondary|unclass/.test(j.k) ? aspal : beton); m.receiveShadow = true; scene.add(m); }
}

/* ---------- rumah: tapak OSM + atap pelana ---------- */
function buatRumah(scene) {
  const pos = [], nor = [], col = []; const A = new T3.Vector3(), B = new T3.Vector3();
  const segi = (a, b, c, w) => { A.subVectors(b, a); B.subVectors(c, a).cross(A).negate().normalize(); for (const q of [a, b, c]) { pos.push(q.x, q.y, q.z); nor.push(B.x, B.y, B.z); col.push(w.r, w.g, w.b); } };
  const V = (x, y, z) => new T3.Vector3(x, y, z);
  const genting = ['#9a4a2e', '#8a3f28', '#a85a38', '#7c3a28', '#95523a', '#6f3b2c'].map(warna), seng = ['#a9adb0', '#8d9296', '#6f6a66'].map(warna), tembok = ['#d9d3c4', '#c9c2b2', '#e4dfd2', '#b9c4bd', '#cdbfa6'].map(warna);
  D.osm.bangunan.forEach((p, i) => {
    let cx = 0, cz = 0; p.forEach((a) => { cx += a[0] / p.length; cz += a[1] / p.length; });
    if (p.length < 3 || cx < P.x0 + 20 || cx > P.x1 - 20 || cz < P.z0 + 20 || cz > P.z1 - 20) return;
    let e = 0, ux = 1, uz = 0; p.forEach((a, k) => { const b = p[(k + 1) % p.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]); if (l > e) { e = l; ux = (b[0] - a[0]) / l; uz = (b[1] - a[1]) / l; } });
    let s0 = 1e9, s1 = -1e9, t0 = 1e9, t1 = -1e9; p.forEach((a) => { const s = (a[0] - cx) * ux + (a[1] - cz) * uz, t = -(a[0] - cx) * uz + (a[1] - cz) * ux; s0 = Math.min(s0, s); s1 = Math.max(s1, s); t0 = Math.min(t0, t); t1 = Math.max(t1, t); });
    if (t1 - t0 > s1 - s0) { [ux, uz] = [-uz, ux];[s0, s1, t0, t1] = [t0, t1, -s1, -s0]; }
    if (s1 - s0 < 3 || t1 - t0 < 2) return;
    const r = acak(i * 7 + 3), W = tembok[Math.floor(r() * 5)], R = (r() < .2 ? seng[Math.floor(r() * 3)] : genting[Math.floor(r() * 6)]).clone().multiplyScalar(.8 + r() * .4);
    const at = (s, t, y) => V(cx + s * ux - t * uz, y, cz + s * uz + t * ux);
    const sud = [[s0, t0], [s1, t0], [s1, t1], [s0, t1]], hh = sud.map(([s, t]) => { const q = at(s, t, 0); return tinggi(q.x, q.z); }), y0 = Math.min(...hh) - 1, y1 = Math.min(Math.max(...hh), Math.min(...hh) + 3.5) + 2.9 + r() * .7;
    for (let k = 0; k < 4; k++) { const a = sud[k], b = sud[(k + 1) % 4]; const q = [at(...a, y0), at(...b, y0), at(...b, y1), at(...a, y1)]; segi(q[0], q[2], q[1], W); segi(q[0], q[3], q[2], W); }
    const o = .7, tm = (t0 + t1) / 2, yr = y1 + (t1 - t0) * .5 * .52 + .2, yo = y1 - o * .45;
    const a = at(s0 - o, t0 - o, yo), b = at(s1 + o, t0 - o, yo), c = at(s1 + o, t1 + o, yo), d = at(s0 - o, t1 + o, yo), m = at(s0 - o, tm, yr), n = at(s1 + o, tm, yr), R2 = R.clone().multiplyScalar(.92);
    segi(a, n, b, R); segi(a, m, n, R); segi(c, m, d, R2); segi(c, n, m, R2); segi(d, m, a, W); segi(b, n, c, W);
  });
  const g = new T3.BufferGeometry(); for (const [n, a] of [['position', pos], ['normal', nor], ['color', col]]) g.setAttribute(n, new T3.BufferAttribute(new Float32Array(a), 3));
  const o = new T3.Mesh(g, berkabut(new T3.MeshLambertMaterial({ vertexColors: true, side: T3.DoubleSide }), (s) => { s.fragmentShader = s.fragmentShader.replace('void main() {', DERAU_GLSL + '\nvoid main() {/*rumah*/').replace('#include <color_fragment>', '#include <color_fragment>\n diffuseColor.rgb*=.8+.4*dN(vKabutW.xz*2.3+vKabutW.y);'); })); o.castShadow = o.receiveShadow = true; scene.add(o); return pos.length / 9;
}

/* ---------- pohon ---------- */
function gabung(gs) { const o = {}; for (const n of ['position', 'normal', 'color', 'uv']) { const t = gs.map((g) => g.attributes[n].array), a = new Float32Array(t.reduce((s, b) => s + b.length, 0)); let k = 0; for (const b of t) { a.set(b, k); k += b.length; } o[n] = a; } const g = new T3.BufferGeometry(); for (const n in o) g.setAttribute(n, new T3.BufferAttribute(o[n], n === 'uv' ? 2 : 3)); return g; }
function teksturDaun(jenis) {
  const c = document.createElement('canvas'); c.width = c.height = 256; const k = c.getContext('2d'), r = acak(jenis === 'daun' ? 11 : 23);
  if (jenis === 'daun') for (let i = 0; i < 420; i++) { const a = r() * 6.283, d = Math.sqrt(r()) * 112, x = 128 + Math.cos(a) * d, y = 128 + Math.sin(a) * d, l = 110 + r() * 130; k.save(); k.translate(x, y); k.rotate(r() * 6.283); k.fillStyle = `rgb(${l},${l},${l * .9})`; k.beginPath(); k.ellipse(0, 0, 9 + r() * 5, 3.4 + r() * 1.8, 0, 0, 6.3); k.fill(); k.strokeStyle = `rgba(255,255,255,.25)`; k.beginPath(); k.moveTo(-8, 0); k.lineTo(8, 0); k.stroke(); k.restore(); }
  else { k.strokeStyle = '#d8d8b8'; k.lineWidth = 5; k.beginPath(); k.moveTo(0, 128); k.lineTo(250, 128); k.stroke(); for (let i = 0; i < 46; i++) for (const s of [-1, 1]) { const x = 6 + i * 5.3, L = 112 * Math.sin(Math.min(1, (i + 6) / 22) * 1.57) * (1 - Math.max(0, i - 24) / 27), l = 130 + r() * 110; k.strokeStyle = `rgb(${l},${l},${l * .85})`; k.lineWidth = 3.6; k.beginPath(); k.moveTo(x, 128); k.quadraticCurveTo(x + 14, 128 + s * L * .6, x + 30, 128 + s * L); k.stroke(); } }
  // jaga warna tepi supaya tidak hitam
  const d = k.getImageData(0, 0, 256, 256); for (let i = 0; i < d.data.length; i += 4) if (d.data[i + 3] < 8) { d.data[i] = d.data[i + 1] = d.data[i + 2] = 150; d.data[i + 3] = 1; } k.putImageData(d, 0, 0);
  const t = new T3.CanvasTexture(c); t.encoding = T3.sRGBEncoding; t.anisotropy = 8; return t;
}
function kartu(c, n, u, v, w, h, isi) { // satu kartu daun; n = arah normal cahaya
  const g = new T3.BufferGeometry(), q = [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]], p = [], nn = [], cl = [], t = [];
  for (const [a, b] of q) { p.push(c.x + u.x * a * w + v.x * b * h, c.y + u.y * a * w + v.y * b * h, c.z + u.z * a * w + v.z * b * h); nn.push(n.x, n.y, n.z); cl.push(isi, isi, isi); t.push((a + 1) / 2, (b + 1) / 2); }
  for (const [k, a, s] of [['position', p, 3], ['normal', nn, 3], ['color', cl, 3], ['uv', t, 2]]) g.setAttribute(k, new T3.BufferAttribute(new Float32Array(a), s)); return g;
}
function batang(tg, r0, r1, bengkok = 0) { const g = new T3.CylinderGeometry(r1, r0, tg, 6, 4, true).toNonIndexed(); const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const y = p.getY(i) / tg + .5; p.setX(i, p.getX(i) + bengkok * y * y); p.setY(i, y * tg); } g.setAttribute('color', new T3.BufferAttribute(new Float32Array(p.count * 3).fill(1), 3)); return g; }
const arahAcak = (r) => { const z = r() * 2 - 1, a = r() * 6.283, s = Math.sqrt(1 - z * z); return new T3.Vector3(Math.cos(a) * s, z, Math.sin(a) * s); };
function tajukKartu(seed, n, rx, ry, gumpal) { // tinggi total 1; pusat tajuk di .62
  const r = acak(seed), gs = [], pusat = []; for (let i = 0; i < gumpal; i++) { const d = arahAcak(r); pusat.push([new T3.Vector3(d.x * rx * .55, .62 + d.y * ry * .5, d.z * rx * .55), .5 + r() * .2]); }
  for (let i = 0; i < n; i++) { const [c, s] = pusat[i % gumpal], d = arahAcak(r); if (d.y < -.35) d.y *= -.6; const q = new T3.Vector3(c.x + d.x * rx * s, c.y + d.y * ry * s, c.z + d.z * rx * s); const nl = q.clone().sub(new T3.Vector3(0, .5, 0)); nl.y *= 1.3; nl.normalize().lerp(d, .35).normalize(); const u = arahAcak(r).cross(d).normalize(), v = d.clone().cross(u).normalize(); const dalam = jepit((q.y - (.62 - ry)) / (2 * ry)); gs.push(kartu(q, nl, u, v.addScaledVector(d, .35).normalize(), rx * .40, rx * .40, .34 + .72 * dalam)); }
  return gabung(gs);
}
function kelapa(seed) { const r = acak(seed), gs = [], N = 17; for (let i = 0; i < N; i++) { const a = i / N * 6.283 * 2.4 + r(), e = camp(.95, -.35, i / N), L = .36; let p = new T3.Vector3(.05, .93, 0); const h = new T3.Vector3(Math.cos(a), 0, Math.sin(a)), sm = new T3.Vector3(-h.z, 0, h.x); let el = e; for (let k = 0; k < 4; k++) { const d = h.clone().multiplyScalar(Math.cos(el)).add(new T3.Vector3(0, Math.sin(el), 0)), q = p.clone().addScaledVector(d, L / 4), nl = new T3.Vector3().crossVectors(d, sm).normalize(); if (nl.y < 0) nl.negate(); const g = new T3.BufferGeometry(), w = .085, P4 = [[p, -1, k / 4], [p, 1, k / 4], [q, 1, (k + 1) / 4], [p, -1, k / 4], [q, 1, (k + 1) / 4], [q, -1, (k + 1) / 4]], A = [], B = [], C = [], U = []; for (const [o, s, u] of P4) { A.push(o.x + sm.x * s * w, o.y - .012, o.z + sm.z * s * w); B.push(nl.x, nl.y, nl.z); const b = .62 + .4 * (1 - i / N); C.push(b, b, b); U.push(u, (s + 1) / 2); } for (const [n, d2, s] of [['position', A, 3], ['normal', B, 3], ['color', C, 3], ['uv', U, 2]]) g.setAttribute(n, new T3.BufferAttribute(new Float32Array(d2), s)); gs.push(g); p = q; el -= .42; } } return gabung(gs); }
function pisang(seed) { const r = acak(seed), gs = []; for (let b = 0; b < 3; b++) { const ox = (r() - .5) * .7, oz = (r() - .5) * .7, s = .75 + r() * .3; for (let i = 0; i < 7; i++) { const a = i * .9 + r(), h = new T3.Vector3(Math.cos(a), 0, Math.sin(a)), sm = new T3.Vector3(-h.z, 0, h.x); let p = new T3.Vector3(ox, .5 * s, oz), el = 1.15 - i * .09; for (let k = 0; k < 3; k++) { const d = h.clone().multiplyScalar(Math.cos(el)).add(new T3.Vector3(0, Math.sin(el), 0)), q = p.clone().addScaledVector(d, .2 * s), nl = new T3.Vector3().crossVectors(d, sm).normalize(); if (nl.y < 0) nl.negate(); const w0 = [.03, .085, .07, .012], A = [], B = [], C = [], U = []; for (const [o, sg, w] of [[p, -1, w0[k]], [p, 1, w0[k]], [q, 1, w0[k + 1]], [p, -1, w0[k]], [q, 1, w0[k + 1]], [q, -1, w0[k + 1]]]) { A.push(o.x + sm.x * sg * w, o.y, o.z + sm.z * sg * w); B.push(nl.x, nl.y, nl.z); const v = .8 + .3 * r(); C.push(v, v, v); U.push(.5, .5); } const g = new T3.BufferGeometry(); for (const [n, d2, sz] of [['position', A, 3], ['normal', B, 3], ['color', C, 3], ['uv', U, 2]]) g.setAttribute(n, new T3.BufferAttribute(new Float32Array(d2), sz)); gs.push(g); p = q; el -= .75; } } } return gabung(gs); }
function gumpalan(seed, rx, ry, det) { const g = new T3.IcosahedronGeometry(1, det); const p = g.attributes.position, c = new Float32Array(p.count * 3), n = new Float32Array(p.count * 3); for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i), d = .78 + .46 * derau(x * 2.1 + seed, z * 2.1 + y * 1.7 + seed); p.setXYZ(i, x * rx * d, .60 + y * ry * d, z * rx * d); const b = .42 + .62 * jepit(y * .5 + .5) * (.75 + .5 * (d - .78) / .46); c.set([b, b, b], i * 3); const q = new T3.Vector3(x, y * 1.2 + .25, z).normalize(); n.set([q.x, q.y, q.z], i * 3); } g.setAttribute('color', new T3.BufferAttribute(c, 3)); g.setAttribute('normal', new T3.BufferAttribute(n, 3)); return g; }

const UP = { uKam: { value: new T3.Vector3() }, uR: { value: 420 } };
const HUTAN = { daftar: [], dekat: [] };
function buatPohon(scene, lintasan = []) { // lintasan kamera rendah harus bebas pohon
  const JENIS = [
    { n: 'lebar', daun: () => tajukKartu(1, 96, .42, .34, 7), jauh: () => gumpalan(3, .40, .33, 2), btg: [.5, .022, .014, 0], w: ['#56693a', '#465f33', '#66743f', '#3b5430', '#5d6b34'] },
    { n: 'kerucut', daun: () => tajukKartu(2, 84, .25, .42, 6), jauh: () => gumpalan(5, .24, .40, 2), btg: [.4, .018, .01, 0], w: ['#40582f', '#4d6538', '#364e2b'] },
    { n: 'kelapa', daun: () => kelapa(3), jauh: null, btg: [.93, .016, .010, .05], w: ['#66783c', '#747f42'] },
    { n: 'pisang', daun: () => pisang(4), jauh: null, btg: [.5, .05, .03, 0], w: ['#7f9548', '#6d873f'] },
  ];
  const [td, tk] = [teksturDaun('daun'), teksturDaun('kelapa')], polos = (() => { const c = document.createElement('canvas'); c.width = c.height = 4; const k = c.getContext('2d'); k.fillStyle = '#ddd'; k.fillRect(0, 0, 4, 4); return new T3.CanvasTexture(c); })();
  const daftar = JENIS.map(() => []);
  // sebaran: grid bergoyang; makin ke utara makin jarang karena jauh dari kamera
  const tabur = (x0, x1, z0, z1, s, luar) => { for (let z = z0; z < z1; z += s) for (let x = x0; x < x1; x += s) { const i = Math.round(x * 3), j = Math.round(z * 3), a = hash2(i, j), b = hash2(i + 91, j - 17), c = hash2(i - 5, j + 333), px = x + (a - .5) * s * .9, pz = z + (b - .5) * s * .9; if (!luar && (px < P.x0 + 5 || px > P.x1 - 5 || pz > P.z1 - 5)) continue; if (luar && px > P.x0 && px < P.x1 && pz > P.z0 && pz < P.z1) continue;
      if (luar && hash2(j, i + 55) < halus(2600, 4600, Math.max(Math.abs(px), pz, -pz - 3600))) continue;
      const m = luar ? [0, 0, 0] : topeng(px, pz); if (m[0] > 60 || m[1] > 100) continue; const rumah = m[2] > 100, bukaan = fbm(px / 95 + 11, pz / 95); if (bukaan < (luar ? .36 : rumah ? .47 : .40)) continue; if (rumah && c > .62) continue;
      let k = c < .60 ? 0 : c < .80 ? 1 : c < .91 ? 2 : 3; if (luar || s > 10) k = c < .75 ? 0 : 1; else if (rumah) k = c < .22 ? 0 : c < .30 ? 1 : c < .44 ? 2 : 3;
      const t = [camp(13, 25, hash2(i + 7, j)), camp(15, 27, hash2(i + 7, j)), camp(13, 21, hash2(i + 7, j)), camp(4.2, 6.2, hash2(i + 7, j))][k] * (luar || s > 10 ? 1.25 : 1) * (rumah && k < 2 ? .62 : 1); const h0 = tinggi(px, pz); if (!luar && lintasan.some((q) => Math.abs(q[0] - px) < 24 && Math.abs(q[2] - pz) < 24 && Math.hypot(q[0] - px, q[2] - pz) < 9 + t * .45 && h0 + t > q[1] - 9)) continue; daftar[k].push([px, h0 - .4, pz, t, a * 6.283, b]); } };
  tabur(P.x0, P.x1, -3600, P.z1, 7.6, false); tabur(P.x0, P.x1, P.z0, -3600, 17, false); tabur(-4700, 4700, -8200, 4700, 23, true);
  HUTAN.semua = daftar; HUTAN.tekstur = td;
  const M = new T3.Matrix4(), Q = new T3.Quaternion(), Y = new T3.Vector3(0, 1, 0), wr = new T3.Color(); let total = 0;
  JENIS.forEach((J, k) => {
    const L = daftar[k], W = J.w.map(warna); total += L.length; const warnai = (o, i, a) => { wr.copy(W[Math.floor(a[5] * W.length * .999)]).multiplyScalar(.78 + .5 * hash2(Math.round(a[0]), Math.round(a[2]))); if (k < 2 && hash2(Math.round(a[2]), 9) > .965) wr.lerp(warna('#8f7a3a'), .45); o.setColorAt(i, wr); };
    const letak = (a) => M.compose(new T3.Vector3(a[0], a[1], a[2]), Q.setFromAxisAngle(Y, a[4]), new T3.Vector3(a[3], a[3], a[3]));
    const gd = J.daun(), gb = batang(...J.btg), peta = k < 2 ? td : k === 2 ? tk : polos;
    const md = berkabut(new T3.MeshLambertMaterial({ map: peta, alphaTest: k === 3 ? 0 : .42, vertexColors: true, side: T3.DoubleSide }), (s) => { s.vertexShader = s.vertexShader.replace('#include <beginnormal_vertex>', 'vec3 objectNormal=vec3(normal);').replace('vLightBack', 'vLightBack'); s.fragmentShader = s.fragmentShader.replace(/gl_FrontFacing/g, 'true'); });
    md.alphaToCoverage = false; const mb = berkabut(new T3.MeshLambertMaterial({ color: warna(k === 3 ? '#8d9a52' : k === 2 ? '#8b8070' : '#5b4d3c') }));
    const R = k === 3 ? 260 : k === 2 ? 900 : UP.uR.value;
    const maks = 14000, od = new T3.InstancedMesh(gd, md, maks), ob = new T3.InstancedMesh(gb, mb, maks); od.setColorAt(0, wr); for (const o of [od, ob]) { o.frustumCulled = false; o.castShadow = true; o.receiveShadow = o === od; o.count = 0; scene.add(o); }
    od.customDepthMaterial = new T3.MeshDepthMaterial({ depthPacking: T3.RGBADepthPacking, map: peta, alphaTest: k === 3 ? 0 : .42, side: T3.DoubleSide });
    // indeks petak untuk mencari pohon dekat kamera
    const sel = new Map(); for (const a of L) { const q = Math.floor(a[0] / 120) + ',' + Math.floor(a[2] / 120); if (!sel.has(q)) sel.set(q, []); sel.get(q).push(a); }
    HUTAN.dekat.push((kx, ky, kz) => { let n = 0; const r = Math.ceil(R / 120), ci = Math.floor(kx / 120), cj = Math.floor(kz / 120); for (let j = cj - r; j <= cj + r; j++) for (let i = ci - r; i <= ci + r; i++) { const g = sel.get(i + ',' + j); if (!g) continue; for (const a of g) { if (Math.hypot(a[0] - kx, a[1] - ky, a[2] - kz) > R || n >= maks) continue; letak(a); od.setMatrixAt(n, M); ob.setMatrixAt(n, M); warnai(od, n, a); n++; } } od.count = ob.count = n; od.instanceMatrix.needsUpdate = ob.instanceMatrix.needsUpdate = od.instanceColor.needsUpdate = true; return n; });
    if (!J.jauh) return;
    const mj = berkabut(new T3.MeshLambertMaterial({ vertexColors: true }), (s) => { Object.assign(s.uniforms, UP); s.vertexShader = s.vertexShader.replace('void main() {', 'uniform vec3 uKam;uniform float uR;\nvoid main() {').replace('#include <begin_vertex>', 'vec3 transformed=position; if(distance((instanceMatrix*vec4(0.,0.,0.,1.)).xyz,uKam)<uR) transformed*=0.;'); s.fragmentShader = s.fragmentShader.replace('void main() {', DERAU_GLSL + '\nvoid main() {/*jauh*/').replace('#include <color_fragment>', '#include <color_fragment>\n float q=dN(vKabutW.xz*1.1+vKabutW.y*.9)*.6+dN(vKabutW.xz*3.1-vKabutW.y*2.)*.4; diffuseColor.rgb=clamp(diffuseColor.rgb,0.,.35)*(.45+1.1*q);').replace('#include <fog_fragment>', 'gl_FragColor.rgb=clamp(gl_FragColor.rgb,vec3(.004),vec3(.55));\n#include <fog_fragment>'); });
    const dj = new T3.MeshDepthMaterial({ depthPacking: T3.RGBADepthPacking }); dj.onBeforeCompile = (s) => { Object.assign(s.uniforms, UP); s.vertexShader = s.vertexShader.replace('void main() {', 'uniform vec3 uKam;uniform float uR;\nvoid main() {').replace('#include <begin_vertex>', 'vec3 transformed=position; if(distance((instanceMatrix*vec4(0.,0.,0.,1.)).xyz,uKam)<uR) transformed*=0.;'); }; const g2 = J.jauh(), g1 = gumpalan(k * 2 + 3, k ? .24 : .40, k ? .40 : .33, 1);
    const petak = new Map(); for (const a of L) { const q = Math.floor(a[0] / 420) + ',' + Math.floor(a[2] / 420); if (!petak.has(q)) petak.set(q, []); petak.get(q).push(a); }
    for (const g of petak.values()) { const jauhB = Math.abs(g[0][0]) > 1300 || g[0][2] < -3600, asal = jauhB ? g1 : g2, gg = new T3.BufferGeometry(); for (const n in asal.attributes) gg.setAttribute(n, asal.attributes[n]); let ax = 0, ay = 0, az = 0; for (const a of g) { ax += a[0] / g.length; ay += a[1] / g.length; az += a[2] / g.length; } gg.boundingSphere = new T3.Sphere(new T3.Vector3(0, 0, 0), 1); const o = new T3.InstancedMesh(gg, mj, g.length); g.forEach((a, i) => { letak(a); o.setMatrixAt(i, M); warnai(o, i, a); }); o.userData.bola = new T3.Sphere(new T3.Vector3(ax, ay, az), 420); o.frustumCulled = false; o.castShadow = !jauhB; o.customDepthMaterial = dj; o.receiveShadow = !jauhB; HUTAN.daftar.push(o); scene.add(o); }
  });
  return total;
}
function perbaruiPohon(kam, bias) { UP.uKam.value.copy(kam.position); const n = HUTAN.dekat.map((f) => f(kam.position.x, kam.position.y, kam.position.z)); const F = new T3.Frustum().setFromProjectionMatrix(new T3.Matrix4().multiplyMatrices(kam.projectionMatrix, kam.matrixWorldInverse)); for (const o of HUTAN.daftar) o.visible = F.intersectsSphere(o.userData.bola); return n; }

/* ---------- langit ---------- */
function buatLangit(scene) {
  const m = new T3.ShaderMaterial({ side: T3.BackSide, depthWrite: false, uniforms: { ...UK, uW: UW }, vertexShader: 'varying vec3 d; void main(){d=position;vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position,1.);gl_Position=p.xyww;}',
    fragmentShader: 'varying vec3 d; uniform float uW;' + DERAU_GLSL + GLSL_LANGIT + `float F(vec2 p){float s=0.,a=.5;for(int i=0;i<6;i++){s+=a*dN(p);p=p*2.03+7.1;a*=.5;}return s;}
    void main(){vec3 r=normalize(d); vec3 c=warnaLangit(r); if(r.y>.012){vec2 p=r.xz/(r.y+.10)*1.15+vec2(uW*.004,0.); float a=F(p+F(p*.7)*.9), t=smoothstep(.50,.80,a)*smoothstep(.012,.14,r.y); float s=max(dot(r,uMatahari),0.); vec3 aw=mix(vec3(.50,.52,.58),vec3(1.5,1.02,.66),pow(s,3.)*.85+.12); aw*=1.05-.5*smoothstep(.62,.95,a); c=mix(c,aw,t*.72);} float s=dot(r,uMatahari); c+=vec3(9.,6.2,3.4)*smoothstep(.99955,.99985,s); gl_FragColor=vec4(mix(c,vec3(1.05,1.08,1.1),uPutih),1.);}` });
  const o = new T3.Mesh(new T3.SphereGeometry(100, 48, 32), m); o.frustumCulled = false; o.renderOrder = -10; scene.add(o);
}
