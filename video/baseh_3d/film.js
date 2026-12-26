/* Film Baseh: kamera, foto uji coba, garis blok, HUD, pasca-proses. renderAt(t) deterministik. */
'use strict';
const Qs = new URLSearchParams(location.search), LW = +Qs.get('w') || 1920, LH = +Qs.get('h') || 1080, SUB = +Qs.get('sub') || 1, FPS = +Qs.get('fps') || 30;
let R, SC, KAM, SURYA, PASCA, FOTO, DRONE, GARIS;

/* ---------- pasca-proses: akumulasi sub-frame (motion blur), bloom, tonemap, gradasi, grain ---------- */
function buatPasca() {
  const hf = { type: T3.HalfFloatType, format: T3.RGBAFormat, minFilter: T3.LinearFilter, magFilter: T3.LinearFilter };
  const o = { utama: new T3.WebGLMultisampleRenderTarget(LW, LH, hf), jumlah: new T3.WebGLRenderTarget(LW, LH, { ...hf, depthBuffer: false }), a: [], b: [] }; o.utama.samples = 4;
  for (let i = 1; i <= 5; i++) for (const k of ['a', 'b']) o[k].push(new T3.WebGLRenderTarget(LW >> i, LH >> i, { ...hf, depthBuffer: false }));
  const vs = 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}', bahan = (f, u, l = {}) => new T3.ShaderMaterial({ vertexShader: vs, fragmentShader: 'varying vec2 v;' + f, uniforms: u, depthTest: false, depthWrite: false, ...l });
  o.tambah = bahan('uniform sampler2D t;uniform float k;void main(){gl_FragColor=vec4(min(texture2D(t,v).rgb,vec3(40.))*k,1.);}', { t: { value: null }, k: { value: 1 } }, { blending: T3.CustomBlending, blendSrc: T3.OneFactor, blendDst: T3.OneFactor, transparent: true });
  o.terang = bahan('uniform sampler2D t;void main(){vec3 c=texture2D(t,v).rgb;float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(.95,2.2,l),1.);}', { t: { value: null } });
  o.kabur = bahan('uniform sampler2D t;uniform vec2 d;void main(){vec3 c=texture2D(t,v).rgb*.227;c+=(texture2D(t,v+d*1.385).rgb+texture2D(t,v-d*1.385).rgb)*.316;c+=(texture2D(t,v+d*3.231).rgb+texture2D(t,v-d*3.231).rgb)*.0703;gl_FragColor=vec4(c,1.);}', { t: { value: null }, d: { value: new T3.Vector2() } });
  o.akhir = bahan(`uniform sampler2D t,b0,b1,b2,b3,b4;uniform float w,redup;float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+w*7.13)*43758.5453);}
   vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
   void main(){vec3 c=texture2D(t,v).rgb;c+=(texture2D(b0,v).rgb+texture2D(b1,v).rgb+texture2D(b2,v).rgb*1.2+texture2D(b3,v).rgb*1.4+texture2D(b4,v).rgb*1.6)*.075;
   c*=1.18*redup; float l=dot(c,vec3(.2126,.7152,.0722)); c=mix(vec3(l),c,1.02); c=mix(c,c*vec3(.90,1.0,1.10),1.-smoothstep(0.,.35,l)); c=aces(max(c-.018,0.)*1.06);
   vec2 q=v-.5; c*=1.-dot(q,q)*.62; c=pow(c,vec3(1./2.2)); c+=(h(v*1000.)-.5)*.022; gl_FragColor=vec4(c,1.);}`, { t: { value: null }, b0: { value: null }, b1: { value: null }, b2: { value: null }, b3: { value: null }, b4: { value: null }, w: { value: 0 }, redup: { value: 1 } });
  o.sc = new T3.Scene(); o.kam = new T3.OrthographicCamera(-1, 1, 1, -1, 0, 1); o.q = new T3.Mesh(new T3.PlaneGeometry(2, 2), o.akhir); o.q.frustumCulled = false; o.sc.add(o.q);
  o.jalan = (m, ke) => { o.q.material = m; R.setRenderTarget(ke); R.render(o.sc, o.kam); };
  return o;
}

