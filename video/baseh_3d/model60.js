/* Model untuk film 60 detik: potongan lereng, timbangan durian, drone, dan pejalan kaki. Semua deterministik. */
'use strict';
const V3 = (x, y, z) => new T3.Vector3(x, y, z);
const lambert = (h, l = {}) => new T3.MeshLambertMaterial({ color: warna(h), fog: false, ...l });
const naikLentur = (u) => { u = jepit(u); return 1 - Math.pow(1 - u, 3) * Math.cos(u * 5.2); }; // tumbuh lalu sedikit memantul

function latarStudio(sc, atas, tengah, bawah) { // langit gelap bergradasi untuk adegan model
  const m = new T3.ShaderMaterial({ side: T3.BackSide, depthWrite: false, uniforms: { a: { value: warna(atas) }, b: { value: warna(tengah) }, c: { value: warna(bawah) } }, vertexShader: 'varying vec3 d;void main(){d=position;vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position,1.);gl_Position=p.xyww;}',
    fragmentShader: 'varying vec3 d;uniform vec3 a,b,c;void main(){vec3 r=normalize(d);vec3 q=mix(b,a,smoothstep(.0,.42,r.y));q=mix(q,c,smoothstep(0.,-.35,r.y));q+=b*1.1*exp(-dot(r.xy-vec2(.02,.05),r.xy-vec2(.02,.05))*26.);gl_FragColor=vec4(q,1.);}' });
  const o = new T3.Mesh(new T3.SphereGeometry(100, 32, 24), m); o.frustumCulled = false; o.renderOrder = -10; sc.add(o);
}
function lampuStudio(sc, arah, L, jauh, warnaL, kuat) {
  const s = new T3.DirectionalLight(warna(warnaL), kuat); s.position.copy(arah).normalize().multiplyScalar(jauh); s.castShadow = true; s.shadow.mapSize.set(4096, 4096); s.shadow.bias = -.0004; s.shadow.normalBias = L / 700; const c = s.shadow.camera; c.left = c.bottom = -L; c.right = c.top = L; c.near = 1; c.far = jauh * 2; sc.add(s, s.target); return s;
}

/* ---------- drone: badan, empat lengan, baling-baling, kamera ---------- */
function buatDrone() {
  const g = new T3.Group(), abu = new T3.MeshStandardMaterial({ color: warna('#dfe3e0'), roughness: .45, metalness: .1, fog: false }), gelap = new T3.MeshStandardMaterial({ color: warna('#2b3134'), roughness: .5, fog: false });
  const badan = new T3.Mesh(new T3.SphereGeometry(1, 28, 18), abu); badan.scale.set(1.25, .42, .72); g.add(badan);
  const tutup = new T3.Mesh(new T3.SphereGeometry(1, 24, 14), gelap); tutup.scale.set(.75, .16, .46); tutup.position.set(-.12, .34, 0); g.add(tutup);
  g.userData.bilah = []; const piring = new T3.MeshBasicMaterial({ color: warna('#dfe9e6'), transparent: true, opacity: .20, side: T3.DoubleSide, depthWrite: false, fog: false });
  for (const [x, z] of [[1.35, 1.25], [1.35, -1.25], [-1.35, 1.25], [-1.35, -1.25]]) {
    const l = Math.hypot(x, z), a = new T3.Mesh(new T3.CylinderGeometry(.11, .15, l, 10), abu); a.position.set(x / 2, .08, z / 2); a.quaternion.setFromUnitVectors(V3(0, 1, 0), V3(x, .10, z).normalize()); g.add(a);
    const mt = new T3.Mesh(new T3.CylinderGeometry(.17, .17, .34, 16), gelap); mt.position.set(x, .2, z); g.add(mt);
    const p = new T3.Group(); p.position.set(x, .42, z); for (const s of [1, -1]) { const b = new T3.Mesh(new T3.BoxGeometry(.92, .025, .13), gelap); b.position.x = s * .46; b.rotation.x = s * .22; p.add(b); } const d = new T3.Mesh(new T3.CircleGeometry(.95, 40), piring); d.rotation.x = -Math.PI / 2; p.add(d); g.add(p); g.userData.bilah.push([p, x * z > 0 ? 1 : -1]);
    const kaki = new T3.Mesh(new T3.CylinderGeometry(.05, .05, .42, 8), gelap); kaki.position.set(x, -.12, z); g.add(kaki);
  }
  const kam = new T3.Mesh(new T3.SphereGeometry(.25, 18, 14), gelap); kam.position.set(1.0, -.36, 0); g.add(kam); const lensa = new T3.Mesh(new T3.CylinderGeometry(.13, .13, .12, 18), new T3.MeshBasicMaterial({ color: new T3.Color(.25, .75, 1.1), fog: false })); lensa.position.set(1.0, -.60, 0); g.add(lensa);
  const lampu = new T3.Mesh(new T3.SphereGeometry(.09, 10, 8), new T3.MeshBasicMaterial({ color: new T3.Color(7, 4.2, .6), fog: false })); lampu.position.set(-1.22, .08, 0); g.add(lampu);
  g.traverse((o) => { if (o.isMesh && !o.material.transparent) o.castShadow = true; }); return g;
}
function putarBilah(d, t, laju = 1) { for (const [p, s] of d.userData.bilah) p.rotation.y = s * t * 47 * laju; }

