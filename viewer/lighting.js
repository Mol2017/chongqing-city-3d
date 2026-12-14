// Compact per-building coordinates survive district batching. One draw can contain
// many different floor heights, occupancies and facade types.
function facadeCoordinates(building, positions, surfaces) {
  var use = building.arch || "";
  var housing = /residential|tenement|slab_block/.test(use);
  var hotel = use === "hotel_tower" || building.id === "w412742035";
  var office = use === "office_tower" || (!use && !building.structure && building.h > 80);
  var shop = /commercial|shop|mall/.test(use);
  var type = housing ? 1 : hotel ? 3 : office ? 2 : shop ? 4 : 5;
  var hash = 2166136261;
  for (var j = 0; j < building.id.length; j++) hash = Math.imul(hash ^ building.id.charCodeAt(j), 16777619);
  var seed = (hash >>> 0) % 4093;
  // Keep neighbouring buildings in a common palette. Custom landmarks have
  // their own finish codes, and never receive generic residential detailing.
  let finish = 0;
  if (housing && building.stage === "base" && !building.detailed) {
    const block = Math.abs(13*Math.floor(building.o[0]/155) + 7*Math.floor(building.o[1]/155));
    finish = use === "tenement" ? 1 + (block % 2) : 3 + ((block + (seed%5 === 0 ? 1 : 0)) % 3);
  }
  var floors = Math.max(1, Math.min(255, building.lv || 1));
  var height = building.source_height || building.h;
  var levels = building.facadeLevels || [0,4.5];
  var pitch = Math.max(2.8, Math.min(4.8, (height - levels[0] - levels[1]) / Math.max(1, floors - 1)));
  var data = new Uint16Array(positions.length);
  for (var i = 0; i < positions.length; i += 3) {
    var relative = Math.max(0, positions[i+1] - building.o[2] - levels[0]);
    var floor = relative <= levels[1] ? relative/levels[1] : 1 + (relative-levels[1])/pitch;
    data[i] = seed; data[i+1] = 256*(type + (building.structure ? 8 : 0) + 16*finish) + floors;
    data[i+2] = Math.min(65535, Math.round(floor*256));
  }
  if (building.deckLine && surfaces) {
    // On the concrete faces the third coordinate measures metres below the graded deck.
    const [a,b] = building.deckLine;
    const dx = b[0]-a[0], dy = b[1]-a[1], slope = (b[2]-a[2])/(dx*dx+dy*dy);
    for (let v=0; v<surfaces.length; v++) {
      const code = surfaces[v];
      if (code!==135 && code!==136) continue;
      const i=v*3, along=(positions[i]-a[0])*dx+(-positions[i+2]-a[1])*dy;
      const depth=a[2]+along*slope-positions[i+1];
      data[i+2]=Math.round(256*Math.min(255,Math.max(0,depth)));
    }
  }
  return new THREE.BufferAttribute(data, 3);
}

