// Use the browser decoder on the published packs, then compare each building
// with the raw scene. Run with Node 18+ from a checkout containing viewer/.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const viewer = path.join(__dirname, "../viewer");
const read = file => fs.readFileSync(path.join(viewer, file));
const context = vm.createContext({
  Blob, DecompressionStream, Response, TextDecoder,
  fetch: async file => new Response(read(file)),
});
vm.runInContext(read("streaming.js").toString(), context);

async function verify() {
  const raw = JSON.parse(read("scene.json"));
  const chunks = Array.from({length:raw.chunks}, (_, i) => read(`scene-${i}.bin`));
  const opening = await context.readScenePack("overview-v5.gz");
  const {buildings, detailPacks, trafficPack} = opening.scene;
  const upgrades = new Map(), surfaces = new Map();
  assert.equal(opening.scene.stats.draft, 0);
  assert.equal(opening.scene.propTemplates.length, 3);
  const files = new Set(Object.values(detailPacks).map(p => p.file));
  for (const file of files) {
    const pack = await context.readScenePack("nearby/" + file);
    for (const [key, [base, records]] of Object.entries(pack.scene)) {
      assert.equal(detailPacks[key].file, file);
      if (key.startsWith("ground/")) {
        surfaces.set(key, records.map(m => m.nt));
        continue;
      }
      for (const [id, record] of Object.entries(records)) {
        assert(!upgrades.has(id), id);
        upgrades.set(id, {record, base, chunks:pack.chunks});
      }
    }
  }
  for (const key of ["roads","streetDetails","terrain","shoreline","hillStairs","streetEdges"]) {
    const layer = opening.scene[key];
    let count = layer.nt, lastEnd = 0;
    for (const [cell, slot, start, length] of layer.refinements || []) {
      assert(start >= lastEnd && start+length <= layer.nt*3, key + " ranges");
      lastEnd = start+length;
      count += surfaces.get(cell)[slot] - length/3;
    }
    assert.equal(count,raw[key].nt,key + " full triangle count");
  }
  assert.equal(buildings.length, raw.buildings.length);
  for (const [i, b] of buildings.entries()) {
    const original = raw.buildings[i], upgrade = upgrades.get(b.id);
    assert.equal(b.id, original.id);
    if (original.detailed) assert(!upgrade, "Opening geometry required for " + b.id);
    function compare(key, field, Type) {
      const {record, chunks:decoder, base} = upgrade?.record[key] ? upgrade :
        {record:b, chunks:opening.chunks, base:0};
      const [chunk, offset, count] = field ? original[key][field] : original[key];
      const values = decoder.view(field ? record[key][field] : record[key], Type, base);
      const source = chunks[chunk].subarray(offset, offset + count * Type.BYTES_PER_ELEMENT);
      assert(source.equals(Buffer.from(values.buffer)), `${b.id} ${key} ${field || ""}`);
    }
    for (const key of ["mesh", "transparentMesh", "daylightMesh"]) {
      if (!original[key]) continue;
      compare(key, "pos", Uint16Array);
      compare(key, "col", Uint8Array);
      compare(key, "idx", original[key].i32 ? Uint32Array : Uint16Array);
    }
    if (original.windowBays) compare("windowBays", null, Uint16Array);
  }
  const traffic = await context.readScenePack("nearby/" + trafficPack.file);
  assert(JSON.stringify(traffic.scene) === JSON.stringify(raw.roadTraffic));
  console.log(`Matched ${buildings.length} buildings and road traffic against the raw scene.`);
}
verify().catch(error => { console.error(error); process.exitCode = 1; });