/* ---------- potongan lereng ----------
   Sumbu x = jalur terbang (dimampatkan 2 kali, jadi tegaknya tampak 2 kali), y = meter sebenarnya, drone datar di Y_TERBANG.
   Profil Blok 5: jalur 5-1 dari data ketinggian, diskalakan ke rentang CD-3 (307 sampai 346 mdpl, terbang 424 mdpl).
   Profil Blok 8: satu jalur Blok 8, diskalakan ke rentang CD-3 (113,5 m; titik tertinggi 80 m di bawah drone). */
const LERENG = { Y: 144, PJ: 645, LANE: -5, dasar: -260, x0: -172, x1: 172, z0: -92, nx: 260, nz: 40 };
const xDariM = (m) => (m - LERENG.PJ / 2) * .5;
function siapkanProfil() {
  const ambil = (jalur, a, b, balik) => { let q = D.misi.jalur[jalur].slice(a, b).map(([x, z]) => bikubik(D.terrain.desa, x, z)); if (balik) q.reverse(); for (let k = 0; k < 2; k++) q = q.map((h, i) => (q[Math.max(0, i - 1)] + 2 * h + q[Math.min(q.length - 1, i + 1)]) / 4); const lo = Math.min(...q), hi = Math.max(...q); return q.map((h) => (h - lo) / (hi - lo)); };
  const baris = (jalur, n) => { const P = D.misi.jalur[jalur], L = []; let k = [0]; for (let i = 1; i < P.length; i++) { if (Math.abs(P[i][1] - P[i - 1][1]) > 15) { L.push(k); k = [i]; } else k.push(i); } L.push(k); const g = L.filter((x) => x.length > 20)[n]; return [g[0], g[g.length - 1] + 1]; };
  const a5 = baris('05', 0), a8 = baris('08', 5), p5 = ambil('05', ...a5, false), p8 = ambil('08', ...a8, false);
  const lihat = (p, u) => { const i = jepit(u) * (p.length - 1), k = Math.min(p.length - 2, Math.floor(i)), f = i - k, g = (j) => p[jepit(j, 0, p.length - 1)]; return cr(g(k - 1), g(k), g(k + 1), g(k + 2), f); };
  LERENG.p5 = (x) => 27 + 39 * jepit(lihat(p5, (x - xDariM(0)) / (LERENG.PJ * .5))) ; LERENG.p8 = (x) => -50 + 114 * jepit(lihat(p8, (x - xDariM(0)) / (LERENG.PJ * .5)));
  // titik lepas landas: di tengah jalur, tanah 324 mdpl (CD-3) = y 44
  let b = 0; for (let x = -40; x <= 40; x += 1) if (Math.abs(LERENG.p5(x) - 44) < Math.abs(LERENG.p5(b) - 44)) b = x; LERENG.xLepas = b;
  const sisa = 44 - LERENG.p5(b), asli = LERENG.p5; LERENG.p5 = (x) => asli(x) + sisa * Math.exp(-(((x - b) / 26) ** 2));
  // letak ujung rentang
  const cariX = (f, tanda) => { let bx = -160, bv = -1e9; for (let x = -160; x <= 160; x += .5) { const v = f(x) * tanda; if (v > bv + 1e-6) { bv = v; bx = x; } } return bx; };
  LERENG.xTinggi5 = cariX(LERENG.p5, 1); LERENG.xRendah5 = cariX(LERENG.p5, -1); LERENG.xRendah8 = cariX(LERENG.p8, -1); LERENG.xTinggi8 = cariX(LERENG.p8, 1);
}
let MORF = 0; const profil = (x) => camp(LERENG.p5(x), LERENG.p8(x), MORF);
const tinggiLereng = (x, z) => { const d = jepit((LERENG.LANE - 4 - z) / 40); return profil(x) + ((fbm(x / 34 + 5, z / 34) - .42) * 26 + d * 5) * d; };
function buatLereng(sc) {
  const L = LERENG, g = new T3.BufferGeometry(), n = L.nx * L.nz, p = new Float32Array(n * 3), c = new Float32Array(n * 3), I = [];
  const xi = (i) => camp(L.x0, L.x1, i / (L.nx - 1)), zj = (j) => camp(0, L.z0, j / (L.nz - 1));
  for (let j = 0; j < L.nz; j++) for (let i = 0; i < L.nx; i++) { const k = (j * L.nx + i) * 3, q = fbm(xi(i) / 9, zj(j) / 9), w = new T3.Color(.075, .125, .035).lerp(new T3.Color(.20, .24, .07), q); c.set([w.r, w.g, w.b], k); if (i < L.nx - 1 && j < L.nz - 1) { const a = j * L.nx + i; I.push(a, a + 1, a + L.nx, a + 1, a + L.nx + 1, a + L.nx); } }
  g.setAttribute('position', new T3.BufferAttribute(p, 3)); g.setAttribute('color', new T3.BufferAttribute(c, 3)); g.setIndex(I);
  const atas = new T3.Mesh(g, new T3.MeshLambertMaterial({ vertexColors: true, fog: false })); atas.receiveShadow = true; sc.add(atas);
  // muka potongan: lapisan tanah
  const potong = (m) => { const q = new T3.BufferGeometry(); q.setAttribute('position', new T3.BufferAttribute(new Float32Array(m * 6), 3)); q.setAttribute('dalam', new T3.BufferAttribute(new Float32Array(m * 2), 1)); const J = []; for (let i = 0; i < m - 1; i++) J.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); q.setIndex(J); return q; };
  const mt = new T3.ShaderMaterial({ side: T3.DoubleSide, uniforms: { gelap: { value: 1 } }, vertexShader: 'attribute float dalam;varying float d;varying vec3 w;void main(){d=dalam;w=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: 'varying float d;varying vec3 w;uniform float gelap;' + DERAU_GLSL + `void main(){vec2 r=mat2(.8,.6,-.6,.8)*w.xy; float n=dN(w.xy*vec2(.05,.11)+w.z*.05)*7.+dN(r*.30)*2.2; float e=d+n-4.; vec3 c=vec3(.055,.034,.020); c=mix(c,vec3(.23,.098,.042),smoothstep(3.,4.4,e)); c=mix(c,vec3(.165,.074,.040),smoothstep(19.,21.,e)); c=mix(c,vec3(.115,.083,.062),smoothstep(38.,41.,e)); c=mix(c,vec3(.070,.066,.062),smoothstep(66.,70.,e));
      float batu=smoothstep(.74,.80,dN(w.xy*vec2(.16,.24)+3.)); c=mix(c,c*1.9+.012,batu*smoothstep(12.,34.,e)); c*=.80+.26*dN(r*.55)+.18*dN(w.yx*.23+9.); c=mix(c,vec3(.10,.17,.045),1.-smoothstep(.9,1.7,d)); c*=mix(1.15,.30,smoothstep(20.,135.,d)); gl_FragColor=vec4(c*gelap*1.5,1.);}` });
  const depan = new T3.Mesh(potong(L.nx), mt), kanan = new T3.Mesh(potong(L.nz), mt.clone()), kiri = new T3.Mesh(potong(L.nz), mt.clone()); kanan.material.uniforms.gelap.value = .8; kiri.material.uniforms.gelap.value = .55; for (const o of [depan, kanan, kiri]) { o.frustumCulled = false; sc.add(o); } atas.frustumCulled = false;
  // pohon di atas model
  const r = acak(41), T = []; for (let k = 0; k < 1500 && T.length < 420; k++) { const x = camp(L.x0 + 5, L.x1 - 5, r()), z = camp(L.LANE - 9, L.z0 + 4, Math.pow(r(), .85)); if (T.some((q) => Math.hypot(q.x - x, q.z - z) < 6.2)) continue; T.push({ x, z, t: camp(11, 19, r()), a: r() * 6.28, w: r(), j: r() < .74 ? 0 : 1 }); }
  const md = new T3.MeshLambertMaterial({ map: HUTAN.tekstur, alphaTest: .42, vertexColors: true, side: T3.DoubleSide, fog: false }); md.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('#include <beginnormal_vertex>', 'vec3 objectNormal=vec3(normal);'); s.fragmentShader = s.fragmentShader.replace(/gl_FrontFacing/g, 'true'); };
  const W = ['#56693a', '#465f33', '#66743f', '#3b5430', '#5d6b34'].map(warna), mb = lambert('#5b4d3c'), M = new T3.Matrix4(), Q = new T3.Quaternion(), Y = V3(0, 1, 0), kel = [0, 1].map((j) => { const q = T.filter((a) => a.j === j), d = new T3.InstancedMesh(j ? tajukKartu(2, 84, .25, .42, 6) : tajukKartu(1, 96, .42, .34, 7), md, q.length), b = new T3.InstancedMesh(batang(.5, .024, .014), mb, q.length); d.customDepthMaterial = new T3.MeshDepthMaterial({ depthPacking: T3.RGBADepthPacking, map: HUTAN.tekstur, alphaTest: .42, side: T3.DoubleSide }); q.forEach((a, i) => d.setColorAt(i, W[Math.floor(a.w * 4.99)].clone().multiplyScalar(1.05 + .5 * a.w))); for (const o of [d, b]) { o.castShadow = o.receiveShadow = true; o.frustumCulled = false; sc.add(o); } return [q, d, b]; });
  let lama = -1; L.perbarui = () => { if (lama === MORF) return; lama = MORF;
    for (let j = 0; j < L.nz; j++) for (let i = 0; i < L.nx; i++) { const x = xi(i), z = zj(j); p.set([x, tinggiLereng(x, z), z], (j * L.nx + i) * 3); } g.attributes.position.needsUpdate = true; g.computeVertexNormals();
    const isi = (o, m, f) => { const a = o.geometry.attributes, P = a.position.array, E = a.dalam.array; for (let i = 0; i < m; i++) { const [x, z] = f(i), y = tinggiLereng(x, z); P.set([x, y, z, x, L.dasar, z], i * 6); E[i * 2] = 0; E[i * 2 + 1] = y - L.dasar; } a.position.needsUpdate = a.dalam.needsUpdate = true; };
    isi(depan, L.nx, (i) => [xi(i), 0]); isi(kanan, L.nz, (j) => [L.x1, zj(j)]); isi(kiri, L.nz, (j) => [L.x0, zj(j)]);
    for (const [q, d, b] of kel) { q.forEach((a, i) => { M.compose(V3(a.x, tinggiLereng(a.x, a.z) - .3, a.z), Q.setFromAxisAngle(Y, a.a), V3(a.t, a.t, a.t)); d.setMatrixAt(i, M); b.setMatrixAt(i, M); }); d.instanceMatrix.needsUpdate = b.instanceMatrix.needsUpdate = true; } };
}

/* ---------- durian: badan lonjong berduri ---------- */
function geoDurian() {
  const pos = [], nor = [], col = [], dasar = warna('#6f7a26'), ujung = warna('#c9b552'), lembah = warna('#474f1a'), A = V3(), B = V3(), N = 150;
  const segi = (a, b, c, wa, wb, wc) => { A.subVectors(b, a); B.subVectors(c, a); const n = A.clone().cross(B).normalize(); if (n.dot(a) < 0) { [b, c] = [c, b];[wb, wc] = [wc, wb]; n.negate(); } for (const [q, w] of [[a, wa], [b, wb], [c, wc]]) { pos.push(q.x, q.y, q.z); nor.push(n.x, n.y, n.z); col.push(w.r, w.g, w.b); } };
  const bentuk = (d, r) => V3(d.x * r, d.y * r * 1.22, d.z * r), ico = new T3.IcosahedronGeometry(1, 2).attributes.position; for (let i = 0; i < ico.count; i += 3) { const q = [0, 1, 2].map((k) => bentuk(V3().fromBufferAttribute(ico, i + k).normalize(), .84)); segi(...q, lembah, lembah, lembah); }
  for (let i = 0; i < N; i++) { const y = 1 - (i + .5) / N * 2, s = Math.sqrt(1 - y * y), a = i * 2.39996, d = V3(Math.cos(a) * s, y, Math.sin(a) * s), u = V3(0, 1, 0).cross(d).normalize(), v = d.clone().cross(u), q = [0, 1, 2, 3, 4].map((k) => bentuk(d.clone().addScaledVector(u, Math.cos(k * 1.2566) * .165).addScaledVector(v, Math.sin(k * 1.2566) * .165).normalize(), .82)), t = bentuk(d, 1.06); for (let k = 0; k < 5; k++) segi(q[k], q[(k + 1) % 5], t, dasar, dasar, ujung); }
  const bt = new T3.CylinderGeometry(.07, .10, .5, 7).toNonIndexed(), bp = bt.attributes.position, bn = bt.attributes.normal, wb = warna('#6b4c2c'); for (let i = 0; i < bp.count; i++) { pos.push(bp.getX(i), bp.getY(i) + 1.38, bp.getZ(i)); nor.push(bn.getX(i), bn.getY(i), bn.getZ(i)); col.push(wb.r, wb.g, wb.b); }
  const g = new T3.BufferGeometry(); for (const [k, a] of [['position', pos], ['normal', nor], ['color', col]]) g.setAttribute(k, new T3.BufferAttribute(new Float32Array(a), 3)); return g;
}
const TIMBANG = { n: 172, r: .33, satuan: 'TON', desimal: 1, penuh: 878.9, hx: 2.25, hz: 1.7, y0: 1.32, t0: 0, dt: 1 / 60 };
function simulasiDurian(mulai, selesai, akhir, kapan = (i, n) => i / n * (selesai - mulai)) { // bola jatuh ke peti, dihitung sekali lalu diputar ulang
  const S = TIMBANG, n = S.n, r = acak(7), X = [], V = [], Qr = [], lahir = [], R = S.r; S.t0 = mulai; const langkah = Math.ceil((akhir - mulai) / S.dt); S.rekam = new Float32Array(langkah * n * 7); S.langkah = langkah;
  for (let i = 0; i < n; i++) { X.push(V3((r() - .5) * 2.6, 9.5 + r() * 1.5, (r() - .5) * 2.0)); V.push(V3((r() - .5) * 1.2, -5 - r() * 2, (r() - .5) * 1.2)); Qr.push(new T3.Quaternion().setFromAxisAngle(arahAcak(r), r() * 6.28)); lahir.push(kapan(i, n)); }
  const sub = 3, h = S.dt / sub, L = V3(), dq = new T3.Quaternion();
  for (let f = 0; f < langkah; f++) {
    for (let s = 0; s < sub; s++) { const ts = (f + s / sub) * S.dt, hidup = lahir.filter((a) => a <= ts).length, lama = X.slice(0, hidup).map((q) => q.clone()); for (let i = 0; i < hidup; i++) { V[i].y -= 14 * h; X[i].addScaledVector(V[i], h); }
      for (let it = 0; it < 4; it++) { for (let i = 0; i < hidup; i++) for (let j = i + 1; j < hidup; j++) { const dx = X[i].x - X[j].x; if (dx > 2 * R || dx < -2 * R) continue; const dy = X[i].y - X[j].y, dz = X[i].z - X[j].z, d2 = dx * dx + dy * dy + dz * dz; if (d2 >= 4 * R * R || d2 < 1e-9) continue; const d = Math.sqrt(d2), k = (2 * R - d) / d * .5; X[i].x += dx * k; X[i].y += dy * k; X[i].z += dz * k; X[j].x -= dx * k; X[j].y -= dy * k; X[j].z -= dz * k; }
        for (let i = 0; i < hidup; i++) { const q = X[i]; if (q.y < S.y0 + 3.1) { q.x = jepit(q.x, -S.hx + R, S.hx - R); q.z = jepit(q.z, -S.hz + R, S.hz - R); } if (q.y < S.y0 + R) q.y = S.y0 + R; } }
      for (let i = 0; i < hidup; i++) { V[i].subVectors(X[i], lama[i]).multiplyScalar(1 / h); const p = V[i].length(); if (p > 12) V[i].multiplyScalar(12 / p); V[i].multiplyScalar(p < .5 ? .90 : .992); L.set(V[i].z, 0, -V[i].x); const w = L.length() / R * h; if (w > 1e-4) { dq.setFromAxisAngle(L.normalize(), Math.min(w, .3)); Qr[i].premultiply(dq); } } }
    for (let i = 0; i < n; i++) { const a = (f * n + i) * 7; if (lahir[i] > f * S.dt) { S.rekam[a + 1] = -999; continue; } S.rekam.set([X[i].x, X[i].y, X[i].z, Qr[i].x, Qr[i].y, Qr[i].z, Qr[i].w], a); }
  }
}
function buatTimbangan(sc) {
  latarStudio(sc, '#0b2422', '#2f6a5a', '#06110f'); lampuStudio(sc, V3(-4, 9, 7), 11, 26, '#ffe2b0', 3.0); sc.add(new T3.HemisphereLight(warna('#8fc4b4'), warna('#3a2a18'), .85)); const tepi = new T3.DirectionalLight(warna('#7fd6c0'), 1.3); tepi.position.set(6, 5, -8); sc.add(tepi);
  const kotak = (w, h, d, x, y, z, m, ke = sc) => { const o = new T3.Mesh(new T3.BoxGeometry(w, h, d), m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; ke.add(o); return o; };
  const lantai = new T3.Mesh(new T3.PlaneGeometry(120, 120), new T3.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: {}, vertexShader: 'varying vec3 w;void main(){w=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);}', fragmentShader: 'varying vec3 w;void main(){float r=length(w.xz*vec2(.8,1.));gl_FragColor=vec4(mix(vec3(.030,.095,.080),vec3(.006,.020,.018),smoothstep(3.,20.,r)),' + (TIMBANG.lebur ? '1.-smoothstep(7.,34.,length(w.xz))' : '1.') + ');}' })); lantai.rotation.x = -Math.PI / 2; sc.add(lantai);
  const byg = new T3.Mesh(new T3.PlaneGeometry(60, 60), new T3.ShadowMaterial({ opacity: .5 })); byg.rotation.x = -Math.PI / 2; byg.position.y = .01; byg.receiveShadow = true; byg.material.fog = false; sc.add(byg);
  const besi = new T3.MeshStandardMaterial({ color: warna('#5c6b68'), roughness: .5, metalness: .35, fog: false }), cat = new T3.MeshStandardMaterial({ color: warna('#d9a51e'), roughness: .55, fog: false }), kayu = ['#9a6b3c', '#8b5e33', '#a87946'].map((h) => new T3.MeshStandardMaterial({ color: warna(h), roughness: .85, fog: false }));
  kotak(6.4, .42, 5.0, 0, .21, 0, besi); const B = new T3.Group(); sc.add(B); TIMBANG.papan = B; kotak(6.0, .24, 4.6, 0, .72, 0, cat, B); const lp = (x) => { for (const z of [-1.7, 1.7]) kotak(.34, .3, .34, x, .5, z, besi); }; lp(-2.5); lp(2.5);
  // peti kayu berbilah
  const hx = TIMBANG.hx + .07, hz = TIMBANG.hz + .07; kotak(2 * hx + .2, .12, 2 * hz + .2, 0, 1.24, 0, kayu[1], B); for (const x of [-1.6, 0, 1.6]) kotak(.5, .34, 2 * hz, x, 1.0, 0, kayu[0], B);
  for (let i = 0; i < 4; i++) { const y = 1.55 + i * .52, m = kayu[i % 3]; for (const s of [-1, 1]) { kotak(2 * hx + .22, .40, .10, 0, y, s * (hz + .02), m, B); kotak(.10, .40, 2 * hz, s * (hx + .02), y, 0, kayu[(i + 1) % 3], B); } } for (const x of [-1, 1]) for (const z of [-1, 1]) kotak(.2, 2.25, .2, x * (hx + .02), 2.32, z * (hz + .10), kayu[1], B);
  // layar angka timbangan
  const c = document.createElement('canvas'); c.width = 1024; c.height = 300; TIMBANG.kv = c; TIMBANG.tx = new T3.CanvasTexture(c); TIMBANG.tx.encoding = T3.sRGBEncoding; TIMBANG.tx.anisotropy = 8;
  kotak(4.1, 1.3, .3, 0, .95, 3.3, besi).rotation.x = -.20; const ly = new T3.Mesh(new T3.PlaneGeometry(3.75, 1.10), new T3.MeshBasicMaterial({ map: TIMBANG.tx, fog: false })); ly.position.set(0, .98, 3.465); ly.rotation.x = -.20; sc.add(ly);
  const im = new T3.InstancedMesh(geoDurian(), new T3.MeshStandardMaterial({ vertexColors: true, roughness: .62, fog: false }), TIMBANG.n); im.castShadow = im.receiveShadow = true; im.frustumCulled = false; sc.add(im); TIMBANG.im = im;
  // lima pohon yang muncul di belakang peti
  const md = new T3.MeshLambertMaterial({ map: HUTAN.tekstur, alphaTest: .42, vertexColors: true, side: T3.DoubleSide, color: warna('#7f9a50'), fog: false }); md.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('#include <beginnormal_vertex>', 'vec3 objectNormal=vec3(normal);'); s.fragmentShader = s.fragmentShader.replace(/gl_FrontFacing/g, 'true'); };
  TIMBANG.pohon = [[-4.9, -5.2, 8.6], [4.5, -5.6, 9.0], [-2.2, -10.5, 11.4], [2.6, -11, 10.6]].map(([x, z, t], i) => { const g = new T3.Group(), d = new T3.Mesh(tajukKartu(60 + i, 130, .36, .34, 8), md), b = new T3.Mesh(batang(.5, .030, .017), lambert('#6a5640')); d.castShadow = b.castShadow = true; d.customDepthMaterial = new T3.MeshDepthMaterial({ depthPacking: T3.RGBADepthPacking, map: HUTAN.tekstur, alphaTest: .42, side: T3.DoubleSide }); g.add(d, b); g.position.set(x, 0, z); g.userData.t = t; sc.add(g); return g; });
}
function gerakTimbangan(t, nilai) {
  const S = TIMBANG, f = jepit((t - S.t0) / S.dt, 0, S.langkah - 1.001), k = Math.floor(f), u = f - k, M = new T3.Matrix4(), a = new T3.Quaternion(), b = new T3.Quaternion(), turun = -.10 * halus(0, 1, nilai / S.penuh); S.papan.position.y = turun;
  for (let i = 0; i < S.n; i++) { const p = (k * S.n + i) * 7, q = p + S.n * 7, R = S.rekam, ada = R[p + 1] > -900, s = ada ? S.r * (.93 + .14 * hash2(i, 3)) : 0; a.fromArray(R, p + 3); b.fromArray(R, q + 3); a.slerp(b, u); M.compose(V3(camp(R[p], R[q], u), ada ? camp(R[p + 1], R[q + 1], u) + turun : -50, camp(R[p + 2], R[q + 2], u)), a, V3(s, s, s)); S.im.setMatrixAt(i, M); } S.im.instanceMatrix.needsUpdate = true;
  const x = S.kv.getContext('2d'); x.fillStyle = '#07120f'; x.fillRect(0, 0, 1024, 300); x.fillStyle = '#ffca3a'; x.font = `700 ${S.desimal ? 235 : 215}px Bahnschrift`; x.textAlign = 'right'; x.textBaseline = 'middle'; x.fillText(nilai.toLocaleString('id-ID', { minimumFractionDigits: S.desimal, maximumFractionDigits: S.desimal }), S.desimal ? 700 : 545, 160); x.fillStyle = '#e8dcae'; x.font = `600 ${S.desimal ? 110 : 92}px Bahnschrift`; x.textAlign = 'left'; x.fillText(S.satuan, S.desimal ? 750 : 580, 192); S.tx.needsUpdate = true;
}

/* ---------- pejalan kaki bercaping ---------- */
function buatOrang() {
  const g = new T3.Group(), baju = lambert('#a03c22'), celana = lambert('#2f3b46'), kulit = lambert('#8a5a3c'), caping = lambert('#a88850', { side: T3.DoubleSide }), sepatu = lambert('#2a2420'); const A = g.userData;
  const silinder = (r0, r1, l, m) => { const q = new T3.Group(), o = new T3.Mesh(new T3.CylinderGeometry(r0, r1, l, 14), m); o.position.y = -l / 2; const s = new T3.Mesh(new T3.SphereGeometry(r0, 14, 10), m); q.add(o, s); return q; };
  const badan = new T3.Group(); g.add(badan); A.badan = badan; const tb = new T3.Mesh(new T3.SphereGeometry(1, 22, 16), baju); tb.scale.set(.215, .33, .135); tb.position.y = 1.17; badan.add(tb); const pg = new T3.Mesh(new T3.SphereGeometry(1, 18, 12), celana); pg.scale.set(.175, .14, .125); pg.position.y = .90; badan.add(pg);
  const kp = new T3.Mesh(new T3.SphereGeometry(.105, 18, 14), kulit); kp.position.y = 1.59; badan.add(kp); const lh = new T3.Mesh(new T3.CylinderGeometry(.05, .06, .14, 10), kulit); lh.position.y = 1.48; badan.add(lh); const cp = new T3.Mesh(new T3.ConeGeometry(.29, .17, 36, 1, true), caping); cp.position.y = 1.72; badan.add(cp);
  const rs = new T3.Mesh(new T3.BoxGeometry(.24, .32, .13), lambert('#4c6b3c')); rs.position.set(0, 1.20, .17); badan.add(rs); // ransel di punggung
  A.kaki = [-1, 1].map((s) => { const a = silinder(.082, .066, .43, celana), b = silinder(.064, .05, .42, celana), k = new T3.Mesh(new T3.BoxGeometry(.09, .07, .24), sepatu); k.position.set(0, -.43, -.05); b.add(k); b.position.y = -.43; a.add(b); a.position.set(s * .095, .88, 0); badan.add(a); return [a, b, s]; });
  A.tangan = [-1, 1].map((s) => { const a = silinder(.052, .044, .29, baju), b = silinder(.042, .034, .27, kulit); b.position.y = -.29; a.add(b); a.position.set(s * .245, 1.38, 0); badan.add(a); return [a, b, s]; });
  g.traverse((o) => { if (o.isMesh) o.castShadow = true; }); return g;
}
function langkahkan(o, f) { // f: fase langkah (radian), menghadap -z
  const A = o.userData; A.badan.position.y = -.025 + .03 * Math.abs(Math.cos(f)); A.badan.rotation.y = .05 * Math.sin(f); for (const [a, b, s] of A.kaki) { const q = Math.sin(f) * s; a.rotation.x = q * .52; b.rotation.x = -.12 - .75 * Math.max(0, Math.cos(f) * s); } for (const [a, b, s] of A.tangan) { a.rotation.x = -Math.sin(f) * s * .5; a.rotation.z = s * .10; b.rotation.x = .35; }
}

/* ---------- kebun contoh dari atas: durian (dikotaki) bercampur kelapa, pisang, dan perdu ---------- */
const KEBUN = { durian: [] };
function buatKebun(sc) {
  const r = acak(97);
  const L = [[], [], [], []], jalan = (x, z) => Math.abs(x + 9 * Math.sin(-z * .045) + 22) < 5; for (let z = -84; z < 84; z += 12) for (let x = -52; x < 53; x += 11.4) { const geser = (Math.round((z + 84) / 12) % 2) * 5.7, px = x + geser + (r() - .5) * 3.4, pz = z + (r() - .5) * 3.4, a = r(); if (jalan(px, pz)) continue; const k = a < .62 ? 0 : a < .82 ? 1 : 3; L[k].push([px, 0, pz, k === 0 ? camp(12.5, 15, r()) : k === 1 ? camp(13, 16, r()) : camp(6, 8, r()), r() * 6.28, r()]); }
  for (let i = 0; i < 260; i++) { const px = camp(-60, 60, r()), pz = camp(-90, 90, r()); if (!jalan(px, pz) && !L[0].some((q) => Math.hypot(q[0] - px, q[2] - pz) < 6.5)) L[2].push([px, 0, pz, camp(1.6, 3.4, r()), r() * 6.28, r()]); }
  tanamKebun(sc, L);
}
function tanamKebun(sc, L) { KEBUN.durian = L[0]; // L: [durian, kelapa, perdu, pisang, pohon lain], tiap isi [x, 0, z, tinggi, putar, acak]
  const tanah = new T3.Mesh(new T3.PlaneGeometry(260, 260, 1, 1), new T3.MeshLambertMaterial({ color: 0xffffff, fog: false })); tanah.material.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('void main() {', 'varying vec2 vP;void main() {vP=position.xy;'); s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec2 vP;' + DERAU_GLSL + 'void main() {').replace('#include <map_fragment>', 'float n=dN(vP*.09)*.5+dN(vP*.31+4.)*.3+dN(vP*1.3)*.2; diffuseColor.rgb=mix(vec3(.035,.075,.020),vec3(.105,.150,.045),n); float j=abs(vP.x+9.*sin(vP.y*.045)+22.)-1.5; diffuseColor.rgb=mix(vec3(.26,.17,.095)*(.8+.4*dN(vP*2.)),diffuseColor.rgb,smoothstep(0.,.9,j));'); }; tanah.rotation.x = -Math.PI / 2; tanah.receiveShadow = true; sc.add(tanah);
  lampuStudio(sc, V3(6, 9, 3.5), 95, 260, '#ffe3b0', 3.4); sc.add(new T3.HemisphereLight(warna('#a9cfe0'), warna('#4a4a22'), 1.15));
  const M = new T3.Matrix4(), Q = new T3.Quaternion(), Y = V3(0, 1, 0), tk = teksturDaun('kelapa'), pasangP = (daftar, g, m, W, peta) => { const o = new T3.InstancedMesh(g, m, daftar.length); daftar.forEach((a, i) => { M.compose(V3(a[0], a[1], a[2]), Q.setFromAxisAngle(Y, a[4]), V3(a[3], a[3], a[3])); o.setMatrixAt(i, M); if (W) o.setColorAt(i, warna(W[Math.floor(a[5] * W.length * .999)]).multiplyScalar(.9 + .35 * a[5])); }); if (peta) o.customDepthMaterial = new T3.MeshDepthMaterial({ depthPacking: T3.RGBADepthPacking, map: peta, alphaTest: .42, side: T3.DoubleSide }); o.castShadow = o.receiveShadow = true; o.frustumCulled = false; sc.add(o); };
  const daun = (map) => { const m = new T3.MeshLambertMaterial({ map, alphaTest: map ? .42 : 0, vertexColors: true, side: T3.DoubleSide, fog: false }); m.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('#include <beginnormal_vertex>', 'vec3 objectNormal=vec3(normal);'); s.fragmentShader = s.fragmentShader.replace(/gl_FrontFacing/g, 'true'); }; return m; };
  pasangP(L[0], tajukKartu(71, 210, .33, .36, 10), daun(HUTAN.tekstur), ['#7c9440', '#6f8a3a', '#879a46'], HUTAN.tekstur); pasangP(L[0], batang(.5, .026, .016), lambert('#5b4d3c')); pasangP(L[1], kelapa(3), daun(tk), ['#8fa05a', '#a0a862'], tk); pasangP(L[1], batang(.93, .016, .010, .05), lambert('#8b8070')); pasangP(L[3], pisang(4), daun(null), ['#a2bb5c', '#8fae50']); if (L[4]) { pasangP(L[4], tajukKartu(33, 190, .36, .30, 6), daun(HUTAN.tekstur), ['#3f5f34', '#4a6838', '#37562f'], HUTAN.tekstur); pasangP(L[4], batang(.5, .026, .016), lambert('#5b4d3c')); } pasangP(L[2], gumpalan(3, .55, .40, 2), new T3.MeshLambertMaterial({ vertexColors: true, fog: false }), ['#3f5a2c', '#4b6631', '#35502b']);
}
