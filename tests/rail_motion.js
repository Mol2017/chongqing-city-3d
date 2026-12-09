/* Test the normal viewer's four timetables, including simultaneous trains and the shot clock. */
const assert = require("node:assert/strict");
const fs = require("node:fs"),
  path = require("node:path"),
  vm = require("node:vm");
const THREE = require("../viewer/vendor/three.min.js");
const root = path.resolve(__dirname, "../viewer");
const data = JSON.parse(fs.readFileSync(path.join(root, "scene.json"))).railTransit;
const ctx = vm.createContext({
  THREE,
  document: { createElement: () => ({ getContext: () => ({ fillRect() {}, fillText() {} }) }) },
});
vm.runInContext(fs.readFileSync(path.join(root, "rail.js"), "utf8"), ctx);
const specs = vm.runInContext("railSpecs", ctx);
for (const line of data.lines) {
  for (const [i, track] of line.tracks.entries()) {
    const d = i ? -1 : 1,
      spec = specs[line.id],
      schedule = ctx.railTimetable(track, d, spec);
    let smallest = Infinity,
      prev;
    for (let t = 0; t <= schedule.duration; t += 0.2) {
      const s = schedule.sample(t);
      assert(s.speed <= spec.speed + 1e-8);
      if (prev) {
        assert((s.s - prev.s) * d >= -1e-7);
        assert(Math.abs(s.s - prev.s) <= spec.speed * 0.2 + 0.001);
        assert(Math.abs(s.speed - prev.speed) <= Math.max(spec.accel, spec.brake) * 0.2 + 0.001);
      }
      if (s.doors > 0) {
        assert.equal(s.speed, 0);
        assert(track.stops.some((st) => st.s === s.s));
      }
      const next = schedule.sample(t + spec.headway);
      if (next) smallest = Math.min(smallest, Math.abs(next.s - s.s) - spec.pitch * 6);
      prev = s;
    }
    for (const stop of track.stops) assert.equal(schedule.sample(schedule.arrivals[stop.name] + 4).doors, 1);
    assert(smallest > 150);
    console.log("Line", line.id, d, "minimum same-direction clear gap", smallest.toFixed(1), "m");
  }
}
const scene = new THREE.Scene(),
  service = ctx.cityRailTransit(scene, data, { value: 0 }, []);
// The scenic view opens on the front carriage emerging from the northeast portal.
const inbound = data.lines.find(line => line.id === "2").tracks[1];
const inboundSchedule = ctx.railTimetable(inbound, -1, specs["2"]);
const stop = inbound.stops.find(stop => stop.name === "李子坝").s;
for (const now of [0, 43, 280, 682.5]) {
  const delay = service.photoDelay(now);
  assert(delay >= 0 && delay < specs["2"].headway);
  const age = (now + delay + inboundSchedule.arrivals["黄花园"] + 3) % specs["2"].headway;
  const trains = Array.from({length:Math.ceil(inboundSchedule.duration / specs["2"].headway)},
    (_,i) => inboundSchedule.sample(age + i * specs["2"].headway)).filter(Boolean);
  assert(trains.some(t => t.speed > 0 && t.doors === 0 &&
    t.s - 3 * specs["2"].pitch < stop - 60 && t.s + 3 * specs["2"].pitch > stop - 60));
}
const cars = scene.children.filter((m) => m.isInstancedMesh);
let previous,
  open = 0;
for (let tick = 0; tick <= 2400; tick++) {
  const t = tick * 0.25;
  service.update(t);
  const view = service.focus(t);
  if (previous) {
    assert(view.at.distanceTo(previous.at) < 6.5, "continuous following camera target");
    assert(view.offset.distanceTo(previous.offset) < 4, "continuous camera bearing");
  }
  for (const mesh of cars) {
    assert(mesh.count <= mesh.instanceMatrix.count);
    for (let i = 0; i < mesh.count; i++) {
      const attr = mesh.geometry.attributes.railState;
      assert(attr.getX(i) <= attr.getY(i));
      if (attr.getZ(i) !== 0) open++;
    }
  }
  previous = view;
}
assert(open > 0);
