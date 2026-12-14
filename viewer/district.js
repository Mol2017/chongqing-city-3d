// Group static street buildings by neighbourhood while retaining each building's triangle range for picking.
function districtTiles(records, chunks, decode, material) {
  var tiles = new Map();
  records.forEach(function (b) {
    var key = Math.floor(b.o[0] / 360) + "," + Math.floor(b.o[1] / 360);
    if (!tiles.has(key)) tiles.set(key, []);
    tiles.get(key).push(b);
  });
  // Split only dense neighbourhoods for view culling. All subtiles keep the
  // 360 m parent key, and therefore share the same download and retry.
  const groups = [];
  for (const members of tiles.values()) {
    if (members.length < 35) { groups.push(members); continue; }
    const cells = [[],[],[],[]];
    for (const b of members) {
      const x = Math.floor(b.o[0]/180) & 1, y = Math.floor(b.o[1]/180) & 1;
      cells[x + 2*y].push(b);
    }
    groups.push(...cells.filter(cell => cell.length));
  }
  return groups.map(function (members) {
    const g = districtGeometry(members, chunks, decode);
    var mesh = new THREE.Mesh(g, material);
    mesh.userData.members = members;
    return mesh;
  });
}

function districtGeometry(members, chunks, decode, descriptor = b => b.mesh) {
  var nv = members.reduce((n, b) => n + descriptor(b).nv, 0);
  var ni = members.reduce((n, b) => n + descriptor(b).nt * 3, 0);
  var pos = new Float32Array(nv*3), col = new Float32Array(nv*3), glow = new Uint8Array(nv);
  var parcel = new Uint16Array(nv*3);
  var idx = nv < 65536 ? new Uint16Array(ni) : new Uint32Array(ni);
  var v = 0, k = 0, g = new THREE.BufferGeometry();
  members.forEach(function (b) {
    var part = decode(descriptor(b), chunks, b, true);
    parcel.set(part.attributes.parcel.array, v*3);
    pos.set(part.attributes.position.array, v*3);
    col.set(part.attributes.color.array, v*3);
    glow.set(part.attributes.glow.array, v);
    for (var j = 0; j < part.index.count; j++) idx[k+j] = v + part.index.array[j];
    b.tileRange = { geometry: g, vertex: v, vertexCount: part.attributes.position.count, index: k, end: k + part.index.count };
    k += part.index.count;
    v += part.attributes.position.count;
  });
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  g.setAttribute("color", new THREE.BufferAttribute(col, 3));
  g.setAttribute("glow", new THREE.BufferAttribute(glow, 1, true));
  g.setAttribute("parcel", new THREE.BufferAttribute(parcel, 3));
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  g.computeBoundingSphere(); g.computeBoundingBox();
  return g;
}

function selectedDistrictGeometry(b) {
  var range = b.tileRange, src = range.geometry, g = new THREE.BufferGeometry();
  Object.keys(src.attributes).forEach(function (name) {
    var a = src.attributes[name], start = range.vertex * a.itemSize;
    var data = a.array.slice(start, start + range.vertexCount * a.itemSize);
    g.setAttribute(name, new THREE.BufferAttribute(data, a.itemSize, a.normalized));
  });
  var idx = src.index.array.slice(range.index, range.end);
  for (var i = 0; i < idx.length; i++) idx[i] -= range.vertex;
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  return g;
}
