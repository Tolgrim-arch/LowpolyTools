// Plays a character exported by LowpolyTools in three.js: clips, eye and mouth expressions, speech and toon light.
// Every value depends only on the time you pass, so it also works in frame-by-frame video renderers.
import * as THREE from 'three';

export class LowpolyCharacter {
  /** gltf: result of GLTFLoader. table: the expressions.json delivered next to the GLB. */
  constructor(gltf, table) {
    this.object = gltf.scene;
    this.table = table;
    this.clips = Object.fromEntries(gltf.animations.map((c) => [c.name, c]));
    this.mixer = new THREE.AnimationMixer(this.object);
    this.planes = {};
    let side;
    this.object.traverse((o) => {
      if (!o.isMesh) return;
      o.frustumCulled = false; // skinned bounds are those of the rest pose
      for (const plane of ['EYES', 'MOUTH']) {
        if (o.name !== plane) continue;
        o.material = o.material.clone();
        o.material.map = o.material.map.clone();
        o.material.map.needsUpdate = true;
        this.planes[plane] = o.material;
      }
      if (o.name === 'MOUTH_SIDE') side = o;
    });
    for (const plane of ['EYES', 'MOUTH']) if (!this.planes[plane]) throw new Error(`the GLB has no ${plane} plane`);
    if (side) this.turnMouth(side);
    this.sequence([[0, 'idle']]);
  }

  /** From the side, the flat mouth is edge-on: past 62 degrees from the front of the head, MOUTH_SIDE shows instead. */
  turnMouth(side) {
    side.material = side.material.clone();
    side.material.map = this.planes.MOUTH.map; // the same expression on both
    const head = side.skeleton.bones.findIndex((b) => b.name === 'head');
    const ears = new THREE.Vector3(), eye = new THREE.Vector3(), turn = new THREE.Matrix4();
    for (const o of [this.object.getObjectByName('MOUTH'), side]) {
      o.onBeforeRender = (renderer, scene, camera) => {
        const bone = o.skeleton.bones[head];
        turn.multiplyMatrices(bone.matrixWorld, o.skeleton.boneInverses[head]);
        ears.set(1, 0, 0).transformDirection(turn);
        if (camera.isOrthographicCamera) camera.getWorldDirection(eye);
        else eye.setFromMatrixPosition(camera.matrixWorld).sub(ears.clone().setFromMatrixPosition(bone.matrixWorld)).normalize();
        o.material.opacity = (Math.abs(eye.dot(ears)) > 0.883) === (o === side) ? 1 : 0;
      };
    }
  }

  /** plan: [[start, clip], ...], as in the .json written by `lowpolytools animate`. The last clip repeats. */
  sequence(plan, fade = 0.3) {
    for (const [, name] of plan) if (!this.clips[name]) throw new Error(`unknown clip ${name}`);
    this.mixer.stopAllAction();
    this.plan = plan;
    this.fade = fade;
    this.actions = plan.map(([, name]) => {
      const action = new THREE.AnimationAction(this.mixer, this.clips[name], this.object);
      action.play();
      return action;
    });
  }

  /** Show the pose, eyes and mouth of one moment. Tracks are [[start, name], ...]. */
  setTime(t, { eyes, mouth } = {}) {
    let i = 0;
    while (i + 1 < this.plan.length && this.plan[i + 1][0] <= t) i += 1;
    const k = i ? Math.min((t - this.plan[i][0]) / this.fade, 1) : 1;
    const ease = k * k * (3 - 2 * k);
    this.actions.forEach((action, j) => {
      action.time = Math.max(0, t - this.plan[j][0]) % action.getClip().duration;
      action.setEffectiveWeight(j === i ? ease : j === i - 1 ? 1 - ease : 0);
    });
    this.mixer.update(0);
    this.express(eyes && at(eyes, t), mouth && at(mouth, t));
  }

  express(eyes, mouth) {
    for (const [plane, name] of [['EYES', eyes], ['MOUTH', mouth]]) {
      if (!name) continue;
      const offset = this.table[plane][name];
      if (!offset) throw new Error(`unknown ${plane.toLowerCase()} ${name}`);
      this.planes[plane].map.offset.fromArray(offset);
    }
  }

  /** Optional two-tone light. The default is unlit: the painted texture is the final colour. */
  toon({ shade = 0.72, direction = [-0.6, 0.8, 0.9], edge = 0.02 } = {}) {
    const light = new THREE.Vector3(...direction).normalize();
    this.object.traverse((o) => {
      if (!o.isMesh || Object.values(this.planes).includes(o.material) || o.name === 'MOUTH_SIDE') return;
      o.material = o.material.clone();
      o.material.onBeforeCompile = (shader) => {
        shader.uniforms.toonLight = { value: light };
        shader.uniforms.toonShade = { value: shade };
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', '#include <common>\nvarying vec3 vToonPosition;')
          .replace('#include <project_vertex>', '#include <project_vertex>\nvToonPosition = (modelMatrix * vec4(transformed, 1.0)).xyz;');
        shader.fragmentShader = shader.fragmentShader
          .replace('#include <common>', '#include <common>\nvarying vec3 vToonPosition;\nuniform vec3 toonLight;\nuniform float toonShade;')
          .replace('#include <opaque_fragment>', `vec3 flatNormal = normalize(cross(dFdx(vToonPosition), dFdy(vToonPosition)));
            outgoingLight *= mix(toonShade, 1.0, smoothstep(-${edge.toFixed(4)}, ${edge.toFixed(4)}, dot(flatNormal, toonLight)));
            #include <opaque_fragment>`);
      };
      o.material.customProgramCacheKey = () => `lowpoly-toon-${edge}`;
    });
  }
}

export function at(track, t) {
  let name = track[0][1];
  for (const [start, value] of track) if (start <= t + 1e-6) name = value;
  return name;
}
