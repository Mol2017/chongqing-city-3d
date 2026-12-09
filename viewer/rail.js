/* Distances are measured independently along each track. Both directions use
 * the same simulation clock as the river, road traffic and reproducible shots. */
function railTimetable(track, direction, spec) {
  const last = track.path[track.path.length - 1][0];
  const stops = direction === 1 ? track.stops : track.stops.slice().reverse();
  const margin = spec.pitch * 3 + 6;
  const from = direction === 1 ? margin : last - margin;
  const to = direction === 1 ? last - margin : margin;
  const phases = [],
    arrivals = {};
  let clock = 0,
    at = from;
  for (const stop of stops.concat({ s: to })) {
    const distance = Math.abs(stop.s - at);
    const v = Math.min(spec.speed, Math.sqrt((2 * distance) / (1 / spec.accel + 1 / spec.brake)));
    const accelTime = v / spec.accel,
      brakeTime = v / spec.brake;
    const cruiseTime = Math.max(0, distance / v - (accelTime + brakeTime) / 2);
    const end = clock + accelTime + cruiseTime + brakeTime;
    phases.push({ start: clock, end, at, target: stop.s, v, accelTime, cruiseTime });
    clock = end;
    at = stop.s;
    if (stop.name) {
      arrivals[stop.name] = clock;
      phases.push({ start: clock, end: clock + spec.dwell, at, stop: stop.name });
      clock += spec.dwell;
    }
  }
  return {
    duration: clock,
    arrivals,
    sample(t) {
      if (t < 0 || t > clock) return null;
      const p = phases.find((p) => t <= p.end),
        dt = t - p.start;
      if (p.stop) {
        const doors = THREE.MathUtils.clamp(Math.min((dt - 0.9) / 1.4, (p.end - t - 1.4) / 1.4), 0, 1);
        return { s: p.at, speed: 0, doors, stop: p.stop };
      }
      let x, speed;
      if (dt < p.accelTime) {
        speed = spec.accel * dt;
        x = 0.5 * speed * dt;
      } else if (dt < p.accelTime + p.cruiseTime) {
        speed = p.v;
        x = p.v * (dt - 0.5 * p.accelTime);
      } else {
        const left = p.end - t;
        return {
          s: p.target - direction * 0.5 * spec.brake * left * left,
          speed: spec.brake * left,
          doors: 0,
        };
      }
      return { s: p.at + direction * x, speed, doors: 0 };
    },
  };
}

const railSpecs = {
  2: {
    pitch: 15.15,
    width: 2.9,
    bogie: 9.25,
    headway: 118,
    speed: 15.5,
    accel: 0.91,
    brake: 0.98,
    dwell: 18,
  },
  6: {
    pitch: 19.5,
    width: 2.82,
    bogie: 12.6,
    headway: 130,
    speed: 19.0,
    accel: 0.94,
    brake: 0.98,
    dwell: 20,
  },
};

const lizibaRiverView = {eye:[-4360.49,-441.99,230], at:[-4352.11,-571.16,240]};

function railPoint(rows, s, out) {
  let lo = 0,
    hi = rows.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (rows[mid][0] <= s) lo = mid;
    else hi = mid;
  }
  const a = rows[lo],
    b = rows[hi],
    u = Math.max(0, Math.min(1, (s - a[0]) / (b[0] - a[0])));
  return out.set(a[1] + u * (b[1] - a[1]), a[3] + u * (b[3] - a[3]), -a[2] - u * (b[2] - a[2]));
}

function railDestinationAtlas() {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 512;
  const c = canvas.getContext("2d");
  ["2  鱼 洞", "2  较场口", "6  茶 园", "6  北 碚"].forEach((s, i) => {
    c.fillStyle = "#141a19";
    c.fillRect(0, i * 64, 512, 64);
    c.font = 'bold 52px "Noto Sans CJK SC",sans-serif';
    c.textAlign = "center";
    c.fillStyle = "#ffc76a";
    c.fillText(s, 256, 52 + i * 64);
  });
  c.fillStyle = "#e4e6df";
  c.fillRect(0, 288, 512, 64);
  c.fillStyle = "#384d49";
  c.font = '600 46px "Noto Sans CJK SC",sans-serif';
  c.fillText("CRT   重庆轨道交通", 256, 338);
  const map = new THREE.CanvasTexture(canvas);
  map.anisotropy = 4;
  return map;
}

