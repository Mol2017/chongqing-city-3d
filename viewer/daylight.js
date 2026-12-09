// Four daylight panoramas of the model, looking out from Chaotianmen, Jiangbeizui,
// Jiefangbei and the south bank. Rows run from top to bottom in the JPEG.
const facadeDayMap = { value: null };
const facadeDayMapReady = { value: 0 };
const facadeProbeSites = [
  new THREE.Vector3(434,306,-748), new THREE.Vector3(-465,260,-1110),
  new THREE.Vector3(-520,350,150), new THREE.Vector3(1090,248,-790)
];
const DAY_FACADE_GLSL = `
uniform sampler2D uDayFacadeMap;
uniform float uDayMapReady;
uniform vec3 uDayProbe[4];
${citySkyAtlasUV}

vec3 probeColor(vec3 dir, float height, float row) {
  // Parallax in elevation puts the reflected skyline lower on the upper floors.
  dir.y+=clamp(height/560.,-.36,.45)*length(dir.xz);
  vec2 uv=citySkyAtlasUV(dir);
  return texture2D(uDayFacadeMap,vec2(uv.x,(3.-row+uv.y)*.25)).rgb;
}

vec3 daySurroundings(vec3 dir) {
  if (uDayMapReady<.5) return mix(vec3(.105,.119,.121),vec3(.35,.45,.54),smoothstep(-.30,.38,dir.y));
  vec2 p=vModel.xz;
  vec2 a=p-uDayProbe[0].xz, b=p-uDayProbe[1].xz;
  vec2 c=p-uDayProbe[2].xz, d=p-uDayProbe[3].xz;
  vec4 w=115600./(vec4(dot(a,a),dot(b,b),dot(c,c),dot(d,d))+115600.);
  w*=w; w/=dot(w,vec4(1.));
  vec3 s=w.x*probeColor(dir,vModel.y-uDayProbe[0].y,0.) + w.y*probeColor(dir,vModel.y-uDayProbe[1].y,1.)
        +w.z*probeColor(dir,vModel.y-uDayProbe[2].y,2.) + w.w*probeColor(dir,vModel.y-uDayProbe[3].y,3.);
  return pow(s,vec3(2.2));
}

// The base glass carries the interior colour. The skyline is an indirect specular
// contribution so a shaded facade can still catch light from across the river.
void dayFacade(float code, vec3 n, float story, float col, float seed, float type,
               inout vec3 base, inout vec3 spec, inout float rough, inout float metal) {
  bool sail=code==170., tower=code==224., canopy=code==225.;
  bool alloy=code==166. || code==222. || code==223. || code==226. || code==228.;
  bool shop=code==178., jade=code==162.;
  bool glazed=sail || tower || canopy || jade || shop || code==174. || code>=230.;
  float upright=1.-smoothstep(.66,.96,abs(n.y));
  if (!glazed && !alloy) {
    float streetShade=mix(.78,1.,smoothstep(0.,3.1,story));
    base*=mix(.97,streetShade,upright);
    if (code==227. && upright>.20) {
      float across=abs(n.x)>abs(n.z) ? vModel.z : vModel.x;
      float course=(vModel.y-188.22)/.90;
      float block=across/2.6+.5*mod(floor(course),2.);
      float joint=aperture(course,.016,.985,fwidth(course))*aperture(block,.009,.991,fwidth(across)/2.6);
      base*=vec3(.89,.91,.92)*(.85+.15*joint+.032*(fieldNoise(vec2(across*.7,course*.4))-.5));
    }
    if (code==0. && type<4.5 && base.g<1.13*base.r) {
      float lot=roomHash(vec2(seed,17.));
      float plaster=fieldNoise(vec2(col*.58,vModel.y*.15))-.5;
      base*=vec3(.95+.06*lot,.96+.036*lot,.99-.035*lot)*(1.+.052*plaster*upright);
    }
    return;
  }
  vec3 eye=normalize(cameraPosition-vModel);
  vec2 along=vec2(.9324,.3614);
  float span=dot(vModel.xz-vec2(434.,-748.),along);
  float fold=span/4.55;
  float foldWidth=fwidth(fold);
  float ndv=clamp(abs(dot(eye,n)),0.,1.);
  float grazing=pow(1.-ndv,3.);
  vec3 environment=daySurroundings(reflect(-eye,n));
  environment=mix(vec3(dot(environment,vec3(.2126,.7152,.0722))),environment,.78);
  if (canopy) {
    // The glass follows the barrel section; the adjacent metal returns have
    // their own geometry, normals and cast shadows.
    float panel=aperture(fold,.014,.986,foldWidth);
    base=vec3(.041,.075,.087)*(.87+.13*panel);
    rough=.20;
    spec+=environment*vec3(.94,1.,1.02)*mix(.32,.76,grazing);
    return;
  }
  if (alloy) {
    float finish=code==166. ? .86 : code==223. ? .55 : code==226. ? .17 : .79;
    if (code==223.) {
      float across=dot(vModel.xz,vec2(-along.y,along.x))+.37*vModel.y;
      finish*=.88+.12*aperture(fold,.018,.982,foldWidth)*aperture(across/1.35,.018,.982,fwidth(across)/1.35);
    }
    base*=finish*vec3(.96,.99,1.);
    rough=code==222. ? .42 : .34; metal=code==166. ? .20 : .34;
    spec+=environment*(code==226. ? .035 : .10+.19*grazing);
    return;
  }
  float u=(sail || tower) ? (abs(dot(n.xz,along))>.73 ? dot(vModel.xz,vec2(-along.y,along.x)) : span)/1.56 : shop ? col*1.80 : col;
  float fw=fwidth(u), fh=fwidth(story);
  float resolved=1.-smoothstep(.32,1.25,max(fw,fh));
  float room=mix(.5,roomHash(vec2(floor(u)+seed,floor(story))),resolved);
  float suite=mix(.5,roomHash(vec2(floor(u/3.0)+seed,floor(story)*.83)),resolved);
  float pane=aperture(u,.029,.971,fw);
  // Tower spandrels and sail louvres are already modeled at each real storey.
  // Individual apartment windows also have physical openings and need no second grid.
  if (!(sail || tower || jade || code==255.)) {
    pane*=aperture(story,.105,.948,fh);
  }
  if (sail) pane*=aperture(u/3.,.044,.956,fw/3.);
  if (code==255. || jade) pane=1.;
  pane=mix(1.,pane,upright);
  float luma=dot(base,vec3(.2126,.7152,.0722));
  vec3 tint=clamp(base/max(luma,.025),vec3(.52),vec3(1.44));
  vec3 glass=sail ? vec3(.045,.054,.064) : tower ? vec3(.038,.054,.062)
           : jade ? vec3(.044,.119,.111)
           : mix(vec3(.025,.044,.054),vec3(.090,.116,.128),clamp(luma,0.,.8));
  if (shop) glass=mix(glass,vec3(.094,.071,.050),.39);
  glass*=mix(vec3(1.),tint,jade || sail ? .20 : .53)*(.60+.42*room+.32*suite);
  // The jamb and head of the recess occlude different pieces of the room as
  // the observer moves. Pre-filter the intervals and fade individual blinds at distance.
  vec2 sight=vec2(dot(eye.xz,vec2(n.z,-n.x)),eye.y)/max(.36,ndv);
  float inside=aperture(u+.24*sight.x,.10,.91,fw)*aperture(story+.17*sight.y,.12,.94,fh);
  float blind=step(.56,suite)*aperture(story,.72-.36*room,.93,fh)*resolved*upright;
  if (!(shop || jade)) {
    glass*=.72+.28*inside;
    glass=mix(glass,mix(vec3(.155,.153,.133),vec3(.235,.229,.201),room),blind*(sail || tower ? .23 : .60));
  }
  float coating=sail ? .29 : tower ? .28 : jade ? .22 : shop ? .165 : .19;
  vec3 frame=sail ? vec3(.65,.67,.66) : tower ? vec3(.36,.39,.40) : vec3(.105,.124,.13);
  base=mix(frame,glass,pane);
  vec3 refl=environment*mix(vec3(1.),tint,.21)*mix(coating,.77,grazing);
  rough=mix(.44,sail ? .25 : .21,pane);
  spec+=refl*mix(.23,1.,pane);
}
`;

// Used only by the offline atlas exporter on its dedicated fixed-shot page.
function createFacadeProbeCapture(renderer, scene, buildings) {
  const host = buildings.find(b => b.id === "raffles_city");
  const camera = new THREE.PerspectiveCamera(90,1,1,22000);
  camera.userData.bakeReflection = true;
  const directions = [[1,0,0],[-1,0,0],[0,0,1],[0,0,-1],[0,1,0],[0,-1,0]];
  return function capture(row,face) {
    if (host) host.group.visible = row !== 0;
    facadeDayMapReady.value = 0; // Never feed yesterday's reflections back into the bake.
    renderer.setSize(256,256,false);
    camera.position.copy(facadeProbeSites[row]);
    camera.up.set(0, face < 4 ? 1 : 0, face === 4 ? -1 : face === 5 ? 1 : 0);
    camera.lookAt(camera.position.clone().add(new THREE.Vector3(...directions[face])));
    camera.updateMatrixWorld();
    renderer.shadowMap.needsUpdate = true;
    renderer.render(scene,camera);
    return renderer.domElement.toDataURL("image/png");
  };
}
