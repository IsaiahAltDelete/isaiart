// A flat, toon-shaded phone running Voice Notes, turning slowly. Same recipe as the critic loop
// floppy: a cel ramp via MeshToonMaterial, ink outlines via inverted hulls, a canvas for the screen.
import * as THREE from 'three';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';

const INK = 0x161616;
const BODY = 0x22232a;
const LENS = 0x0d0d10;
const ORANGE = '#e8501a';
const W = 4.7, H = 9.8, D = 0.42, R = 0.62;

const stage = document.getElementById('stage');
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
stage.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(28, 1, 0.1, 100);
camera.position.set(0, 0.3, 22.5);
camera.lookAt(0, 0, 0);

scene.add(new THREE.AmbientLight(0xffffff, 1.1));
const sun = new THREE.DirectionalLight(0xffffff, 2.2);
sun.position.set(-6, 8, 10);
scene.add(sun);

const ramp = new THREE.DataTexture(new Uint8Array([90, 170, 255]), 3, 1, THREE.RedFormat);
ramp.minFilter = ramp.magFilter = THREE.NearestFilter;
ramp.needsUpdate = true;
const toon = (color) => new THREE.MeshToonMaterial({ color, gradientMap: ramp });

const hullMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    uniforms: { thickness: { value: 0.07 }, color: { value: new THREE.Color(INK) } },
    vertexShader: `
        uniform float thickness;
        void main() {
            vec3 p = position + normal * thickness;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
        }`,
    fragmentShader: `
        uniform vec3 color;
        void main() { gl_FragColor = vec4(color, 1.0); }`,
});

function withOutline(geometry, material) {
    const group = new THREE.Group();
    group.add(new THREE.Mesh(geometry, material));
    const g = geometry.clone();
    for (const k of Object.keys(g.attributes)) if (k !== 'position') g.deleteAttribute(k);
    const smooth = mergeVertices(g, 1e-3);
    smooth.computeVertexNormals();
    group.add(new THREE.Mesh(smooth, hullMat));
    return group;
}

function roundedRect(w, h, r) {
    const s = new THREE.Shape(), x0 = -w / 2, x1 = w / 2, y0 = -h / 2, y1 = h / 2;
    s.moveTo(x0 + r, y0);
    s.lineTo(x1 - r, y0);
    s.quadraticCurveTo(x1, y0, x1, y0 + r);
    s.lineTo(x1, y1 - r);
    s.quadraticCurveTo(x1, y1, x1 - r, y1);
    s.lineTo(x0 + r, y1);
    s.quadraticCurveTo(x0, y1, x0, y1 - r);
    s.lineTo(x0, y0 + r);
    s.quadraticCurveTo(x0, y0, x0 + r, y0);
    return s;
}

const phone = new THREE.Group();
scene.add(phone);

// Body.
{
    const g = new THREE.ExtrudeGeometry(roundedRect(W, H, R), { depth: D, bevelEnabled: false, curveSegments: 10 });
    g.translate(0, 0, -D / 2);
    phone.add(withOutline(g, toon(BODY)));
}

// Side buttons: volume and power on the right edge.
for (const [y, h] of [[2.1, 1.3], [0.55, 0.8]]) {
    const g = new THREE.BoxGeometry(0.12, h, 0.18);
    g.translate(W / 2 + 0.05, y, 0);
    phone.add(withOutline(g, toon(BODY)));
}

// Back: three lenses down the top left, the way the recent Galaxy phones do it.
{
    const ring = toon(0x3a3c45), glass = new THREE.MeshBasicMaterial({ color: LENS });
    for (let i = 0; i < 3; i++) {
        const y = H / 2 - 1.05 - i * 1.05, x = W / 2 - 1.0;
        const g = new THREE.CylinderGeometry(0.42, 0.42, 0.14, 32);
        g.rotateX(Math.PI / 2);
        g.translate(x, y, -D / 2 - 0.07);
        phone.add(withOutline(g, ring));
        const lens = new THREE.Mesh(new THREE.CircleGeometry(0.27, 32), glass);
        lens.position.set(x, y, -D / 2 - 0.145);
        lens.rotation.y = Math.PI;
        phone.add(lens);
    }
    // The flash, in the app's orange.
    const flash = new THREE.Mesh(new THREE.CircleGeometry(0.13, 20), new THREE.MeshBasicMaterial({ color: ORANGE }));
    flash.position.set(W / 2 - 2.0, H / 2 - 1.05, -D / 2 - 0.004);
    flash.rotation.y = Math.PI;
    phone.add(flash);
}

