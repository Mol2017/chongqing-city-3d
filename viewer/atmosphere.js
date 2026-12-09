// The sky is fixed to the horizon, including in the river's reflected camera.
// Haze is concentrated over the built-up peninsula and financial district.
function citySky(night, daySun, overview = {value:0}) {
  var material = new THREE.ShaderMaterial({
    uniforms: { uNight: night, uOverview: overview, uSun: {value: daySun.clone().normalize()} }, side: THREE.BackSide, depthWrite: false, depthTest: false, toneMapped: false,
    vertexShader: `
      varying vec3 vDirection;
      void main() {
        vDirection=position;
        vec4 clip=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);
        gl_Position=clip.xyww;
      }`,
    fragmentShader: `
      uniform float uNight, uOverview; uniform vec3 uSun;
      varying vec3 vDirection;
      float cloudNoise(vec3 p) {
        vec3 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
        vec4 k=dot(i,vec3(1.,37.,113.))+vec4(0.,37.,113.,150.);
        vec4 v=mix(fract(sin(k)*14352.37),fract(sin(k+1.)*14352.37),f.x);
        return mix(mix(v.x,v.y,f.y),mix(v.z,v.w,f.y),f.z);
      }
      float quarterGlow(vec2 ray, vec2 centre) {
        vec2 delta=centre-cameraPosition.xz;
        vec2 bearing=delta/max(length(delta),1.);
        return pow(max(0.,dot(ray,bearing)),4.)/(1.+length(delta)*.00023);
      }
      void main() {
        vec3 ray=normalize(vDirection);
        float h=max(ray.y,0.);
        vec2 bearing=ray.xz/max(length(ray.xz),.001);
        float city=quarterGlow(bearing,vec2(-430.,-90.))+.6*quarterGlow(bearing,vec2(-800.,-1550.));
        float haze=exp(-h*7.);
        vec3 dark=mix(vec3(.028,.044,.084),vec3(.170,.190,.231),haze);
        dark+=vec3(.074,.030,.009)*min(1.,city)*exp(-h*12.);
        float below=smoothstep(-.025,.37,-ray.y);
        float aerial=uOverview*below;
        dark=mix(dark,mix(vec3(.105,.149,.206),vec3(.043,.069,.111),below),aerial);
        if(uNight>.5) { gl_FragColor=vec4(dark,1.); return; }
        float sun=max(0.,dot(ray,uSun));
        vec3 day=mix(vec3(.38,.55,.72),vec3(.79,.82,.84),exp(-h*3.2));
        vec3 p=vec3(5.5*ray.x+2.2*ray.z,17.*ray.y+2.5*ray.x,8.*ray.z);
        float veil=.61*cloudNoise(p)+.27*cloudNoise(p*2.08)+.12*cloudNoise(p*4.3);
        day=mix(day,vec3(.85,.87,.88),.21*smoothstep(.38,.76,veil)*smoothstep(.01,.19,h));
        day+=vec3(.11,.085,.052)*pow(sun,8.)+vec3(.06,.055,.045)*pow(sun,90.);
        day=mix(day,mix(vec3(.71,.78,.82),vec3(.57,.68,.74),below),aerial);
        gl_FragColor=vec4(day,1.);
      }`
  });
  var mesh=new THREE.Mesh(new THREE.SphereGeometry(1,32,16),material);
  mesh.renderOrder=-1000; mesh.frustumCulled=false;
  return mesh;
}

