/* Instanced road vehicles. Local +X points forward, +Y up, +Z to the right. */
function cityRoadTraffic(scene, routes, night, camera, signals) {
  const models = ["sedan", "taxi", "bus"];
  const colours = ["#e6e4d8", "#c4cacb", "#38464d", "#7d8f92", "#dedad4", "#84665c", "#354d63", "#a24a3f"];
  const busColours = ["#c55248", "#e3d9b8", "#4d8c86"];
  const records = models.map(() => []);
  const batches = [];
  const white = new THREE.Color(0xffffff);
  const vertex = new THREE.Vector3();
  function swatch(hex) {
    return new THREE.Color(hex).convertSRGBToLinear();
  }
  function random(seed) {
    let state = seed >>> 0;
    return function () {
      state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
      return state / 4294967296;
    };
  }

  // Geometry is built just once per silhouette. Panels, glazing, tyres and
  // fixtures keep their own colours when an instance gets a different body paint.
  function vehicleGeometry(type, distant) {
    const positions = [],
      normals = [],
      colors = [],
      weights = [],
      lamps = [];
    function add(shape, color, body, emission) {
      const g = shape.index ? shape.toNonIndexed() : shape;
      const p = g.getAttribute("position"),
        n = g.getAttribute("normal");
      const tint = body ? white : swatch(color),
        light = emission || [0, 0, 0];
      for (let i = 0; i < p.count; i++) {
        positions.push(p.getX(i), p.getY(i), p.getZ(i));
        normals.push(n.getX(i), n.getY(i), n.getZ(i));
        colors.push(tint.r, tint.g, tint.b);
        weights.push(body ? 1 : 0);
        lamps.push(...light);
      }
      if (g !== shape) g.dispose();
      shape.dispose();
    }
    function box(x, y, z, l, h, w, c, body = false, light = null) {
      add(new THREE.BoxGeometry(l, h, w).translate(x, y, z), c, body, light);
    }
    function shell(rows, c, body = false) {
      // Rows run tail to nose; each contains longitudinal position, roof height,
      // sill height and the half-width at the roof and the sill.
      const pos = [];
      const rings = rows.map(([x, roof, sill, top, bottom]) => [
        [x, sill, -bottom],
        [x, roof, -top],
        [x, roof, top],
        [x, sill, bottom],
      ]);
      function quad(a, b, c, d) {
        pos.push(...a, ...b, ...d, ...b, ...c, ...d);
      }
      for (let i = 1; i < rings.length; i++)
        for (let k = 0; k < 4; k++)
          quad(rings[i - 1][k], rings[i - 1][(k + 1) % 4], rings[i][(k + 1) % 4], rings[i][k]);
      quad(...rings[0].slice().reverse());
      quad(...rings[rings.length - 1]);
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.computeVertexNormals();
      add(g, c, body);
    }
    function wheels(axles, half, r) {
      for (const x of axles)
        for (const side of [-1, 1]) {
          add(
            new THREE.CylinderGeometry(r, r, 0.2, 12).rotateX(Math.PI / 2).translate(x, r, side * half),
            0x282a29,
          );
          add(
            new THREE.CylinderGeometry(r * 0.58, r * 0.58, 0.023, 10)
              .rotateX(Math.PI / 2)
              .translate(x, r, side * (half + 0.106)),
            0xa3a6a5,
          );
        }
    }
    if (distant) {
      const bus = type === "bus";
      box(0, bus ? 1.19 : 0.68, 0, bus ? 10.45 : 4.47, bus ? 1.98 : 0.67, bus ? 2.44 : 1.77, 0, true);
      if (bus) box(0, 2.56, 0, 10.3, 0.82, 2.42, 0x4b6468, false, [0.025, 0.035, 0.031]);
      else
        shell(
          [
            [-1.57, 0.94, 0.88, 0.78, 0.81],
            [-0.87, 1.53, 0.9, 0.69, 0.84],
            [0.43, 1.52, 0.91, 0.68, 0.84],
            [1.17, 0.99, 0.92, 0.78, 0.83],
          ],
          0x475f66,
        );
    } else if (type === "bus") {
      box(0, 1.68, 0, 10.5, 2.56, 2.43, 0, true);
      box(0, 2.92, 0, 10.28, 0.18, 2.4, 0xc1cac4);
      box(-0.9, 3.09, 0, 2.8, 0.28, 1.34, 0x989d98);
      for (const side of [-1, 1]) {
        for (let i = 0; i < 7; i++)
          box(
            -4.46 + i * 1.39,
            2.08,
            side * 1.226,
            1.24,
            1.08,
            0.028,
            0x445d64,
            false,
            [0.065, 0.079, 0.066],
          );
        box(0, 1.33, side * 1.229, 10.2, 0.12, 0.025, 0xddcf9d);
        for (const x of [-1.12, 3.79])
          if (side === 1) {
            box(x, 1.56, 1.246, 1.03, 2.23, 0.025, 0x37494a);
            box(x, 1.9, 1.263, 0.052, 1.46, 0.024, 0xa6a89d);
          }
      }
      box(5.26, 2.08, 0, 0.035, 1.11, 2.28, 0x3c5660);
      box(5.278, 2.78, 0, 0.03, 0.25, 1.85, 0x3b3a31);
      for (let i = 0; i < 9; i++)
        box(5.296, 2.79, -0.48 + i * 0.12, 0.028, 0.077, 0.071, 0xe5b364, false, [0.61, 0.3, 0.05]);
      box(-5.26, 2.12, 0, 0.028, 0.87, 2.0, 0x485f63);
      wheels([-3.21, 3.22], 1.13, 0.49);
    } else {
      shell(
        [
          [-2.27, 0.7, 0.4, 0.7, 0.75],
          [-2.07, 0.82, 0.32, 0.83, 0.85],
          [-1.82, 0.91, 0.29, 0.89, 0.89],
          [0.86, 0.95, 0.29, 0.9, 0.89],
          [1.65, 0.87, 0.3, 0.87, 0.88],
          [2.03, 0.78, 0.35, 0.81, 0.84],
          [2.29, 0.7, 0.44, 0.74, 0.75],
        ],
        0,
        true,
      );
      box(2.282, 0.55, 0, 0.026, 0.17, 0.85, 0x303a3b);
      for (const y of [0.51, 0.56, 0.62]) box(2.3, y, 0, 0.018, 0.014, 0.79, 0x87918d);
      box(-2.245, 0.46, 0, 0.055, 0.07, 1.3, 0x586362);
      shell(
        [
          [-1.54, 0.91, 0.88, 0.78, 0.79],
          [-0.88, 1.53, 0.89, 0.675, 0.85],
          [0.43, 1.54, 0.9, 0.67, 0.85],
          [1.18, 0.98, 0.91, 0.78, 0.84],
        ],
        0x455e68,
      );
      box(-0.19, 1.537, 0, 1.3, 0.075, 1.34, 0, true);
      for (const side of [-1, 1]) {
        const post = new THREE.BoxGeometry(0.105, 0.62, 0.042);
        post.rotateX(-side * 0.27).translate(-0.23, 1.21, side * 0.768);
        add(post, 0x323b3a);
        box(0.72, 1.05, side * 0.936, 0.25, 0.16, 0.16, 0, true);
        box(-0.87, 0.85, side * 0.893, 0.16, 0.033, 0.02, 0xc1c4bf);
        box(0.36, 0.85, side * 0.902, 0.16, 0.033, 0.022, 0xbec4c0);
        box(-0.18, 0.64, side * 0.9, 0.022, 0.48, 0.012, 0x555d59);
        box(0, 0.36, side * 0.897, 2.0, 0.08, 0.025, 0x555c58);
      }
      wheels([-1.39, 1.36], 0.817, 0.325);
      if (type === "taxi") {
        box(-0.17, 1.7, 0, 0.55, 0.22, 0.72, 0xf4e7ab, false, [0.62, 0.55, 0.28]);
        for (const side of [-1, 1]) box(0, 0.7, side * 0.903, 0.63, 0.18, 0.022, 0x485b56);
      }
    }
    const bus = type === "bus",
      x = bus ? 5.275 : 2.235,
      h = bus ? 0.86 : 0.7,
      edge = bus ? 0.94 : 0.59;
    for (const side of [-1, 1]) {
      box(x, h, side * edge, 0.09, bus ? 0.16 : 0.105, bus ? 0.4 : 0.3, 0xf4ebd4, false, [2.25, 1.92, 1.38]);
      box(-x, h + 0.012, side * edge, 0.1, 0.13, bus ? 0.31 : 0.32, 0xb32e24, false, [1.65, 0.046, 0.012]);
    }
    if (!distant) {
      box(x, 0.53, 0, 0.068, 0.12, 0.43, 0x356a8d);
      box(-x, 0.54, 0, 0.058, 0.12, 0.43, 0x517995);
    }
    const g = new THREE.BufferGeometry();
    for (const [name, data, size] of [
      ["position", positions, 3],
      ["normal", normals, 3],
      ["color", colors, 3],
      ["paintMask", weights, 1],
      ["lampColor", lamps, 3],
    ])
      g.setAttribute(name, new THREE.Float32BufferAttribute(data, size));
    return g;
  }

  const surface = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.49,
    metalness: 0.17,
    side: THREE.DoubleSide,
  });
  surface.onBeforeCompile = function (shader) {
    shader.uniforms.cityNight = night;
    shader.vertexShader =
      "attribute float paintMask; attribute vec3 lampColor; varying vec3 vLamp;\n" + shader.vertexShader;
    shader.vertexShader = shader.vertexShader.replace(
      "#include <color_vertex>",
      "#include <color_vertex>\n vColor.xyz=color*mix(vec3(1.),instanceColor,paintMask); vLamp=lampColor;",
    );
    shader.fragmentShader = "uniform float cityNight; varying vec3 vLamp;\n" + shader.fragmentShader;
    shader.fragmentShader = shader.fragmentShader.replace(
      "#include <emissivemap_fragment>",
      "#include <emissivemap_fragment>\n totalEmissiveRadiance += cityNight*(vLamp+diffuseColor.rgb*.08);",
    );
  };
  // Soft tyre contact and headlamp spill are attached to each vehicle's road plane.
  // Neither moving cars nor headlamps enter the baked directional shadow map.
  const decal = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -2,
    uniforms: { cityNight: night },
    side: THREE.DoubleSide,
    vertexShader: `varying vec2 vUv;
      void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}`,
    fragmentShader: `varying vec2 vUv;uniform float cityNight;
      void main(){
        float s=vUv.x; float y=abs(vUv.y*2.-1.);
        float shadow=(1.-smoothstep(.16,.94,length(vec2((s-.17)/.17,y*2.7))))*.31;
        float beam=smoothstep(.30,.38,s)*(1.-smoothstep(.37,1.,s))*
          (1.-smoothstep(.10,.98,y/(.26+.87*s)))*.31*cityNight;
        gl_FragColor=vec4(mix(vec3(.025),vec3(.90,.74,.48),beam/(beam+shadow+.00001)),beam+shadow);
        #include <encodings_fragment>
      }`,
  });
  function pathPoint(route, d, answer) {
    const ss = route.dist,
      p = route.points;
    d = Math.max(0, Math.min(route.length, d));
    let l = 0,
      h = ss.length - 1;
    while (h - l > 1) {
      let mid = (l + h) >> 1;
      if (ss[mid] <= d) l = mid;
      else h = mid;
    }
    const f = (d - ss[l]) / (ss[h] - ss[l]);
    answer.set(
      p[l][0] + f * (p[h][0] - p[l][0]),
      p[l][2] + f * (p[h][2] - p[l][2]),
      -p[l][1] - f * (p[h][1] - p[l][1]),
    );
  }
  for (const route of routes || []) {
    const p = route.points,
      ds = new Float64Array(p.length);
    for (let i = 1; i < p.length; i++)
      ds[i] = ds[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]);
    route.dist = ds;
    route.length = ds[ds.length - 1];
    const rng = random(route.seed),
      gap = route.length / route.count,
      phase = rng() * gap;
    function appearance() {
      const kind = rng(),
        type = route.bus && route.length > 125 && kind < 0.078 ? 2 : kind < 0.31 ? 1 : 0;
      const palette = type === 2 ? busColours : colours;
      const color = type === 1 ? "#e8a923" : palette[Math.floor(rng() * palette.length)];
      return { type, route, color: swatch(color) };
    }
    if (route.schedule) {
      for (const trip of route.schedule) {
        const duration = trip.curve[trip.curve.length - 1][0];
        // Successive departures appear sixty seconds apart on the same curve.
        // Several vehicles can be on a long road between the same pair of signals.
        const busOrCar = appearance();
        for (let lap = 0; lap < Math.ceil(duration / 60); lap++)
          records[busOrCar.type].push(Object.assign({ trip, lap, duration }, busOrCar));
      }
    } else {
      for (let i = 0; i < route.count; i++) {
        const offset = (i + 0.16 * (rng() - 0.5)) * gap + phase,
          car = appearance();
        records[car.type].push(Object.assign({ offset }, car));
      }
    }
  }
  for (let k = 0; k < models.length; k++) {
    const count = records[k].length;
    if (!count) continue;
    const mesh = new THREE.InstancedMesh(vehicleGeometry(models[k], false), surface, count);
    const far = new THREE.InstancedMesh(vehicleGeometry(models[k], true), surface, count);
    const bus = k === 2,
      lo = bus ? -5.6 : -2.6,
      hi = bus ? 23 : 13;
    const plane = new THREE.BufferGeometry();
    plane.setAttribute(
      "position",
      new THREE.Float32BufferAttribute([lo, 0.073, -3.1, hi, 0.073, -3.1, hi, 0.073, 3.1, lo, 0.073, 3.1], 3),
    );
    plane.setAttribute("uv", new THREE.Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 1], 2));
    plane.setIndex([0, 2, 1, 0, 3, 2]);
    const floor = new THREE.InstancedMesh(plane, decal, count);
    floor.instanceMatrix = mesh.instanceMatrix;
    floor.renderOrder = 2;
    floor.frustumCulled = false;
    for (const layer of [mesh, far]) {
      layer.frustumCulled = false;
      layer.receiveShadow = true;
      layer.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      layer.setColorAt(0, white);
      layer.instanceColor.setUsage(THREE.DynamicDrawUsage);
    }
    scene.add(mesh, far, floor);
    batches.push({ mesh, far, floor, vehicles: records[k], wheelbase: bus ? 6.43 : 2.75 });
  }
  const front = new THREE.Vector3(),
    rear = new THREE.Vector3(),
    fwd = new THREE.Vector3(),
    side = new THREE.Vector3();
  const up = new THREE.Vector3(),
    worldUp = new THREE.Vector3(0, 1, 0),
    matrix = new THREE.Matrix4();
  const frustum = new THREE.Frustum(),
    projection = new THREE.Matrix4(),
    bound = new THREE.Sphere(vertex, 15);
  const faces = signals || [],
    bulbMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const lenses = new THREE.InstancedMesh(
    new THREE.SphereGeometry(0.145, 8, 6),
    bulbMat,
    Math.max(1, faces.length * 3),
  );
  lenses.frustumCulled = false;
  lenses.count = faces.length * 3;
  const lampMatrix = new THREE.Matrix4(),
    bulb = new THREE.Color(),
    dull = swatch("#343737");
  for (let i = 0; i < faces.length; i++) {
    const h = faces[i];
    for (let j = 0; j < 3; j++) {
      lampMatrix.makeScale(0.91, 0.91, 0.91);
      lampMatrix.setPosition(h.xy[0], h.z + (1 - j) * 0.34, -h.xy[1]);
      lenses.setMatrixAt(i * 3 + j, lampMatrix);
    }
  }
  if (faces.length) scene.add(lenses);
  function journey(v, t) {
    if (!v.trip) return THREE.MathUtils.euclideanModulo(v.offset + t * v.route.speed, v.route.length);
    const age = THREE.MathUtils.euclideanModulo(t - v.trip.depart, 60) + 60 * v.lap;
    if (age >= v.duration) return -1;
    const curve = v.trip.curve;
    let l = 0,
      h = curve.length - 1;
    while (h - l > 1) {
      const m = (h + l) >> 1;
      if (curve[m][0] <= age) l = m;
      else h = m;
    }
    const a = curve[l],
      b = curve[h];
    return a[1] + ((b[1] - a[1]) * (age - a[0])) / (b[0] - a[0]);
  }
  return {
    update(time) {
      for (let i = 0; i < faces.length; i++) {
        const phase = THREE.MathUtils.euclideanModulo(time + faces[i].phase, 60);
        const active = phase < 21 ? 0 : phase >= 57 ? 1 : 2;
        bulb.setRGB(
          active === 0 ? 2.35 : active === 1 ? 1.85 : 0.018,
          active === 0 ? 0.014 : active === 1 ? 0.68 : 1.24,
          active === 2 ? 0.2 : 0.012,
        );
        for (let j = 0; j < 3; j++) lenses.setColorAt(i * 3 + j, j === active ? bulb : dull);
      }
      if (faces.length) lenses.instanceColor.needsUpdate = true;
      camera.updateMatrixWorld();
      frustum.setFromProjectionMatrix(
        projection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse),
      );
      for (const batch of batches) {
        let nearCount = 0,
          farCount = 0;
        for (let i = 0; i < batch.vehicles.length; i++) {
          const v = batch.vehicles[i],
            run = v.route,
            half = batch.wheelbase / 2;
          const d = journey(v, time);
          if (d < half + 0.65 || d > run.length - half - 0.65) continue;
          pathPoint(run, d, vertex);
          if (!frustum.intersectsSphere(bound)) continue;
          const distant = vertex.distanceToSquared(camera.position) > 500 * 500;
          pathPoint(run, d + half, front);
          pathPoint(run, d - half, rear);
          fwd.subVectors(front, rear).normalize();
          side.crossVectors(fwd, worldUp).normalize();
          up.crossVectors(side, fwd);
          matrix.makeBasis(fwd, up, side);
          vertex.addVectors(front, rear).multiplyScalar(0.5);
          vertex.y += 0.045;
          const layer = distant ? batch.far : batch.mesh,
            slot = distant ? farCount++ : nearCount++;
          matrix.setPosition(vertex);
          layer.setMatrixAt(slot, matrix);
          layer.setColorAt(slot, v.color);
        }
        batch.far.count = farCount;
        batch.floor.count = batch.mesh.count = nearCount;
        for (const layer of [batch.mesh, batch.far]) {
          layer.instanceMatrix.needsUpdate = true;
          layer.instanceColor.needsUpdate = true;
        }
      }
    },
  };
}
