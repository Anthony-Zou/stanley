// Stanley avatar looks. Each factory returns { group, update(f) } where
// f = { t, dt, mode, mouth (0..1 speech amplitude), level (mic 0..1), gaze:{x,y}, blink (0..1), accent:Color }
import * as THREE from "three";

const lerp = (a, b, k) => a + (b - a) * k;

/* shared head motion for all looks */
function headMotion(g, f, base = 0) {
  const think = f.mode === "thinking";
  g.rotation.y = lerp(g.rotation.y, Math.sin(f.t * 0.45) * 0.12 + f.gaze.x * 0.28, 0.08);
  g.rotation.x = lerp(g.rotation.x, Math.sin(f.t * 0.6) * 0.04 - f.gaze.y * 0.14 + (think ? -0.14 : 0) + f.mouth * 0.05, 0.08);
  g.rotation.z = lerp(g.rotation.z, think ? 0.09 + Math.sin(f.t * 1.3) * 0.04 : f.mode === "listening" ? 0.07 : 0, 0.06);
  g.position.y = base + Math.sin(f.t * 1.1) * 0.025 + (f.mode === "listening" ? 0.03 : 0);
}

/* ------------------------------------------------------------------ */
/* 1. Stanley — soft stylised human                                   */
/* ------------------------------------------------------------------ */
export function human(opts = {}) {
  const tone = opts.skin ?? 0xe2c2a2, hairCol = opts.hair ?? 0x2a211c;
  const g = new THREE.Group();
  const skin = new THREE.MeshPhysicalMaterial({ color: tone, roughness: 0.62, sheen: 0.6, sheenColor: 0xffd9c8, sheenRoughness: 0.5, clearcoat: 0.08 });
  const hairM = new THREE.MeshStandardMaterial({ color: hairCol, roughness: 0.75 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x1b1412, roughness: 0.4 });

  // head: slightly egg-shaped with a narrower jaw
  const geo = new THREE.SphereGeometry(1, 96, 72);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    let x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const jaw = y < 0 ? 1 - 0.22 * Math.pow(-y, 1.6) : 1;
    x *= 0.9 * jaw; z *= 0.95 * (y < 0 ? 1 - 0.08 * -y : 1); y *= 1.1;
    if (z > 0.6 && y < 0.1 && y > -0.75) z += 0.04 * Math.cos(x * 3); // cheeks
    p.setXYZ(i, x, y, z);
  }
  geo.computeVertexNormals();
  const head = new THREE.Mesh(geo, skin); g.add(head);

  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.42, 0.8, 32), skin);
  neck.position.set(0, -1.25, -0.12); g.add(neck);
  const shirt = new THREE.Mesh(new THREE.SphereGeometry(1.2, 48, 24, 0, Math.PI * 2, 0, Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: opts.shirt ?? 0x2f3b52, roughness: 0.9 }));
  shirt.scale.set(1.0, 0.42, 0.7); shirt.position.set(0, -1.95, -0.15); g.add(shirt);

  for (const s of [-1, 1]) {
    const ear = new THREE.Mesh(new THREE.SphereGeometry(0.2, 32, 24), skin);
    ear.scale.set(0.45, 1, 0.7); ear.position.set(0.87 * s, 0.02, -0.08); g.add(ear);
  }
  // hair: cap + fringe
  const cap = new THREE.Mesh(new THREE.SphereGeometry(1.04, 64, 32, 0, Math.PI * 2, 0, Math.PI * 0.46), hairM);
  cap.scale.set(0.93, 1.12, 1.0); cap.rotation.x = -0.32; cap.position.y = 0.05; g.add(cap);
  const swoop = new THREE.Mesh(new THREE.SphereGeometry(0.5, 48, 24), hairM);
  swoop.scale.set(1.35, 0.32, 0.62); swoop.position.set(0.12, 0.8, 0.5); swoop.rotation.set(0.35, 0, -0.18); g.add(swoop);

  const nose = new THREE.Mesh(new THREE.SphereGeometry(0.1, 32, 24), skin);
  nose.scale.set(0.85, 1.25, 1.1); nose.position.set(0, -0.02, 1.0); g.add(nose);
  const blush = new THREE.MeshBasicMaterial({ color: 0xff8a80, transparent: true, opacity: 0.18, depthWrite: false });
  for (const s of [-1, 1]) {
    const b = new THREE.Mesh(new THREE.CircleGeometry(0.13, 24), blush);
    b.position.set(0.48 * s, -0.2, 0.86); b.rotation.y = 0.5 * s; g.add(b);
  }

  // eyes
  const white = new THREE.MeshPhysicalMaterial({ color: 0xfafaf7, roughness: 0.15, clearcoat: 1 });
  const irisM = new THREE.MeshStandardMaterial({ color: opts.eyes ?? 0x3b2a20, roughness: 0.3 });
  const eyes = [], lids = [], brows = [];
  for (const s of [-1, 1]) {
    const e = new THREE.Group(); e.position.set(0.31 * s, 0.2, 0.8); g.add(e);
    e.add(new THREE.Mesh(new THREE.SphereGeometry(0.13, 32, 24), white));
    const iris = new THREE.Group(); e.add(iris); eyes.push(iris);
    const ir = new THREE.Mesh(new THREE.SphereGeometry(0.075, 32, 16), irisM); ir.position.z = 0.085; ir.scale.z = 0.5; iris.add(ir);
    const pu = new THREE.Mesh(new THREE.SphereGeometry(0.038, 16, 12), dark); pu.position.z = 0.115; pu.scale.z = 0.4; iris.add(pu);
    const hl = new THREE.Mesh(new THREE.SphereGeometry(0.014, 8, 8), new THREE.MeshBasicMaterial({ color: 0xffffff }));
    hl.position.set(0.025, 0.03, 0.128); iris.add(hl);
    const lid = new THREE.Mesh(new THREE.SphereGeometry(0.142, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2), skin);
    e.add(lid); lids.push(lid);
    const brow = new THREE.Mesh(new THREE.CapsuleGeometry(0.03, 0.2, 4, 12), hairM);
    brow.rotation.z = Math.PI / 2 + 0.08 * s; brow.position.set(0.31 * s, 0.43, 0.86); g.add(brow); brows.push(brow);
  }

  // mouth
  const mouth = new THREE.Group(); mouth.position.set(0, -0.42, 0.86); g.add(mouth);
  const cav = new THREE.Mesh(new THREE.SphereGeometry(0.15, 32, 16), new THREE.MeshStandardMaterial({ color: 0x4a1a1e, roughness: 0.9 }));
  cav.scale.set(1.25, 0.1, 0.45); mouth.add(cav);
  const teeth = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.035, 0.05), new THREE.MeshStandardMaterial({ color: 0xf4f1ea }));
  teeth.position.set(0, 0.03, 0.03); mouth.add(teeth);
  const lipM = new THREE.MeshPhysicalMaterial({ color: 0xc07a70, roughness: 0.4, clearcoat: 0.4 });
  const up = new THREE.Mesh(new THREE.CapsuleGeometry(0.028, 0.28, 6, 16), lipM); up.rotation.z = Math.PI / 2;
  const lo = new THREE.Mesh(new THREE.CapsuleGeometry(0.034, 0.24, 6, 16), lipM); lo.rotation.z = Math.PI / 2;
  mouth.add(up, lo);

  return {
    group: g,
    update(f) {
      headMotion(g, f);
      const think = f.mode === "thinking";
      for (const i of eyes) { i.position.x = lerp(i.position.x, f.gaze.x * 0.035 + (think ? 0.03 : 0), 0.2); i.position.y = lerp(i.position.y, f.gaze.y * 0.03 + (think ? 0.045 : 0), 0.2); }
      for (const l of lids) l.rotation.x = -1.45 + f.blink * 1.25 + (f.mode === "listening" ? -0.1 : 0);
      for (const b of brows) b.position.y = 0.43 + (f.mode === "listening" ? 0.05 : 0) + (think ? 0.035 : 0) + f.mouth * 0.03;
      const smile = f.mode === "idle" || f.mode === "listening" ? 0.012 : 0;
      cav.scale.y = 0.1 + f.mouth * 0.95; cav.scale.x = 1.25 - f.mouth * 0.25;
      teeth.visible = f.mouth > 0.15;
      up.position.y = 0.012 + f.mouth * 0.055 + smile;
      lo.position.y = -0.012 - f.mouth * 0.12 + smile;
      up.scale.y = lo.scale.y = 1 - f.mouth * 0.25;
    },
  };
}