function citySurfaceMaterial(night, shadowNormal, ground, fixtures, riverDatum, downlights, carving, windowBays) {
  var mat = new THREE.MeshStandardMaterial({
    vertexColors: true, flatShading: true, roughness: ground ? 1 : .78, side: THREE.DoubleSide
  });
  const foreshore = ground === "foreshore";
  const bank = ground === "bank" || foreshore;
  const plaza = ground === "jiefangbei";
  const quayWalk = ground === "quayWalk";
  const landing = ground === "qiansimen";
  const landingLamps = landing ? (fixtures || []).map(p => new THREE.Vector4(p[0],p[2],-p[1],p[3])) : [];
  const pavedSite = landing || plaza || ground === "theatre" || ground === "square" || quayWalk;
  const screens = plaza ? (fixtures || []) : [];
  var lights = (ground ? [] : fixtures || []).map(p => new THREE.Vector4(p[0],p[2],-p[1],p[3]));
  mat.customProgramCacheKey = function () { return ground ? "ground-" + ground + (carving ? "-carved" : "") + (plaza ? "-"+screens.length : "") + (landing ? "-"+landingLamps.length : "") : "building-surface-" + lights.length + (downlights ? "-downlit" : "") + (windowBays ? "-window-bays" : ""); };
  let inscription;
  if (carving) {
    const canvas=document.createElement("canvas"); canvas.width=640; canvas.height=144;
    const ctx=canvas.getContext("2d"); ctx.fillStyle="#000"; ctx.fillRect(0,0,640,144); ctx.fillStyle="#fff";
    ctx.textAlign="center"; ctx.textBaseline="middle"; ctx.font='600 111px "Noto Serif CJK SC","SimSun",serif';
    Array.from(carving.text).forEach((glyph,i) => ctx.fillText(glyph,80+i*160,69));
    inscription=new THREE.CanvasTexture(canvas); inscription.anisotropy=4;
  }
  mat.onBeforeCompile = function (shader) {
    shadowNormal(shader);
    shader.uniforms.uNight = night;
    var vertex = "attribute float glow; varying float vGlow; varying vec3 vModel;\n";
    if (!ground) vertex += "attribute vec3 parcel; varying vec3 vParcel;\n";
    if (windowBays) vertex += "attribute vec3 windowBay; varying vec3 vWindowBay;\n";
    shader.vertexShader = vertex + shader.vertexShader.replace("#include <begin_vertex>",
      "#include <begin_vertex>\n vModel = transformed; vGlow = glow;" + (ground ? "" : " vParcel = parcel;") +
      (windowBays ? " vWindowBay = windowBay;" : ""));
    var common = "uniform float uNight; varying float vGlow; varying vec3 vModel;\n";
    if (windowBays) common += "#define HAIKE_APARTMENTS\nvarying vec3 vWindowBay;\n";
    if (ground) {
      if (bank) {
        // On steep banks a PCF tap can land uphill of its receiver. Bias by the
        // receiving plane's depth change over a texel, leaving flat quays alone.
        const shadow = THREE.ShaderChunk.shadowmap_pars_fragment.replace("shadowCoord.z += shadowBias;", `
          shadowCoord.z += shadowBias;
          if (uNight<.5) {
            vec3 dx=dFdx(shadowCoord.xyz), dy=dFdy(shadowCoord.xyz);
            float det=abs(dx.x*dy.y-dx.y*dy.x);
            vec2 depthSlope=abs(vec2(dx.z*dy.y-dy.z*dx.y,dx.x*dy.z-dy.x*dx.z))/max(det,1.e-18);
            shadowCoord.z-=min(.001,1.4*dot(depthSlope,1./shadowMapSize));
          }`);
        shader.fragmentShader=shader.fragmentShader.replace("#include <shadowmap_pars_fragment>",shadow);
      }
      if (ground === "road") {
        common += `float roadHash(vec2 p) {
          vec3 q = fract(p.xyx * vec3(.1031,.1379,.1247));
          q += dot(q,q.yzx+19.41);
          return fract((q.x+q.y)*q.z);
        }
        float asphaltNoise(vec2 p) {
          vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
          return mix(mix(roadHash(i),roadHash(i+vec2(1.,0.)),f.x),
                     mix(roadHash(i+vec2(0.,1.)),roadHash(i+1.),f.x),f.y);
        }
        `;
        shader.fragmentShader = shader.fragmentShader.replace("#include <color_fragment>", `
          #include <color_fragment>
          float asphalt = (1.-smoothstep(.105,.17,vColor.r))*(1.-smoothstep(.012,.035,abs(vColor.r-vColor.g)));
          vec2 p=vModel.xz, grain=p*8.;
          float resolve=1.-smoothstep(.25,1.1,max(fwidth(grain.x),fwidth(grain.y)));
          float tone=(asphaltNoise(p*.22)-.5)*.18+(asphaltNoise(grain)-.5)*.25*resolve;
          diffuseColor.rgb *= 1.+asphalt*tone;`);
      }
      const island = ground === "reef" || ground === "alluvium";
      if (bank || island) {
        shader.uniforms.uRiverDatum = riverDatum;
        common += `uniform float uRiverDatum;
          float stoneRand(vec2 p) {
            vec3 q=fract(p.xyx*vec3(.1031,.1137,.0973));
            q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z);
          }
          float bedding(vec2 p) {
            vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
            return mix(mix(stoneRand(i),stoneRand(i+vec2(1.,0.)),f.x),
                       mix(stoneRand(i+vec2(0.,1.)),stoneRand(i+1.),f.x),f.y);
          }
        `;
        shader.fragmentShader = shader.fragmentShader.replace("#include <color_fragment>", `
          #include <color_fragment>
          float height=vModel.y-uRiverDatum;
          float margin=(1.-smoothstep(13.,22.,height))*smoothstep(-2.,-.2,height);
          float mineral=smoothstep(-.018,.023,vColor.r-vColor.g)*margin;
          if (mineral>.001) {
            vec2 p=vModel.xz+vec2(.42,-.76)*height;
            float mottle=bedding(p*.33+.46*bedding(p*.09))-.5;
            vec2 pebble=p*2.65;
            float resolve=1.-smoothstep(.25,1.2,max(fwidth(pebble.x),fwidth(pebble.y)));
            float grit=resolve*(bedding(pebble)-.5);
            float course=height*1.47+p.x*.029-p.y*.017+1.8*bedding(p*.047);
            float visible=1.-smoothstep(.28,.92,fwidth(course));
            float seam=(1.-smoothstep(.018,.13,abs(fract(course)-.5)))*visible;
            float damp=1.-smoothstep(.2,2.5,height);
            diffuseColor.rgb*=1.+mineral*(.36*mottle+.36*grit-.15*seam-.14*damp);
          }`);
        if (bank) {
          shader.fragmentShader=shader.fragmentShader.replace("#include <color_fragment>",`
            #include <color_fragment>
            vec2 cliffDelta=vModel.xz-vec2(-469.49,-399.38);
            if (abs(cliffDelta.x)<58. && abs(cliffDelta.y)<67.) {
              float lateral=dot(cliffDelta,vec2(.94021185,-.34059020));
              float forward=dot(cliffDelta,vec2(-.34059020,-.94021185));
              float blend=(1.-smoothstep(22.,40.,abs(lateral)))*(1.-smoothstep(23.,36.,abs(forward-11.)));
              vec2 face=vec2(lateral+.18*forward,vModel.y*.81+forward*.47);
              float mass=bedding(face*.61)+.37*bedding(face*2.1);
              vec3 cliffColor=mix(vec3(.136,.112,.085),vec3(.069,.093,.050),smoothstep(.43,.76,mass));
              cliffColor*=.70+.34*mass+.19*bedding(face*9.5);
              diffuseColor.rgb=mix(diffuseColor.rgb,cliffColor,blend*.95);
            }`);
        }
        if (foreshore) {
          shader.uniforms.uEdgeMap=fixtures.map;
          shader.uniforms.uEdgeRegion=fixtures.region;
          shader.uniforms.uEdgeReach=fixtures.reach;
          common+=riverEdgeGLSL;
          shader.fragmentShader=shader.fragmentShader.replace("#include <color_fragment>", `
            #include <color_fragment>
            vec2 bankXY=vec2(vModel.x,-vModel.z);
            vec2 edge=riverBedEdge(bankXY);
            float bankZ=vModel.y-uRiverDatum;
            float mineralBelt=(1.-smoothstep(16.,37.,edge.x))*(1.-smoothstep(6.,10.,bankZ))*smoothstep(-2.2,-.45,bankZ);
            float gravel=1.-smoothstep(.38,1.12,edge.y);
            float stains=bedding(bankXY*.19+vec2(bankZ*.32,-bankZ*.16));
            float wetFilm=mineralBelt*(1.-smoothstep(.32,1.35,bankZ+.50*(stains-.5)));
            float deposit=bedding(bankXY*.082+vec2(1.3*stains,.7*stains));
            float sediment=mineralBelt*gravel*smoothstep(.27,.76,deposit);
            // The exposed gravel changes scale with view distance, without sparkling
            // from a panorama. The broken silt mark follows elevation around each bend.
            vec2 stones=bankXY*2.15;
            float resolve=1.-smoothstep(.24,1.05,max(fwidth(stones.x),fwidth(stones.y)));
            float grain=(bedding(stones+.42*stains)-.5)*resolve;
            vec3 gravelColour=mix(vec3(.217,.185,.137),vec3(.352,.316,.245),stains);
            diffuseColor.rgb=mix(diffuseColor.rgb,gravelColour*(1.+.62*grain),.40*sediment);
            float mark=bankZ-1.85-.44*stains-.21*deposit;
            float tide=(1.-smoothstep(.12,.52,abs(mark)))*smoothstep(.33,.70,deposit);
            diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.35,.32,.246),.23*mineralBelt*tide);
            diffuseColor.rgb*=mix(vec3(1.),vec3(.63,.67,.70),wetFilm);
          `);
          shader.fragmentShader=shader.fragmentShader.replace("#include <roughnessmap_fragment>", `
            #include <roughnessmap_fragment>
            roughnessFactor=mix(roughnessFactor,.38,wetFilm);`);
        }
        if (island) {
          shader.fragmentShader = shader.fragmentShader.replace("#include <roughnessmap_fragment>", `
            #include <roughnessmap_fragment>
            float rise = vModel.y-uRiverDatum;
            float wetStone = (1.-smoothstep(.15,1.7,rise))*smoothstep(-.017,.025,vColor.r-vColor.g);
            roughnessFactor=mix(roughnessFactor,.34,wetStone);`);
          shader.fragmentShader = shader.fragmentShader.replace("#include <color_fragment>", `
            #include <color_fragment>
            vec2 soil=vModel.xz;
            float canopy=smoothstep(.002,.043,vColor.g-vColor.r);
            vec2 turf=vec2(.91*soil.x+.41*soil.y,-.41*soil.x+.91*soil.y)*vec2(1.6,4.7);
            float grassDetail=(bedding(turf)-.5)*(1.-smoothstep(.31,1.12,max(fwidth(turf.x),fwidth(turf.y))));
            diffuseColor.rgb*=1.+canopy*(grassDetail*.47+(bedding(soil*.20)-.5)*.29);
            ${ground === "reef" ? `
            // Dipping sandstone beds and intersecting joints, in metres, continue down the broken faces.
            vec2 course=vec2((soil.x*.942+soil.y*.335)*.17 + vModel.y*.57,
                             (soil.y*.94-soil.x*.335)*.095);
            course+=vec2(.45*bedding(soil*.13),.47*bedding(soil*.076));
            vec2 a=max(fwidth(course),vec2(.001));
            vec2 gap=1.-smoothstep(vec2(.012)-a*.32,vec2(.075)+a*.35,abs(fract(course)-.5));
            gap*=1.-smoothstep(vec2(.27),vec2(.88),a);
            diffuseColor.rgb*=1.-.19*gap.x-.21*gap.y;
            ` : `
            // Embedded pebbles on the gravel apron, filtered out once their cell is smaller than a pixel.
            vec2 grain=soil*vec2(4.75,6.4);
            float detail=(1.-canopy)*(1.-smoothstep(.18,.90,max(fwidth(grain.x),fwidth(grain.y))));
            if(detail>.01) {
              vec2 cell=floor(grain), local=fract(grain);
              float nearest=1., pebble=0.;
              for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++) {
                vec2 o=vec2(float(x),float(y)), id=cell+o;
                vec2 jitter=vec2(stoneRand(id),stoneRand(id+17.3));
                vec2 delta=o+.12+.76*jitter-local;
                float d=dot(delta,delta);
                if(d<nearest) { nearest=d; pebble=jitter.x; }
              }
              diffuseColor.rgb*=1.+detail*((1.-smoothstep(.017,.20,nearest))*(pebble*.23+.055)-.075);
            }
            `}`);
          if (carving) {
            shader.uniforms.uCarvedText={value:inscription};
            shader.uniforms.uCarvedFrame={value:new THREE.Vector4(...carving.at,...carving.axis)};
            shader.uniforms.uCarvedSize={value:new THREE.Vector2(...carving.size)};
            common+="uniform sampler2D uCarvedText; uniform vec4 uCarvedFrame; uniform vec2 uCarvedSize;\n";
            shader.fragmentShader=shader.fragmentShader.replace("#include <color_fragment>",`
              #include <color_fragment>
              vec2 deltaText=vec2(vModel.x,-vModel.z)-uCarvedFrame.xy;
              vec2 glyphUV=.5+vec2(dot(deltaText,uCarvedFrame.zw),dot(deltaText,vec2(-uCarvedFrame.w,uCarvedFrame.z)))/uCarvedSize;
              if(min(glyphUV.x,glyphUV.y)>0. && max(glyphUV.x,glyphUV.y)<1.) {
                float cut=texture2D(uCarvedText,glyphUV).r;
                float lip=texture2D(uCarvedText,glyphUV+vec2(.0025,.009)).r-cut;
                diffuseColor.rgb*=1.-cut*(.48+.14*bedding(deltaText*3.))+lip*.38;
              }`);
          }
        }
      }
      if (screens.length) {
        const tint = {times:[.94,.57,.31], department:[1.,.69,.40], river:[.37,.67,.79], cable:[.90,.43,.32]};
        shader.uniforms.uDisplayAt = {value:screens.map(s => new THREE.Vector4(s.at[0],s.at[2],-s.at[1],s.width))};
        shader.uniforms.uDisplayFacing = {value:screens.map(s => new THREE.Vector2(s.normal[0],-s.normal[1]))};
        shader.uniforms.uDisplayTint = {value:screens.map(s => new THREE.Vector3(...tint[s.art]))};
        common += `#define DISPLAY_COUNT ${screens.length}
          uniform vec4 uDisplayAt[DISPLAY_COUNT];
          uniform vec2 uDisplayFacing[DISPLAY_COUNT];
          uniform vec3 uDisplayTint[DISPLAY_COUNT];
          vec3 shopSpill(vec3 surface) {
            vec3 sum = vec3(0.);
            vec3 normal = cross(dFdx(vModel),dFdy(vModel));
            normal *= inversesqrt(max(dot(normal,normal),.00000001));
            for (int i=0; i<DISPLAY_COUNT; i++) {
              vec3 delta = vModel-uDisplayAt[i].xyz;
              vec2 dir = uDisplayFacing[i];
              float forward = dot(delta.xz,dir);
              float side = max(0.,abs(dot(delta.xz,vec2(-dir.y,dir.x)))-uDisplayAt[i].w*.45);
              float lobe = exp(-side*side/180.-forward*forward/950.);
              float incidence=.20+.80*abs(dot(normal,delta/max(length(delta),.01)));
              sum += uDisplayTint[i]*incidence*lobe*smoothstep(-1.,4.,forward)*clamp(-delta.y*.09,0.,1.);
            }
            return sum*(.004+.38*surface);
          }
`;
      }
      if (landing && landingLamps.length) {
        shader.uniforms.uLandingLamps = {value: landingLamps};
        common += `uniform vec4 uLandingLamps[${landingLamps.length}];
          vec3 landingLight() {
            vec3 response = (.014+.42*vGlow)*vec3(.68,.77,.90);
            vec3 face = normalize(cross(dFdx(vModel),dFdy(vModel)));
            for (int i=0;i<${landingLamps.length};i++) {
              vec4 lamp=uLandingLamps[i];
              vec3 toLight=lamp.xyz-vModel;
              float d=length(toLight), reach=abs(lamp.w);
              float falloff=pow(max(0.,1.-d/reach),2.)/(1.+.035*d*d);
              float incidence=.20+.80*abs(dot(face,toLight/max(.01,d)));
              vec3 tint=lamp.w>0. ? vec3(1.,.63,.31) : vec3(.75,.87,1.);
              response+=tint*falloff*incidence;
            }
            return response;
          }
`;
      }
      if (pavedSite) {
        if (quayWalk) {
          common += "uniform float uRiverDatum;\n";
          shader.uniforms.uRiverDatum = riverDatum;
        }
        shader.fragmentShader = shader.fragmentShader.replace("#include <color_fragment>", `
          #include <color_fragment>
          // Honed granite slabs and narrow running-bond joints, resolved only at walking distance.
          vec3 normalGeo = cross(dFdx(vModel),dFdy(vModel));
          float horizontal = abs(normalGeo.y)/max(length(normalGeo),.00001);
          ${quayWalk ? `
          // Cut sandstone blocks follow the river on upright faces. The same
          // stone is laid broad-face up, in staggered bays, on the walks.
          vec2 axis = vModel.x < 390. ? vec2(.835,-.55) : vec2(.05,-.99875);
          float along = dot(vModel.xz,axis);
          float faceProjection = abs(dot(normalGeo.xz,axis))/max(length(normalGeo.xz),.00001);
          vec2 crossAxis = vec2(-axis.y,axis.x);
          float crossBank = dot(vModel.xz,crossAxis);
          vec2 course = vec2(faceProjection>.72 ? crossBank : along, vModel.y);
          vec2 stoneUV = horizontal>.7 ? vec2(along/1.34,crossBank/.66) : course/vec2(1.65,.55);
          ` : ""}
          vec2 tile = ${quayWalk ? "stoneUV" : ground === "square" ?
            "vec2(dot(vModel.xz-vec2(-2970.268,-407.757),vec2(.981397,.191989))/.91,dot(vModel.xz-vec2(-2970.268,-407.757),vec2(.191989,-.981397))/.59)" :
            plaza ? "vec2(dot(vModel.xz,vec2(.588,-.809))/.95,dot(vModel.xz,vec2(.809,.588))/.54)" :
            "vec2(vModel.x/1.48,vModel.z/.76)"};
          vec2 footprint = max(fwidth(tile), vec2(.001));
          float row = floor(tile.y); tile.x += .5*mod(row,2.);
          vec2 seam = min(fract(tile),1.-fract(tile));
          vec2 face = smoothstep(vec2(.006)-footprint*.5,vec2(.006)+footprint*.5,seam);
          float stone = ${quayWalk ? "smoothstep(.15,.28,vColor.r)*smoothstep(.002,.02,vColor.r-vColor.g)" :
                                      "smoothstep(.31,.45,vColor.r)*smoothstep(.75,.95,horizontal)"};
          float resolvable = 1.-smoothstep(.28,1.05,max(footprint.x,footprint.y));
          vec2 grid = floor(tile);
          float tone = fract(sin(mod(dot(grid,vec2(13.81,34.19)),6.28318))*2834.1);
          float slabTexture = 1.+stone*resolvable*((tone-.5)*.085-.19*(1.-face.x*face.y));
          ${quayWalk ? `
          float broad = .5+.5*sin(along*.73+sin(vModel.y*1.4)+.36*sin(crossBank*2.1));
          float wet = 1.-smoothstep(.15,2.8,vModel.y-uRiverDatum);
          slabTexture *= 1.+stone*(resolvable*((tone-.5)*.14+(broad-.5)*.055)-wet*.23);
          ` : ""}
          diffuseColor.rgb *= slabTexture;
          float leaves = smoothstep(.014,.045,vColor.g-vColor.r)*(1.-smoothstep(.18,.32,vColor.r));
          vec3 leafGrid = floor(vModel*vec3(4.,6.,4.));
          float leafTone = fract(sin(mod(dot(leafGrid,vec3(17.4,27.7,11.2)),6.28318))*3183.1);
          float leafSize = max(fwidth(vModel.x),max(fwidth(vModel.y),fwidth(vModel.z)));
          diffuseColor.rgb *= 1.+leaves*(1.-smoothstep(.12,.8,leafSize))*(leafTone-.53)*.38;`);
      }
      shader.fragmentShader = common + shader.fragmentShader.replace("#include <emissivemap_fragment>", `
        #include <emissivemap_fragment>
        if (uNight > .5) {
          if (vGlow > .5) totalEmissiveRadiance += vColor.rgb * ${island ? "vec3(.30,.85,.22)" : landing ? "mix(vec3(2.0,2.25,2.6),vec3(2.65,1.70,.88),smoothstep(.05,.25,vColor.r-vColor.b))" : "vec3(2.4,1.45,.62)"};
          else totalEmissiveRadiance += ${landing && landingLamps.length ? "slabTexture*vColor.rgb*landingLight()" : island ? "vColor.rgb*vec3(.032,.038,.052) + vGlow*vec3(.55,.37,.21)" : (plaza || quayWalk) ?
            "slabTexture * (vGlow * vec3(.71,.51,.34) * (.08+1.72*vColor.rgb) + .021*vColor.rgb)" : pavedSite ?
            "vGlow * vec3(.61,.39,.22) * (.40 + 1.3*vColor.rgb) + .008*vColor.rgb" :
            (ground === true || ground === "road") ? "vGlow * vec3(.61,.42,.26) * (.12 + 1.25*vColor.rgb) + .008*vColor.rgb" :
            "vGlow * vec3(.57,.29,.115)"};
          ${screens.length ? "totalEmissiveRadiance += shopSpill(vColor.rgb)*slabTexture;" : ""}
        }`);
      return;
    }
    if (lights.length) {
      if (downlights) common += "#define STATION_DOWNLIGHTS\n";
      shader.uniforms.uFixtures = { value: lights };
      common += "#define FIXTURE_COUNT " + lights.length + "\nuniform vec4 uFixtures[FIXTURE_COUNT];\n";
    }
    shader.uniforms.uDayFacadeMap = facadeDayMap;
    shader.uniforms.uDayMapReady = facadeDayMapReady;
    shader.uniforms.uDayProbe = {value: facadeProbeSites};
    shader.fragmentShader = common + FACADE_GLSL + "\n" + shader.fragmentShader.replace("#include <emissivemap_fragment>", `
      #include <emissivemap_fragment>
      shadeFacade(diffuseColor.rgb, totalEmissiveRadiance, reflectedLight.indirectSpecular, roughnessFactor, metalnessFactor);
    `);
  };
  return mat;
}

