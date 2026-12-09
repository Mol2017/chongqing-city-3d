/* Two cars on one reciprocating haul, measured along the same rope as the visible steelwork. */
function cablewayService(route) {
  const path = route.path,
    length = path[path.length - 1][0];
  const half = route.dwell + route.travel,
    ramp = route.ramp;
  const forward = new THREE.Vector3(route.direction[0], 0, -route.direction[1]);
  const left = new THREE.Vector3(-route.direction[1], 0, -route.direction[0]);
  const pitchAxis = forward.clone().cross(new THREE.Vector3(0, 1, 0));
  const cars = [];

  function sample(distance, out) {
    let lo = 0,
      hi = path.length - 1;
    while (hi - lo > 1) {
      const mid = (hi + lo) >> 1;
      if (path[mid][0] < distance) lo = mid;
      else hi = mid;
    }
    const a = path[lo],
      b = path[hi];
    const f = THREE.MathUtils.clamp((distance - a[0]) / (b[0] - a[0]), 0, 1);
    return out.set(a[1] + (b[1] - a[1]) * f, a[3] + (b[3] - a[3]) * f, -a[2] - (b[2] - a[2]) * f);
  }

  function service(time) {
    // The established t=30 city photograph catches the two cars passing in midspan.
    const clock = THREE.MathUtils.euclideanModulo(time + route.dwell + route.travel / 2 - 30, 2 * half);
    const leg = clock % half,
      t = Math.max(0, leg - route.dwell);
    const remaining = route.travel - t,
      run = route.travel - ramp;
    let fraction = t < ramp ? (t * t) / (2 * ramp * run) : (t - ramp / 2) / run;
    if (remaining < ramp) fraction = 1 - (remaining * remaining) / (2 * ramp * run);
    const door = THREE.MathUtils.smoothstep(Math.min(leg - 1.1, route.dwell - leg - 1.1), 0, 1.8);
    return { distance: (clock < half ? fraction : 1 - fraction) * length, door: door };
  }

  const ahead = new THREE.Vector3(),
    behind = new THREE.Vector3();
  function update(time) {
    const state = service(time);
    cars.forEach((car) => {
      const j = car.joint,
        d = j.lateral > 0 ? state.distance : length - state.distance;
      sample(d, car.pivot.position).addScaledVector(left, j.lateral);
      sample(d - 1.38, behind);
      sample(d + 1.38, ahead);
      const pitch = Math.atan2(ahead.y - behind.y, Math.hypot(ahead.x - behind.x, ahead.z - behind.z));
      car.parts.forEach((p) => {
        if (p.role === "bogie") p.pivot.quaternion.setFromAxisAngle(pitchAxis, pitch - j.restPitch);
        if (p.role === "door") p.pivot.position.copy(forward).multiplyScalar(state.door * p.travel);
      });
    });
    return THREE.MathUtils.smoothstep(Math.min(state.distance, length - state.distance), 14, 95);
  }
  function focus(time) {
    const first = cars[0];
    const point = sample(service(time).distance, new THREE.Vector3()).addScaledVector(
      left,
      first.joint.lateral,
    );
    point.y -= 3.22;
    return point;
  }
  function approachAngle(time) {
    // Face the open side of the south station before the car goes under its roof.
    return 2.58 * THREE.MathUtils.smoothstep(service(time).distance, length - 125, length - 24);
  }
  return {
    add: (joint, pivot, parts) => cars.push({ joint, pivot, parts }),
    update,
    focus,
    approachAngle,
  };
}

