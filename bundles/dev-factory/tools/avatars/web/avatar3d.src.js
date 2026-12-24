/* Avatar3D: realistic GLB people (built with Blender + MPFB, tools/avatars) drawn with three.js into an offscreen canvas, one sprite per person,
   placed in the page's own scene by the same camera. Bundled by tools/avatars/web/build.sh into web/static/vendor/avatar3d.js (three.js: MIT). */
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';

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
  if (/^skin$/i.test(m.name)) { m.roughness = .62; m.metalness = 0; }
  if (/eyelash|eyebrow|lashes|brows/i.test(m.name)) { m.transparent = true; m.depthWrite = false; m.alphaTest = .02; }
  if (/^eyes$|high-poly|eyeball/i.test(m.name)) { m.roughness = .5; m.metalness = 0; }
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

const DOLLS = {};           // gender -> Promise of the parsed base GLB (parsed once, cloned for every person)
const PIECES = {};          // file -> Promise of a parsed piece of the wardrobe
let CFG = { url: f => '/models/' + f, manifest: null };
function configure(c) { CFG = Object.assign(CFG, c); }
const loadGltf = url => new Promise((ok, no) => new GLTFLoader().load(url, ok, undefined, no));
function baseGltf(gender) {
  if (!DOLLS[gender]) {
    const f = CFG.manifest && CFG.manifest.base && CFG.manifest.base[gender];
    if (!f) return Promise.reject(new Error('no base model for ' + gender));
    DOLLS[gender] = loadGltf(CFG.url(f)).then(g => { g.scene.traverse(o => { if (o.isMesh && /^eyes$/.test(o.name)) dropCornea(o.geometry); }); return g; });
    DOLLS[gender].catch(() => { delete DOLLS[gender]; });
  }
  return DOLLS[gender];
}
function pieceGltf(file) {
  if (!PIECES[file]) { PIECES[file] = loadGltf(CFG.url(file)); PIECES[file].catch(() => { delete PIECES[file]; }); }
  return PIECES[file];
}

/* one person = one of the two base models (male, female) cloned with its own skeleton, materials and morph influences. The clothes, hair and accessories are
   separate skinned meshes bound to that skeleton (see dress). */
function make(id, gender) {
  if (!init()) return Promise.reject(new Error('WebGL unavailable'));
  const cur = people[id];
  if (cur && cur.gender === gender) return cur.promise;
  if (cur) dispose(id);
  const p = { id, gender, ready: false, failed: false, worn: {}, lookKey: '' };
  p.promise = baseGltf(gender).then(gltf => {
    const root = new THREE.Group();
    const model = SkeletonUtils.clone(gltf.scene);
    root.add(model);
    p.model = model;
    p.parts = {};
    model.traverse(o => {
      if (o.isMesh || o.isSkinnedMesh) {
        o.frustumCulled = false;
        o.material = Array.isArray(o.material) ? o.material.map(m => m.clone()) : o.material.clone();
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(prepMaterial);
        p.parts[o.name] = o;
      }
    });
    const body = p.parts.body;
    p.body = body;
    body.geometry = body.geometry.clone();
    p.idx0 = body.geometry.index.array.slice();
    p.skeleton = body.skeleton;
    p.boneIndex = {};
    p.skeleton.bones.forEach((b, i) => { p.boneIndex[b.name] = i; });
    p.headBone = p.skeleton.bones.find(b => b.name === 'head');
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
    // how far the feet drop when the legs get longer (the model is lifted by that much so the feet stay on the floor)
    const bg = body.geometry, pos = bg.attributes.position, li = body.morphTargetDictionary && body.morphTargetDictionary.legs;
    let m0 = 1e9, m1 = 1e9;
    if (li !== undefined) { const d = bg.morphAttributes.position[li]; for (let i = 0; i < pos.count; i++) { m0 = Math.min(m0, pos.getY(i)); m1 = Math.min(m1, pos.getY(i) + d.getY(i)); } }
    p.legLift = m1 < 1e8 ? m0 - m1 : 0;
    p.w = {}; p.t = {}; p.face = {};
    p.blink = { next: 1 + Math.random() * 3, t: -1 };
    p.ready = true;
    root.visible = false;
    scene.add(root);
    return p;
  }, err => { delete people[id]; throw err; });
  people[id] = p;
  return p.promise;
}
function dispose(id) {
  const p = people[id]; if (!p) return;
  if (p.root) { scene.remove(p.root); p.root.traverse(o => { if (o.isMesh) { o.geometry && !o.geometry.userData.shared && 0; } }); }
  delete people[id]; delete PROPS[id];
}
function load(id, gender) { return make(id, gender); }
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
  p.ik = st.ik || null;      // applied in render(), once the person is placed
  if (p.headBone && p.headS) p.headBone.scale.setScalar(p.headS);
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
/* Hands on the desk: after the clips, a two-bone IK puts each wrist on a point the page gives (the keyboard, the mouse) in page coordinates
   (x right, y up, z forward: the same frame as the props). st.ik = {w: 0..1, L: [x,y,z], R: [x,y,z]}. The upper arm turns so the elbow lands
   where the pole says (out, down and back), then the forearm turns so the wrist lands on the point; the wrist keeps the clip's turn. */