// The screen: the Voice Notes list, drawn once the fonts are in.
async function makeScreen() {
    try { await document.fonts.load('700 120px Poppins'); await document.fonts.load('600 40px Poppins'); await document.fonts.load('400 30px Poppins'); } catch (e) {}
    const cw = 940, ch = Math.round(cw * H / W);
    const cv = document.createElement('canvas');
    cv.width = cw; cv.height = ch;
    const x = cv.getContext('2d');
    const k = cw / W;                    // canvas px per world unit
    const rr = (px, py, w, h, r) => { x.beginPath(); x.roundRect(px, py, w, h, r); };

    // bezel, then the cream screen inside it
    x.fillStyle = '#0c0c0f';
    rr(0, 0, cw, ch, R * k); x.fill();
    const b = 0.16 * k, sx = b, sy = b, sw = cw - 2 * b, sh = ch - 2 * b;
    x.save();
    rr(sx, sy, sw, sh, (R - 0.14) * k); x.clip();
    x.fillStyle = '#f2ece1';
    x.fillRect(sx, sy, sw, sh);

    const MONO = (sz, wt = 600) => `${wt} ${sz}px ui-monospace, "SF Mono", Consolas, monospace`;
    const pad = 64;
    const L = sx + pad, Rt = sx + sw - pad;
    const ink = '#111111', dim = '#6e675d', line = '#d5cbba';

    // status bar
    x.fillStyle = ink;
    x.font = '600 30px Poppins, sans-serif';
    x.fillText('9:41', L, sy + 70);
    x.fillRect(Rt - 52, sy + 46, 44, 24);
    x.fillStyle = '#f2ece1'; x.fillRect(Rt - 50, sy + 48, 14, 20);
    // punch-hole camera
    x.fillStyle = '#0c0c0f';
    x.beginPath(); x.arc(cw / 2, sy + 58, 17, 0, Math.PI * 2); x.fill();

    let y = sy + 160;
    x.letterSpacing = '4px';
    x.font = MONO(26);
    x.fillStyle = ink;
    x.fillText('VOICE NOTES', L, y);
    x.textAlign = 'right';
    x.fillStyle = dim;
    x.fillText('4 SAVED', Rt, y);
    x.fillStyle = ink;
    x.fillText('IMPORT', Rt - 170, y);
    x.textAlign = 'left';
    y += 44;
    x.font = MONO(22);
    x.fillStyle = ink;
    x.fillText('CLEANUP: GEMINI NANO', L, y);
    x.textAlign = 'right';
    x.fillStyle = dim;
    x.fillText('KEEP AWAKE: OFF', Rt, y);
    x.textAlign = 'left';
    x.letterSpacing = '0px';
    y += 34;
    x.fillStyle = line; x.fillRect(L, y, Rt - L, 3);

    y += 150;
    x.fillStyle = ink;
    x.font = '700 150px Poppins, sans-serif';
    x.letterSpacing = '-6px';
    x.fillText('Notes', L - 6, y);
    x.letterSpacing = '0px';

    y += 80;
    x.font = '400 36px Poppins, sans-serif';
    x.fillStyle = dim;
    x.fillText('Search notes', L, y);
    y += 30;
    x.fillStyle = line; x.fillRect(L, y, Rt - L, 3);

    const rows = [
        ['Cruise plans for spring', '2:14', 'We set sail on a cruise in April. Book the', 'balcony room and ask about the port days.', 'TODAY · 9:12 AM', ''],
        ['Grocery run', '0:38', 'Eggs, oat milk, the good bread, limes and', 'something for dinner Thursday.', 'TODAY · 8:03 AM', ''],
        ['Lecture, week 6', '48:51', 'Imported. It gets written down shortly.', '', 'NOV 12 · 2:30 PM', '● TRANSCRIBING'],
        ['Idea for the site', '1:05', 'A page for the voice notes app with the', 'phone turning slowly at the top.', 'NOV 10 · 11:47 PM', ''],
    ];
    y += 34;
    for (const [title, len, s1, s2, meta, tag] of rows) {
        y += 62;
        x.fillStyle = ink;
        x.font = '600 42px Poppins, sans-serif';
        x.fillText(title, L, y);
        x.textAlign = 'right';
        x.font = MONO(28, 500);
        x.fillText(len, Rt, y);
        x.textAlign = 'left';
        x.fillStyle = dim;
        x.font = '400 32px Poppins, sans-serif';
        x.fillText(s1, L, y + 50);
        if (s2) x.fillText(s2, L, y + 92);
        x.letterSpacing = '3px';
        x.font = MONO(22);
        const my = y + (s2 ? 146 : 104);
        x.fillText(meta, L, my);
        if (tag) { x.fillStyle = ORANGE; x.fillText(tag, L + x.measureText(meta).width + 24, my); }
        x.letterSpacing = '0px';
        y = my + 38;
        x.fillStyle = line; x.fillRect(sx, y, sw, 2);
    }

    // the record slab
    const bh = 190, by = sy + sh - bh - 70;
    x.fillStyle = ink;
    x.fillRect(L - 20, by, Rt - L + 40, bh);
    x.fillStyle = ORANGE;
    x.beginPath(); x.arc(L + 60, by + bh / 2, 26, 0, Math.PI * 2); x.fill();
    x.fillStyle = '#f2ece1';
    x.letterSpacing = '6px';
    x.font = MONO(34);
    x.fillText('RECORD', L + 120, by + bh / 2 + 12);
    x.letterSpacing = '0px';
    x.restore();

    const tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    const m = new THREE.Mesh(new THREE.PlaneGeometry(W - 0.002, H - 0.002),
        new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.5 }));
    m.position.z = D / 2 + 0.004;
    phone.add(m);
}
makeScreen();

