// R stores distance to the finished waterline. G stores the grade of the bank at that contact.
const riverEdgeGLSL = `
  uniform sampler2D uEdgeMap;
  uniform vec4 uEdgeRegion;
  uniform float uEdgeReach;
  vec2 riverBedEdge(vec2 en) {
    if (uEdgeRegion.z <= 0.) return vec2(uEdgeReach, .7);
    vec2 uv=(en-uEdgeRegion.xy)/uEdgeRegion.zw;
    if (min(uv.x,uv.y)<0. || max(uv.x,uv.y)>1.) return vec2(uEdgeReach, .7);
    return texture2D(uEdgeMap,uv).rg*vec2(uEdgeReach,1.5);
  }
`;

// Planar reflection of the actual skyline, mixed with the two terrain-derived river colours.
function makeRiver(geometry, level, night, waterTime, lightArea, maps, traffic, islandWater, shallowMap, shoreField) {
  geometry.translate(0, -level, 0).rotateX(Math.PI / 2);
  var river = new THREE.Reflector(geometry, {
    textureWidth: 896, textureHeight: 504, clipBias: 0.0002,
    shader: {
      uniforms: { color: {value: null}, tDiffuse: {value: null}, textureMatrix: {value: null},
                  uNight: {value: 0}, uTime: {value: 0}, uShore: {value:null}, uLampHead: {value:null}, uRegion: {value:null},
                  uWakeBounds: {value:null}, uWakeTrail: {value:null}, uIslets:{value:null},
                  uIsletRects:{value:null}, uBeacon:{value:null} },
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
        uniform sampler2D tDiffuse, uShore, uLampHead, uIslets;
        uniform vec4 uRegion, uWakeBounds[5];
        uniform vec4 uIsletRects[5];
        uniform vec3 uBeacon;
        ${riverEdgeGLSL}
        uniform vec2 uWakeTrail[30];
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
        float wash(vec2 p, float pixel) {
          float largest=0.;
          for (int i=0; i<5; i++) {
            vec4 boat=uWakeBounds[i];
            if (boat.z < 1. || distance(p,boat.xy) > boat.z*1.38) continue;
            float best=1.e8, along=0., side=0.;
            for (int j=0; j<5; j++) {
              vec2 a=uWakeTrail[6*i+j], v=uWakeTrail[6*i+j+1]-a;
              float u=dot(p-a,v)/max(.01,dot(v,v));
              vec2 delta=p-a-clamp(u,0.,1.)*v;
              float d2=dot(delta,delta);
              if (d2<best) {
                best=d2;
                along=(float(j)+u)*boat.z/5.;
                side=sqrt(d2);
              }
            }
            if (along<=0. || along>=boat.z) continue;
            float age=along/boat.z;
            float spread=boat.w*.39+along*.215, soft=1.0+.9*age+min(pixel,3.)*.5;
            float ridge=exp(-pow((side-spread)/soft,2.));
            float echo=.45*exp(-pow((side-spread*.72)/(soft*1.22),2.));
            float churn=.65*exp(-side*side/(12.+.10*along*along)-4.8*age);
            float broken=.28+.72*noise(p*.28+vec2(uTime*.32,0.));
            largest=max(largest,(ridge+echo+churn)*broken*smoothstep(0.,4.,along)*(1.-smoothstep(.48,1.,age)));
          }
          return largest;
        }
        vec2 islandEdge(vec2 en) {
          for (int i=0;i<5;i++) {
            vec4 r=uIsletRects[i];
            if (r.z<=0.) continue;
            vec2 uv=(en-r.xy)/r.zw;
            if (min(uv.x,uv.y)<=0. || max(uv.x,uv.y)>=1.) continue;
            vec2 tile=vec2(mod(float(i),3.),floor(float(i)/3.));
            return texture2D(uIslets,(tile+clamp(uv,.003,.997))/vec2(3.,2.)).rg;
          }
          return vec2(1.,.5);
        }
        float navGlint(vec2 en, vec2 eye, float eyeHeight, float facet) {
          if (uBeacon.z<=0. || distance(en,uBeacon.xy)>85.) return 0.;
          vec2 delta=eye-uBeacon.xy;
          float range=length(delta);
          vec2 axis=delta/max(.01,range);
          float reach=range*uBeacon.z/(max(.1,eyeHeight)+uBeacon.z);
          vec2 arm=en-uBeacon.xy;
          float side=dot(arm,vec2(-axis.y,axis.x)), along=dot(arm,axis);
          float spread=.24+.012*reach;
          float phase=along*17.+side*3.7+2.8*sin(side*2.3+along*1.2)+2.1*facet-3.6*uTime;
          // Only short crests catch the lantern. At a distance integrate their average coverage.
          float crest=mix(smoothstep(.35,.95,cos(phase)),.26,smoothstep(.75,3.1,fwidth(phase)));
          vec2 offset=vec2(side/spread,(along-reach)/(2.1+.18*reach));
          return exp(-dot(offset,offset))
                 *smoothstep(0.,4.,along)*(1.-smoothstep(58.,85.,length(arm)))*facet*(.04+.96*crest);
        }
        void main() {
          vec2 xy=vWorld.xz;
          vec2 en=vec2(xy.x,-xy.y);
          float washAmount=wash(en,max(fwidth(en.x),fwidth(en.y)));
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
          // Short, crossing wave trains break the metre-scale swell into small glints.
          // Filter their mean out once a pixel covers more than one capillary wave.
          vec2 chop=mat2(.76,-.65,.65,.76)*xy;
          chop+=vec2(noise(p*.043+drift*.2),noise(xy*.058-drift*.17))*3.8;
          vec2 microFoot=fwidth(chop);
          float resolve=1.-smoothstep(.22,1.2,max(microFoot.x*.54,microFoot.y*.94));
          float skin=resolve*(noise(chop*vec2(.54,.94)+drift*1.34)-.5);
          vec2 crossWave=mat2(.58,.81,-.81,.58)*chop;
          float grain=(1.-smoothstep(.28,1.28,max(fwidth(crossWave.x)*1.12,fwidth(crossWave.y)*1.85)))*
                      (noise(crossWave*vec2(1.12,1.85)-drift*2.1)-.5);
          vec2 shelf=islandEdge(en);
          vec2 bed=riverBedEdge(en);
          float islet=1.-smoothstep(.72,1.,shelf.x);
          float edgeMetres=min(bed.x,shelf.x*32.);
          float bank=1.-smoothstep(2.,26.,edgeMetres);
          float shoal=(1.-smoothstep(.22,1.03,bed.y))*(1.-islet);
          float lee=mix(.18+.42*shoal,shelf.y,islet);
          float contact=0.;
          if (bank>.001) {
            // Small wavelets curl around the actual coastline; the downstream side is sheltered.
            float phase=edgeMetres*1.55-uTime*1.7+2.9*noise(en*.16+drift*.28)+1.6*swell;
            float filtered=1.-smoothstep(.72,3.,fwidth(edgeMetres)*1.55);
            contact=(.5+.5*cos(phase))*filtered*(1.-smoothstep(.4,8.5,edgeMetres))
                    *(.24+.76*noise(en*.21+uTime*.05))*(1.-.48*lee);
          }
          vec2 slope=vec2(.48*ripples+.36*swell+.23*skin,.39*ripples+.33*swell+.33*capillary+.20*grain);
          slope*=1.-bank*(.10+.42*lee);

          vec2 uv=vMirror.xy/vMirror.w;
          uv+=slope*vec2(.005+.018*grazing,.014+.065*grazing);
          vec3 centre=reflected(uv);
          vec3 tint=max(vTint,vec3(0.));
          vec3 day=mix(tint*(.94+.12*ripples),centre,.11+.23*pow(grazing,3.));
          day*=1.+.11*skin+.06*grain;
          // Sediment is visible through the first metres of shallow water. A wall
          // reflects almost to its foot, while a gravel bank attenuates the mirror.
          float bedPatch=.74+.26*noise(en*.12+1.9*noise(en*.032));
          float shallowness=shoal*(1.-smoothstep(1.,18.,edgeMetres))*bedPatch;
          vec3 silt=mix(tint,vec3(.285,.240,.168),.64);
          day=mix(day,vec3(.27,.29,.22),bank*.17);
          day=mix(day,silt,.47*shallowness*(1.-.52*grazing));
          day+=contact*vec3(.12,.13,.105);
          day=mix(day,vec3(.43,.48,.45),min(.65,washAmount*.59));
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
          // The atlas is anchored to the real lamp heads. Break their near-bank pools
          // with metre-scale ripples, leaving long reflected skyline streaks independent.
          vec2 shoreUV=(en + vec2(ripples*2.8,swell*1.6)-uRegion.xy)/uRegion.zw;
          vec3 energy=texture2D(uShore,clamp(shoreUV,0.,1.)).rgb;
          energy*=energy;
          float facet=clamp(.73+.46*ripples+.67*capillary+1.68*skin+1.07*grain,.10,1.77);
          dark+=(energy.r*vec3(.084,.045,.021)+energy.g*vec3(.075,.053,.033))*(.40+.55*facet);
          // A point light glints on facets whose normal bisects the light and view rays.
          // This makes the bright part of the reflection move as the observer walks the bank.
          if (energy.b > .0001) {
            vec3 head=texture2D(uLampHead,clamp((en-uRegion.xy)/uRegion.zw,0.,1.)).rgb*255.;
            vec3 lightDir=normalize(vec3(head.r-127.5,max(.4,head.b/3.),127.5-head.g));
            vec3 halfRay=lightDir+normalize(cameraPosition-vWorld);
            vec2 tilt=halfRay.xz/max(.035,halfRay.y);
            vec2 microNormal=vec2(.20*ripples+.35*skin+.14*grain,.28*capillary+.20*skin-.25*grain);
            vec2 mismatch=tilt-microNormal;
            float rough=dot(mismatch,mismatch);
            float sparkle=.21+1.64*facet*facet;
            float spec=(.40*exp(-rough*3.)+.96*exp(-rough*23.))*sparkle;
            dark+=energy.b*spec*mix(vec3(.74,.41,.16),vec3(.69,.51,.34),energy.g/max(.001,energy.r+energy.g));
          }
          dark*=1.-shallowness*.11;
          vec3 crestLight=mix(vec3(.0016,.0023,.0031),vec3(.008,.011,.012),islet);
          crestLight+=energy.r*vec3(.11,.073,.039)+energy.g*vec3(.095,.079,.057);
          dark+=contact*(crestLight+.20*lobe);
          dark+=vec3(.007,.145,.032)*navGlint(en,vec2(cameraPosition.x,-cameraPosition.z),
                       cameraPosition.y-vWorld.y,clamp(.30+2.1*skin+1.4*grain+.75*ripples,.02,1.24));
          dark+=washAmount*(vec3(.020,.027,.029)+.27*lobe+energy.r*vec3(.10,.061,.025));
          gl_FragColor=vec4(pow(dark,vec3(1./2.2)),1.);
        }`
    }
  });
  river.material.vertexColors = true;
  river.material.extensions.derivatives = true;
  river.material.uniforms.uEdgeMap = shoreField.map;
  river.material.uniforms.uEdgeRegion = shoreField.region;
  river.material.uniforms.uEdgeReach = shoreField.reach;
  river.material.uniforms.uNight = night;
  river.material.uniforms.uTime = waterTime;
  function atlas(texture, filter) {
    if (!texture) {
      texture = new THREE.DataTexture(new Uint8Array([0,0,0,255]),1,1);
      texture.needsUpdate = true;
    }
    // PNG row zero is the south side of the projected grid.
    texture.flipY = false;
    texture.minFilter = texture.magFilter = filter;
    texture.generateMipmaps = false;
    return texture;
  }
  river.material.uniforms.uShore.value = atlas(maps[0],THREE.LinearFilter);
  river.material.uniforms.uLampHead.value = atlas(maps[1],THREE.NearestFilter);
  river.material.uniforms.uIslets.value = atlas(shallowMap,THREE.LinearFilter);
  river.material.uniforms.uIsletRects.value = Array.from({length:5}, (_,i) =>
    new THREE.Vector4(...(islandWater && islandWater.rects[i] || [0,0,0,0])));
  const beacon=islandWater && islandWater.beacon;
  river.material.uniforms.uBeacon.value = beacon ? new THREE.Vector3(beacon[0],beacon[1],beacon[2]-level) : new THREE.Vector3();
  river.material.uniforms.uRegion.value = lightArea ?
    new THREE.Vector4(...lightArea.origin,...lightArea.size) : new THREE.Vector4(0,0,1,1);
  river.material.uniforms.uWakeBounds.value = traffic.bounds;
  river.material.uniforms.uWakeTrail.value = traffic.trail;
  river.rotation.x = -Math.PI / 2;
  river.position.y = level;
  // Camera and reflection matrices are updated as a pair. Reuse the texture between updates.
  var drawReflection = river.onBeforeRender, last = -Infinity, previousNight = -1;
  river.onBeforeRender = function(renderer, scene, camera) {
    var now = performance.now();
    if (camera.userData.bakeReflection || now-last >= 150 || previousNight !== night.value) {
      drawReflection.call(river, renderer, scene, camera);
      last = now; previousNight = night.value;
    }
  };
  return river;
}