var FACADE_GLSL = `
varying vec3 vParcel;

// Stable in model space, including the translated or rotating ferry meshes.
float roomHash(vec2 p) {
  vec3 q = fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
  q += dot(q,q.yzx+33.33);
  return fract((q.x+q.y)*q.z);
}
// Box-filter a periodic interval over the actual pixel footprint. Thin mullions
// gradually average out at city scale instead of sparkling as the camera moves.
float pulseIntegral(float x, float a, float b) {
  return floor(x)*(b-a) + clamp(fract(x)-a,0.,b-a);
}
float aperture(float x, float a, float b, float footprint) {
  float w = max(.006,footprint);
  return (pulseIntegral(x+w*.5,a,b)-pulseIntegral(x-w*.5,a,b))/w;
}

float fieldNoise(vec2 p) {
  vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(roomHash(i),roomHash(i+vec2(1.,0.)),f.x),
             mix(roomHash(i+vec2(0.,1.)),roomHash(i+vec2(1.)),f.x),f.y);
}

${DAY_FACADE_GLSL}

// Hongyadong's exposed timber, lime infill, windows and applied luminaires have distinct night responses.
void hongyaSurface(float code, vec3 n, inout vec3 color, inout vec3 light) {
  vec2 en = vModel.xz-vec2(-357.35232,-444.75831);
  vec2 u = vec2(.94021185,-.34059020), v = vec2(-.34059020,-.94021185);
  float along = dot(en,u), across = dot(en,v), z = vModel.y-197.87;
  float bay = abs(dot(n.xz,u))>.65 ? across : along;
  float height = z-(6.32-.082*along);
  float room = roomHash(vec2(floor((bay+1.12)/3.36),floor((height+.28)/4.0)));
  float grain = fieldNoise(vec2(bay*2.8,z*.31))-.5;
  float post = .5+.5*cos((bay+.82)*1.88);
  float band = fract((height+.18)/3.93);
  float warmth = (.12+.88*pow(post,4.))*(.22+.78*exp(-band*2.9));
  if (code==205.) {
    float row=across/.54, tile=along/1.06+.5*mod(floor(row),2.);
    float mortar=1.-aperture(tile,.012,.989,fwidth(tile))*aperture(row,.019,.981,fwidth(row));
    float stone=roomHash(vec2(floor(tile),floor(row)));
    color*=.94+.09*stone-.23*mortar+.055*(fieldNoise(en*3.6)-.5);
    if(uNight>.5) light+=vec3(.033,.016,.005)*(.35+.65*stone);
  } else if (code==207. || code==220. || code==221.) {
    // Rows break across each pitch. The tangent follows the actual roof normal, including cross-gables.
    vec2 slope=n.xz/max(.001,length(n.xz));
    float roll=dot(en,vec2(-slope.y,slope.x))/.24, course=z/.17;
    float rib=aperture(roll,.08,.38,fwidth(roll)), lap=aperture(course,.78,.96,fwidth(course));
    color*=.83+.22*rib-.11*lap+.12*fieldNoise(en*.9);
    if(uNight>.5) {
      float wash=.09+.91*smoothstep(.22,.84,fieldNoise(vec2(along*.073,across*.142)));
      if(code==220.) light+=vec3(.52,.175,.040)*wash;
      else if(code==221.) light+=vec3(.51,.157,.026)*(.29+.71*wash);
      else light+=vec3(.29,.115,.034)*(.23+.77*rib)*(.47+.53*abs(n.y))*wash;
    }
  } else if (code==206. || code==208. || code==212. || code==214. || code==215.) {
    if(code==206.) color*=vec3(1.055,1.,.96)*(.96+.18*grain);
    if(code==208. || code==215.) color*=.94+.11*fieldNoise(vec2(bay*.9,z*.8));
    if(code==215.) {
      float row=z/.50, joint=aperture(row,.06,.98,fwidth(row));
      float block=bay/1.12+mod(floor(row),2.)*.5;
      color*=.72+.28*joint*aperture(block,.028,.978,fwidth(block));
    }
    if(uNight>.5){
      if(code==214.) light+=vec3(.87,.42,.105)*(.12+.88*exp(-band*2.2));
      else if(code==212.) light+=vec3(.35,.173,.053)*(.24+.76*post)*(.29+2.15*color.r);
      else light+=vec3(.38,.151,.044)*(code==206.? .29 : code==208.? .56 : .41)*(.095+warmth);
      // Amber light from the eave falls onto the nearest timber bays and dies into the galleries.
      if(code==206.) light+=vec3(.32,.092,.019)*smoothstep(.65,.98,band)*(.18+.82*post)*(.32+.68*room);
    }
  } else if (code==209. || code==210. || code==216. || code==219.) {
    float vertical=aperture(bay/.92,.06,.97,fwidth(bay)/.92);
    vec3 view=normalize(cameraPosition-vModel);
    float facing=abs(dot(n,view)),sky=.5+.5*smoothstep(-.4,.8,reflect(-view,n).y);
    if(code==216.) color=mix(color,vec3(.18,.20,.185)*sky,.36);
    else {
      color*=.72+.21*vertical+.18*room;
      if(uNight<.5) {
        float pane=floor(bay/.92), blind=aperture(z/.25,.11,.47,fwidth(z)*4.);
        float interior=fieldNoise(vec2(bay*.79,z*.88));
        vec3 glass=mix(vec3(.67,.72,.71),vec3(1.01,1.12,1.13),sky);
        color*=glass*(.63+.57*interior+.16*room);
        if(code==209.) color*=1.+.14*(blind-.58)*step(.59,roomHash(vec2(pane,floor(z/3.83))));
        if(code==210.) color+=vec3(.019,.026,.029)*sky*vertical;
      }
    }
    if(uNight>.5) {
      if(code==216.) light+=mix(vec3(.025,.032,.035),vec3(.13,.119,.092),room)*(.38+.58*vertical);
      else if(code==210.) {
        vec3 shop=mix(vec3(.78,.39,.14),vec3(.57,.72,.76),smoothstep(-.025,.095,color.b-color.r));
        float display=fieldNoise(vec2(bay*1.12,z*1.8));
        float shelves=aperture(z/1.5,.14,.90,fwidth(z)/1.5);
        light+=shop*(.27+.6*display+.18*room)*(.30+.70*shelves)*(.49+.51*vertical);
      } else {
        vec3 inside=mix(vec3(.44,.20,.065),vec3(.69,.44,.21),room);
        float occupied=code==219.? .055+.15*room : .24+.70*room;
        light+=inside*occupied*vertical*(.37+.62*aperture(z/3.89,.08,.87,fwidth(z)/3.89));
      }
      light+=vec3(.008,.014,.019)*sky*(1.-.58*facing);
    }
  } else if (uNight>.5) {
    if(code==211.) light+=vec3(2.68,.91,.13)*(.83+.17*room);
    else if(code==213.) light+=vec3(1.18,.072,.016)*(.69+.31*post);
    else if(code==217.) light+=color.r>color.g*2.8 ? vec3(1.66,.048,.016) : vec3(1.22,.60,.15);
    else if(code==218.) light+=vec3(.27,.64,.32)*aperture(z/.27,.06,.73,fwidth(z)/.27);
  }
}

#ifdef HAIKE_APARTMENTS
// Haike Yingzhou. The balcony slabs, sill returns and garden rails are separate
// meshes. Divide the glazing on the actual storey datum above the shared podium.
void haikeSurface(float code, vec3 n, float seed, float story, float floors,
                  inout vec3 base, inout vec3 light, inout vec3 spec, inout float rough, inout float metal) {
  float side=1.-smoothstep(.64,.96,abs(n.y));
  if (code==122.) {
    float blade=aperture(vModel.y/.31,.24,.95,fwidth(vModel.y)/.31);
    base*=mix(1.,.72+.26*blade,side);
    if (uNight>.5) {
      float direction=atan(n.z,n.x+.0001);
      float beam=pow(.5+.5*cos(5.*direction+.7),1.8);
      float reach=clamp((floors-story)/2.9,0.,1.);
      light+=side*vec3(1.,.63,.32)*(.12+.37*beam)*(.40+.60*reach)*(.72+.28*blade);
    }
    return;
  }
  if (code==125.) {
    if (uNight>.5) light+=vec3(.79,.46,.22)*(.30+.42*smoothstep(7.,floors,story));
    return;
  }
  if (code==123.) {
    float door=vModel.z/1.65;
    if (uNight<.5) dayFacade(178.,n,story,door,seed,1.,base,spec,rough,metal);
    else light+=vec3(.92,.55,.27)*(.36+.17*aperture(door,.09,.91,fwidth(door)));
    return;
  }
  float u=vWindowBay.x, col=floor(vWindowBay.y+.5), panes=floor(vWindowBay.z+.5);
  float row=floor(story), fw=fwidth(u), fh=fwidth(story);
  float suite=roomHash(vec2(seed+floor(col/2.),row+11.));
  float room=roomHash(vec2(col+seed+37.,row+53.));
  float tint=roomHash(vec2(col+24.,row+seed*.33));
  float sill=code==121. ? .095 : mix(.24,.15,step(24.,row));
  float glazing=aperture(story,sill,.924,fh)*aperture(u,.032,.968,fw);
  float sash=aperture(u*panes,.023,.977,panes*fw);
  float transom=1.-.77*aperture(story,.732,.757,fh);
  float resolved=1.-smoothstep(.38,1.38,max(fw,fh));
  if (uNight<.5) {
    vec3 glass=base, reflection=vec3(0.);
    dayFacade(255.,n,story,col+u,seed,1.,glass,reflection,rough,metal);
    vec3 frame=code==121. ? vec3(.27,.30,.27) : vec3(.38,.405,.35);
    base=mix(frame,glass*vec3(.87,1.065,1.025),glazing*sash*transom);
    spec+=reflection*glazing;
    return;
  }
  float rate=.40+.10*roomHash(vec2(seed,14.));
  float home=step(1.-rate,suite);
  float on=home*step(.11,room)*(.31+.69*room)+(1.-home)*step(.91,room)*.46;
  // A drawn curtain filters the light from one side; a roller blind descends from the head.
  float lateral=mix(u,1.-u,step(.5,tint));
  float drape=1.-smoothstep(.15+.23*room,.19+.23*room,lateral);
  float blind=step(.61,room)*aperture(story,.83-.33*suite,.93,fh);
  float fabric=(1.-.64*blind)*(1.-drape*(.40+.18*aperture(lateral*13.,.22,.69,13.*fw)));
  float height=clamp((fract(story)-sill)/(.924-sill),0.,1.);
  float ceiling=.57+.46*smoothstep(.08,.93,height)*(.62+.38*lateral);
  vec3 lamp=mix(vec3(1.,.37,.13),vec3(.99,.73,.44),tint);
  lamp=mix(lamp,vec3(.65,.79,.86),smoothstep(.77,.94,tint));
  vec3 interior=mix(vec3(.84,.57,.35)*(.50*rate),lamp*on*fabric*ceiling,resolved);
  vec3 unlit=vec3(.006,.012,.016)*(.65+.35*abs(n.x));
  light+=glazing*(interior*(code==121. ? .83 : 1.02)*sash*transom+unlit);
  base=mix(vec3(.22,.24,.225),base*.55,glazing);
}
#endif

void shadeFacade(inout vec3 diffuse, inout vec3 light, inout vec3 spec, inout float rough, inout float metal) {
  float code = floor(vGlow*255.+.5);
  if (uNight>.5 && code>=222. && code<=227.) {
    if (code<=223.) code=0.;           // Floor bands and soffit
    else if (code==224.) code=239.;    // Tower curtain wall
    else if (code==225.) code=174.;    // Crystal glazing
    else if (code==226.) code=142.;    // Illuminated frame
    else code=134.;                    // Podium stone
  }
  // Parcel identity is discrete. Perspective interpolation can perturb even equal vertex
  // values; snap them before hashing or a single lit room breaks up into bright speckles.
  float seed = floor(vParcel.x + .5);
  float parcelType = floor(vParcel.y + .5);
  float finish = floor(parcelType/4096.);
  float packedType = mod(floor(parcelType/256.),16.);
  float type = mod(packedType,8.);
  // Towers sharing one selectable site have different tenants and independently lit floors.
  if (code == 231.) { type = 3.; seed += 613.; }
  if (code == 235.) seed += 817.;
  float numberOfFloors = max(1.,mod(parcelType,256.));
  float story = vParcel.z/256.;
  float ht = clamp(story/numberOfFloors,0.,1.);
  vec3 crossN = cross(dFdx(vModel), dFdy(vModel));
  vec3 n = crossN * inversesqrt(max(dot(crossN,crossN),1.e-16));
  #ifdef HAIKE_APARTMENTS
  if ((code>=120. && code<=123.) || code==125.) {
    haikeSurface(code,n,seed,story,numberOfFloors,diffuse,light,spec,rough,metal); return;
  }
  #endif
  if (code==229. || code==230.) {
    if (uNight>.5) {
      if (code==230.) light += vec3(.96,.78,.52);
      else {
        float facing=.60+.40*abs(dot(n,normalize(vec3(.65,.20,-.72))));
        float rise=smoothstep(.05,.91,ht);
        float wash=.48+.42*pow(1.-rise,1.6)+.28*smoothstep(.74,.98,rise);
        light+=diffuse*vec3(1.04,.70,.39)*facing*wash;
      }
    }
    return;
  }
  if (code>=232. && code<=234.) {
    // Visible shop displays, brass pulls and goods stay legible behind the street glazing.
    float along = abs(n.x)>abs(n.z) ? vModel.z : vModel.x;
    float bay = floor(along/4.3);
    float variation = roomHash(vec2(bay,seed));
    if (code==234.) {
      if (uNight>.5) light+=diffuse*vec3(.72,.55,.38);
      return;
    }
    vec3 eye=normalize(cameraPosition-vModel);
    vec3 ray=reflect(-eye,n);
    float sky=smoothstep(-.20,.50,ray.y);
    float fresnel=pow(1.-abs(dot(eye,n)),2.);
    float glassLine=aperture(along/1.45,.024,.977,fwidth(along)/1.45);
    if (uNight>.5) {
      float ceiling=.62+.38*pow(.5+.5*cos(along*1.43),3.);
      if (code==232.) light+=mix(vec3(.33,.155,.074),vec3(.76,.55,.36),variation)*ceiling*glassLine;
      else {
        float room=roomHash(vec2(bay,floor(vModel.y/3.8)));
        light+=mix(vec3(.014,.032,.041),vec3(.36,.27,.18),smoothstep(.55,.90,room))*glassLine;
      }
    } else {
      diffuse=mix(diffuse*.63,mix(vec3(.13,.15,.14),vec3(.37,.47,.50),sky),
                  .18+.42*fresnel+.10*variation);
      diffuse*=.82+.18*glassLine;
      rough=.37;
    }
    return;
  }
  if (code>=205. && code<=221.) { hongyaSurface(code,n,diffuse,light); return; }
  float facadeAxis = abs(n.x)>abs(n.z) ? vModel.z : vModel.x;
  bool housing = type < 1.5;
  bool office = type > 1.5 && type < 2.5;
  bool guest = type > 2.5 && type < 3.5;
  float lot = roomHash(vec2(seed,17.));
  float bay = housing ? 3.25 : guest ? 3.75 : office ? 3.05 : 3.6;
  float col = facadeAxis/bay + fract(seed*.618)*3.;
  float fw = fwidth(col), fh = fwidth(story);
  // Code 119 marks an overview wall. Derive its windows from the original
  // floor count until the individual full-resolution window panels arrive.
  bool shell = code == 119.;
  bool glass = code >= 230. || shell;
  bool shopfront = code == 178.;
  float face = 1. - smoothstep(.65,.95,abs(n.y));
  float shellWindows = shell ? face * aperture(col,.18,.82,fw)*aperture(story,.25,.84,fh) : 1.;
  if (shell && uNight < .5) {
    vec3 glazing = diffuse * vec3(.37,.45,.50);
    vec3 gloss = vec3(0.); float r=.42, m=0.;
    dayFacade(255.,n,story,col,seed,type,glazing,gloss,r,m);
    diffuse = mix(diffuse,glazing,shellWindows);
    spec += gloss * shellWindows;
    rough = mix(rough,r,shellWindows); metal = mix(metal,m,shellWindows);
    return;
  }
  // Older walk-ups have patched brick, rain hoods and grilles. Taller
  // compounds use contrasting lift bays, ceramic tile and shaded loggias.
  // Filter every narrow feature in screen space, including window mullions.
  if (finish > .5 && face > .05 && (code == 0. || code == 255.)) {
    bool walkup = finish < 2.5;
    float close = 1.-smoothstep(.09,.45,max(fw,fh));
    float rail = aperture(story,.26,.34,fh);
    float trim = aperture(col,.025,.085,fw);
    float bayGroup = aperture(col/3.,.04,.34,fw/3.);
    if (code == 0.) {
      vec3 plaster = finish<1.5 ? vec3(1.04,.91,.79) : finish<2.5 ? vec3(.86,.92,.98)
                   : finish<3.5 ? vec3(1.10,1.09,1.02) : finish<4.5 ? vec3(.94,1.02,1.10) : vec3(1.07,.96,.87);
      float band = aperture(story,.025,.14,fh);
      vec3 piers = finish<3.5 ? vec3(.74,.57,.49) : vec3(.58,.66,.73);
      diffuse *= mix(vec3(1.),plaster,face);
      if (walkup) {
        float r = vModel.y/.115;
        float brick = aperture(facadeAxis/.27+mod(floor(r),2.)*.5,.06,.94,fw*12.)*aperture(r,.08,.92,fh*28.);
        diffuse *= 1.+close*((brick-.72)*.19-.14*trim-.16*band);
        float hood = aperture(story,.83,.93,fh)*aperture(col,.07,.95,fw);
        vec3 enamel = lot>.55 ? vec3(.105,.212,.191) : vec3(.30,.106,.060);
        diffuse = mix(diffuse,enamel,.72*hood*close*step(.51,roomHash(vec2(floor(col)+seed,floor(story)))));
      } else {
        diffuse *= mix(vec3(1.),piers,.7*bayGroup*face);
        diffuse *= 1.+close*(.21*band-.20*trim-.17*rail);
      }
    } else if (close>.001) {
      float sash = aperture(col*2.,.03,.965,fw*2.)*aperture(story,.28,.76,fh);
      float grille = walkup ? .20*aperture(col*10.,.09,.91,fw*10.) : 0.;
      diffuse *= 1.+close*(.21*sash+grille-.34);
    }
  }
  bool masonry = code == 124. || code == 126.;
  if (masonry && face > .04) {
    // Project running-bond brickwork in metres and fade the joints before they alias.
    vec2 tangent = vec2(n.z,-n.x) / max(length(n.xz),.01);
    float u = dot(vModel.xz,tangent) / (code==124. ? .255 : .33);
    float course = vModel.y / (code==124. ? .085 : .13);
    float texel = max(fwidth(u),fwidth(course));
    float column = u + .5*mod(floor(course),2.);
    float brick = aperture(column,.035,.965,min(texel,.45))*aperture(course,.06,.94,min(texel,.45));
    float grain = roomHash(vec2(floor(column),floor(course)));
    float resolved = 1.-smoothstep(.38,1.25,texel);
    diffuse *= 1.+resolved*mix(.08,(grain-.56)*.32,brick);
  }
  if (code==128.) {
    vec2 q=vec2(facadeAxis,vModel.y);
    float patina=.58*fieldNoise(q*vec2(.67,.31))+.27*fieldNoise(q*4.3)+.15*fieldNoise(q*14.);
    diffuse *= .71+.39*patina;
    float moss=(1.-smoothstep(.15,.95,story))*(1.-smoothstep(.32,.67,patina));
    diffuse=mix(diffuse,diffuse*vec3(.65,.84,.57),.65*moss);
  }
  if (code==190.) {
    vec2 q=vec2(dot(vModel.xz,vec2(.192,-.981)) / 2.5, vModel.y / 1.22);
    q.x+=.5*mod(floor(q.y),2.);
    float joint=aperture(q.x,.008,.992,fwidth(q.x))*aperture(q.y,.014,.986,fwidth(q.y));
    diffuse *= .82 + .14*joint + .08*roomHash(floor(q));
  }
  if (code==132.) {
    vec2 q=face>.55 ? vec2(facadeAxis/1.45,vModel.y/.55) : vModel.xz/vec2(1.45,.80);
    q.x+=.5*mod(floor(q.y),2.);
    float stone=aperture(q.x,.008,.992,fwidth(q.x))*aperture(q.y,.016,.984,fwidth(q.y));
    diffuse *= .70+stone*.28+.055*(roomHash(floor(q))-.5);
  }
  if (code==162.) {
    vec2 panel=vec2(facadeAxis/2.45,vModel.y/1.02);
    float joints=aperture(panel.x,.018,.982,fwidth(panel.x))*aperture(panel.y,.018,.982,fwidth(panel.y));
    vec2 cell=floor(panel);
    float glassTone=.7*fieldNoise(cell*.43)+.3*roomHash(cell);
    float skyAmount=.5+.5*n.y;
    diffuse *= (.77+.15*glassTone+.11*skyAmount)*(.78+.22*joints);
    diffuse *= mix(vec3(.82,.97,.99),vec3(.99,1.02,.95),glassTone);
  }
  if (code == 188. || code == 196. || code == 198. || code == 200.) {
    if (uNight > .5) {
      float facing=.48+.52*abs(dot(n,vec3(-.68,.16,.71)));
      vec3 spill=code==200.?vec3(.92,.68,.43):code==198.?vec3(.24,.15,.10):
                 code==188.?vec3(.23,.14,.10):vec3(.075,.081,.09);
      light+=diffuse*spill*facing;
    }
    return;
  }
  if (uNight < .5) {
    if (packedType<8.) {
      dayFacade(code,n,story,col,seed,type,diffuse,spec,rough,metal);
      return;
    }
    if (glass || shopfront || code==162. || code==171. || code==174.) {
      vec3 ray = normalize(cameraPosition-vModel);
      vec3 skyRay = reflect(-ray,n);
      float fresnel = pow(1.-clamp(abs(dot(ray,n)),0.,1.),2.);
      float sky = smoothstep(-.42,.40,skyRay.y);
      vec3 reflected = mix(vec3(.105,.128,.128),vec3(.34,.49,.57),sky);
      float pane = roomHash(vec2(floor(col*.5)+seed,floor(story)));
      diffuse = mix(diffuse*(.91+.09*pane),reflected,.10+.26*fresnel);
      if (glass && code < 250.) {
        float paneArea = aperture(col,.045,.955,fw)*aperture(story,.11,.88,fh);
        diffuse *= mix(1.,.81+.19*paneArea,face);
      }
    } else {
      // The lowest bays sit in the shade of the street. Taller walls catch more sky.
      diffuse *= .91+.09*smoothstep(0.,7.,story);
    }
    return;
  }
  // Cool diffuse sky and a small warm bounce from the street, tapering up the facade.
  light += diffuse * (.003*vec3(.60,.75,1.) + (.022+.012*lot)*exp(-story*.31)*vec3(1.,.48,.20));
  #ifdef FIXTURE_COUNT
    // Project light from the model's lanterns onto the terraces, steps and planting.
    // Per-pixel evaluation keeps the pools continuous across the large paving slabs.
    float pool=0.;
    for (int i=0; i<FIXTURE_COUNT; i++) {
      vec3 ray=uFixtures[i].xyz-vModel;
      float d2=max(dot(ray,ray),.01);
      float incident=.19+.81*abs(dot(n,ray*inversesqrt(d2)));
      #ifdef STATION_DOWNLIGHTS
        float vertical=ray.y*inversesqrt(d2);
        incident *= smoothstep(.15,.78,vertical) * (1.-smoothstep(9.65,10.45,ray.y)) * .70;
      #endif
      pool += uFixtures[i].w*incident*(1.-smoothstep(400.,1024.,d2))/(5.+d2);
    }
    light += diffuse * vec3(1.,.70,.39)*min(pool,1.35);
  #endif
  if (glass || shopfront) {
    if (face < .01) return;
    float row = floor(story);
    float unit = floor(col);
    float floorRnd = roomHash(vec2(seed,row+109.));
    float suite = roomHash(vec2(floor(col/(office?4.:2.))+seed*.33,row));
    float room = roomHash(vec2(unit+seed,row+23.));
    float rate = housing ? .24+.20*lot : guest ? .39+.13*lot : office ? .26+.25*lot : .28+.15*lot;
    float openSuite = step(1.-rate,suite);
    float occupancy = openSuite * (.45+.55*room);
    if (office) {
      // A working office floor tends to light several adjacent bays together.
      float working = step(.46+.20*lot,floorRnd);
      occupancy = working*step(.24+.12*lot,suite)*(.33+.44*suite+.16*room) + (1.-working)*.48*step(.94,room);
    }
    if (shopfront) occupancy = (.42+.52*suite)*step(.16,roomHash(vec2(seed,2.)));
    float tint = roomHash(vec2(office ? floor(col/5.) : unit,row+seed*.25));
    vec3 warm = mix(vec3(1.,.41,.14),vec3(1.,.74,.44),tint);
    vec3 neutral = mix(vec3(.66,.81,.94),vec3(1.,.80,.57),.42*floorRnd+.58*tint);
    vec3 lamp = office ? neutral : mix(warm, vec3(.70,.82,.88), smoothstep(.83,1.,tint));
    if (shopfront) lamp = mix(vec3(1.,.49,.19),vec3(1.,.79,.52),tint);
    float shade = housing ? .11*step(.68,tint) : 0.;
    float pane = aperture(col,.07,.92,fw)*aperture(story,glass && code<250.?.19:.08,.91-shade,fh);
    if (finish > .5) {
      pane *= .35+.65*aperture(col*2.,.035,.965,fw*2.);
      if (finish<2.5) lamp = mix(lamp,vec3(1.,.52,.21),.26);
    }
    // At subpixel scale, converge toward the block's mean rather than a white speckle.
    float far = smoothstep(.44,1.65,max(fw,fh));
    float mean = office ? .23+.10*lot : rate*.62;
    occupancy = mix(occupancy, mean, .90*far);
    float intensity = shopfront ? .88 : office ? .54 : guest ? .81 : .83;
    light += shellWindows*face*(lamp * pane * occupancy * intensity + diffuse*vec3(.012,.024,.036));
    return;
  }
  float side = .55+.45*abs(n.x*.72+n.z*.68);
  if (code == 130.) {
    light += side*vec3(.22,.083,.026)*(.66+.34*cos(facadeAxis*.062));
  } else if (code == 134. || masonry) {
    float along = (vModel.x*.91+vModel.z*.41)/22.;
    float cones = pow(.5+.5*cos(6.28318*along),mix(1.15,3.6,ht));
    light += face*side*(.018+.20*cones)*vec3(1.,.56,.26)*(.55+.45*ht);
  } else if (code == 135.) {
    // The parapet grazes the upper edge of the haunch; its deep root and soffit stay in shade.
    float sideWall = 1. - smoothstep(.30,.93,abs(n.y));
    float beam = .80+.20*cos(6.28318*facadeAxis/12.);
    light += diffuse*vec3(.58,.43,.29)*(.014+(.06+.52*exp2(-story*.30))*sideWall*beam);
  } else if (code == 136.) {
    // Downlighting starts where the twin leaves meet the haunch, 13.7 m below deck.
    float incidence = .18+.82*abs(n.x*.82+n.z*.57);
    float wash = .035+.355*exp2(-max(story-13.7,0.)*.061);
    light += diffuse*vec3(.77,.54,.33)*face*incidence*wash;
  } else if (code == 138.) {
    light += vec3(1.48,.53,.105)*(.78+.22*side);
  } else if (code == 142.) {
    light += mix(vec3(.88,.57,.32),vec3(.80,.82,.79),ht)*(.73+.27*side);
  } else if (code == 146.) {
    light += vec3(.66,.96,1.32)*(.74+.26*ht);
  } else if (code == 150.) {
    light += vec3(.41,.59,.73)*side*(.05+.23*ht*ht);
  } else if (code == 154.) {
    light += vec3(.75,.145,.037) * (.56+.44*pow(.5+.5*cos(facadeAxis*.066),2.));
  } else if (code == 160.) {
    light += vec3(.20,.50,.47)*(.24+.54*side)*(.55+.45*face);
  } else if (code == 162.) {
    float layer=fieldNoise(vec2(facadeAxis*.026,vModel.y*.057));
    float panes=aperture(facadeAxis/2.45,.035,.965,fwidth(facadeAxis)/2.45);
    float inner=.23+.65*layer+.22*ht;
    vec3 jade=mix(vec3(.035,.14,.12),vec3(.10,.27,.24),layer);
    light += jade*inner*(.27+.66*side)*(.31+.69*face)*(.72+.28*panes);
  } else if (code == 166. || code == 170.) {
    // Narrow upward sweeps across the curved sail leave its shadow side visible.
    float u = vModel.x*.91+vModel.z*.41;
    float sweep = pow(.5+.5*cos(u*.076-story*.048+.7*sin(story*.059)),3.5);
    float fade = smoothstep(3.,13.,story)*(.58+.42*ht);
    float flutes = aperture(u/4.4,.43,.55,fwidth(u)/4.4);
    vec3 silver = vec3(.49,.57,.63);
    vec3 champagne = vec3(.96,.57,.27);
    vec3 tint = mix(champagne,silver,.11+.74*smoothstep(.26,.91,ht));
    diffuse *= .48;
    float fins = aperture(story,.87,.995,fh);
    light += vec3(.007,.010,.016) + tint*fade*side*(sweep*(code==166.?.48:.205+.075*fins)+.12*flutes);
  } else if (code == 171.) {
    // The Nanshan viewing galleries are single rooms behind continuous curved glass.
    float direction = dot(n, normalize(vec3(-.73,.12,.61)));
    float interior = .5 + .5*cos(dot(vModel.xz,vec2(.17,.11)) + floor(vModel.y/3.64)*.75);
    light += vec3(.89,.83,.68) * (.28+.27*interior+.09*direction) * face;
  } else if (code == 174.) {
    float bayLight = .4+.6*pow(.5+.5*cos((vModel.x*.85+vModel.z*.53)*.098),2.);
    vec3 glassTint = mix(vec3(.28,.43,.55),vec3(.76,.52,.31),bayLight);
    light += glassTint*bayLight*(.055+.25*face);
  } else if (code == 180. || code == 182. || code == 184.) {
    // Painted timber, glazed roofs and polychrome beams take different amounts of uplight.
    float rhythm = .68 + .32*cos((vModel.x*.19+vModel.z*.982)*.68);
    float falloff = code==180. ? .11+.25*rhythm : code==182. ? .19+.19*ht : .43;
    vec3 wash = code==182. ? vec3(.47,.76,.69) : vec3(1.05,.65,.37);
    light += diffuse*wash*falloff*(.59+.41*side);
  } else if (code == 176.) {
    float row = roomHash(vec2(floor(col*.65),floor(story)));
    float bars = aperture(col*2.,.055,.945,fw*2.) * aperture(story,.09,.90,fh);
    light += mix(vec3(.19,.080,.031),vec3(.61,.33,.12),row)*(.4+.6*bars);
  } else if (code == 190.) {
    float pool=.5+.5*cos(dot(vModel.xz,vec2(.192,-.981))*.092);
    light += diffuse*vec3(.51,.36,.22)*(.19+.49*pool)*(.25+.75*face);
  } else if (code == 186.) {
    light += mix(vec3(.56,.22,.058),vec3(.90,.53,.19),roomHash(vec2(floor(col),floor(story))))*.84;
  } else if (code == 194.) {
    vec3 crownTint = mix(vec3(.48,.76,1.),vec3(1.,.62,.30),smoothstep(.06,.26,diffuse.r-diffuse.b+.12*lot));
    light += crownTint*(.21+.30*side)*(.72+.28*aperture(col,.06,.94,fw));
  } else if (code == 204.) {
    light += diffuse*1.65 + .018;
  }
}`;