/* ---------- jalur kamera: titik kunci [t, posisi, sasaran], disambung Hermite ---------- */
function hermit(K, t, a) { let i = 0; while (i < K.length - 2 && t > K[i + 1][0]) i++; const g = (j) => K[jepit(j, 0, K.length - 1)], p0 = g(i), p1 = g(i + 1), h = p1[0] - p0[0], u = jepit((t - p0[0]) / h), m = (j) => { const l = g(j - 1), r = g(j + 1), d = r[0] - l[0] || 1; return j <= 0 || j >= K.length - 1 ? [0, 1, 2].map((q) => (r[a][q] - l[a][q]) / d * .6) : [0, 1, 2].map((q) => (r[a][q] - l[a][q]) / d); }, m0 = m(i), m1 = m(i + 1), u2 = u * u, u3 = u2 * u; return [0, 1, 2].map((q) => (2 * u3 - 3 * u2 + 1) * p0[a][q] + (u3 - 2 * u2 + u) * h * m0[q] + (-2 * u3 + 3 * u2) * p1[a][q] + (u3 - u2) * h * m1[q]); }
const diAtas = (x, z, h) => [x, tinggi(x, z) + h, z];
let KUNCI;
function siapkanKamera() {
  const s = haluskanGaris(SUNGAI.map((a) => [a[0], a[1]]), 50), y = haluskanGaris(SUNGAI.map((a) => [a[2], 0]), 400), cari = (z) => { let b = 0; s.forEach((a, i) => { if (Math.abs(a[1] - z) < Math.abs(s[b][1] - z)) b = i; }); return [s[b][0], y[b][0], s[b][1]]; };
  const di = (z, h) => { const q = cari(z); return [q[0], q[1] + h, q[2]]; };
  KUNCI = [ // klip contoh: susur Sungai Logawa -> naik -> foto Blok 5
    [0, di(1760, 26), di(1480, 6)], [1.6, di(1440, 24), di(1120, 8)], [3.2, di(1010, 34), di(600, 26)], [4.6, di(640, 95), [-330, tinggi(-330, 60) + 40, 60]],
    [5.8, [-560, 560, 820], [-120, 345, 380]], [7.2, [-400, 640, 830], [-20, 325, 360]], [12.5, [-150, 610, 800], [130, 322, 330]],
    // gambar 2: seluruh desa dan 22 blok
    [20, [1750, 1500, 2350], [-150, 420, -1250]], [22, [1690, 1510, 2300], [-150, 420, -1300]],
  ];
}

