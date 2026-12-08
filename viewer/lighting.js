// Compact per-building coordinates survive district batching. One draw can contain
// many different floor heights, occupancies and facade types.
function facadeCoordinates(building, positions) {
  var use = building.arch || "";
  var housing = /residential|tenement|slab_block/.test(use);
  var hotel = use === "hotel_tower" || building.id === "w412742035";
  var office = use === "office_tower" || (!use && !building.structure && building.h > 80);
  var shop = /commercial|shop|mall/.test(use);
  var type = housing ? 1 : hotel ? 3 : office ? 2 : shop ? 4 : 5;
  var hash = 2166136261;
  for (var j = 0; j < building.id.length; j++) hash = Math.imul(hash ^ building.id.charCodeAt(j), 16777619);
  var seed = (hash >>> 0) % 4093;
  var floors = Math.max(1, Math.min(255, building.lv || 1));
  var height = building.source_height || building.h;
  var pitch = Math.max(2.8, Math.min(4.8, (height - 4.5) / Math.max(1, floors - 1)));
  var data = new Uint16Array(positions.length);
  for (var i = 0; i < positions.length; i += 3) {
    var relative = Math.max(0, positions[i+1] - building.o[2]);
    var floor = relative <= 4.5 ? relative/4.5 : 1 + (relative-4.5)/pitch;
    data[i] = seed; data[i+1] = 256*type + floors;
    data[i+2] = Math.min(65535, Math.round(floor*256));
  }
  return new THREE.BufferAttribute(data, 3);
}

function citySurfaceMaterial(night, shadowNormal, ground, fixtures) {
  var mat = new THREE.MeshStandardMaterial({
    vertexColors: true, flatShading: true, roughness: ground ? 1 : .78, side: THREE.DoubleSide
  });
  var lights = (fixtures || []).map(p => new THREE.Vector4(p[0],p[2],-p[1],p[3]));
  mat.customProgramCacheKey = function () { return ground ? "riverbank-surface" : "building-surface-" + lights.length; };
  mat.onBeforeCompile = function (shader) {
    shadowNormal(shader);
    shader.uniforms.uNight = night;
    var vertex = "attribute float glow; varying float vGlow; varying vec3 vModel;\n";
    if (!ground) vertex += "attribute vec3 parcel; varying vec3 vParcel;\n";
    shader.vertexShader = vertex + shader.vertexShader.replace("#include <begin_vertex>",
      "#include <begin_vertex>\n vModel = transformed; vGlow = glow;" + (ground ? "" : " vParcel = parcel;"));
    var common = "uniform float uNight; varying float vGlow; varying vec3 vModel;\n";
    if (ground) {
      shader.fragmentShader = common + shader.fragmentShader.replace("#include <emissivemap_fragment>", `
        #include <emissivemap_fragment>
        if (uNight > .5) {
          if (vGlow > .5) totalEmissiveRadiance += vColor.rgb * vec3(2.4,1.45,.62);
          else totalEmissiveRadiance += vGlow * vec3(.57,.29,.115);
        }`);
      return;
    }
    if (lights.length) {
      shader.uniforms.uFixtures = { value: lights };
      common += "#define FIXTURE_COUNT " + lights.length + "\nuniform vec4 uFixtures[FIXTURE_COUNT];\n";
    }
    shader.fragmentShader = common + FACADE_GLSL + "\n" + shader.fragmentShader.replace("#include <emissivemap_fragment>", `
      #include <emissivemap_fragment>
      shadeFacade(diffuseColor.rgb, totalEmissiveRadiance);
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

void shadeFacade(inout vec3 diffuse, inout vec3 light) {
  float code = floor(vGlow*255.+.5);
  // Parcel identity is discrete. Perspective interpolation can perturb even equal vertex
  // values; snap them before hashing or a single lit room breaks up into bright speckles.
  float seed = floor(vParcel.x + .5);
  float parcelType = floor(vParcel.y + .5);
  float type = floor(parcelType/256.);
  // Towers sharing one selectable site have different tenants and independently lit floors.
  if (code == 231.) { type = 3.; seed += 613.; }
  if (code == 235.) seed += 817.;
  float numberOfFloors = max(1.,mod(parcelType,256.));
  float story = vParcel.z/256.;
  float ht = clamp(story/numberOfFloors,0.,1.);
  vec3 crossN = cross(dFdx(vModel), dFdy(vModel));
  vec3 n = crossN * inversesqrt(max(dot(crossN,crossN),1.e-16));
  float facadeAxis = abs(n.x)>abs(n.z) ? vModel.z : vModel.x;
  bool housing = type < 1.5;
  bool office = type > 1.5 && type < 2.5;
  bool guest = type > 2.5 && type < 3.5;
  float lot = roomHash(vec2(seed,17.));
  float bay = housing ? 3.25 : guest ? 3.75 : office ? 3.05 : 3.6;
  float col = facadeAxis/bay + fract(seed*.618)*3.;
  float fw = fwidth(col), fh = fwidth(story);
  bool glass = code >= 230.;
  bool shopfront = code == 178.;
  float face = 1. - smoothstep(.65,.95,abs(n.y));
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
  if (uNight < .5) {
    if (glass || shopfront || code==162. || code==174.) {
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
    // At subpixel scale, converge toward the block's mean rather than a white speckle.
    float far = smoothstep(.44,1.65,max(fw,fh));
    float mean = office ? .23+.10*lot : rate*.62;
    occupancy = mix(occupancy, mean, .90*far);
    float intensity = shopfront ? .88 : office ? .54 : guest ? .81 : .83;
    light += face*(lamp * pane * occupancy * intensity + diffuse*vec3(.012,.024,.036));
    return;
  }
  float side = .55+.45*abs(n.x*.72+n.z*.68);
  if (code == 130.) {
    light += side*vec3(.22,.083,.026)*(.66+.34*cos(facadeAxis*.062));
  } else if (code == 134. || masonry) {
    float along = (vModel.x*.91+vModel.z*.41)/22.;
    float cones = pow(.5+.5*cos(6.28318*along),mix(1.15,3.6,ht));
    light += face*side*(.018+.20*cones)*vec3(1.,.56,.26)*(.55+.45*ht);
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
  } else if (code == 162.) {
    float panes = .74+.26*aperture(col,.10,.90,fw);
    light += panes*vec3(.038,.19,.17)*(.20+.66*side)*(.35+.65*face);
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
  } else if (code == 174.) {
    float bayLight = .4+.6*pow(.5+.5*cos((vModel.x*.85+vModel.z*.53)*.098),2.);
    vec3 glassTint = mix(vec3(.28,.43,.55),vec3(.76,.52,.31),bayLight);
    light += glassTint*bayLight*(.055+.25*face);
  } else if (code == 186.) {
    light += mix(vec3(.56,.22,.058),vec3(.90,.53,.19),roomHash(vec2(floor(col),floor(story))))*.84;
  } else if (code == 194.) {
    vec3 crownTint = mix(vec3(.48,.76,1.),vec3(1.,.62,.30),smoothstep(.06,.26,diffuse.r-diffuse.b+.12*lot));
    light += crownTint*(.21+.30*side)*(.72+.28*aperture(col,.06,.94,fw));
  } else if (code == 204.) {
    light += diffuse*1.65 + .018;
  }
}`;