const _ikA = new THREE.Vector3(), _ikB = new THREE.Vector3(), _ikC = new THREE.Vector3(), _ikT = new THREE.Vector3(), _ikP = new THREE.Vector3(), _ikE = new THREE.Vector3();
const _ikQ = new THREE.Quaternion(), _ikQ2 = new THREE.Quaternion(), _ikI = new THREE.Quaternion();
function turnBone(bone, from, to, w) {        // rotate a bone in world space so the direction `from` becomes `to` (weight w)
  if (from.lengthSq() < 1e-10 || to.lengthSq() < 1e-10) return;
  _ikQ.setFromUnitVectors(from.clone().normalize(), to.clone().normalize());
  if (w < 1) _ikQ.slerp(_ikI.identity(), 1 - w);
  bone.getWorldQuaternion(_ikQ2);
  _ikQ2.premultiply(_ikQ);
  const pq = new THREE.Quaternion(); bone.parent.getWorldQuaternion(pq);
  bone.quaternion.copy(pq.invert().multiply(_ikQ2));
  bone.updateMatrixWorld(true);
}
function armIK(p, side, target, w) {
  const S = p.root.getObjectByName('upperarm01' + side), E = p.root.getObjectByName('lowerarm01' + side), Wr = p.root.getObjectByName('wrist' + side);
  if (!S || !E || !Wr || w <= 0) return;
  S.getWorldPosition(_ikA); E.getWorldPosition(_ikB); Wr.getWorldPosition(_ikC);
  const a = _ikA.distanceTo(_ikB), b = _ikB.distanceTo(_ikC);
  _ikT.set(-target[0], target[1], target[2]);                       // page -> three (mirrored x)
  const d = _ikT.clone().sub(_ikA), dist = clamp(d.length(), Math.abs(a - b) + 1e-3, (a + b) * .999); d.normalize();
  // the elbow: out to its side, down and a little back (page frame, then mirrored), kept off the shoulder-target line
  const sx = side === 'R' ? 1 : -1;
  _ikP.set(-(sx * .55), -1, -.35).normalize();
  const pole = _ikP.clone().sub(d.clone().multiplyScalar(_ikP.dot(d))).normalize();
  const ca = clamp((a * a + dist * dist - b * b) / (2 * a * dist), -1, 1), sa = Math.sqrt(1 - ca * ca);
  _ikE.copy(_ikA).add(d.clone().multiplyScalar(a * ca)).add(pole.multiplyScalar(a * sa));
  turnBone(S, _ikB.clone().sub(_ikA), _ikE.clone().sub(_ikA), w);
  E.getWorldPosition(_ikB); Wr.getWorldPosition(_ikC);
  const goal = _ikA.clone().add(d.clone().multiplyScalar(dist));
  turnBone(E, _ikC.clone().sub(_ikB), goal.clone().sub(_ikB), w);
  Wr.getWorldPosition(_ikC);
  (p.ikLast || (p.ikLast = {}))[side] = { miss: +_ikC.distanceTo(_ikT).toFixed(3), reach: +(a + b).toFixed(3), need: +_ikT.distanceTo(_ikA).toFixed(3), wrist: _ikC.toArray().map(v => +v.toFixed(3)), target: _ikT.toArray().map(v => +v.toFixed(3)), shoulder: _ikA.toArray().map(v => +v.toFixed(3)) };
}
function applyIK(p) {
  const k = p.ik; if (!k || !(k.w > .001)) return;
  if (k.L) armIK(p, 'L', k.L, k.w);
  if (k.R) armIK(p, 'R', k.R, k.w);
}