/* ---------- foto uji coba, di posisi EXIF ---------- */
const T_FOTO = [6.7, 11.4];
async function buatFoto() {
  const F = D.misi.foto.filter((f) => f.pitch < -80), ld = new T3.TextureLoader(), y0 = tinggi(...D.misi.lepas_landas_05), n = F.length;
  const tek = await Promise.all(F.map((f) => new Promise((ok, no) => ld.load('/outputs/video/data/foto/' + f.f, ok, undefined, no))));
  FOTO = F.map((f, i) => {
    const agl = y0 + f.rel - tinggi(f.x, f.z), w = 125.4 * agl / 90, l = w * .5625, a = f.yaw * Math.PI / 180; // a: arah hidung drone dari utara
    const g = new T3.PlaneGeometry(w, l, 10, 6), p = g.attributes.position, ca = Math.cos(a), sa = Math.sin(a), rel = [];
    for (let k = 0; k < p.count; k++) { const u = p.getX(k), v = p.getY(k), x = u * ca + v * sa, z = u * sa - v * ca; rel.push(x, z, tinggi(f.x + x, f.z + z) + 27 + i * .035); }
    tek[i].encoding = T3.sRGBEncoding; tek[i].anisotropy = 8;
    const m = berkabut(new T3.MeshBasicMaterial({ map: tek[i], side: T3.DoubleSide, transparent: true, color: new T3.Color(.92, .92, .92) }), (s) => { s.fragmentShader = s.fragmentShader.replace('#include <map_fragment>', '#include <map_fragment>\n vec2 b=min(vUv,1.-vUv)*vec2(512.,288.); float tp=1.-smoothstep(1.2,2.6,min(b.x,b.y)); diffuseColor.rgb=mix(diffuseColor.rgb,vec3(1.6,1.5,1.2),tp*.55);'); });
    const o = new T3.Mesh(g, m); o.frustumCulled = false; o.renderOrder = 5 + i * .001; o.visible = false; SC.add(o); return { o, rel, f, y: y0 + f.rel, t: T_FOTO[0] + (T_FOTO[1] - T_FOTO[0]) * i / (n - 1) };
  });
  // drone kecil penanda (diperbesar supaya terlihat)
  DRONE = new T3.Group(); const abu = new T3.MeshLambertMaterial({ color: warna('#d7dad8') }), hitam = new T3.MeshLambertMaterial({ color: warna('#33383a') });
  berkabut(abu); berkabut(hitam); const kotak = (w, h, d, x, y, z, m, r = 0) => { const b = new T3.Mesh(new T3.BoxGeometry(w, h, d), m); b.position.set(x, y, z); b.rotation.y = r; DRONE.add(b); return b; };
  kotak(.9, .35, 1.9, 0, 0, 0, abu); kotak(.5, .3, .4, 0, -.18, -1, hitam); for (const [x, z] of [[1.5, -1.2], [-1.5, -1.2], [1.5, 1.2], [-1.5, 1.2]]) { kotak(1.7, .14, .2, x / 2, .05, z / 2, abu, -Math.atan2(z, x)); const c = new T3.Mesh(new T3.CylinderGeometry(1, 1, .03, 24), new T3.MeshBasicMaterial({ color: 0x9fa8a6, transparent: true, opacity: .35 })); c.position.set(x, .3, z); DRONE.add(c); }
  const lampu = new T3.Mesh(new T3.SphereGeometry(.22, 10, 8), new T3.MeshBasicMaterial({ color: new T3.Color(9, 6, 1) })); lampu.position.set(0, .1, 1.05); DRONE.add(lampu); DRONE.scale.setScalar(5); SC.add(DRONE);
}
function gerakFoto(t) {
  let n = 0; for (const q of FOTO) { const u = jepit((t - q.t) / .75); q.o.visible = u > 0 && t < 15.2; if (!q.o.visible) continue; q.o.material.opacity = 1 - halus(13.8, 15.2, t); n++; const e = u * u * (3 - 2 * u), p = q.o.geometry.attributes.position, s = camp(.06, 1, Math.pow(u, .6)); if (q.akhir === u) continue; q.akhir = u; for (let k = 0; k < p.count; k++) { const a = q.rel[k * 3] * s, b = q.rel[k * 3 + 1] * s; p.setXYZ(k, q.f.x + a, camp(q.y - 2, q.rel[k * 3 + 2], e), q.f.z + b); } p.needsUpdate = true; }
  const i = jepit((t - T_FOTO[0]) / (T_FOTO[1] - T_FOTO[0]), 0, .9999) * (FOTO.length - 1), k = Math.floor(i), a = FOTO[k], b = FOTO[Math.min(k + 1, FOTO.length - 1)], u = i - k;
  DRONE.visible = t > T_FOTO[0] - .8 && t < 15; const naik = halus(T_FOTO[0] - .8, T_FOTO[0], t); DRONE.position.set(camp(a.f.x, b.f.x, u), camp(a.y - 70, camp(a.y, b.y, u), naik) + 4, camp(a.f.z, b.f.z, u)); DRONE.rotation.y = -(b.f.yaw * Math.PI / 180);
  return n;
}

/* ---------- garis 22 blok ---------- */
function buatGaris() {
  GARIS = new T3.Group(); GARIS.userData.bahan = [];
  for (const [no, polis] of Object.entries(D.misi.blok)) { const uji = +no >= 5 && +no <= 10; for (const p of polis) { const q = rapatkan(p, 14); if (Math.hypot(p[0][0] - p[p.length - 1][0], p[0][1] - p[p.length - 1][1]) > 1) q.push(...rapatkan([p[p.length - 1], p[0]], 14)); const w = uji ? new T3.Color(3.4, 2.15, .28) : new T3.Color(.85, 1.0, .95); const m = new T3.MeshBasicMaterial({ color: w, transparent: true, opacity: uji ? 1 : .62, side: T3.DoubleSide, depthWrite: false }); m.fog = false; GARIS.userData.bahan.push([+no, m, m.opacity]); const o = new T3.Mesh(pita(q, uji ? 11 : 6, (x, z) => tinggi(x, z) + 36), m); o.renderOrder = 4; GARIS.add(o); } }
  SC.add(GARIS);
}

