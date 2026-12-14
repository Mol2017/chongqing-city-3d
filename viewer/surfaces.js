// Keep downloads geographically grouped, but cull the dense pieces separately.
// Position, colour and material bytes in the source geometry remain authoritative.
function surfaceSubset(source, indices) {
  const result = new THREE.BufferGeometry();
  const map = new Uint32Array(source.attributes.position.count);
  const vertices = [];
  for (let i = 0; i < indices.length; i++) {
    const old = indices[i];
    if (!map[old]) map[old] = vertices.push(old);
    indices[i] = map[old] - 1;
  }
  const Index = vertices.length < 65536 ? Uint16Array : Uint32Array;
  result.setIndex(new THREE.BufferAttribute(new Index(indices), 1));
  for (const [name, attr] of Object.entries(source.attributes)) {
    const width = attr.itemSize, data = new attr.array.constructor(vertices.length * width);
    for (let i = 0; i < vertices.length; i++) {
      for (let k = 0; k < width; k++) data[i*width+k] = attr.array[vertices[i]*width+k];
    }
    result.setAttribute(name, new THREE.BufferAttribute(data, width, attr.normalized));
  }
  if (!vertices.length) {
    result.boundingBox = new THREE.Box3();
    result.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 0);
    return result;
  }
  result.computeBoundingBox();
  result.computeBoundingSphere();
  return result;
}

// As each replacement lands, retire its exact coarse range. Once all ranges
// have been replaced, free the old GPU buffers, retaining any untiled faces.
function retireSurface(mesh, offset, length) {
  const g = mesh.geometry, ranges = g.userData.refinements;
  if (g.userData.remaining === undefined) g.userData.remaining = ranges.length;
  if (--g.userData.remaining > 0) {
    g.index.array.fill(0, offset, offset+length);
    g.index.needsUpdate = true;
    return;
  }
  const live = [];
  let pos = 0;
  for (const [, , start, count] of ranges) {
    for (; pos < start; pos++) live.push(g.index.array[pos]);
    pos = start + count;
  }
  for (; pos < g.index.count; pos++) live.push(g.index.array[pos]);
  // The mesh is also the transform parent of the new pieces.
  mesh.geometry = surfaceSubset(g, live);
  g.dispose();
}

// Trees along the river are not exact translates. Some have irregular crowns,
// and every point has already been quantized in world coordinates. Share the
// topology, and fetch each instance's unmodified XYZ from one texture row.
function propMaterial(base, positions) {
  const mat = base.clone();
  mat.color = base.color;
  mat.customProgramCacheKey = () => "street-props-" + base.customProgramCacheKey();
  mat.onBeforeCompile = (shader, renderer) => {
    base.onBeforeCompile(shader, renderer);
    shader.uniforms.propPoints = {value:positions};
    shader.vertexShader = "uniform highp sampler2D propPoints;\n" +
      shader.vertexShader.replace("#include <begin_vertex>",
        "vec3 transformed = texelFetch(propPoints, ivec2(gl_VertexID, gl_InstanceID), 0).xyz;");
  };
  return mat;
}

function propInstances(source, material, pattern, starts) {
  const attrs = source.attributes, width = 1 + Math.max(...pattern);
  const n = starts.length, pixels = new Float32Array(width*n*4);
  const colors = new Float32Array(n*3), glow = new Uint8Array(n);
  const g = new THREE.InstancedBufferGeometry();
  g.instanceCount = n;
  g.setIndex(pattern);
  for (let i = 0; i < n; i++) {
    const start = starts[i];
    colors.set(attrs.color.array.subarray(3*start, 3*start+3), 3*i);
    glow[i] = attrs.glow.array[start];
    for (let j = 0; j < width; j++) {
      const to = 4*(i*width+j), from = 3*(start+j);
      for (let k = 0; k < 3; k++) pixels[to+k] = attrs.position.array[from+k];
    }
  }
  g.setAttribute("position", new THREE.BufferAttribute(attrs.position.array.slice(3*starts[0], 3*(starts[0]+width)), 3));
  g.setAttribute("color", new THREE.InstancedBufferAttribute(colors, 3));
  g.setAttribute("glow", new THREE.InstancedBufferAttribute(glow, 1, true));
  g.boundingBox = new THREE.Box3().setFromBufferAttribute(new THREE.BufferAttribute(pixels, 4));
  g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere());
  const texture = new THREE.DataTexture(pixels, width, n, THREE.RGBAFormat, THREE.FloatType);
  texture.needsUpdate = true;
  const mesh = new THREE.Mesh(g, propMaterial(material, texture));
  mesh.customDepthMaterial = propMaterial(new THREE.MeshDepthMaterial({depthPacking:THREE.RGBADepthPacking}), texture);
  g.addEventListener("dispose", () => {
    texture.dispose(); mesh.material.dispose(); mesh.customDepthMaterial.dispose();
  });
  return mesh;
}