/* ------------------------------------------------------------------ */
/* 2. Bot — glossy robot with LED visor and equaliser mouth           */
/* ------------------------------------------------------------------ */
export function bot(opts = {}) {
  const g = new THREE.Group();
  const shell = new THREE.MeshPhysicalMaterial({ color: opts.shell ?? 0xeef1f5, roughness: 0.25, metalness: 0.1, clearcoat: 1, clearcoatRoughness: 0.15 });
  const visorM = new THREE.MeshPhysicalMaterial({ color: 0x0a0d14, roughness: 0.08, metalness: 0.6, clearcoat: 1 });
  const ledM = new THREE.MeshBasicMaterial({ color: 0x5aa9ff });
  const head = new THREE.Mesh(new THREE.CapsuleGeometry(0.95, 0.35, 16, 48), shell);
  head.scale.set(1.05, 0.95, 0.95); g.add(head);
  const visor = new THREE.Mesh(new THREE.CapsuleGeometry(0.55, 0.75, 16, 48), visorM);
  visor.rotation.z = Math.PI / 2; visor.scale.set(0.85, 1, 0.4); visor.position.set(0, 0.05, 0.72); g.add(visor);
  for (const s of [-1, 1]) {
    const ear = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.16, 32), shell);
    ear.rotation.z = Math.PI / 2; ear.position.set(1.02 * s, 0, 0); g.add(ear);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.14, 0.025, 12, 32), ledM);
    ring.rotation.y = Math.PI / 2; ring.position.set(1.11 * s, 0, 0); g.add(ring);
  }
  const ant = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.4), shell); ant.position.y = 1.4; g.add(ant);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.08, 24, 16), ledM); bulb.position.y = 1.62; g.add(bulb);
  const eyes = [];
  for (const s of [-1, 1]) {
    const e = new THREE.Mesh(new THREE.CapsuleGeometry(0.07, 0.12, 8, 16), ledM);
    e.position.set(0.34 * s, 0.24, 0.93); g.add(e); eyes.push(e);
  }
  const bars = [];
  for (let i = 0; i < 9; i++) {
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.1, 0.02), ledM);
    b.position.set((i - 4) * 0.075, -0.22, 0.98); g.add(b); bars.push(b);
  }
  return {
    group: g,
    update(f) {
      headMotion(g, f);
      ledM.color.copy(f.accent);
      for (const e of eyes) {
        e.position.x = Math.sign(e.position.x) * 0.34 + f.gaze.x * 0.05;
        e.scale.y = Math.max(0.08, 1 - f.blink) * (f.mode === "thinking" ? 0.55 : 1);
      }
      bars.forEach((b, i) => {
        const c = Math.abs(i - 4) / 4;
        const wave = f.mode === "speaking" ? f.mouth * (1 - c * 0.6) * (0.7 + 0.3 * Math.sin(f.t * 30 + i * 1.7))
          : f.mode === "listening" ? f.level * (1 - c * 0.5) * 0.8
          : f.mode === "thinking" ? 0.15 * (0.5 + 0.5 * Math.sin(f.t * 5 - i * 0.7)) : 0.02;
        b.scale.y = lerp(b.scale.y, 0.3 + wave * 4, 0.35);
      });
      bulb.scale.setScalar(1 + (f.mode === "thinking" ? 0.3 * Math.sin(f.t * 8) : 0));
    },
  };
}