/* ---------- HUD ---------- */
const E = (i) => document.getElementById(i), BAB = ['MASALAH', 'PILIHAN', 'UJI COBA', 'OLAH DATA', 'TARGET', 'STATUS'];
const NARASI = [ // [mulai, selesai, teks]; *kata* = kuning. Waktu sementara, dikunci setelah suara jadi.
  [.6, 4.6, 'Ini *Desa Baseh,* di lereng selatan Gunung Slamet.'], [7.4, 11.2, 'Hasilnya *206 foto pertama* dari udara Baseh.'], [16.4, 21.4, 'Ada *22 blok.* Uji coba dimulai dari Blok 5.'],
];
const rib = (n) => Math.round(n).toLocaleString('id-ID');
function hud(t, n) {
  const adegan = t < 5.6 ? 0 : t < 15 ? 1 : 2, J = [['DESA BASEH', 'SUNGAI LOGAWA'], ['BLOK 05', 'UJI COBA 29 NOVEMBER 2026'], ['DESA BASEH', '22 BLOK DARI SELATAN KE UTARA']][adegan];
  E('ka').innerHTML = `<b>${J[0]}</b><i>${J[1]}</i>`; E('ilus').textContent = 'VEGETASI: ILUSTRASI';
  const la = LAT0 - KAM.position.z / MLAT, lo = LON0 + KAM.position.x / MLON; E('kn').innerHTML = `${Math.abs(la).toFixed(5).replace('.', ',')}° LS<br>${lo.toFixed(5).replace('.', ',')}° BT<br>KAMERA ${rib(KAM.position.y)} mdpl<br>TANAH ${rib(tinggi(KAM.position.x, KAM.position.z))} mdpl`;
  const ab = [0, 2, 2][adegan]; E('bab').innerHTML = BAB.map((b, i) => `<span class="${i === ab ? 'on' : ''}">${b}</span>`).join('');
  E('angka').innerHTML = adegan === 1 ? `<b>${rib(Math.min(206, Math.round(n * 206 / FOTO.length)))}</b><i>FOTO UDARA (CD-3)</i>` : adegan === 2 ? '<b>22</b><i>BLOK PEMETAAN (CD-3)</i>' : '';
  const s = NARASI.find((q) => t >= q[0] && t < q[1]); if (!s) { E('sub').innerHTML = ''; return; } const kata = s[2].split(' '), m = Math.ceil(jepit((t - s[0]) / ((s[1] - s[0]) * .72)) * kata.length); let on = false, h = ''; kata.forEach((k, i) => { let w = k; if (w.startsWith('*')) { on = true; w = w.slice(1); } const tutup = w.endsWith('*'); if (tutup) w = w.slice(0, -1); if (i < m) h += (on ? `<em>${w}</em>` : w) + ' '; if (tutup) on = false; }); E('sub').innerHTML = h ? `<span>${h}</span>` : '';
}