function takeProps(g, material, templates, maxSize, output) {
  const idx = g.index.array, color = g.attributes.color.array, glow = g.attributes.glow.array;
  const matches = templates.map(() => []);
  for (let k = 0; k < idx.length; k += 3) {
    for (let t = 0; t < templates.length; t++) {
      const pattern = templates[t], start = idx[k] - pattern[0];
      if (start < 0 || k+pattern.length > idx.length || idx[k+1] !== start+pattern[1]) continue;
      let i = 2;
      while (i < pattern.length && idx[k+i] === start+pattern[i]) i++;
      if (i !== pattern.length) continue;
      const width = 1 + Math.max(...pattern);
      let j = start+1;
      while (j < start+width && glow[j] === glow[start] &&
             color[3*j] === color[3*start] && color[3*j+1] === color[3*start+1] &&
             color[3*j+2] === color[3*start+2]) j++;
      if (j === start+width) matches[t].push(k);
      k += pattern.length-3;
      break;
    }
  }
  const mask = new Uint8Array(idx.length/3);
  matches.forEach((offsets,t) => {
    const pattern = templates[t];
    // Tiny batches cost more in draw calls than they save in buffers.
    if (offsets.length*pattern.length < 3600) return;
    for (let i = 0; i < offsets.length; i += maxSize) {
      const starts = offsets.slice(i,i+maxSize).map(k => {
        mask.fill(1,k/3,(k+pattern.length)/3);
        return idx[k] - pattern[0];
      });
      output.push(propInstances(g,material,pattern,starts));
    }
  });
  return mask;
}

function surfaceMeshes(g, parent, templates, capabilities) {
  const result = [], material = parent.material;
  const idx = g.index.array, p = g.attributes.position.array;
  const outdoor = templates && capabilities.isWebGL2 && capabilities.maxVertexTextures > 0;
  const mask = outdoor && idx.length >= 3600 ?
    takeProps(g, material, templates, capabilities.maxTextureSize, result) : null;
  const center = g.boundingBox.getCenter(new THREE.Vector3());
  const size = g.boundingBox.getSize(new THREE.Vector3());
  const split = idx.length > 36000 && Math.max(size.x,size.z) > 170;
  if (!result.length && !split) result.push(new THREE.Mesh(g,material));
  else {
    const bins = [[],[],[],[]];
    for (let i = 0; i < idx.length; i+=3) {
      if (mask && mask[i/3]) continue;
      const a = idx[i], b = idx[i+1], c = idx[i+2];
      const east = split && size.x > 140 && p[3*a]+p[3*b]+p[3*c] > 3*center.x;
      const south = split && size.z > 140 && p[3*a+2]+p[3*b+2]+p[3*c+2] > 3*center.z;
      bins[Number(east)+2*Number(south)].push(a,b,c);
    }
    for (const bin of bins) if (bin.length) result.push(new THREE.Mesh(surfaceSubset(g,bin),material));
  }
  for (const child of result) {
    child.castShadow = parent.castShadow;
    child.receiveShadow = parent.receiveShadow;
    child.renderOrder = parent.renderOrder;
  }
  return result;
}
