/* Avatar3D: realistic GLB people (built with Blender + MPFB, tools/avatars) drawn with three.js into an offscreen canvas, one sprite per person,
   placed in the page's own scene by the same camera. Bundled by tools/avatars/web/build.sh into web/static/vendor/avatar3d.js (three.js: MIT). */
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const FACE_BLINK = ['eyeBlinkLeft', 'eyeBlinkRight'];
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const damp = (cur, tgt, rate, dt) => cur + (tgt - cur) * (1 - Math.exp(-rate * dt));

let renderer = null, scene = null, camera = null, sun = null, hemi = null, fill = null;
const people = {};
const ONESHOT = new Set(['drink', 'give']);      // played once: the last frame is held, never wrapped to the first

function init() {
  if (renderer) return true;
  try {
    renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, premultipliedAlpha: true, powerPreference: 'high-performance' });
  } catch (e) { renderer = null; return false; }
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(30, 1, 0.05, 200);
  hemi = new THREE.HemisphereLight(0xdfe9ff, 0x8a7a68, 1.0);
  sun = new THREE.DirectionalLight(0xfff1de, 2.2);
  fill = new THREE.DirectionalLight(0xaec6ff, .55);
  scene.add(hemi, sun, fill, sun.target, fill.target);
  return true;
}

function prepMaterial(m, name) {
  m.side = m.side === THREE.DoubleSide ? THREE.DoubleSide : THREE.FrontSide;
  if (m.map) m.map.anisotropy = 4;
  if (/body/i.test(m.name)) { m.roughness = .62; m.metalness = 0; }
  if (/eyelash|eyebrow/i.test(m.name)) { m.transparent = true; m.depthWrite = false; m.alphaTest = .02; }
  if (/hair|bob|short\d|long\d|ponytail|afro|braid/i.test(m.name) && m.alphaTest > 0) { m.transparent = false; }
  if (/high-poly|^human\.eyes?$|eyeball/i.test(m.name) && !/brow|lash/i.test(m.name)) { m.roughness = .5; m.metalness = 0; }
  m.needsUpdate = true;
}

/* MakeHuman's eyes carry a cornea shell drawn with a transparent material in Blender; in glTF it would be an opaque lilac disc over the iris.
   Its faces are the ones mapped on the small disc in the corner of the eye texture: leave them out. */
function dropCornea(geo) {
  const uv = geo.attributes.uv, idx = geo.index;
  if (!uv || !idx) return;
  const keep = [];
  for (let i = 0; i < idx.count; i += 3) {
    let u = 0, v = 0;
    for (let k = 0; k < 3; k++) { const j = idx.getX(i + k); u += uv.getX(j); v += uv.getY(j); }
    u /= 3; v /= 3;
    const inDisc = (u - .935) * (u - .935) + (Math.min(v, 1 - v) - .065) * (Math.min(v, 1 - v) - .065) < .0055;
    if (!inDisc) keep.push(idx.getX(i), idx.getX(i + 1), idx.getX(i + 2));
  }
  geo.setIndex(keep);
}

function load(id, url) {
  if (!init()) return Promise.reject(new Error('WebGL unavailable'));
  if (people[id]) return people[id].promise;
  const p = { id, ready: false, failed: false };
  p.promise = new Promise((resolve, reject) => {
    new GLTFLoader().load(url, gltf => {
      const root = new THREE.Group();
      const model = gltf.scene;
      root.add(model);
      model.traverse(o => {
        if (o.isMesh || o.isSkinnedMesh) {
          o.frustumCulled = false;
          (Array.isArray(o.material) ? o.material : [o.material]).forEach(prepMaterial);
          if (/high-poly/i.test((o.material && o.material.name) || '')) dropCornea(o.geometry);
        }
      });
      const box = new THREE.Box3().setFromObject(model);
      p.height = Math.max(1, box.max.y - box.min.y);
      p.foot = box.min.y;
      p.root = root;
      p.mixer = new THREE.AnimationMixer(model);
      p.actions = {};
      p.dur = {};
      for (const clip of gltf.animations) {
        const a = p.mixer.clipAction(clip);
        a.play(); a.paused = true; a.enabled = true; a.setEffectiveWeight(0);
        p.actions[clip.name] = a; p.dur[clip.name] = clip.duration;
      }
      // upper-body and lower-body versions of two clips, so a person can carry a folder in both hands while the legs walk
      const ARMS = /(clavicle|shoulder|upperarm|lowerarm|wrist|finger|metacarpal|hand)/i;
      const derive = (src, name, keep) => { const c = gltf.animations.find(x => x.name === src); if (!c) return;
        const d = new THREE.AnimationClip(name, c.duration, c.tracks.filter(t => keep(ARMS.test(t.name.split('.')[0])))); const a = p.mixer.clipAction(d);
        a.play(); a.paused = true; a.enabled = true; a.setEffectiveWeight(0); p.actions[name] = a; p.dur[name] = d.duration; };
      derive('walk', 'walk_legs', arm => !arm);
      derive('carry', 'carry_arms', arm => arm);
      p.morph = [];
      model.traverse(o => { if (o.morphTargetDictionary && o.morphTargetInfluences) p.morph.push(o); });
      p.w = {};            // smoothed clip weights
      p.t = {};            // clip clocks
      p.face = {};         // smoothed face values
      p.blink = { next: 1 + Math.random() * 3, t: -1 };
      p.ready = true;
      root.visible = false;
      scene.add(root);
      resolve(p);
    }, undefined, err => { delete people[id]; reject(err); });
  });
  people[id] = p;
  return p.promise;
}