function render(id, view) {
  const p = id ? people[id] : { root: standIn, ready: true, lift: 0 };      // id null: furniture only
  if (!p || !p.ready || !renderer) return null;
  if (id && !people[id]) return null;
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
  placeProps(view.props || []);
  p.root.visible = !!id;
  p.root.position.set(-view.pos[0], view.pos[1] + (p.lift || 0) * view.scale, view.pos[2]);
  p.root.rotation.set(0, -view.yaw, 0);
  p.root.scale.setScalar(view.scale);
  p.root.updateMatrixWorld(true);
  if (id) { applyIK(p); updateProps(p); } p.root.updateMatrixWorld(true);
  const L = view.light || [-.4, .85, .45];
  sun.position.set(-L[0] * 6 + p.root.position.x, L[1] * 6 + p.root.position.y, L[2] * 6 + p.root.position.z);
  sun.target.position.copy(p.root.position); sun.target.updateMatrixWorld();
  fill.position.set(L[0] * 5 + p.root.position.x, 2 + p.root.position.y, -L[2] * 5 + p.root.position.z);
  fill.target.position.copy(p.root.position); fill.target.updateMatrixWorld();
  try { renderer.render(scene, camera); } catch (e) { p.root.visible = false; return null; }
  p.root.visible = false; propGroup.visible = false;
  return renderer.domElement;
}

/* furniture (f-<key>.glb, tools/avatars/furniture.py): drawn in the same pass as the person who sits in it, so a chair, a desk and a body hide each other correctly.
   view.props = [{k: 'desk', pos: [x,y,z], yaw, scale: [sx,sy,sz] | s, screen: '#rrggbb' (the monitor), glow: 0..1, tint: '#rrggbb' (the cloth)}] */
const standIn = new THREE.Group(), propGroup = new THREE.Group(), PROPTPL = {}, PROPINST = {};
function loadProps(keys) {
  return Promise.all(keys.map(k => PROPTPL[k] ? 0 : loadGltf(CFG.url('f-' + k + '.glb')).then(g => { PROPTPL[k] = g.scene; })));
}
function propInst(slot, k) {
  const key = slot + ':' + k;
  if (!PROPINST[key]) {
    const o = SkeletonUtils.clone(PROPTPL[k]);
    o.traverse(m => { if (m.isMesh) { m.material = Array.isArray(m.material) ? m.material.map(x => x.clone()) : m.material.clone(); m.frustumCulled = false; } });
    propGroup.add(o); PROPINST[key] = o;
  }
  return PROPINST[key];
}
function placeProps(list) {
  if (!scene) return;
  if (!propGroup.parent) { scene.add(propGroup); scene.add(standIn); }
  propGroup.visible = true;
  for (const key in PROPINST) PROPINST[key].visible = false;
  list.forEach((d, i) => {
    if (!PROPTPL[d.k]) return;
    const o = propInst(i, d.k);
    o.visible = true;
    o.position.set(-d.pos[0], d.pos[1], d.pos[2]); o.rotation.set(0, -(d.yaw || 0), 0);
    const s = d.scale == null ? [1, 1, 1] : Array.isArray(d.scale) ? d.scale : [d.scale, d.scale, d.scale];
    o.scale.set(s[0], s[1], s[2]);
    o.updateMatrixWorld(true);
    o.traverse(m => {
      if (!m.isMesh) return;
      const mm = m.material;
      if (mm.name === 'screen') {
        if (d.code != null && d.code >= 0) {      // a working monitor shows lines of code that scroll
          if (!mm.userData.cv) { const cv = document.createElement('canvas'); cv.width = 160; cv.height = 90; mm.userData.cv = cv; mm.userData.tex = new THREE.CanvasTexture(cv); mm.userData.tex.colorSpace = THREE.SRGBColorSpace; mm.userData.tex.flipY = false; }
          if (mm.userData.code !== d.code) {
            mm.userData.code = d.code;
            const x = mm.userData.cv.getContext('2d'); x.fillStyle = '#0d1f26'; x.fillRect(0, 0, 160, 90);
            const pal = ['#7ee787', '#79c0ff', '#f2cc60', '#d2a8ff'];
            for (let r = 0; r < 9; r++) {
              let n = Math.sin((r + d.code * 3) * 12.9898) * 43758.5453; n -= Math.floor(n);
              const ind = ((r + d.code) % 3) * 10, wd = 30 + n * 90 - ind * .5;
              x.fillStyle = pal[(r + d.code) % 4]; x.fillRect(8 + ind, 6 + r * 9, Math.max(14, wd), 4);
            }
            mm.userData.tex.needsUpdate = true;
          }
          mm.map = mm.userData.tex; mm.emissiveMap = mm.userData.tex; mm.color.set('#ffffff'); mm.emissive.set('#ffffff'); mm.emissiveIntensity = .7; mm.needsUpdate = true;
        } else { if (mm.map) { mm.map = null; mm.emissiveMap = null; mm.needsUpdate = true; } mm.color.set(d.screen || '#0b1d1b'); mm.emissive.set(d.screen || '#000000'); mm.emissiveIntensity = d.glow == null ? .6 : d.glow; }
      }
      else if (mm.name === 'fabric' && d.tint) mm.color.set(d.tint);
      else if (mm.name === 'sofa' && d.tint) mm.color.set(d.tint);
      else if (mm.name === 'cushion' && d.tint) mm.color.set(d.tint).lerp(new THREE.Color(1, 1, 1), .22);
    });
  });
}