// Keep the seasonal palette local to the planted ravine. The existing rock,
// paving and architecture retain their authored vertex colours.
function dicuiGardenMaterial(night, shadowNormal, season, fixtures) {
  const material = citySurfaceMaterial(night, shadowNormal, true);
  const vector = ([x,y,z]) => new THREE.Vector3(x,z,-y);
  const origins = fixtures.map(f => vector(f.at));
  const axes = fixtures.map((f,i) => vector(f.aim).sub(origins[i]).normalize());
  const compileGround = material.onBeforeCompile;
  material.customProgramCacheKey = () => "dicui-garden-" + fixtures.length;
  material.onBeforeCompile = function(shader) {
    compileGround.call(material,shader);
    shader.uniforms.uGardenSeason = season;
    shader.uniforms.uGardenLens = {value:origins};
    shader.uniforms.uGardenAxis = {value:axes};
    shader.fragmentShader = `uniform int uGardenSeason;
      uniform vec3 uGardenLens[${fixtures.length}], uGardenAxis[${fixtures.length}];
      float leafHash(vec2 cell) {
        vec3 p = fract(cell.xyx*vec3(.1031,.1137,.0973));
        p += dot(p,p.yzx+31.7);
        return fract((p.x+p.y)*p.z);
      }
      float crownNoise(vec2 uv) {
        vec2 cell = floor(uv), t = fract(uv);
        t *= t*(3.-2.*t);
        return mix(mix(leafHash(cell),leafHash(cell+vec2(1.,0.)),t.x),
                   mix(leafHash(cell+vec2(0.,1.)),leafHash(cell+1.),t.x),t.y);
      }
    ` + shader.fragmentShader.replace("#include <color_fragment>", `
      #include <color_fragment>
      float nearFalls = 1.-smoothstep(26.,52.,length(vModel.xz-uGardenLens[0].xz));
      float leaf = nearFalls * smoothstep(.012,.035,vColor.g-max(vColor.r,vColor.b));
      float leafTone = .5+.5*sin(vModel.x*.63+vModel.z*.47+.44*sin(vModel.y*.71));
      float green = max(vColor.g,.055);
      vec3 pigment = vColor.rgb;
      if (uGardenSeason == 0) pigment = green*mix(vec3(.47,1.28,.26),vec3(1.36,1.60,.50),leafTone);
      if (uGardenSeason == 2) pigment = green*mix(vec3(1.58,.48,.13),vec3(2.28,1.36,.20),leafTone);
      if (uGardenSeason == 3) pigment = green*mix(vec3(.47,.68,.53),vec3(.93,.81,.56),leafTone);
      // Fine leaf clusters fade into larger clumps as the camera pulls away.
      vec2 crownUV = vModel.xz+vModel.y*vec2(.48,-.68);
      vec2 fineUV = crownUV*5.7;
      float resolved = 1.-smoothstep(.23,.86,max(fwidth(fineUV.x),fwidth(fineUV.y)));
      float clump = crownNoise(crownUV*1.56);
      float fleck = crownNoise(fineUV+clump);
      pigment *= .63+.72*clump+.51*resolved*(fleck-.5);
      diffuseColor.rgb = mix(diffuseColor.rgb,pigment,leaf);
    `).replace("#include <emissivemap_fragment>", `
      #include <emissivemap_fragment>
      if (uNight>.5 && nearFalls>0.) {
        float lux = 0.;
        for (int i=0; i<${fixtures.length}; ++i) {
          vec3 delta = vModel-uGardenLens[i];
          float d = max(.05,length(delta));
          float beam = smoothstep(.64,.92,dot(delta/d,uGardenAxis[i]));
          lux += (beam*1.65+.09)/(1.+.075*d*d);
        }
        totalEmissiveRadiance += diffuseColor.rgb*vec3(1.32,1.08,.66)*(lux+leaf*.16)*nearFalls;
      }
    `);
  };
  return material;
}