function setMorph(p, name, v) {
  for (const m of p.morph) { const i = m.morphTargetDictionary[name]; if (i !== undefined) m.morphTargetInfluences[i] = v; }
}

/* st: { weights: {clip: target weight}, clock: {clip: seconds} (clips listed here are driven by the caller, e.g. walk by its phase),
         speed: playback rate of the other clips, face: {smile, talk, brow, worry, blink: 0/1 force}, dt } */
function pose(id, st) {
  const p = people[id];
  if (!p || !p.ready) return false;
  const dt = clamp(st.dt || 0.016, 0.001, 0.1);
  let sum = 0;
  const names = Object.keys(p.actions);
  for (const n of names) {
    const tgt = (st.weights && st.weights[n]) || 0;
    const rate = st.blendRate || 7;
    p.w[n] = damp(p.w[n] || 0, tgt, rate, dt);
    if (p.w[n] < .002 && tgt === 0) p.w[n] = 0;
    sum += p.w[n];
  }
  if (sum < 1e-4) { p.w.idle = 1; sum = 1; }
  for (const n of names) {
    const a = p.actions[n], w = (p.w[n] || 0) / sum, D = p.dur[n];
    if (st.clock && st.clock[n] !== undefined) p.t[n] = st.clock[n];
    else p.t[n] = ((p.t[n] || 0) + dt * (st.speed || 1)) ;
    let t = p.t[n];
    t = ONESHOT.has(n) ? clamp(t, 0, Math.max(0, D - 1 / 30)) : (D > 0 ? (((t % D) + D) % D) : 0);
    a.time = t;
    a.setEffectiveWeight(w);
  }
  p.mixer.update(0);
  // face: blink on a random clock, mouth while talking, a soft smile
  const f = st.face || {};
  p.blink.next -= dt;
  if (p.blink.next <= 0 && p.blink.t < 0) { p.blink.t = 0; p.blink.next = 2.2 + Math.random() * 4.5; }
  let blink = 0;
  if (p.blink.t >= 0) { p.blink.t += dt; const k = p.blink.t / .16; blink = k < 1 ? Math.sin(k * Math.PI * .5) : Math.max(0, 1 - (k - 1) * 1.6); if (k > 1.6) p.blink.t = -1; }
  blink = Math.max(blink, f.blink || 0);
  const tt = (p.talkT = (p.talkT || 0) + dt * 9);
  const talk = f.talk || 0, mouth = talk * (.28 + .22 * Math.sin(tt) + .15 * Math.sin(tt * 1.7 + 1)) ;
  const V = {
    eyeBlinkLeft: blink, eyeBlinkRight: blink,
    jawOpen: Math.max(0, mouth), mouthFunnel: talk * .12 * (1 + Math.sin(tt * .8)) * .5, mouthSmileLeft: (f.smile || 0) + .12, mouthSmileRight: (f.smile || 0) + .12,
    browInnerUp: (f.worry || 0) * .7 + (f.brow || 0) * .5, browDownLeft: (f.frown || 0), browDownRight: (f.frown || 0),
    mouthFrownLeft: (f.worry || 0) * .35, mouthFrownRight: (f.worry || 0) * .35, eyeWideLeft: (f.surprise || 0), eyeWideRight: (f.surprise || 0),
  };
  for (const k in V) { p.face[k] = damp(p.face[k] || 0, V[k], k.startsWith('eyeBlink') ? 40 : 14, dt); setMorph(p, k, clamp(p.face[k], 0, 1)); }
  return true;
}