function railCarGeometry(id, kind) {
  // Local +X faces the cab, +Y is up, +Z is the right side. The same car
  // geometry drives both tracks. Door leaves are real sliding panels.
  const pos = [],
    col = [],
    uv = [],
    part = [];
  const spec = railSpecs[id],
    mono = id === "2",
    half = spec.pitch / 2 - 0.19,
    w = spec.width / 2;
  const white = 0xe4e6df,
    silver = 0xcbd1ce,
    green = mono ? 0x22954a : 0xc9698c;
  const roof = 0xd3d7d3,
    trim = 0x3e4849,
    tyre = 0x252e30,
    seal = 0x252e2e,
    pane = 0x476663;
  const floor = mono ? 1.08 : 1.12,
    sill = floor + 0.77,
    lintel = floor + 2.04,
    top = floor + 2.64;
  const cab = kind !== "middle",
    end = cab ? half - 1.28 : half - 0.15,
    start = -half + 0.17;
  const palette = new Map();
  function quad(a, b, c, d, color, finish = 0, slide = 0, side = 0) {
    if (!palette.has(color)) palette.set(color, new THREE.Color(color).convertSRGBToLinear().toArray());
    const rgb = palette.get(color);
    const paneSeed = Math.abs(Math.sin((a[0] + b[0]) * 11.3 + a[2] * 18.7) * 1937.11) % 1;
    for (const [p, u, v] of [
      [a, 0, 0],
      [b, 1, 0],
      [c, 1, 1],
      [a, 0, 0],
      [c, 1, 1],
      [d, 0, 1],
    ]) {
      pos.push(...p);
      uv.push(u, v, slide ? 0 : Math.abs(b[0] - a[0]));
      col.push(...rgb);
      part.push(finish, slide, side, paneSeed);
    }
  }
  function box(x0, x1, y0, y1, z0, z1, color, finish = 0, slide = 0, side = 0) {
    const l = [
        [x0, y0, z0],
        [x0, y0, z1],
        [x0, y1, z1],
        [x0, y1, z0],
      ],
      r = [
        [x1, y0, z0],
        [x1, y0, z1],
        [x1, y1, z1],
        [x1, y1, z0],
      ];
    for (let i = 0; i < 4; i++) {
      const j = (i + 1) % 4;
      quad(l[i], l[j], r[j], r[i], color, finish, slide, side);
    }
    quad(...l.slice().reverse(), color, finish, slide, side);
    quad(...r, color, finish, slide, side);
  }
  function face(x0, x1, y0, y1, z, color, finish = 0, slide = 0, side = 0) {
    quad([x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z], color, finish, slide, side);
  }
  function folded(rows, color) {
    for (let i = 1; i < rows.length; i++) {
      const a = rows[i - 1],
        b = rows[i];
      quad(...[a[0], b[0], b[1], a[1]], color);
    }
  }
  box(start, end, floor - 0.2, floor, -w + 0.06, w - 0.06, 0x909795);
  // The monorail's side aprons straddle the concrete beam. Metro cars have
  // exposed two-axle bogies below the sill instead.
  for (const side of [-1, 1]) {
    const z = side * w;
    folded(
      [
        [-half + 0.16, 0.62],
        [-half + 0.44, 0.24],
        [half - 0.55, 0.24],
        [half - 0.19, 0.58],
      ].map(([x, y]) => [
        [x, mono ? y - 0.54 : y, side * (w - 0.22)],
        [x, floor - 0.04, side * (w - 0.04)],
      ]),
      mono ? 0x909792 : 0x78817e,
    );
    box(start, end, floor - 0.13, floor + 0.04, z - 0.055, z + 0.055, silver);
  }
  for (const x of [-spec.bogie / 2, spec.bogie / 2]) {
    box(x - 0.98, x + 0.98, 0.12, 0.7, -w + 0.35, w - 0.35, tyre);
    if (!mono) {
      for (const dx of [-0.72, 0.72])
        for (const s of [-1, 1]) {
          const z = s * 0.72,
            ring = [];
          for (let i = 0; i <= 12; i++) {
            const a = (i * Math.PI) / 6;
            ring.push([x + dx + 0.34 * Math.cos(a), 0.34 + 0.34 * Math.sin(a), z]);
          }
          for (let i = 1; i < ring.length; i++) {
            const a = ring[i - 1],
              b = ring[i];
            quad(a, b, [b[0], b[1], z + s * 0.12], [a[0], a[1], z + s * 0.12], 0x4e5553);
            quad(
              [x + dx, 0.34, z + s * 0.12],
              [a[0], a[1], z + s * 0.12],
              [b[0], b[1], z + s * 0.12],
              [x + dx, 0.34, z + s * 0.12],
              0x5e6664,
            );
          }
        }
    }
  }
  box(start, end, top - 0.19, top - 0.07, -w + 0.08, w - 0.08, white);
  for (const side of [-1, 1]) {
    const edge = side * w,
      near = side * (w - 0.16);
    quad(
      [start, top - 0.3, edge],
      [end, top - 0.3, edge],
      [end, top - 0.07, near],
      [start, top - 0.07, near],
      silver,
    );
  }
  box(start, end, top - 0.07, top, -w + 0.18, w - 0.18, roof);
  // Roof air-conditioning housings, grille slats and conduit.
  for (const x of [-half * 0.47, half * 0.42]) {
    box(x - 1.14, x + 1.14, top, top + 0.29, -0.72, 0.72, 0x9fa9a8);
    box(x - 1.06, x + 1.06, top + 0.29, top + 0.34, -0.69, 0.69, 0xc7ccca);
    for (let j = -5; j <= 5; j++)
      box(x + j * 0.15 - 0.035, x + j * 0.15 + 0.035, top + 0.342, top + 0.353, -0.46, 0.46, 0x71817e);
  }
  box(start + 0.1, end - 0.15, top, top + 0.06, -1.0, -0.93, 0x94a09e);

  const centers = mono ? [-half * 0.49, half * 0.43] : [-half * 0.78, -half * 0.29, half * 0.22, half * 0.69];
  const dh = mono ? 0.69 : 0.67;
  for (const side of [-1, 1]) {
    const z = side * w;
    const outside = side * (w + 0.012),
      glass = side * (w + 0.023);
    let last = start;
    function bay(a, b) {
      if (b - a < 0.1) return;
      face(a, b, floor, top - 0.28, z, white);
      face(a, b, floor + 0.32, floor + 0.61, outside, green);
      face(a, b, floor + 0.24, floor + 0.29, outside, mono ? 0x6eac72 : 0xc5a0aa);
      const count = Math.max(1, Math.round((b - a) / 2.05));
      for (let j = 0; j < count; j++) {
        const x0 = a + ((b - a) * j) / count + 0.15,
          x1 = a + ((b - a) * (j + 1)) / count - 0.15;
        if (x1 - x0 < 0.6) continue;
        face(x0, x1, sill, lintel, outside, seal);
        face(x0 + 0.055, x1 - 0.055, sill + 0.055, lintel - 0.055, glass, pane, 1);
        face(x0 + 0.065, x1 - 0.065, lintel - 0.24, lintel - 0.205, side * (w + 0.028), trim);
      }
    }
    centers.forEach((x) => {
      bay(last, x - dh - 0.045);
      last = x + dh + 0.045;
      face(x - dh - 0.045, x + dh + 0.045, lintel + 0.09, top - 0.26, z, white);
      // The recessed open doorway reveals the sill, seats and the opposite wall.
      box(x - dh - 0.045, x - dh, floor, lintel + 0.1, z - 0.05, z + 0.05, seal);
      box(x + dh, x + dh + 0.045, floor, lintel + 0.1, z - 0.05, z + 0.05, seal);
      box(x - dh - 0.04, x + dh + 0.04, lintel + 0.025, lintel + 0.1, z - 0.048, z + 0.048, seal);
      for (const dir of [-1, 1]) {
        const a = dir < 0 ? x - dh : x + 0.009,
          b = dir < 0 ? x - 0.009 : x + dh,
          dz = side * (w + 0.041);
        box(a, b, floor + 0.016, lintel + 0.022, dz - 0.017, dz + 0.017, silver, 0, dir, side);
        face(a + 0.017, b - 0.017, floor + 0.32, floor + 0.61, dz + side * 0.019, green, 0, dir, side);
        face(a + 0.073, b - 0.073, sill + 0.02, lintel - 0.09, dz + side * 0.02, seal, 0, dir, side);
        face(a + 0.11, b - 0.11, sill + 0.06, lintel - 0.13, dz + side * 0.024, pane, 1, dir, side);
      }
    });
    bay(last, end);
    const labelX = mono ? -0.4 : -half * 0.52;
    face(labelX - 0.58, labelX + 0.58, floor + 0.64, floor + 0.785, side * (w + 0.029), white, 8);
    box(start, end, top - 0.32, top - 0.285, z - 0.019, z + 0.019, 0xb9c6c3);
    // Continuous interior benches and handrails are visible when doors open.
    for (const x of mono ? [-half * 0.8, -0.2, half * 0.74] : [-half * 0.54, -0.32, half * 0.48]) {
      box(x - 0.67, x + 0.67, floor + 0.37, floor + 0.46, side * (w - 0.47), side * (w - 0.12), 0x899c98, 7);
      box(x - 0.67, x + 0.67, floor + 0.44, floor + 0.75, side * (w - 0.14), side * (w - 0.09), 0xa6b0ad, 7);
    }
    box(start, end, top - 0.4, top - 0.35, side * 0.7 - 0.04, side * 0.7 + 0.04, 0xffedd1, 7);
    for (const x of centers)
      box(x + 0.8, x + 0.84, floor, top - 0.32, side * 0.78 - 0.022, side * 0.78 + 0.022, 0xaab3af, 7);
  }
  // End gangways and flexible folds bridge the articulation gap on curves.
  box(-half - 0.09, start, floor + 0.06, top - 0.3, -0.94, 0.94, 0x46514f);
  for (let j = 0; j < 3; j++)
    box(-half - 0.14 + j * 0.11, -half - 0.09 + j * 0.11, floor + 0.05, top - 0.25, -1.03, 1.03, 0x36403f);
  if (!cab) {
    box(end, half + 0.13, floor + 0.06, top - 0.3, -1.0, 1.0, 0x434e4b);
  } else {
    // Front sections form a curved shoulder and a raked, two-piece windshield.
    const nose = [
      [floor - 0.52, half - 0.12, 0.83 * w, 0x555e5c],
      [floor - 0.13, half + 0.03, 0.92 * w, silver],
      [floor + 0.24, half + 0.06, 0.97 * w, white],
      [floor + 0.59, half + 0.09, 0.955 * w, green],
      [floor + 0.73, half + 0.09, 0.947 * w, seal],
      [floor + 2.05, half - 0.25, 0.87 * w, 0x294343],
      [floor + 2.37, half - 0.39, 0.81 * w, 0x344647],
      [top - 0.08, half - 0.56, 0.73 * w, white],
      [top, half - 0.72, 0.71 * w, roof],
    ];
    for (let j = 1; j < nose.length; j++) {
      const [yl, xl, wl] = nose[j - 1],
        [yh, xh, wh, color] = nose[j];
      quad([xl, yl, -wl], [xl, yl, wl], [xh, yh, wh], [xh, yh, -wh], color, j === 5 || j === 6 ? 2 : 0);
      for (const s of [-1, 1])
        quad(
          [end, yl, s * (w - 0.013)],
          [xl, yl, s * wl],
          [xh, yh, s * wh],
          [end, yh, s * (j > 6 ? w - 0.14 : w - 0.013)],
          color,
          j === 5 ? 2 : 0,
        );
    }
    box(half - 0.11, half + 0.12, floor - 0.23, floor + 0.1, -0.42, 0.42, tyre);
    box(half + 0.12, half + 0.22, floor - 0.15, floor + 0.02, -0.22, 0.22, 0x656e69);
    for (const side of [-1, 1]) {
      const z = side * w * 0.72;
      box(half + 0.032, half + 0.072, floor + 0.11, floor + 0.235, z - 0.2, z + 0.2, seal);
      box(
        half + 0.075,
        half + 0.083,
        floor + 0.133,
        floor + 0.203,
        z - 0.14,
        z + 0.14,
        kind === "head" ? 0xffedc4 : 0xdf362d,
        kind === "head" ? 3 : 4,
      );
    }
    quad(
      [half + 0.092, floor + 0.73, -0.027],
      [half + 0.092, floor + 0.73, 0.027],
      [half - 0.248, floor + 2.05, 0.021],
      [half - 0.248, floor + 2.05, -0.021],
      seal,
    );
    // Two swept wipers lie on the sloping glazing above the waist band.
    function wiper(y0, z0, y1, z1, width, color) {
      const xAt = (y) => half + 0.104 - ((y - (floor + 0.73)) * 0.34) / 1.32;
      quad(
        [xAt(y0), y0, z0 - width],
        [xAt(y0), y0, z0 + width],
        [xAt(y1), y1, z1 + width],
        [xAt(y1), y1, z1 - width],
        color,
      );
    }
    for (const side of [-1, 1]) {
      wiper(floor + 0.76, side * 0.12, floor + 1.12, side * 0.7, 0.022, 0x344046);
      wiper(floor + 0.98, side * 0.5, floor + 1.29, side * 0.98, 0.027, 0x252c2c);
    }
    const x1 = half - 0.265,
      x2 = half - 0.4;
    quad(
      [x1 + 0.008, floor + 2.08, 0.59],
      [x1 + 0.008, floor + 2.08, -0.59],
      [x2 + 0.015, floor + 2.36, -0.59],
      [x2 + 0.015, floor + 2.36, 0.59],
      0xffffff,
      6,
    );
  }
  const geo = new THREE.BufferGeometry();
  for (const [key, data, size] of [
    ["position", pos, 3],
    ["color", col, 3],
    ["railPanel", uv, 3],
    ["railPart", part, 4],
  ])
    geo.setAttribute(key, new THREE.Float32BufferAttribute(data, size));
  geo.computeVertexNormals();
  return geo;
}