function info(id) { const p = people[id]; return p && p.ready ? { height: p.height, foot: p.foot, clips: Object.keys(p.actions), dur: p.dur, ik: p.ikLast || null } : null; }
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

/* ---- the wardrobe: pieces are separate skinned meshes bound to the person's own skeleton, tinted with the colour the user picked ---- */
const lin = hex => new THREE.Color(hex);               // THREE converts the sRGB hex to linear
const clampC = (c, k) => { c.r = Math.min(k, c.r); c.g = Math.min(k, c.g); c.b = Math.min(k, c.b); return c; };

function weightOf(v, lo, hi) { v = +v; if (!isFinite(v)) return 0; return v >= 1 ? (v - 1) / (hi - 1) : -(1 - v) / (1 - lo); }

/* morph influences from the studio's slider values: {shoulders: 1.05, ..., build: 1.2} (1.0 = the base model) */
function morphWeights(sl) {
  const out = {}, S = (CFG.manifest && CFG.manifest.sliders) || {};
  for (const k in S) { const [key, lo, hi, gain] = S[k]; out[key] = clamp(weightOf(sl[k] == null ? 1 : sl[k], lo, hi) * gain, -1.5, 1.5); }
  const b = +(sl.build == null ? 1 : sl.build);
  out['build+'] = b > 1 ? clamp((b - 1) / .4, 0, 1.3) : 0;
  out['build-'] = b < 1 ? clamp((1 - b) / .25, 0, 1.3) : 0;
  return out;
}

function applyMorphs(p, w) {
  const set = m => { if (!m.morphTargetDictionary) return; for (const k in w) { const i = m.morphTargetDictionary[k]; if (i !== undefined) m.morphTargetInfluences[i] = w[k]; } };
  p.root.traverse(o => { if (o.isMesh) set(o); });
  p.lift = Math.max(0, (w.legs || 0)) * p.legLift + Math.min(0, (w.legs || 0)) * p.legLift;
}

function setHidden(p, set) {
  const g = p.body.geometry, src = p.idx0, keep = [], vid = g.attributes._vid;
  if (!vid) return;
  const h = i => set.has(Math.round(vid.getX(i)));
  for (let i = 0; i < src.length; i += 3) { if (!(h(src[i]) && h(src[i + 1]) && h(src[i + 2]))) keep.push(src[i], src[i + 1], src[i + 2]); }
  g.setIndex(keep);
}

async function fitPiece(p, slot, def) {      // def: {id, file, hide}
  const gl = await pieceGltf(def.file);
  const clone = SkeletonUtils.clone(gl.scene);
  const meshes = [];
  clone.traverse(o => { if (o.isSkinnedMesh) meshes.push(o); });
  const grp = new THREE.Group();
  for (const m of meshes) {
    const g = m.geometry.clone();
    const names = m.skeleton.bones.map(b => b.name), map = names.map(n => p.boneIndex[n] === undefined ? 0 : p.boneIndex[n]), si = g.attributes.skinIndex;
    for (let i = 0; i < si.array.length; i++) si.array[i] = map[si.array[i]];
    if (def.smooth) g.computeVertexNormals();      // cloth cut from the body: its normals come from the cloth, not from the skin it was copied from
    m.geometry = g;
    m.material = Array.isArray(m.material) ? m.material.map(x => x.clone()) : m.material.clone();
    m.frustumCulled = false;
    m.removeFromParent();
    m.position.copy(p.body.position); m.quaternion.copy(p.body.quaternion); m.scale.copy(p.body.scale);
    p.body.parent.add(m);
    m.bind(p.skeleton, p.body.bindMatrix);
    m.updateMatrixWorld(true);
    (Array.isArray(m.material) ? m.material : [m.material]).forEach(mt => { mt.userData.piece = true; if (slot === 'bottom' || slot === 'shoe') { mt.polygonOffset = true; mt.polygonOffsetFactor = -5; mt.polygonOffsetUnits = -5; }      // trousers, skirts and shoes win over whatever is tucked inside them
      mt.needsUpdate = true; });
    grp.userData.meshes = (grp.userData.meshes || []).concat([m]);
  }
  return grp.userData.meshes || [];
}