/* view: { W, H, focal (pixels), cam: [x,y,z] engine camera position, target: [x,y,z], x0,y0,w,h: the sprite rectangle in screen pixels,
           pos: [x,y,z] engine world position of the feet, yaw: engine yaw (radians), scale: engine metres per model metre, light: [x,y,z] }
   Everything is mirrored in x: the page's world is left-handed (x to the right when looking along +z), three.js is right-handed. */
function render(id, view) {
  const p = people[id];
  if (!p || !p.ready || !renderer) return null;
  const { W, H, focal, x0, y0 } = view, pr = view.dpr || 1;
  const w = Math.max(2, Math.ceil(view.w)), h = Math.max(2, Math.ceil(view.h));
  // one drawing buffer that only ever grows; each person is drawn into its top-left corner (viewport) and cut out with drawImage
  const need = [Math.ceil(w * pr), Math.ceil(h * pr)];
  if (!renderer.__buf || renderer.__buf[0] < need[0] || renderer.__buf[1] < need[1]) {
    const up = v => Math.ceil(v / 128) * 128 + 128;
    const nb = [up(Math.max(need[0], renderer.__buf ? renderer.__buf[0] : 0)), up(Math.max(need[1], renderer.__buf ? renderer.__buf[1] : 0))];
    renderer.setPixelRatio(1); renderer.setSize(nb[0], nb[1], false); renderer.__buf = nb;
  }
  renderer.setViewport(0, 0, need[0], need[1]);
  renderer.setScissor(0, 0, need[0], need[1]); renderer.setScissorTest(true);
  renderer.clear();
  camera.aspect = W / H;
  camera.fov = 2 * Math.atan(H / 2 / focal) * 180 / Math.PI;
  camera.setViewOffset(W, H, x0, y0, w, h);
  camera.position.set(-view.cam[0], view.cam[1], view.cam[2]);
  camera.up.set(0, 1, 0);
  camera.lookAt(-view.target[0], view.target[1], view.target[2]);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();
  p.root.visible = true;
  p.root.position.set(-view.pos[0], view.pos[1], view.pos[2]);
  p.root.rotation.set(0, -view.yaw, 0);
  p.root.scale.set(view.scale * (p.build || 1), view.scale, view.scale * (p.build || 1));
  p.root.updateMatrixWorld(true);
  updateProps(p); p.root.updateMatrixWorld(true);
  const L = view.light || [-.4, .85, .45];
  sun.position.set(-L[0] * 6 + p.root.position.x, L[1] * 6 + p.root.position.y, L[2] * 6 + p.root.position.z);
  sun.target.position.copy(p.root.position); sun.target.updateMatrixWorld();
  fill.position.set(L[0] * 5 + p.root.position.x, 2 + p.root.position.y, -L[2] * 5 + p.root.position.z);
  fill.target.position.copy(p.root.position); fill.target.updateMatrixWorld();
  try { renderer.render(scene, camera); } catch (e) { p.root.visible = false; return null; }
  p.root.visible = false;
  return renderer.domElement;
}

function info(id) { const p = people[id]; return p && p.ready ? { height: p.height, foot: p.foot, clips: Object.keys(p.actions), dur: p.dur } : null; }
function has(id) { return !!(people[id] && people[id].ready); }
function failed(id) { return !!(people[id] && people[id].failed); }

/* things held in a hand: a folder, a phone, a cup. They are children of the wrist bone, so they follow the hand. `kind` is one of folder, phone, cup or null (nothing). */
const PROPS = {}, PROPCACHE = {};
function makeProp(kind) {
  const g = new THREE.Group();
  const mat = (c, r) => new THREE.MeshStandardMaterial({ color: c, roughness: r === undefined ? .6 : r, metalness: 0 });
  if (kind === 'folder') {
    const b = new THREE.Mesh(new THREE.BoxGeometry(.22, .015, .30), mat(0xf59e0b)); g.add(b);
    const p = new THREE.Mesh(new THREE.BoxGeometry(.2, .006, .28), mat(0xfffdf5, .9)); p.position.y = .011; g.add(p);
  } else if (kind === 'phone') {
    const b = new THREE.Mesh(new THREE.BoxGeometry(.07, .008, .145), mat(0x111827, .3)); g.add(b);
    const sc = new THREE.Mesh(new THREE.BoxGeometry(.062, .002, .13), new THREE.MeshStandardMaterial({ color: 0x7dd3fc, emissive: 0x4aa8d8, emissiveIntensity: .8, roughness: .2 })); sc.position.y = .0055; g.add(sc);
  } else if (kind === 'axes') {
    for (const [ax, c] of [[0, 0xff0000], [1, 0x00ff00], [2, 0x0000ff]]) { const m = new THREE.Mesh(new THREE.BoxGeometry(ax === 0 ? .2 : .02, ax === 1 ? .2 : .02, ax === 2 ? .2 : .02), mat(c)); m.position.set(ax === 0 ? .1 : 0, ax === 1 ? .1 : 0, ax === 2 ? .1 : 0); g.add(m); }
  } else if (kind === 'cup') {
    const c = new THREE.Mesh(new THREE.CylinderGeometry(.034, .028, .085, 16), mat(0xffffff, .4)); g.add(c);
  }
  return g;
}
/* kind: 'folder' (carried in both hands), 'phone' or 'cup' (in the right hand); null removes it. The prop follows the wrist position(s) and keeps its own
   orientation in the character's frame, so it does not depend on how the wrist bone is turned. */