function railCarMaterial(night, maps, west) {
  const atlas = railDestinationAtlas();
  const mat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    side: THREE.DoubleSide,
    roughness: 0.6,
    metalness: 0.1,
  });
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.westernEdge = { value: west };
    shader.uniforms.skyDay = { value: maps[0] };
    shader.uniforms.skyNight = { value: maps[1] };
    shader.uniforms.railNight = night;
    shader.uniforms.destinations = { value: atlas };
    shader.vertexShader =
      "attribute vec4 railState; attribute vec4 railPart; attribute vec3 railPanel; varying vec3 vPaneWorld; varying vec3 vPaneNormal; varying vec4 vRail; varying vec3 vPanel; varying vec2 vDisplay;\n" +
      shader.vertexShader.replace(
        "#include <begin_vertex>",
        `
      #include <begin_vertex>
      if(railPart.z*railState.z>0.) transformed.x+=railPart.y*abs(railState.z)*.66;
      vRail=vec4(railPart.x,transformed.x-railState.x,railState.y-transformed.x,position.y);
      vPanel=railPanel; vDisplay=vec2(floor(railState.w),fract(railPart.w+fract(railState.w)*2.7));
      vPaneWorld=(modelMatrix*instanceMatrix*vec4(transformed,1.)).xyz;
      vPaneNormal=mat3(modelMatrix)*mat3(instanceMatrix)*normal;
    `,
      );
    shader.fragmentShader =
      citySkyAtlasUV +
      "\n uniform float westernEdge; uniform sampler2D skyDay; uniform sampler2D skyNight; uniform float railNight; uniform sampler2D destinations; varying vec3 vPaneWorld; varying vec3 vPaneNormal; varying vec4 vRail; varying vec3 vPanel; varying vec2 vDisplay;\n" +
      shader.fragmentShader
        .replace(
          "#include <color_fragment>",
          `
      #include <color_fragment>
      if(min(vRail.y,vRail.z)<0. || vPaneWorld.x < westernEdge) discard;
      float kind=vRail.x, light=0.;
      vec3 skyline=vec3(0.);float fresnel=0.;
      if(kind>.5 && kind<2.5){
        vec3 n=normalize(vPaneNormal), eye=normalize(cameraPosition-vPaneWorld);
        fresnel=pow(1.-abs(dot(n,eye)),2.);
        vec2 viewUV=citySkyAtlasUV(reflect(-eye,n));
        vec3 sky=railNight>.5 ? texture2D(skyNight,viewUV).rgb : texture2D(skyDay,viewUV).rgb;
        skyline=pow(sky,vec3(2.2));
      }
      if(kind>.5 && kind<1.5){
        // Cool skylight in the upper pane, warmer seat backs and poles below.
        float x=vPanel.x,y=vPanel.y;
        float edge=smoothstep(0.,.04,min(min(x,1.-x),min(y,1.-y)));
        float seat=(1.-smoothstep(.17,.25,y))*smoothstep(.03,.11,x)*(1.-smoothstep(.88,.96,x));
        float pole=1.-smoothstep(.008,.019,abs(x-.74));
        float ceiling=smoothstep(.82,.87,y)*(1.-smoothstep(.91,.96,y));
        float reflection=smoothstep(.38,.98,y+.19*x);
        diffuseColor.rgb=mix(vec3(.048,.078,.077),vec3(.18,.258,.254),reflection);
        diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.12,.15,.15),seat*.5);
        vec3 cabin=mix(vec3(.36,.38,.32),vec3(.60,.59,.46),y);
        cabin=mix(cabin,vec3(.12,.18,.17),seat*.9);
        float cx=.18+.64*fract(vDisplay.y*73.51), cy=.53+.18*fract(vDisplay.y*11.13);
        float width=max(.35,vPanel.z);
        vec2 head=vec2((x-cx)*width/.105,(y-cy)/.109);
        vec2 shoulders=vec2((x-cx)*width/.237,max(0.,y-cy+.24)/.169);
        float person=1.-smoothstep(.83,1.14,min(length(head),length(shoulders)));
        person*=step(.52,vDisplay.y)*step(.01,vPanel.z);
        cabin=mix(cabin,vec3(.135,.158,.145),person*.67);
        diffuseColor.rgb*=1.-person*.28;
        cabin=mix(cabin,vec3(.18,.21,.19),pole*.8);
        cabin+=ceiling*vec3(.62,.55,.39);
        diffuseColor.rgb=mix(diffuseColor.rgb,cabin*edge,railNight*.9);
        diffuseColor.rgb=mix(diffuseColor.rgb,skyline*vec3(.76,.89,.89),
                             mix(.37+.34*fresnel,.15+.24*fresnel,railNight));
        light=.67*edge;
      } else if(kind>1.5 && kind<2.5){
        diffuseColor.rgb=mix(diffuseColor.rgb*.38,skyline*vec3(.57,.72,.73),.61+.28*fresnel);
        light=.52;
      } else if(kind>5.5 && kind<6.5){
        vec2 uvLED=vec2(vPanel.x,(7.-vDisplay.x+clamp(vPanel.y,.015,.985))*.125);
        diffuseColor.rgb=pow(texture2D(destinations,uvLED).rgb,vec3(2.2));
        light=1.25;
      } else if(kind>7.5){
        vec2 labelUV=vec2(vPanel.x,.3125+.125*clamp(vPanel.y,.02,.98));
        diffuseColor.rgb=pow(texture2D(destinations,labelUV).rgb,vec3(2.2));
      } else if(kind>2.5 && kind<4.5) light=2.7;
      else if(kind>6.5) light=.29;
    `,
        )
        .replace(
          "#include <emissivemap_fragment>",
          `
      #include <emissivemap_fragment>
      totalEmissiveRadiance+=diffuseColor.rgb*(light*(.14+railNight*.97)+railNight*.065);
    `,
        );
  };
  return mat;
}

