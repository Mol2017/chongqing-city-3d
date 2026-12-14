// Exercise the download budget and retry behaviour without network timings.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const viewer = process.argv[2] || path.resolve(__dirname,"../viewer");
const THREE = require(path.join(viewer, "vendor/three.min.js"));

async function check(saveData) {
  const active = new Map(), received = new Set(), decode = [];
  const listeners = new EventTarget();
  const targets = Array.from({length:60}, (_,i)=>({
    ids:new Set([String(i)]), key:String(i), file:i+".gz", bytes:256*1024,
    bounds:new THREE.Sphere(new THREE.Vector3(0,0,-5-i),1),
    upgrade() {
      assert(!received.has(i));
      received.add(i);
    },
  }));
  let last, focus = "0", once = true;
  const ctx = vm.createContext({
    window:listeners,document:listeners,THREE,AbortController, navigator:{onLine:true,connection:{saveData}},
    setTimeout,clearTimeout,matchMedia:()=>({matches:true}),
  });
  vm.runInContext(fs.readFileSync(path.join(viewer,"streaming.js"),"utf8"),ctx);
  ctx.fetchScenePack = (file,signal,cache,priority) => new Promise((resolve,reject)=>{
    const i = parseInt(file.split("/").pop(),10);
    assert(!active.has(i));
    active.set(i,{priority, finish(){
      active.delete(i);
      // A bad pack must return its slot and budget before retry.
      if(i===38 && once){once=false;reject(Error("offline"));return;}
      resolve(i);
    }});
  });
  ctx.decodeScenePack = i => new Promise(resolve=>{
    decode.push(()=>resolve({scene:{[i]:[0,{}]}}));
  });
  const controls = new THREE.EventDispatcher();
  controls.target = new THREE.Vector3(0,0,-5);
  const view=ctx.streamViewDetails({targets,camera:new THREE.PerspectiveCamera(60,1,.1,100),
    controls,focus:()=>focus,paused:()=>false,changed:()=>{},report:r=>last=r});
  const next = () => new Promise(resolve=>setImmediate(resolve));
  const wait = () => new Promise(resolve=>setTimeout(resolve,280));
  await wait();
  assert.equal(active.size,3);
  let maxActive=0, maxDecode=0, retried=false, moved=false;
  for(let tick=0;tick<100 && received.size<targets.length;tick++) {
    maxActive=Math.max(active.size,maxActive);
    if(!saveData && !moved && active.size===8){
      moved=true;
      focus="59";
      view.schedule();
      await wait();
      assert.equal(active.get(59)?.priority,"auto","new viewpoint has a foreground slot");
    }
    if(last.failed && !retried){retried=true;view.retry();await wait();}
    for(const transfer of [...active.values()]) transfer.finish();
    await next();
    maxDecode=Math.max(maxDecode,decode.length);
    for(const finish of decode.splice(0)) finish();
    await next();
  }
  assert.equal(maxActive,saveData ? 3 : 8);
  assert.equal(maxDecode,3);
  assert.equal(received.size,60);
  assert.equal(last.progress,1);
  assert(retried);
  assert.equal(last.failed,false);
}
Promise.all([check(false),check(true)]).then(()=>console.log("Verified streaming limits, view changes and retries."))
  .catch(error=>{console.error(error);process.exitCode=1;});
