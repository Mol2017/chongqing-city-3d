// Planar reflection of the actual skyline, mixed with the two terrain-derived river colours.
function makeRiver(geometry, level, night, waterTime) {
  geometry.translate(0, -level, 0).rotateX(Math.PI / 2);
  var river = new THREE.Reflector(geometry, {
    textureWidth: 768, textureHeight: 432, clipBias: 0.0002,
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
        void main() {
          vec2 p=vWorld.xz;
          float dist=length(cameraPosition-vWorld);
          float a=noise(p*vec2(.043,.21)+vec2(uTime*.12,-uTime*.18));
          float b=noise(p*vec2(.11,.54)+vec2(-uTime*.22,uTime*.21));
          float waves=mix(a,b,.32)-.5;
          float horizon=1.-abs(normalize(cameraPosition-vWorld).y);
          vec2 uv=vMirror.xy/vMirror.w;
          float amp=mix(.004,.019,horizon)*exp(-dist/11000.);
          uv+=vec2(waves*amp, (a-.5)*amp*.68);
          vec3 reflection=texture2D(tDiffuse,clamp(uv,.002,.998)).rgb;
          vec3 riverTint=pow(max(vTint,vec3(0.)),vec3(.4545))*(.96+waves*.095);
          vec3 day=mix(riverTint, reflection, .10+.23*pow(horizon,3.));
          vec3 deep=vec3(.029,.062,.094)+.024*riverTint;
          vec3 dark=mix(deep,reflection,.26+.29*horizon);
          gl_FragColor=vec4(mix(day,dark,uNight),1.);
        }`
    }
  });
  river.material.vertexColors = true;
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