function railStationMaterial(data, night, shadowNormal) {
  const base = citySurfaceMaterial(night, shadowNormal, true);
  const line = data.lines.find((l) => l.id === "2"),
    a = new THREE.Vector3(),
    b = new THREE.Vector3();
  const axes = [],
    origins = [];
  line.tracks[0].stops.forEach((stop, i) => {
    const p = railPoint(line.tracks[0].path, stop.s, a).clone();
    const q = railPoint(line.tracks[1].path, line.tracks[1].stops[i].s, b);
    origins.push(q.clone().lerp(p, 0.5));
    railPoint(line.tracks[0].path, stop.s + 2, a);
    railPoint(line.tracks[0].path, stop.s - 2, b);
    axes.push(new THREE.Vector2(a.x - b.x, a.z - b.z).normalize());
  });
  const compile = base.onBeforeCompile;
  const stationCount = origins.length;
  base.customProgramCacheKey = () => "station-platforms-" + stationCount;
  base.onBeforeCompile = (shader) => {
    compile(shader);
    shader.uniforms.railOrigins = { value: origins };
    shader.uniforms.railAxes = { value: axes };
    shader.fragmentShader =
      `uniform vec3 railOrigins[${stationCount}]; uniform vec2 railAxes[${stationCount}];\n` +
      shader.fragmentShader.replace(
        "#include <emissivemap_fragment>",
        `
      #include <emissivemap_fragment>
      for(int i=0;i<${stationCount};i++){
        vec3 delta=vModel-railOrigins[i];vec2 dir=railAxes[i];
        vec2 p=vec2(dot(delta.xz,dir),dot(delta.xz,vec2(-dir.y,dir.x)));
        if(abs(p.x)>58.||abs(p.y)>11.)continue;
        float lampAxis=abs(mod(p.x+54.2+3.9,7.8)-3.9);
        float spill=exp(-.08*lampAxis*lampAxis-.11*pow(abs(p.y)-5.8,2.));
        totalEmissiveRadiance+=uNight*spill*vec3(.19,.178,.141)*(.18+vColor.rgb);
        if(abs(delta.y-1.08)<.13 && abs(p.y)>3.35){
          vec2 tiles=p/vec2(1.20,.60),aa=min(fwidth(tiles),vec2(.5));
          vec2 d=min(fract(tiles),1.-fract(tiles));
          vec2 seam=smoothstep(vec2(.009)-aa*.4,vec2(.029)+aa*.4,d);
          float floorTone=fract(sin(dot(floor(tiles),vec2(8.71,13.49)))*12791.1);
          diffuseColor.rgb*=(.965+.065*floorTone)*(.78+.22*seam.x*seam.y);
          if(vColor.r-vColor.b>.29 && vColor.g>.24){
            vec2 rows=fract(p*9.0)-.5;
            float studs=(1.-smoothstep(.18,.30,length(rows)))*(1.-smoothstep(.18,.70,max(fwidth(p.x),fwidth(p.y))));
            diffuseColor.rgb*=.91+.25*studs;
          }
        }
        if(delta.y>5.3 && delta.y<6.15){
          float ridge=.5+.5*cos(p.x*23.);
          diffuseColor.rgb*=1.-.14*ridge*(1.-smoothstep(.06,.32,fwidth(p.x)));
        }
      }`,
      );
  };
  return base;
}

