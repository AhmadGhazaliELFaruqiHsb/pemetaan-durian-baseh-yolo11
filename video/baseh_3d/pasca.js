/* Dipakai film.js dan film60.js: pasca-proses dan jalur kamera Hermite. Butuh global R, LW, LH dari berkas film. */
'use strict';
/* ---------- pasca-proses: akumulasi sub-frame (motion blur), bloom, tonemap, gradasi, grain ---------- */
function buatPasca() {
  const hf = { type: T3.HalfFloatType, format: T3.RGBAFormat, minFilter: T3.LinearFilter, magFilter: T3.LinearFilter };
  const o = { utama: new T3.WebGLMultisampleRenderTarget(LW, LH, hf), jumlah: new T3.WebGLRenderTarget(LW, LH, { ...hf, depthBuffer: false }), a: [], b: [] }; o.utama.samples = 4;
  for (let i = 1; i <= 5; i++) for (const k of ['a', 'b']) o[k].push(new T3.WebGLRenderTarget(LW >> i, LH >> i, { ...hf, depthBuffer: false }));
  const vs = 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}', bahan = (f, u, l = {}) => new T3.ShaderMaterial({ vertexShader: vs, fragmentShader: 'varying vec2 v;' + f, uniforms: u, depthTest: false, depthWrite: false, ...l });
  o.tambah = bahan('uniform sampler2D t;uniform float k;void main(){gl_FragColor=vec4(min(texture2D(t,v).rgb,vec3(40.))*k,1.);}', { t: { value: null }, k: { value: 1 } }, { blending: T3.CustomBlending, blendSrc: T3.OneFactor, blendDst: T3.OneFactor, transparent: true });
  o.terang = bahan('uniform sampler2D t;void main(){vec3 c=texture2D(t,v).rgb;float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(.95,2.2,l),1.);}', { t: { value: null } });
  o.kabur = bahan('uniform sampler2D t;uniform vec2 d;void main(){vec3 c=texture2D(t,v).rgb*.227;c+=(texture2D(t,v+d*1.385).rgb+texture2D(t,v-d*1.385).rgb)*.316;c+=(texture2D(t,v+d*3.231).rgb+texture2D(t,v-d*3.231).rgb)*.0703;gl_FragColor=vec4(c,1.);}', { t: { value: null }, d: { value: new T3.Vector2() } });
  o.akhir = bahan(`uniform sampler2D t,b0,b1,b2,b3,b4;uniform float w,redup,jenuh,kontras,butir;float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+w*7.13)*43758.5453);}
   vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
   void main(){vec3 c=texture2D(t,v).rgb;c+=(texture2D(b0,v).rgb+texture2D(b1,v).rgb+texture2D(b2,v).rgb*1.2+texture2D(b3,v).rgb*1.4+texture2D(b4,v).rgb*1.6)*.075;
   c*=1.18*redup; float l=dot(c,vec3(.2126,.7152,.0722)); c*=pow(max(l,.004)/.20,kontras-1.); l=dot(c,vec3(.2126,.7152,.0722)); c=mix(vec3(l),c,jenuh); c=mix(c,c*vec3(.90,1.0,1.10),1.-smoothstep(0.,.35,l)); c=aces(max(c-.018,0.)*1.06);
   vec2 q=v-.5; c*=1.-dot(q,q)*.62; c=pow(c,vec3(1./2.2)); c+=(h(v*1000.)-.5)*butir; gl_FragColor=vec4(c,1.);}`, { t: { value: null }, b0: { value: null }, b1: { value: null }, b2: { value: null }, b3: { value: null }, b4: { value: null }, w: { value: 0 }, redup: { value: 1 }, jenuh: { value: 1.02 }, kontras: { value: 1 }, butir: { value: .022 } });
  o.sc = new T3.Scene(); o.kam = new T3.OrthographicCamera(-1, 1, 1, -1, 0, 1); o.q = new T3.Mesh(new T3.PlaneGeometry(2, 2), o.akhir); o.q.frustumCulled = false; o.sc.add(o.q);
  o.jalan = (m, ke) => { o.q.material = m; R.setRenderTarget(ke); R.render(o.sc, o.kam); };
  return o;
}

/* ---------- jalur kamera: titik kunci [t, posisi, sasaran], disambung Hermite ---------- */
function hermit(K, t, a) { let i = 0; while (i < K.length - 2 && t > K[i + 1][0]) i++; const g = (j) => K[jepit(j, 0, K.length - 1)], p0 = g(i), p1 = g(i + 1), h = p1[0] - p0[0], u = jepit((t - p0[0]) / h), m = (j) => { const l = g(j - 1), r = g(j + 1), d = r[0] - l[0] || 1; return j <= 0 || j >= K.length - 1 ? [0, 1, 2].map((q) => (r[a][q] - l[a][q]) / d * .6) : [0, 1, 2].map((q) => (r[a][q] - l[a][q]) / d); }, m0 = m(i), m1 = m(i + 1), u2 = u * u, u3 = u2 * u; return [0, 1, 2].map((q) => (2 * u3 - 3 * u2 + 1) * p0[a][q] + (u3 - 2 * u2 + u) * h * m0[q] + (-2 * u3 + 3 * u2) * p1[a][q] + (u3 - u2) * h * m1[q]); }