function fit() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
}
new ResizeObserver(fit).observe(stage);
fit();

// Motion: a slow turn, a little sway, and a flick if you drag it. It lingers face-on so the
// screen can be read, then carries on round.
const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const BASE = still ? 0 : 0.35;
let angle = -0.35, vel = BASE, dragging = false, lastX = 0, lastT = 0;

stage.addEventListener('pointerdown', (e) => {
    dragging = true; lastX = e.clientX; lastT = performance.now();
    stage.setPointerCapture(e.pointerId);
});
stage.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    const now = performance.now(), dx = e.clientX - lastX;
    angle += dx * 0.012;
    vel = (dx * 0.012) / Math.max((now - lastT) / 1000, 1 / 120);
    lastX = e.clientX; lastT = now;
});
const release = () => { dragging = false; };
stage.addEventListener('pointerup', release);
stage.addEventListener('pointercancel', release);

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
    const dt = Math.min(clock.getDelta(), 0.05), t = clock.elapsedTime;
    if (!dragging) {
        // slower near face-on (angle a multiple of 2π), quicker past the back
        const face = Math.cos(angle);
        const target = BASE * (face > 0 ? 1 - 0.6 * face * face : 1.6);
        vel += (target - vel) * Math.min(dt * 1.5, 1);
        angle += vel * dt;
    }
    phone.rotation.set(-0.1 + (still ? 0 : Math.sin(t * 0.6) * 0.03), angle, still ? 0 : Math.sin(t * 0.4) * 0.03);
    phone.position.y = still ? 0 : Math.sin(t * 0.8) * 0.1;
    renderer.render(scene, camera);
});