function dropPiece(p, slot) {
  const w = p.worn[slot]; if (!w) return;
  for (const m of w.meshes) { m.removeFromParent(); m.geometry.dispose(); (Array.isArray(m.material) ? m.material : [m.material]).forEach(x => x.dispose()); }
  delete p.worn[slot];
}

function eyeColour(p, hex) {
  const m = p.parts.eyes; if (!m) return;
  const mt = Array.isArray(m.material) ? m.material[0] : m.material;
  if (!mt.map || !mt.map.image) return;
  if (!p.eyeSrc) {
    const im = mt.map.image, c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
    const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(im, 0, 0);
    p.eyeSrc = x.getImageData(0, 0, c.width, c.height); p.eyeCv = c; p.eyeCx = x;
    const t = new THREE.CanvasTexture(c); t.flipY = mt.map.flipY; t.colorSpace = mt.map.colorSpace; t.anisotropy = 4; t.channel = mt.map.channel;
    mt.map = t; mt.needsUpdate = true; p.eyeTex = t;
  }
  const c = new THREE.Color(hex), src = p.eyeSrc, dst = new ImageData(new Uint8ClampedArray(src.data), src.width, src.height), d = dst.data;
  const tr = c.r * 255, tg = c.g * 255, tb = c.b * 255, tl = Math.max(20, (tr * .3 + tg * .59 + tb * .11));
  for (let i = 0; i < d.length; i += 4) {
    const r = d[i], g = d[i + 1], b = d[i + 2], mx = Math.max(r, g, b), mn = Math.min(r, g, b), sat = mx ? (mx - mn) / mx : 0;
    if (sat > .18 && mx > 30) {                       // the coloured iris (the white of the eye and the dark pupil are not saturated)
      const l = (r * .3 + g * .59 + b * .11) / 110, k = Math.min(1.7, l);
      d[i] = Math.min(255, tr * k); d[i + 1] = Math.min(255, tg * k); d[i + 2] = Math.min(255, tb * k);
    }
  }
  p.eyeCx.putImageData(dst, 0, 0); p.eyeTex.needsUpdate = true;
}

/* look: { skin: '#hex', hair: '#hex', eye: '#hex', lip: '#hex', head: 1.0, sliders: {shoulders: 1.05, ..., build: 1.2},
           pieces: {slot: {id, colour}} } ; slots: top outer dress bottom socks shoe acc hat hair beard glasses. Returns a promise that settles when the pieces are on. */