/* ---------- utama ---------- */
const LAT0 = -7.36, LON0 = 109.1845, MLAT = 110574, MLON = 111320 * Math.cos(LAT0 * Math.PI / 180);
function pasangKamera(t) { const p = hermit(KUNCI, t, 1), s = hermit(KUNCI, t, 2); p[1] = Math.max(p[1], tinggi(p[0], p[2]) + 12); KAM.position.set(...p); KAM.lookAt(...s); KAM.updateMatrixWorld(); KAM.matrixWorldInverse.copy(KAM.matrixWorld).invert(); return s; }
window.renderAt = (t) => {
  UK.uPutih.value = t < 3 ? (1 - halus(.1, 1.7, t)) : 0; PASCA.akhir.uniforms.w.value = t; let n = 0;
  R.setRenderTarget(PASCA.jumlah); R.setClearColor(0, 0); R.clear();
  for (let k = 0; k < SUB; k++) {
    const u = t + (k / SUB) * .55 / FPS; UW.value = u; const s = pasangKamera(u); n = gerakFoto(u);
    GARIS.visible = t > 15; for (const [no, m, o] of GARIS.userData.bahan) m.opacity = o * (t > 19.5 ? 1 : halus(16 + no * .1, 16.4 + no * .1, u));
    if (k === 0) { perbaruiPohon(KAM); const jl = T3.MathUtils.clamp(Math.hypot(s[0] - KAM.position.x, s[2] - KAM.position.z) * .62, 220, 900), L = jepit(jl * 1.25, 420, 1500), d = new T3.Vector3(s[0] - KAM.position.x, 0, s[2] - KAM.position.z).normalize(), c = [KAM.position.x + d.x * jl, KAM.position.z + d.z * jl].map((q) => Math.round(q / 4) * 4), y = tinggi(c[0], c[1]); SURYA.target.position.set(c[0], y, c[1]); SURYA.position.copy(SURYA.target.position).addScaledVector(MATAHARI_BAYANG, 2600); SURYA.target.updateMatrixWorld(); const q = SURYA.shadow.camera; q.left = q.bottom = -L; q.right = q.top = L; q.near = 200; q.far = 5200; q.updateProjectionMatrix(); R.shadowMap.needsUpdate = true; }
    R.setRenderTarget(PASCA.utama); R.clear(); R.render(SC, KAM); PASCA.tambah.uniforms.t.value = PASCA.utama.texture; PASCA.tambah.uniforms.k.value = 1 / SUB; R.autoClear = false; PASCA.jalan(PASCA.tambah, PASCA.jumlah); R.autoClear = true;
  }
  let src = PASCA.jumlah.texture; PASCA.terang.uniforms.t.value = src; PASCA.jalan(PASCA.terang, PASCA.a[0]);
  PASCA.a.forEach((a, i) => { const b = PASCA.b[i]; if (i) { PASCA.kabur.uniforms.t.value = PASCA.a[i - 1].texture; PASCA.kabur.uniforms.d.value.set(0, 0); PASCA.jalan(PASCA.kabur, a); } for (let r = 0; r < 2; r++) { PASCA.kabur.uniforms.t.value = a.texture; PASCA.kabur.uniforms.d.value.set(1.2 / a.width, 0); PASCA.jalan(PASCA.kabur, b); PASCA.kabur.uniforms.t.value = b.texture; PASCA.kabur.uniforms.d.value.set(0, 1.2 / a.height); PASCA.jalan(PASCA.kabur, a); } });
  const U = PASCA.akhir.uniforms; U.t.value = src; PASCA.a.forEach((a, i) => { U['b' + i].value = a.texture; }); PASCA.jalan(PASCA.akhir, null); hud(t, n);
};
const MATAHARI_BAYANG = new T3.Vector3(.80, .42, .34).normalize(); // sedikit lebih tinggi dari matahari yang terlihat, supaya lereng tidak gelap seluruhnya
(async () => {
  await muat(); R = new T3.WebGLRenderer({ canvas: E('layar'), antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' }); R.setPixelRatio(1); R.setSize(LW, LH); R.outputEncoding = T3.LinearEncoding; R.shadowMap.enabled = true; R.shadowMap.type = T3.PCFSoftShadowMap; R.shadowMap.autoUpdate = false;
  E('hud').style.transform = `scale(${LW / 1920})`; SC = new T3.Scene(); SC.fog = new T3.Fog(0xffffff, 1, 1e5); KAM = new T3.PerspectiveCamera(48, LW / LH, 2, 60000);
  siapkanTinggi(); buatLangit(SC); buatTerrain(SC); buatAirJalan(SC); siapkanKamera(); const lin = []; for (let t = 0; t < 8; t += .06) lin.push(hermit(KUNCI, t, 1)); const nr = buatRumah(SC), np = buatPohon(SC, lin);
  SURYA = new T3.DirectionalLight(new T3.Color(1, .74, .46), 3.3); SURYA.castShadow = true; SURYA.shadow.mapSize.set(4096, 4096); SURYA.shadow.bias = -.0006; SURYA.shadow.normalBias = 1.2; SC.add(SURYA, SURYA.target);
  SC.add(new T3.HemisphereLight(new T3.Color(.50, .64, .82), new T3.Color(.20, .19, .12), 1.05));
  await buatFoto(); buatGaris(); PASCA = buatPasca(); const g = R.getContext(), x = g.getExtension('WEBGL_debug_renderer_info');
  window.INFO = `${np} pohon, ${nr} segitiga rumah, ${FOTO.length} foto, ${x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : ''}`; window.SIAP = true;
})().catch((e) => { console.error(e.stack || e); });