function railStationSigns(scene, signs) {
  const textures = new Map();
  for (const sign of signs) {
    const key = sign.name + (sign.direction || "");
    if (!textures.has(key)) {
      const canvas = document.createElement("canvas");
      canvas.width = 768;
      canvas.height = 160;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#e6e9de";
      ctx.fillRect(0, 0, 768, 160);
      ctx.fillStyle = "#186348";
      ctx.fillRect(0, 0, 145, 160);
      ctx.fillRect(145, 141, 623, 19);
      ctx.textAlign = "center";
      ctx.fillStyle = "#f8f9e9";
      ctx.font = "bold 106px Arial";
      ctx.fillText("2", 73, 113);
      ctx.textAlign = "left";
      ctx.fillStyle = "#263733";
      ctx.font = '600 74px "Noto Sans CJK SC",sans-serif';
      ctx.fillText(sign.name, 180, 85);
      ctx.font = "32px Arial,sans-serif";
      ctx.fillText(sign.en, 184, 125);
      if (sign.direction) {
        ctx.textAlign = "right";
        ctx.font = '500 35px "Noto Sans CJK SC",sans-serif';
        ctx.fillStyle = "#43604d";
        ctx.fillText(sign.direction + "方向", 736, 111);
      }
      const map = new THREE.CanvasTexture(canvas);
      map.encoding = THREE.sRGBEncoding;
      map.anisotropy = 4;
      textures.set(key, new THREE.MeshBasicMaterial({ map }));
    }
    const geom = new THREE.PlaneGeometry(sign.direction ? 2.28 : 4.8, sign.direction ? 0.57 : 1),
      axis = new THREE.Vector3(sign.dir[0], 0, -sign.dir[1]).normalize();
    const normal = new THREE.Vector3(-axis.z, 0, axis.x);
    for (const side of [-1, 1]) {
      const face = new THREE.Mesh(geom, textures.get(key));
      const p = sign.at;
      face.position.set(p[0], p[2], -p[1]).addScaledVector(normal, side * (sign.direction ? 0.081 : 0.032));
      face.rotation.y = Math.atan2(normal.x * side, normal.z * side);
      scene.add(face);
    }
  }
}