/* ------------------------------------------------------------------ */
/* 3. Orb — abstract presence whose surface ripples with the voice    */
/* ------------------------------------------------------------------ */
export function orb() {
  const g = new THREE.Group();
  const geo = new THREE.IcosahedronGeometry(1.05, 64);
  const base = geo.attributes.position.array.slice();
  const mat = new THREE.MeshPhysicalMaterial({ color: 0x5aa9ff, roughness: 0.15, metalness: 0.05, transmission: 0.25, thickness: 1.2, clearcoat: 1, emissive: 0x0b1e3a, emissiveIntensity: 0.6 });
  const ball = new THREE.Mesh(geo, mat); g.add(ball);
  const core = new THREE.Mesh(new THREE.SphereGeometry(0.42, 32, 24), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.5 }));
  g.add(core);
  const v = new THREE.Vector3();
  return {
    group: g,
    update(f) {
      const amp = f.mode === "speaking" ? 0.05 + f.mouth * 0.22 : f.mode === "listening" ? 0.04 + f.level * 0.16 : f.mode === "thinking" ? 0.07 : 0.03;
      const speed = f.mode === "thinking" ? 2.4 : 1.2;
      const pos = geo.attributes.position;
      for (let i = 0; i < pos.count; i++) {
        v.set(base[i * 3], base[i * 3 + 1], base[i * 3 + 2]);
        const n = Math.sin(v.x * 3.1 + f.t * speed) * Math.sin(v.y * 2.7 + f.t * speed * 1.3) * Math.sin(v.z * 3.3 + f.t * speed * 0.7);
        v.multiplyScalar(1 + n * amp);
        pos.setXYZ(i, v.x, v.y, v.z);
      }
      pos.needsUpdate = true; geo.computeVertexNormals();
      mat.color.lerp(f.accent, 0.08); mat.emissive.copy(f.accent).multiplyScalar(0.18);
      core.scale.setScalar(1 + (f.mode === "speaking" ? f.mouth * 0.5 : 0) + Math.sin(f.t * 2) * 0.03);
      g.rotation.y += f.dt * (f.mode === "thinking" ? 0.9 : 0.2);
      g.position.y = Math.sin(f.t * 1.1) * 0.04;
    },
  };
}