function hold(id, kind) {
  const p = people[id]; if (!p || !p.ready) return;
  const cur = PROPS[id];
  if (cur && cur.kind === kind) return;
  if (cur) { cur.g.visible = false; delete PROPS[id]; }
  if (!kind) return;
  const key = id + ':' + kind;
  let g = PROPCACHE[key];
  if (!g) { g = PROPCACHE[key] = makeProp(kind); p.root.add(g); }
  PROPS[id] = { kind, g };
}
const _v = new THREE.Vector3(), _w = new THREE.Vector3(), _o = new THREE.Vector3();
function updateProps(p) {
  const pr = PROPS[p.id]; if (!pr) return;
  const R = p.wristR || (p.wristR = p.root.getObjectByName('wristR')), L = p.wristL || (p.wristL = p.root.getObjectByName('wristL'));
  if (!R || !L) { pr.g.visible = false; return; }
  R.getWorldPosition(_v); p.root.worldToLocal(_v);
  L.getWorldPosition(_w); p.root.worldToLocal(_w);
  const g = pr.g;
  if (pr.kind === 'folder') { g.position.copy(_v).add(_w).multiplyScalar(.5).add(_o.set(0, .035, .07)); g.rotation.set(-.25, 0, 0); }
  else if (pr.kind === 'phone') { g.position.copy(_v).add(_o.set(0, .02, .07)); g.rotation.set(-1.1, 0, 0); }
  else if (pr.kind === 'cup') { g.position.copy(_v).add(_o.set(0, .02, .05)); g.rotation.set(0, 0, 0); }
  g.visible = true;
}

/* the Agent studio's changes that a ready-made model can take: skin and hair colour (a tint over the photographed textures) and build (wider or
   slimmer). opts: {skin: '#rrggbb'|null, hair: '#rrggbb'|null, build: 1.0}. The hair style and the clothes stay those of the model. */
const SKIN_REF = new THREE.Color('#c99a78');
function look(id, opts) {
  const p = people[id]; if (!p || !p.ready) return;
  const key = JSON.stringify(opts || {});
  if (p.lookKey === key) return;
  p.lookKey = key;
  const o = opts || {};
  p.root.traverse(m => {
    if (!m.isMesh) return;
    (Array.isArray(m.material) ? m.material : [m.material]).forEach(mt => {
      if (!mt.userData.base) mt.userData.base = mt.color.clone();
      const n = mt.name || '';
      let t = null;
      if (/body/i.test(n) && o.skin) { const c = new THREE.Color(o.skin); t = new THREE.Color(Math.min(1.6, c.r / SKIN_REF.r), Math.min(1.6, c.g / SKIN_REF.g), Math.min(1.6, c.b / SKIN_REF.b)); }
      else if (/hair|bob|short\d|long\d|ponytail|afro|braid|eyebrow/i.test(n) && o.hair) { const c = new THREE.Color(o.hair); t = new THREE.Color(Math.min(2.2, c.r * 2.2 + .05), Math.min(2.2, c.g * 2.2 + .05), Math.min(2.2, c.b * 2.2 + .05)); }
      mt.color.copy(mt.userData.base); if (t) mt.color.multiply(t);
    });
  });
  p.build = Math.max(.8, Math.min(1.3, o.build || 1));
}

function bone(id, name) {      // world position of a bone (for tests and for props held in a hand)
  const p = people[id]; if (!p || !p.ready) return null;
  p.root.updateMatrixWorld(true);
  const o = p.root.getObjectByName(name.replace(/[.\[\]/:]/g, ''));
  if (!o) return null;
  const v = new THREE.Vector3(); o.getWorldPosition(v); return [v.x, v.y, v.z];
}
window.Avatar3D = { init, load, pose, render, info, has, failed, bone, hold, look, THREE_REVISION: THREE.REVISION };