function cityRailTransit(scene, data, night, maps) {
  const surface = railCarMaterial(night, maps, data.westernEdge ?? data.mesh.lo[0]),
    services = [],
    meshes = [];
  const front = new THREE.Vector3(),
    rear = new THREE.Vector3(),
    fwd = new THREE.Vector3();
  const up = new THREE.Vector3(),
    right = new THREE.Vector3(),
    worldUp = new THREE.Vector3(0, 1, 0);
  const matrix = new THREE.Matrix4();
  for (const line of data.lines) {
    const spec = railSpecs[line.id];
    const schedules = line.tracks.map((track, k) => {
      const sign = k ? -1 : 1,
        timetable = railTimetable(track, sign, spec);
      const zero =
        line.id === "2"
          ? timetable.arrivals["黄花园"] + (k ? 3 : 40)
          : timetable.arrivals[k ? "上新街" : "大剧院"] + (k ? 62 : 46);
      const count = Math.ceil(timetable.duration / spec.headway);
      const exposed = track.covered ? [[track.visible[0][0], track.visible[1][1]]] : track.visible;
      const service = {
        id: line.id,
        spec,
        track,
        exposed,
        sign,
        timetable,
        zero,
        count,
        display: (line.id === "6" ? 2 : 0) + k,
      };
      services.push(service);
      return service;
    });
    const max = schedules.reduce((n, s) => n + s.count, 0);
    const buckets = {};
    for (const kind of ["head", "middle", "tail"]) {
      const capacity = kind === "middle" ? 4 * max : max,
        g = railCarGeometry(line.id, kind);
      const state = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 4), 4);
      state.setUsage(THREE.DynamicDrawUsage);
      g.setAttribute("railState", state);
      const mesh = new THREE.InstancedMesh(g, surface, capacity);
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      mesh.frustumCulled = false;
      mesh.receiveShadow = true;
      mesh.count = 0;
      scene.add(mesh);
      meshes.push(mesh);
      buckets[kind] = mesh;
    }
    for (const service of schedules) service.buckets = buckets;
  }
  railStationSigns(scene, data.signs);
  function pose(service, s, direction) {
    const reach = service.spec.bogie * 0.5 * direction;
    railPoint(service.track.path, s + reach, front);
    railPoint(service.track.path, s - reach, rear);
    fwd.subVectors(front, rear).normalize();
    right.crossVectors(fwd, worldUp).normalize();
    up.crossVectors(right, fwd);
    matrix.makeBasis(fwd, up, right);
    front.lerp(rear, 0.5);
    matrix.setPosition(front);
  }
  function mod(t, period) {
    return ((t % period) + period) % period;
  }
  function update(t) {
    meshes.forEach((m) => {
      m.count = 0;
    });
    for (const service of services) {
      const { spec, sign, timetable, exposed, buckets } = service;
      const first = mod(t + service.zero, spec.headway);
      for (let trip = 0; trip < service.count; trip++) {
        const state = timetable.sample(first + trip * spec.headway);
        if (!state) continue;
        for (let j = 0; j < 6; j++) {
          const s = state.s + (2.5 - j) * spec.pitch * sign,
            half = spec.pitch / 2 + 0.4;
          const visible = exposed.find((v) => s + half > v[0] && s - half < v[1]);
          if (!visible) continue;
          const facing = (j === 5 ? -1 : 1) * sign;
          const extent = visible.map((v) => (v - s) * facing);
          const bucket = buckets[j === 0 ? "head" : j === 5 ? "tail" : "middle"],
            idx = bucket.count++;
          pose(service, s, facing);
          bucket.setMatrixAt(idx, matrix);
          bucket.geometry.attributes.railState.setXYZW(
            idx,
            Math.min(...extent),
            Math.max(...extent),
            (j === 5 ? -1 : 1) * state.doors,
            service.display + j / 16,
          );
        }
      }
    }
    meshes.forEach((m) => {
      m.instanceMatrix.needsUpdate = true;
      m.geometry.attributes.railState.needsUpdate = true;
    });
  }
  const [west, east] = services.filter((s) => s.id === "2");
  // Change trains at a station. If the next service has yet to arrive, the
  // camera stays on the river side of the platforms until its departure.
  const headway = west.spec.headway,
    dwell = west.spec.dwell;
  function following(departure, earliest) {
    return departure + Math.ceil((earliest - departure) / headway) * headway;
  }
  const departureW = west.timetable.arrivals["黄花园"] + dwell - west.zero;
  const lizibaIndex = west.track.stops.findIndex(stop => stop.name === "李子坝");
  const world = ([east,north,height]) => new THREE.Vector3(east,height,-north);
  const lizibaOffset = world(lizibaRiverView.eye).sub(world(lizibaRiverView.at));
  const endIndex = west.track.stops.length - 1, endStop = west.track.stops[endIndex].name;
  const arrivalW = west.timetable.arrivals[endStop] - west.zero;
  const departureE = following(east.timetable.arrivals[endStop] + dwell - east.zero, arrivalW + 6);
  const arrivalE = departureE + east.timetable.arrivals["黄花园"] - east.timetable.arrivals[endStop] - dwell;
  const cycle = following(departureW, arrivalE + 6) - departureW;
  function platformFocus(index) {
    const stop = west.track.stops[index];
    pose(west, stop.s, 1);
    return {
      at: front.clone().addScaledVector(up, 2.8),
      offset: fwd.clone().multiplyScalar(-38).addScaledVector(right, 24).addScaledVector(up, 9.5),
    };
  }
  function leg(service, elapsed, first, duration, origin, destination) {
    const age = service.timetable.arrivals[first] + dwell + elapsed,
      state = service.timetable.sample(age);
    pose(service, state.s + service.spec.pitch * 2.5 * service.sign, service.sign);
    const view = {
      at: front.clone().addScaledVector(fwd, -8).addScaledVector(up, 1.9),
      offset: fwd
        .clone()
        .multiplyScalar(35)
        .addScaledVector(right, service.sign * 16.5)
        .addScaledVector(up, 7.6),
    };
    const ease = THREE.MathUtils.smoothstep(Math.min(elapsed, duration - elapsed), 0, 12);
    if (lizibaIndex >= 0) {
      // Watch the train enter the residential block from the river while the driver runs inside.
      const distance = Math.abs(state.s - service.track.stops[lizibaIndex].s);
      const exterior = 1 - THREE.MathUtils.smoothstep(distance, 54, 310);
      view.offset.lerp(lizibaOffset, exterior);
    }
    if (ease < 1) {
      const station = platformFocus(elapsed < duration / 2 ? origin : destination);
      view.at.lerp(station.at, 1 - ease);
      view.offset.lerp(station.offset, 1 - ease);
    }
    return view;
  }
  function focus(t) {
    const time = departureW + mod(t - departureW, cycle);
    if (time < arrivalW) return leg(west, time - departureW, "黄花园", arrivalW - departureW, 0, endIndex);
    if (time < departureE) return platformFocus(endIndex);
    if (time < arrivalE) return leg(east, time - departureE, endStop, arrivalE - departureE, endIndex, 0);
    return platformFocus(0);
  }
  function photoDelay(now) {
    const arrival = east.timetable.arrivals["李子坝"];
    return arrival === undefined ? 0 : mod(arrival + dwell + 9.8 - east.zero - now, headway);
  }
  return { update, focus, photoDelay };
}