// Light is evaluated in the moving cabin. The doors and pitching carriage use
// their actual transforms; neither the light nor its spill stays behind on the rope.
function cableBodyMaterial(night, shadowNormal, route, anchor) {
  const rig = route.lighting;
  const mat = new THREE.MeshStandardMaterial({
    vertexColors: true, flatShading: true, side: THREE.DoubleSide, roughness: .78,
  });
  mat.onBeforeCompile = shader => {
    shadowNormal(shader);
    const vec2 = a => new THREE.Vector2(...a);
    Object.assign(shader.uniforms, {
      uCableNight: night, uCableAnchor: {value: anchor}, uFloorDrop: {value: rig.floorDrop},
      uDirection: {value: vec2([route.direction[0], -route.direction[1]])},
      uHalfSize: {value: vec2(rig.halfSize)}, uBelts: {value: vec2(rig.belts)},
      uPosts: {value: vec2(rig.posts)}, uCeiling: {value: new THREE.Vector3(...rig.ceiling)},
      uLens: {value: [197, 199, 201, 202].map(code => new THREE.Vector3(...rig.emission[code]))},
    });
    const varyings = "varying vec3 vCabin; varying float vFixture;\n";
    shader.vertexShader = varyings + `attribute float glow; uniform vec2 uDirection;
      uniform vec3 uCableAnchor; uniform float uFloorDrop;\n` + shader.vertexShader.replace(
      "#include <begin_vertex>", `#include <begin_vertex>
      vec3 delta=(modelMatrix*vec4(transformed,1.)).xyz-uCableAnchor;
      vCabin=vec3(dot(delta.xz,uDirection),delta.y+uFloorDrop,dot(delta.xz,vec2(-uDirection.y,uDirection.x)));
      vFixture=glow;`);
    shader.fragmentShader = varyings + `
      uniform float uCableNight;
      uniform vec2 uHalfSize, uBelts, uPosts;
      uniform vec3 uCeiling, uLens[4];
      float ceilingLight(vec3 p, vec3 n, float side) {
        vec3 ray=vec3(clamp(p.x,-uCeiling.x,uCeiling.x),uCeiling.z,side*uCeiling.y)-p;
        float d2=max(.002,dot(ray,ray));
        return (.14+.86*max(0.,dot(n,ray*inversesqrt(d2))))/(.62+.45*d2);
      }
      vec3 cabinLight(float code, vec3 base, vec3 p, vec3 n) {
        if (code==197.) return 2.55*uLens[0]; // warm-white outlines
        if (code==199.) return 1.20*uLens[1]; // amber top caps
        if (code==201.) return .88*uLens[2];  // red skirt corners
        if (code==202.) return 2.05*uLens[3]; // cabin ceiling and inner valance
        if (code==204.) return 1.35*base;     // small end markers
        if (code==200.) {
          float direct=ceilingLight(p,n,-1.)+ceilingLight(p,n,1.);
          float bounce=.24+.11*smoothstep(0.,uCeiling.z,p.y);
          return base*uLens[3]*(1.25*direct+bounce);
        }
        vec2 edge=abs(p.xz)-uHalfSize;
        float rim=abs(length(max(edge,0.))+min(max(edge.x,edge.y),0.));
        float rail=length(vec2(rim,min(abs(p.y-uBelts.x),abs(p.y-uBelts.y))));
        float post=min(length(vec2(abs(p.x)-uPosts.x,edge.y)),length(vec2(edge.x,abs(p.z)-uPosts.y)));
        post=length(vec2(post,max(max(uBelts.x-p.y,p.y-uBelts.y),0.)));
        float wash=.67*exp(-4.8*rail)+.42*exp(-6.*post);
        float corner=length(vec3(max(vec2(0.),-edge-.16),p.y-uBelts.x));
        vec3 spill=uLens[0]*wash+.24*uLens[2]*exp(-7.*corner);
        return base*(vec3(.10,.094,.092)+spill)*(code==196. ? .76 : 1.);
      }\n` + shader.fragmentShader.replace("#include <emissivemap_fragment>", `
        #include <emissivemap_fragment>
        if (uCableNight>.5) {
          vec3 n=cross(dFdx(vCabin),dFdy(vCabin));
          n*=inversesqrt(max(dot(n,n),1.e-16));
          totalEmissiveRadiance+=cabinLight(floor(255.*vFixture+.5),diffuseColor.rgb,vCabin,n);
        }`);
  };
  return mat;
}