// Extract only bright sources from the actual image. A small quarter-resolution
// separable blur keeps window frames sharp and lets lamps bloom into the air.
function nightBloom(renderer) {
  var stage = new THREE.Scene(), camera = new THREE.Camera();
  var geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position",new THREE.Float32BufferAttribute([-1,-1,0, 3,-1,0, -1,3,0],3));
  var quad = new THREE.Mesh(geometry); quad.frustumCulled=false; stage.add(quad);
  var vertex = "varying vec2 uv0; void main(){ uv0=position.xy*.5+.5; gl_Position=vec4(position.xy,0.,1.); }";
  function pass(uniforms, fragment) {
    return new THREE.ShaderMaterial({
      uniforms:uniforms, vertexShader:vertex, fragmentShader:"varying vec2 uv0;\n"+fragment,
      depthTest:false, depthWrite:false, toneMapped:false
    });
  }
  var bright = pass({ image:{value:null}, px:{value:new THREE.Vector2()} }, `
    uniform sampler2D image; uniform vec2 px;
    vec3 extractAt(vec2 uv) {
      vec3 c=pow(texture2D(image,uv).rgb,vec3(2.2));
      float value=dot(c,vec3(.28,.57,.15))*.52+.48*max(c.r,max(c.g,c.b));
      return c*smoothstep(.17,.62,value);
    }
    void main(){
      vec3 s=extractAt(uv0-px)+extractAt(uv0+px)+extractAt(uv0+vec2(px.x,-px.y))+extractAt(uv0+vec2(-px.x,px.y));
      // Square-root storage preserves faint diffuse halos in an 8-bit target.
      gl_FragColor=vec4(sqrt(.25*s),1.);
    }`);
  var blur = pass({ image:{value:null}, delta:{value:new THREE.Vector2()} }, `
    uniform sampler2D image; uniform vec2 delta;
    vec3 sampleLight(vec2 uv){ vec3 encoded=texture2D(image,uv).rgb; return encoded*encoded; }
    void main(){
      vec3 s=.227027*sampleLight(uv0);
      s+=.316216*(sampleLight(uv0+delta*1.384615)+sampleLight(uv0-delta*1.384615));
      s+=.070270*(sampleLight(uv0+delta*3.230769)+sampleLight(uv0-delta*3.230769));
      gl_FragColor=vec4(sqrt(s),1.);
    }`);
  var finish = pass({ image:{value:null}, halo:{value:null} }, `
    uniform sampler2D image,halo;
    void main(){
      vec3 s=pow(texture2D(image,uv0).rgb,vec3(2.2));
      vec3 glow=texture2D(halo,uv0).rgb;
      gl_FragColor=vec4(pow(s+glow*glow*.51,vec3(1./2.2)),1.);
    }`);
  var full, small, temp, size=new THREE.Vector2();
  function prepare() {
    renderer.getDrawingBufferSize(size);
    if (!full) {
      var supportsMSAA=renderer.capabilities.isWebGL2 && THREE.WebGLMultisampleRenderTarget;
      var Target=supportsMSAA ? THREE.WebGLMultisampleRenderTarget : THREE.WebGLRenderTarget;
      // The packed depth/stencil attachment gives the night pass 24-bit depth.
      // At street-level camera distances the 16-bit target overlaps sashes and plaster.
      full=new Target(1,1,{format:THREE.RGBAFormat,stencilBuffer:true});
      if (supportsMSAA) full.samples=2;
      full.texture.encoding=THREE.sRGBEncoding;
      small=new THREE.WebGLRenderTarget(1,1,{depthBuffer:false,stencilBuffer:false});
      temp=small.clone();
    }
    if (full.width !== size.x || full.height !== size.y) {
      full.setSize(size.x,size.y);
      var w=Math.max(1,Math.ceil(size.x/4)), h=Math.max(1,Math.ceil(size.y/4));
      small.setSize(w,h); temp.setSize(w,h);
      bright.uniforms.px.value.set(1.25/size.x,1.25/size.y);
    }
  }
  function draw(material,target) {
    quad.material=material;
    renderer.setRenderTarget(target);
    renderer.render(stage,camera);
  }
  return function render(scene,eye) {
    prepare();
    renderer.setRenderTarget(full);
    renderer.render(scene,eye);
    bright.uniforms.image.value=full.texture;
    draw(bright,small);
    blur.uniforms.image.value=small.texture; blur.uniforms.delta.value.set(1.45/small.width,0);
    draw(blur,temp);
    blur.uniforms.image.value=temp.texture; blur.uniforms.delta.value.set(0,1.45/small.height);
    draw(blur,small);
    finish.uniforms.image.value=full.texture; finish.uniforms.halo.value=small.texture;
    draw(finish,null);
  };
}