// Thin streams on the stepped Hongya Dicui rock face. The shot clock and the live clock share one uniform.
function hongyaWaterMaterial(night, clock, square) {
  const material = new THREE.MeshStandardMaterial({vertexColors:true, flatShading:true, side:THREE.DoubleSide,
    roughness:.39, metalness:.08, transparent:true, opacity:.68, depthWrite:false});
  material.onBeforeCompile = function(shader) {
    const inlet = square?.inlet || [-479,420,213];
    shader.uniforms.uPlungePool = {value:new THREE.Vector3(inlet[0],inlet[2],-inlet[1])};
    shader.uniforms.uFallsTime = clock;
    shader.uniforms.uFallsNight = night;
    shader.vertexShader = "varying vec3 vFalls;\n" + shader.vertexShader.replace("#include <begin_vertex>",
      "#include <begin_vertex>\n vFalls = transformed;");
    shader.fragmentShader = `
      varying vec3 vFalls;
      uniform vec3 uPlungePool;
      uniform float uFallsTime, uFallsNight;
      float streamHash(vec2 p) {
        vec3 v=fract(p.xyx*vec3(.1031,.1030,.0973));
        v+=dot(v,v.yzx+33.33);
        return fract((v.x+v.y)*v.z);
      }
      float streamNoise(vec2 p) {
        vec2 i=floor(p), f=fract(p);
        f=f*f*(3.-2.*f);
        return mix(mix(streamHash(i),streamHash(i+vec2(1,0)),f.x),
                   mix(streamHash(i+vec2(0,1)),streamHash(i+vec2(1,1)),f.x),f.y);
      }
    ` + shader.fragmentShader.replace("#include <emissivemap_fragment>", `
        #include <emissivemap_fragment>
        vec2 offset=vFalls.xz-uPlungePool.xz;
        float u=dot(offset,vec2(.94021185,-.34059020));
        float y=vFalls.y-uPlungePool.y;
        float drift=streamNoise(vec2(u*1.12,y*.093+uFallsTime*.15))-.5;
        float fiber=streamNoise(vec2(u*8.7+drift*.92,y*.065+uFallsTime*.24));
        float thin=streamNoise(vec2(u*20.+drift*2.2,y*.15+uFallsTime*.48));
        float beads=streamNoise(vec2(u*5.8+drift,(y+uFallsTime*4.9)*1.75));
        float spray=smoothstep(.49,.86,beads)*(.27+.73*fiber);
        float flow=.62*fiber+.38*thin;
        float density=mix(.17,.96,smoothstep(.12,.81,flow))+.30*spray;
        float basin=1.-smoothstep(.07,.17,abs(y));
        float r=length(offset);
        float ripple=.5+.5*sin(r*6.2-uFallsTime*3.8+1.7*streamNoise(offset*2.));
        vec3 froth=mix(vec3(.39,.45,.42),vec3(.94,.96,.91),.78*flow+.22*spray);
        diffuseColor.rgb=mix(froth,diffuseColor.rgb*1.13+exp(-r*.8)*ripple*vec3(.13,.17,.15),basin);
        diffuseColor.a*=mix(density,.72,basin);
        totalEmissiveRadiance+=mix(vec3(.12,.145,.14)*(.35+.68*flow+.49*spray),
                                  vec3(.036,.051,.05)*(.65+.35*ripple),basin)*mix(.65,.96,uFallsNight);
      `);
  };
  return material;
}

