// Verify draw geometry on the same Three.js revision as the viewer.
const {strict: assert} = require("node:assert");
const fs = require("node:fs");
const vm = require("node:vm");
const THREE = require("../viewer/vendor/three.min.js");
const env = vm.createContext({THREE});
vm.runInContext(fs.readFileSync(require.resolve("../viewer/surfaces.js"), "utf8"), env);

function fixture(n) {
  const g = new THREE.BufferGeometry();
  const pos = new Float32Array(n*9), col = new Float32Array(n*9);
  const glow = new Uint8Array(n*3);
  for (let i=0; i<n; i++) {
    pos.set([i,0,0, i+1,2,0, i,3,5], i*9);
    col.fill(i/n,i*9,i*9+9);
    glow.fill(i%255,i*3,i*3+3);
  }
  g.setAttribute("position", new THREE.BufferAttribute(pos,3));
  g.setAttribute("color", new THREE.BufferAttribute(col,3));
  g.setAttribute("glow", new THREE.BufferAttribute(glow,1,true));
  g.setIndex(Array.from({length:n*3},(_,i)=>i));
  g.computeBoundingBox();
  const parent = new THREE.Mesh(g, new THREE.MeshStandardMaterial());
  parent.receiveShadow = parent.castShadow = true;
  return parent;
}

const parent = fixture(5);
let disposed = 0;
parent.geometry.addEventListener("dispose",()=>disposed++);
parent.geometry.userData.refinements = [["first",0,3,3],["later",0,9,3]];
env.retireSurface(parent,9,3);
assert.equal(disposed,0);
assert.deepEqual([...parent.geometry.index.array.slice(9,12)],[0,0,0]);
env.retireSurface(parent,3,3);
assert.equal(disposed,1);
assert.equal(parent.geometry.index.count,9);
assert.deepEqual([...parent.geometry.attributes.glow.array],[0,0,0,2,2,2,4,4,4]);
assert(parent.geometry.attributes.glow.normalized);
const empty = fixture(2);
empty.geometry.userData.refinements = [["full",0,0,6]];
env.retireSurface(empty,0,6);
assert.equal(empty.geometry.index.count,0);
assert.equal(empty.geometry.boundingSphere.radius,0);

const road = fixture(1201);
const g = road.geometry;
g.attributes.glow.array[1] = 25; // Never share a triangle with varying glow.
const caps = {isWebGL2:true, maxVertexTextures:8, maxTextureSize:512};
const parts = env.surfaceMeshes(g,road,[[0,1,2]],caps);
let triangles = 0, instances = 0;
for (const mesh of parts) {
  assert(mesh.castShadow && mesh.receiveShadow);
  const geo = mesh.geometry;
  if (!geo.isInstancedBufferGeometry) {
    triangles += geo.index.count/3;
    assert.equal(geo.attributes.glow.array[1],25);
    continue;
  }
  assert(geo.instanceCount<=caps.maxTextureSize);
  const shader = {uniforms:{}, vertexShader:"#include <begin_vertex>"};
  mesh.material.onBeforeCompile(shader);
  assert.match(shader.vertexShader,/texelFetch/);
  assert(mesh.customDepthMaterial);
  const texture = shader.uniforms.propPoints.value;
  for (let k=0; k<geo.instanceCount; k++) {
    instances++;
    assert.equal(geo.attributes.glow.array[k],instances%255);
    assert.equal(geo.attributes.color.array[3*k],g.attributes.color.array[instances*9]);
    for (let j=0; j<3; j++) {
      const offset=(k*3+j)*4, from=instances*9+j*3;
      assert.deepEqual([...texture.image.data.slice(offset,offset+3)], [...g.attributes.position.array.slice(from,from+3)]);
    }
  }
  geo.dispose();
}
assert.equal(instances,1200);
assert.equal(triangles,1);
const legacy = env.surfaceMeshes(g,road,[[0,1,2]],{...caps,isWebGL2:false});
assert.equal(legacy[0].geometry,g);
const dense = fixture(12100);
const split = env.surfaceMeshes(dense.geometry,dense,null,caps);
assert.equal(split.length,2);
assert.equal(split.reduce((n,m)=>n+m.geometry.index.count,0),dense.geometry.index.count);
console.log("Verified out-of-order replacement, culling partitions, instanced data and WebGL 1 fallback.");