/* ------------------------------------------------------------------ */
/* 4. Mochi — round cat-eared mascot                                  */
/* ------------------------------------------------------------------ */
export function mochi(opts = {}) {
  const g = new THREE.Group();
  const fur = new THREE.MeshPhysicalMaterial({ color: opts.fur ?? 0xf6efe6, roughness: 0.8, sheen: 1, sheenColor: 0xffffff, sheenRoughness: 0.6 });
  const pink = new THREE.MeshStandardMaterial({ color: 0xf2a0a8, roughness: 0.6 });
  const ink = new THREE.MeshPhysicalMaterial({ color: 0x1a1a1f, roughness: 0.1, clearcoat: 1 });
  const body = new THREE.Mesh(new THREE.SphereGeometry(1.05, 64, 48), fur); body.scale.set(1.1, 0.95, 0.95); g.add(body);
  for (const s of [-1, 1]) {
    const ear = new THREE.Mesh(new THREE.ConeGeometry(0.32, 0.55, 32), fur);
    ear.position.set(0.62 * s, 0.88, 0); ear.rotation.z = -0.45 * s; g.add(ear);
    const inner = new THREE.Mesh(new THREE.ConeGeometry(0.19, 0.36, 24), pink);
    inner.position.set(0.6 * s, 0.86, 0.1); inner.rotation.z = -0.45 * s; g.add(inner);
    const cheek = new THREE.Mesh(new THREE.CircleGeometry(0.14, 24), new THREE.MeshBasicMaterial({ color: 0xff8fa0, transparent: true, opacity: 0.45 }));
    cheek.position.set(0.56 * s, -0.12, 0.86); cheek.rotation.y = 0.55 * s; g.add(cheek);
    for (const k of [0, 1]) {
      const w = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.42), ink);
      w.rotation.z = Math.PI / 2 + (k ? 0.12 : -0.08) * s; w.position.set(0.82 * s, -0.08 - k * 0.07, 0.62); g.add(w);
    }
  }
  const eyes = [];
  for (const s of [-1, 1]) {
    const e = new THREE.Mesh(new THREE.SphereGeometry(0.11, 32, 24), ink); e.scale.set(0.85, 1.1, 0.5);
    e.position.set(0.32 * s, 0.12, 0.92); g.add(e); eyes.push(e);
    const hl = new THREE.Mesh(new THREE.SphereGeometry(0.03, 12, 8), new THREE.MeshBasicMaterial({ color: 0xffffff }));
    hl.position.set(0.03, 0.05, 0.08); e.add(hl);
  }
  const nose = new THREE.Mesh(new THREE.SphereGeometry(0.045, 16, 12), pink); nose.scale.set(1.3, 0.8, 0.7); nose.position.set(0, -0.06, 1.0); g.add(nose);
  const mouth = new THREE.Mesh(new THREE.SphereGeometry(0.1, 32, 16), new THREE.MeshStandardMaterial({ color: 0x8a2a3a })); mouth.scale.set(1, 0.1, 0.4);
  mouth.position.set(0, -0.22, 0.97); g.add(mouth);
  return {
    group: g,
    update(f) {
      headMotion(g, f);
      g.scale.set(1 + f.mouth * 0.02, 1 - f.mouth * 0.02 + (f.mode === "listening" ? f.level * 0.03 : 0), 1);
      for (const e of eyes) {
        e.scale.y = 1.1 * Math.max(0.08, 1 - f.blink) * (f.mode === "thinking" ? 0.45 : 1);
        e.position.x = Math.sign(e.position.x) * 0.32 + f.gaze.x * 0.04;
      }
      mouth.scale.y = 0.1 + f.mouth * 0.9;
    },
  };
}