// Six photographed directions from the model at midspan, ordered +X,-X,+Z,-Z,+Y,-Y.
// Keeping them in two small atlases avoids rendering the city again for every pane.
const citySkyAtlasUV = `vec2 citySkyAtlasUV(vec3 r) {
        vec3 a=abs(r); float face; vec2 p;
        if(a.x>=a.y && a.x>=a.z) {face=r.x>0.?0.:1.;p=vec2(sign(r.x)*r.z,r.y)/a.x;}
        else if(a.z>=a.y) {face=r.z>0.?2.:3.;p=vec2(-sign(r.z)*r.x,r.y)/a.z;}
        else {face=r.y>0.?4.:5.;p=vec2(-r.x,-sign(r.y)*r.z)/a.y;}
        p=clamp(.5+.5*p,vec2(.002),vec2(.998));return vec2((face+p.x)/6.,p.y);
      }`;

function cableGlass(night, maps) {
  const material = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false });
  material.userData.openSpan = { value: 1 };
  material.onBeforeCompile = function (shader) {
    shader.uniforms.uCableNight = night;
    shader.uniforms.uOpenSpan = material.userData.openSpan;
    shader.uniforms.uSpanDay = { value: maps[0] };
    shader.uniforms.uSpanNight = { value: maps[1] };
    shader.vertexShader =
      "varying vec3 vPaneWorld; varying vec3 vPaneN;\n" +
      shader.vertexShader.replace(
        "#include <project_vertex>",
        "#include <project_vertex>\n vPaneWorld=(modelMatrix*vec4(transformed,1.)).xyz; vPaneN=mat3(modelMatrix)*normal;",
      );
    shader.fragmentShader =
      `uniform float uCableNight; uniform float uOpenSpan;
      uniform sampler2D uSpanDay; uniform sampler2D uSpanNight;
      varying vec3 vPaneWorld; varying vec3 vPaneN;
      ${citySkyAtlasUV}\n` +
      shader.fragmentShader.replace(
        "#include <color_fragment>",
        `
        #include <color_fragment>
        vec3 n=normalize(vPaneN), eye=normalize(cameraPosition-vPaneWorld);
        float fresnel=pow(1.-clamp(abs(dot(n,eye)),0.,1.),2.0);
        vec2 uv=citySkyAtlasUV(reflect(-eye,n));
        vec3 image=uCableNight>.5?texture2D(uSpanNight,uv).rgb:texture2D(uSpanDay,uv).rgb;
        vec3 neutral=mix(vec3(.16,.26,.28),vec3(.045,.071,.083),uCableNight);
        diffuseColor.rgb=mix(neutral,pow(image,vec3(2.2))*vec3(.84,.98,1.02),.89*uOpenSpan);
        diffuseColor.a=mix(.26+.47*fresnel,.13+.39*fresnel,uCableNight);`,
      );
  };
  return material;
}

function modelLettering(sign) {
  const canvas = document.createElement("canvas");
  canvas.width = sign.vertical ? Math.round(1024 * sign.width / sign.height) : 1024;
  canvas.height = sign.vertical ? 1024 : Math.max(64, Math.round(1024 * sign.height / sign.width));
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = sign.ink;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const family = sign.typeface === "serif" ? '"Noto Serif CJK SC","SimSun",serif' : '"Noto Sans CJK SC","Microsoft YaHei",sans-serif';
  const glyphs = Array.from(sign.text);
  const cell = sign.vertical ? canvas.height / glyphs.length : canvas.height;
  ctx.font = "600 " + Math.floor(cell * .9) + "px " + family;
  if (sign.vertical) {
    glyphs.forEach((glyph, i) => ctx.fillText(glyph, canvas.width / 2, cell * (i + .49), canvas.width * .95));
  } else {
    ctx.fillText(sign.text, canvas.width / 2, canvas.height * .49, canvas.width * .97);
  }
  const map = new THREE.CanvasTexture(canvas);
  map.encoding = THREE.sRGBEncoding;
  map.anisotropy = 4;
  const mat = new THREE.MeshStandardMaterial({
    map,
    alphaTest: 0.32,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -3,
    roughness: 0.86,
    emissive: 0xffffff,
    emissiveMap: map,
    emissiveIntensity: sign.inkGlow ?? 0.3,
  });
  const face = new THREE.Mesh(new THREE.PlaneGeometry(sign.width, sign.height), mat);
  face.rotation.y = Math.atan2(sign.normal[0], -sign.normal[1]);
  face.position.set(sign.at[0], sign.at[2], -sign.at[1]);
  face.userData.inscription = true;
  return face;
}
