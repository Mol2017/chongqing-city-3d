// Planar reflection of the actual skyline, mixed with the two terrain-derived river colours.
function makeRiver(geometry, level, night, waterTime) {
  geometry.translate(0, -level, 0).rotateX(Math.PI / 2);
  var river = new THREE.Reflector(geometry, {
    textureWidth: 896, textureHeight: 504, clipBias: 0.0002,
    shader: {
      uniforms: { color: {value: null}, tDiffuse: {value: null}, textureMatrix: {value: null},
                  uNight: {value: 0}, uTime: {value: 0} },
      vertexShader: `
        uniform mat4 textureMatrix;
        varying vec3 vTint, vWorld;
        varying vec4 vMirror;
        void main() {
          vTint = color;
          vWorld = (modelMatrix * vec4(position, 1.)).xyz;
          vMirror = textureMatrix * vec4(position, 1.);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
        }`,
      fragmentShader: `
        uniform sampler2D tDiffuse;
        uniform float uTime, uNight;
        varying vec3 vTint, vWorld;
        varying vec4 vMirror;
        float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
        float noise(vec2 p) {
          vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
          return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
        }
        vec3 reflected(vec2 uv) {
          // The Reflector target uses the renderer's sRGB output encoding. Mix in linear light.
          return pow(texture2D(tDiffuse,clamp(uv,.002,.998)).rgb,vec3(2.2));
        }
        void main() {
          vec2 xy=vWorld.xz;
          vec2 p=mat2(.89,.456,-.456,.89)*xy;
          float grazing=1.-abs(normalize(cameraPosition-vWorld).y);
          // From a low camera a distant pixel spans many metres of river. Suppress
          // each unresolved octave to keep the far bank's reflections continuous.
          vec2 footprint=fwidth(p);
          float wide=1.-smoothstep(.35,1.65,max(footprint.x*.018,footprint.y*.042));
          float medium=1.-smoothstep(.27,1.35,max(footprint.x*.044,footprint.y*.25));
          float fine=1.-smoothstep(.22,1.20,max(footprint.x*.13,footprint.y*.68));
          vec2 drift=vec2(.17,-.12)*uTime;
          float swell=wide*(noise(p*vec2(.018,.042)+drift*.34)-.5);
          float ripples=medium*(noise(p*vec2(.044,.25)+drift)-.5);
          float capillary=fine*(noise(p*vec2(.13,.68)-drift*1.3)-.5);
          vec2 slope=vec2(.63*ripples+.37*swell,.46*ripples+.38*swell+.36*capillary);
          vec2 uv=vMirror.xy/vMirror.w;
          uv+=slope*vec2(.005+.018*grazing,.014+.065*grazing);
          vec3 centre=reflected(uv);
          vec3 tint=max(vTint,vec3(0.));
          vec3 day=mix(tint*(.94+.12*ripples),centre,.11+.23*pow(grazing,3.));
          if (uNight < .5) {
            gl_FragColor=vec4(pow(day,vec3(1./2.2)),1.);
            return;
          }
          // Integrate a narrow vertical footprint in reflected camera space. Bright
          // windows and quay lamps make broken streaks in their own reflection paths.
          vec2 spread=vec2((swell+.35*capillary)*.006,.013+.051*grazing);
          vec3 lobe=.24*centre;
          lobe+=.20*(reflected(uv+spread*.24)+reflected(uv-spread*.24));
          lobe+=.12*(reflected(uv+spread*.64)+reflected(uv-spread*.64));
          lobe+=.06*(reflected(uv+spread*1.12)+reflected(uv-spread*1.12));
          float bright=smoothstep(.018,.20,dot(lobe,vec3(.28,.57,.15)));
          float glitter=mix(1.,clamp(.93+1.1*ripples+.58*capillary,.49,1.42),bright);
          vec3 deep=vec3(.0017,.0033,.0054)+.012*tint;
          vec3 dark=deep+lobe*(.28+.44*grazing)*glitter;
          gl_FragColor=vec4(pow(dark,vec3(1./2.2)),1.);
        }`
    }
  });
  river.material.vertexColors = true;
  river.material.extensions.derivatives = true;
  river.material.uniforms.uNight = night;
  river.material.uniforms.uTime = waterTime;
  river.rotation.x = -Math.PI / 2;
  river.position.y = level;
  // Camera and reflection matrices are updated as a pair. Reuse the texture between updates.
  var drawReflection = river.onBeforeRender, last = -Infinity, previousNight = -1;
  river.onBeforeRender = function(renderer, scene, camera) {
    var now = performance.now();
    if (now-last >= 150 || previousNight !== night.value) {
      drawReflection.call(river, renderer, scene, camera);
      last = now; previousNight = night.value;
    }
  };
  return river;
}