const ZH = n => `${n} (Chinese (China mainland))`;
// en = Ollama phonon voice, zh = macOS `say` voice
export const LOOKS = {
  stanley: { label: "Stanley", make: () => human(), voice: { en: "Hugh", zh: "kokoro:zm_012|Han (Premium)" } },
  stanley_warm: { label: "Stanley · warm", make: () => human({ skin: 0xb98763, hair: 0x15100e, shirt: 0x5b3b2a }), voice: { en: "Miles", zh: ZH("Reed") } },
  bot: { label: "Bot", make: () => bot(), voice: { en: "Spencer", zh: ZH("Rocko") } },
  orb: { label: "Orb", make: () => orb(), voice: { en: "Freya", zh: "Meijia" } },
  mochi: { label: "Mochi", make: () => mochi(), voice: { en: "Zoey", zh: ZH("Flo") } },
};
// voices for ready-made VRM characters, by file name (others get FEMALE_DEFAULT)
export const VRM_VOICES = {
  "pixiv-sample.vrm": { en: "Pippa", zh: "kokoro:zf_046|Tingting" },
  "Seed-san.vrm": { en: "Lottie", zh: "kokoro:zf_005|" + ZH("Shelley") },
  // VRoid CC0 sample characters
  "Sakurada_Fumiriya.vrm": { en: "Hugh", zh: "kokoro:zm_033|Han (Premium)" },
  "HairSample_Male.vrm": { en: "Spencer", zh: "kokoro:zm_010|" + ZH("Rocko") },
  "Sendagaya_Shibu.vrm": { en: "Zoey", zh: "kokoro:zf_021|Meijia" },
  "Sendagaya_Shino.vrm": { en: "Pippa", zh: "kokoro:zf_059|" + ZH("Flo") },
  "Darkness_Shibu.vrm": { en: "Freya", zh: "kokoro:zf_002|Tingting" },
};
export const FEMALE_DEFAULT = { en: "Lottie", zh: "kokoro:zf_001|Tingting" };

/* ------------------------------------------------------------------ */
/* 5. VRM — ready-made cartoon characters (VRoid / VRM 1.0 / 0.x)      */
/* ------------------------------------------------------------------ */
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { VRMLoaderPlugin, VRMUtils } from "@pixiv/three-vrm";