async function dress(id, look) {
  const p = people[id]; if (!p || !p.ready) return false;
  const key = JSON.stringify(look || {});
  if (p.lookKey === key) return true;
  p.lookKey = key;
  const L = look || {}, man = CFG.manifest, G = p.gender;
  let pieces = Object.assign({}, L.pieces || {});
  if (pieces.dress && pieces.dress.id) { delete pieces.top; delete pieces.bottom; }
  // body shape
  p.sl = L.sliders || {};
  applyMorphs(p, morphWeights(p.sl));
  if (p.headBone) p.headS = clamp(L.head || 1, .8, 1.25);
  // skin
  const skinM = p.parts.body && (Array.isArray(p.parts.body.material) ? p.parts.body.material[0] : p.parts.body.material);
  if (skinM && L.skin) {
    const ref = (man && man.skin_ref && man.skin_ref[G]) || [.6, .4, .3], c = new THREE.Color(L.skin);
    skinM.color.setRGB(Math.min(1.8, c.r / ref[0]), Math.min(1.8, c.g / ref[1]), Math.min(1.8, c.b / ref[2]));
  }
  if (L.eye) eyeColour(p, L.eye);
  // pieces
  const jobs = [];
  for (const slot of Object.keys(p.worn)) if (!pieces[slot] || pieces[slot].id !== p.worn[slot].id) dropPiece(p, slot);
  for (const slot in pieces) {
    const pc = pieces[slot], item = man && man.items && man.items[pc.id], file = item && item.files && item.files[G];
    if (!pc.id || !file) continue;
    if (!p.worn[slot]) {
      p.worn[slot] = { id: pc.id, meshes: [], loading: true };
      jobs.push(fitPiece(p, slot, { id: pc.id, file, smooth: !!(item && item.shell) }).then(ms => { if (!people[id] || people[id] !== p || !p.worn[slot] || p.worn[slot].id !== pc.id) { ms.forEach(m => m.removeFromParent()); return; } p.worn[slot].meshes = ms; p.worn[slot].loading = false; applyMorphs(p, morphWeights(p.sl)); tintPieces(p, L); }, () => { delete p.worn[slot]; }));
    }
  }
  await Promise.all(jobs);
  if (p.lookKey !== key) return false;            // a newer look arrived meanwhile
  const hide = new Set((man.base_hide && man.base_hide[G]) || []);
  for (const slot in p.worn) { const it = man.items[p.worn[slot].id]; const h = it && it.hide && it.hide[G]; if (h) h.forEach(v => hide.add(v)); }
  setHidden(p, hide);
  if (p.parts.underwear) p.parts.underwear.visible = !(p.worn.bottom || p.worn.dress);     // the briefs would poke through trousers and skirts; the bra stays under every top
  trimTop(p, man);
  const so = p.worn.socks, bo = p.worn.bottom;      // socks under long trousers would only poke through them
  if (so) { const under = (so.id === 'ankle' || so.id === 'crew') && bo && (bo.id === 'pants' || bo.id === 'slacks'); for (const m of so.meshes) m.visible = !under; }
  tintPieces(p, L);
  applyMorphs(p, morphWeights(p.sl));
  return true;
}

function trimTop(p, man) {      // a top ends inside the trousers or the skirt: its hem (and what would poke through the waistband) is cut off just under the waist line
  const top = p.worn.top, bo = p.worn.bottom;
  const wy = bo && man.items[bo.id] && man.items[bo.id].topy && man.items[bo.id].topy[p.gender];
  for (const m of (top && top.meshes) || []) {
    const g = m.geometry;
    if (!g.userData.idx0) g.userData.idx0 = g.index.array.slice();
    const src = g.userData.idx0;
    if (!wy) { if (g.index.array.length !== src.length) g.setIndex(new THREE.BufferAttribute(src.slice(), 1)); continue; }
    const pos = g.attributes.position, cut = wy - .12, keep = [];
    for (let i = 0; i < src.length; i += 3) {
      if (Math.max(pos.getY(src[i]), pos.getY(src[i + 1]), pos.getY(src[i + 2])) >= cut) keep.push(src[i], src[i + 1], src[i + 2]);
    }
    g.setIndex(keep);
  }
}

function tintPieces(p, L) {
  const pieces = L.pieces || {};
  for (const slot in p.worn) {
    const w = p.worn[slot], pc = pieces[slot];
    const hex = slot === 'hair' || slot === 'beard' ? L.hair : pc && pc.colour;
    if (!hex) continue;
    const c = new THREE.Color(hex);
    if (slot !== 'hair' && slot !== 'beard') { c.r = Math.min(1, c.r * 1.12); c.g = Math.min(1, c.g * 1.12); c.b = Math.min(1, c.b * 1.12); }
    for (const m of w.meshes) (Array.isArray(m.material) ? m.material : [m.material]).forEach(mt => mt.color.copy(c));
  }
  // brows and lashes follow the hair colour (darkened)
  if (L.hair) for (const n of ['brows', 'lashes']) { const m = p.parts[n]; if (m) { const c = new THREE.Color(L.hair).multiplyScalar(.7); (Array.isArray(m.material) ? m.material : [m.material]).forEach(mt => mt.color.copy(c)); } }
}

function bone(id, name) {      // world position of a bone (for tests and for props held in a hand)
  const p = people[id]; if (!p || !p.ready) return null;
  p.root.updateMatrixWorld(true);
  const o = p.root.getObjectByName(name.replace(/[.\[\]/:]/g, ''));
  if (!o) return null;
  const v = new THREE.Vector3(); o.getWorldPosition(v); return [v.x, v.y, v.z];
}
window.Avatar3D = { init, configure, loadProps, make, load, dispose, dress, pose, render, info, has, failed, bone, hold, THREE_REVISION: THREE.REVISION };
