/* Exercise the same clock, position and door transforms as the browser, over two complete legs. */
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const THREE = require("../viewer/vendor/three.min.js");
const viewer = path.join(__dirname, "../viewer");
const entry = JSON.parse(fs.readFileSync(path.join(viewer, "scene.json"))).buildings.find(
  (b) => b.cableway,
);
const ctx = vm.createContext({ THREE });
vm.runInContext(fs.readFileSync(path.join(viewer, "cableway.js"), "utf8"), ctx);
const route = entry.cableway,
  service = ctx.cablewayService(route);
const tracks = entry.moving.map((j) => {
  const pivot = new THREE.Group();
  const parts = j.pieces.map((p) => ({ role: p.role, travel: p.travel, pivot: new THREE.Group() }));
  service.add(j, pivot, parts);
  return { j, pivot, parts };
});
const [a, b] = tracks,
  start = route.path[0],
  end = route.path[route.path.length - 1];
const course = new THREE.Vector3(route.direction[0], 0, -route.direction[1]);
const normal = new THREE.Vector3(-route.direction[1], 0, -route.direction[0]);
const p0 = new THREE.Vector3(start[1], start[3], -start[2]),
  p1 = new THREE.Vector3(end[1], end[3], -end[2]);
let prev,
  smallest = Infinity,
  openSamples = 0;
const pose = (t) => {
  service.update(t);
  return a.pivot.position.clone();
};
const full = 2 * (route.dwell + route.travel);
for (let tick = 0; tick <= full * 4; tick++) {
  const t = tick / 4;
  const here = pose(t),
    next = pose(t + 0.001);
  service.update(t);
  const speed = here.distanceTo(next) * 1000;
  assert(speed < 5.1);
  if (prev) assert(prev.distanceTo(here) < 1.3);
  prev = here;
  for (const car of tracks) {
    const delta = car.pivot.position.clone().sub(p0);
    assert(Math.abs(delta.dot(normal) - car.j.lateral) < 0.00003);
    assert(car.pivot.quaternion.angleTo(new THREE.Quaternion()) < 1e-7);
    const doors = car.parts.filter((p) => p.role === "door");
    if (doors.some((p) => p.pivot.position.length() > 0.01)) {
      assert(speed < 0.001);
      openSamples++;
    }
    for (const sign of [-1, 1]) {
      const pair = doors.filter((p) => Math.sign(p.travel) === sign);
      assert.equal(pair.length, 2);
      assert(pair[0].pivot.position.distanceTo(pair[1].pivot.position) < 1e-9);
    }
  }
  smallest = Math.min(smallest, here.distanceTo(b.pivot.position));
}
assert(openSamples > 150 && Math.abs(smallest - 7.2) < 0.001);
for (const [t, at] of [
  [165, p1],
  [435, p0],
]) {
  pose(t);
  assert(a.pivot.position.distanceTo(at.clone().addScaledVector(normal, a.j.lateral)) < 0.001);
  assert(
    a.parts
      .filter((p) => p.role === "door")
      .every((p) => Math.abs(p.pivot.position.length() - 0.77) < 1e-8),
  );
}
assert(pose(0).distanceTo(pose(full)) < 1e-8);
console.log(
  "Checked both cabins at 0.25 s intervals for",
  full,
  "s. Minimum centre separation",
  smallest.toFixed(2),
  "m; doors open only while stopped.",
);