// Weathered bedding, damp runnels and moss use the cliff's own metre coordinates.
function hongyaRockMaterial(night, shadowNormal, walkLamps=[]) {
  const material = new THREE.MeshStandardMaterial({vertexColors:true, flatShading:true, side:THREE.DoubleSide, roughness:.88});
  const fixtures=walkLamps.map(([x,y,z])=>new THREE.Vector3(x,z,-y));
  material.customProgramCacheKey=()=>"hongya-sandstone-"+fixtures.length;
  material.onBeforeCompile = function(shader) {
    shadowNormal(shader);
    shader.uniforms.uRavineNight = night;
    if(fixtures.length) shader.uniforms.uWalkLamps={value:fixtures};
    shader.vertexShader = "varying vec3 vRock;\n"+shader.vertexShader.replace("#include <begin_vertex>",
      "#include <begin_vertex>\n vRock=transformed;");
    shader.fragmentShader = `varying vec3 vRock;
      uniform float uRavineNight;
      ${fixtures.length ? `uniform vec3 uWalkLamps[${fixtures.length}];` : ""}
      float ravineHash(vec2 p) {
        vec3 s=fract(p.xyx*vec3(.1031,.11369,.13787));
        s+=dot(s,s.yzx+19.19); return fract((s.x+s.y)*s.z);
      }
      float rockNoise(vec2 p) {
        vec2 a=floor(p), f=fract(p); f=f*f*(3.-2.*f);
        return mix(mix(ravineHash(a),ravineHash(a+vec2(1.,0.)),f.x),
                   mix(ravineHash(a+vec2(0.,1.)),ravineHash(a+1.),f.x),f.y);
      }\n` + shader.fragmentShader.replace("#include <color_fragment>",`
        #include <color_fragment>
        vec2 origin=vRock.xz-vec2(-469.49,-399.38);
        vec2 rockUV=vec2(dot(origin,vec2(.94021185,-.34059020)),vRock.y-219.);
        float deep=dot(origin,vec2(-.34059020,-.94021185));
        vec2 q=rockUV+vec2(deep*.22,deep*.26);
        float coarse=rockNoise(q*vec2(.64,1.13)), mid=rockNoise(q*vec2(2.8,5.4)), grit=rockNoise(q*18.);
        float bed=q.y*1.83+.13*q.x+2.1*rockNoise(q*.54)+.93*mid;
        float parting=1.-smoothstep(.03,.17+fwidth(bed),abs(fract(bed)-.5));
        float fissure=1.-smoothstep(.025,.11,abs(rockNoise(q*vec2(3.9,1.21))-.54));
        float damp=exp(-pow((rockUV.x-1.1*sin(deep*.15))*.30,2.));
        float moss=smoothstep(.48,.75,.61*coarse+.27*mid+.12*grit);
        float sand=.68+.55*coarse+.27*mid+.19*grit;
        diffuseColor.rgb*=sand*(1.-.27*parting*(.42+.58*mid))*(1.-.16*fissure);
        diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*vec3(.48,.70,.40),moss*.79);
        diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*vec3(.39,.53,.48),damp*.63);
      `).replace("#include <emissivemap_fragment>",`
        #include <emissivemap_fragment>
        if(uRavineNight>.5) {
          vec2 a=(rockUV-vec2(-6.,12.4))/vec2(4.6,5.8);
          vec2 b=(rockUV-vec2(6.,4.))/vec2(4.,4.8);
          float lamp=.075+exp(-dot(a,a))*.75+exp(-dot(b,b))*.63;
          ${fixtures.length ? `for (int i=0; i<${fixtures.length}; ++i) {
            vec3 ray = uWalkLamps[i]-vRock;
            float d2=dot(ray,ray);
            lamp += 3.4*(1.-smoothstep(25.,100.,d2))/(3.5+d2);
          }` : ""}
          totalEmissiveRadiance+=diffuseColor.rgb*vec3(1.44,1.21,.73)*lamp*(.48+.7*coarse);
        }`);
  };
  return material;
}