const vrmCache = new Map();
function loadVRM(url) {
  if (!vrmCache.has(url)) {
    const loader = new GLTFLoader();
    loader.register(p => new VRMLoaderPlugin(p));
    vrmCache.set(url, loader.loadAsync(url).then(gltf => {
      const vrm = gltf.userData.vrm;
      VRMUtils.removeUnnecessaryVertices(gltf.scene);
      VRMUtils.combineSkeletons?.(gltf.scene);
      VRMUtils.rotateVRM0(vrm); // VRM 0.x faces -Z
      vrm.scene.traverse(o => { o.frustumCulled = false; });
      return vrm;
    }));
  }
  return vrmCache.get(url);
}

export function vrmAvatar(url, onError) {
  const g = new THREE.Group();
  const lookTarget = new THREE.Object3D(); g.add(lookTarget);
  let vrm = null, head = null, neck = null, spine = null;
  loadVRM(url).then(v => {
    vrm = v;
    const H = n => v.humanoid.getNormalizedBoneNode(n);
    head = H("head"); neck = H("neck"); spine = H("spine");
    // relaxed arms instead of T-pose
    // VRM 0.x normalized bones are mirrored (model is turned 180°), so flip y/z
    const k = v.meta?.metaVersion === "0" ? -1 : 1;
    const set = (n, x, y, z) => { const b = H(n); if (b) b.rotation.set(x * k, y * k, z * k); };
    set("leftUpperArm", 0, 0, -1.2); set("rightUpperArm", 0, 0, 1.2);
    set("leftLowerArm", 0, -0.25, 0); set("rightLowerArm", 0, 0.25, 0);
    v.update(0);
    // frame the face: head bone at the origin. Measure in the model's own space (the cached
    // model may still hang under a previous avatar group with its own transform).
    v.scene.removeFromParent(); v.scene.position.set(0, 0, 0); v.scene.scale.setScalar(1);
    v.scene.updateMatrixWorld(true);
    const hp = new THREE.Vector3(); H("head").getWorldPosition(hp);
    const s = 1.25 / 0.26;
    v.scene.scale.setScalar(s);
    v.scene.position.set(-hp.x * s, -hp.y * s + 0.2, -hp.z * s);
    g.add(v.scene);
    if (v.lookAt) v.lookAt.target = lookTarget;
    v.springBoneManager?.reset?.(); // don't let hair fly after the model was moved
  }).catch(e => onError?.(e));

  let blinkHold = 0;
  return {
    group: g,
    update(f) {
      if (!vrm) return;
      const think = f.mode === "thinking";
      const em = vrm.expressionManager;
      // mouth: aa follows loudness, oh/ih wobble a little so it doesn't look like a hinge
      const m = f.mouth;
      em?.setValue("aa", Math.min(1, m * 1.2));
      em?.setValue("oh", m * 0.35 * (0.5 + 0.5 * Math.sin(f.t * 17)));
      em?.setValue("ih", m * 0.25 * (0.5 + 0.5 * Math.sin(f.t * 11 + 1)));
      em?.setValue("blink", f.blink);
      em?.setValue("relaxed", f.mode === "idle" ? 0.35 : 0);
      em?.setValue("happy", f.mode === "listening" ? 0.25 : f.mode === "speaking" ? 0.15 : 0);
      // gaze + head motion on bones
      lookTarget.position.set(f.gaze.x * 1.5 + (think ? 0.6 : 0), f.gaze.y * 1.0 + (think ? 0.8 : 0), 4);
      if (head) {
        head.rotation.y = lerp(head.rotation.y, Math.sin(f.t * 0.45) * 0.1 + f.gaze.x * 0.25, 0.08);
        head.rotation.x = lerp(head.rotation.x, -f.gaze.y * 0.12 + (think ? -0.12 : 0) + Math.sin(f.t * 0.6) * 0.03 - m * 0.05, 0.08);
        head.rotation.z = lerp(head.rotation.z, think ? 0.1 : f.mode === "listening" ? 0.08 : 0, 0.06);
      }
      if (spine) spine.rotation.x = Math.sin(f.t * 1.1) * 0.015; // breathing
      vrm.update(f.dt);
    },
  };
}
