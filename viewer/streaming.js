// The coarse scene is self-contained; all requests after it are optional.
async function readScenePack(url, signal) {
  const response = await fetch(url, {signal});
  if (!response.ok) throw new Error(url + " " + response.status);
  let buffer = await response.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  if (bytes[0] === 0x1f && bytes[1] === 0x8b) {
    if (typeof DecompressionStream === "function") {
      const stream = new Blob([buffer]).stream().pipeThrough(new DecompressionStream("gzip"));
      buffer = await new Response(stream).arrayBuffer();
    } else {
      const {gunzipSync} = await import("./vendor/gunzip.mjs");
      buffer = gunzipSync(bytes).buffer;
    }
  }
  const length = new DataView(buffer).getUint32(0, true);
  const scene = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, length)));
  const start = 4 + Math.ceil(length / 4) * 4;
  const chunks = {view: (ref, Type) => new Type(buffer, start + ref[1], ref[2])};
  return {scene, chunks};
}

async function readOpeningPack(onRetry) {
  for (let attempt = 0; ; attempt++) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 90000);
    try {
      return await readScenePack("overview.gz", controller.signal);
    } catch (error) {
      if (attempt >= 1 || !navigator.onLine) throw error;
      onRetry();
    } finally {
      clearTimeout(timeout);
    }
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
}

function sceneArray(chunks, ref, Type) {
  return chunks.view ? chunks.view(ref, Type) : new Type(chunks[ref[0]], ref[1], ref[2]);
}

function streamViewDetails({targets, camera, controls, focus, changed, report}) {
  const frustum = new THREE.Frustum(), matrix = new THREE.Matrix4();
  let wanted = [], active = 0, timer = 0, retryTimer = 0;
  const displayed = new Set(), pending = new Map();
  const failures = new Map();

  function pump() {
    clearTimeout(retryTimer);
    let nextRetry = Infinity;
    for (const target of wanted) {
      if (displayed.has(target) || pending.has(target)) continue;
      const failure = failures.get(target);
      if (failure && failure.after > Date.now()) {
        nextRetry = Math.min(nextRetry, failure.after);
        continue;
      }
      if (active >= 2) break;
      const controller = new AbortController();
      pending.set(target, controller); active++;
      const timeout = setTimeout(() => controller.abort(), 90000);
      readScenePack("nearby/" + target.file, controller.signal).then(pack => {
        if (controller.signal.aborted || !wanted.includes(target)) return;
        target.upgrade(pack);
        displayed.add(target);
        failures.delete(target);
        changed(target);
      }).catch(() => {
        if (wanted.includes(target)) {
          const tries = (failures.get(target)?.tries || 0) + 1;
          failures.set(target, {tries, after: tries < 3 ? Date.now() + tries * 3000 : Infinity});
        }
      }).finally(() => {
        clearTimeout(timeout);
        pending.delete(target); active--; pump();
      });
    }
    if (Number.isFinite(nextRetry)) retryTimer = setTimeout(pump, Math.max(0, nextRetry - Date.now()));
    report(displayed.size, wanted.some(t => failures.has(t)), active > 0);
  }

  function refresh() {
    camera.updateMatrixWorld();
    frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const focusId = focus();
    const ranked = targets.map(t => {
      const direct = focusId && t.ids.has(focusId);
      const distance = Math.max(1, camera.position.distanceTo(t.bounds.center) - t.bounds.radius);
      const radiusOnScreen = t.bounds.radius * camera.zoom / distance;
      const nearFocus = controls.target.distanceTo(t.bounds.center);
      const score = direct ? Infinity : radiusOnScreen * (t.landmark ? 3 : 1) / (1 + nearFocus / 750);
      return {t, score, visible: direct || (frustum.intersectsSphere(t.bounds) && radiusOnScreen > .065)};
    }).filter(r => r.visible).sort((a,b) => b.score - a.score);
    wanted = [];
    let bytes = 0;
    for (const {t} of ranked) {
      if (wanted.length >= 4) break;
      if (bytes + t.bytes > 5 * 1024 * 1024) continue;
      wanted.push(t); bytes += t.bytes;
    }
    for (const target of displayed) {
      if (wanted.includes(target)) continue;
      target.restore(); displayed.delete(target); changed(target);
    }
    for (const [target, controller] of pending) {
      if (!wanted.includes(target)) controller.abort();
    }
    pump();
  }

  function schedule() {
    if (timer) return;
    timer = setTimeout(() => { timer = 0; refresh(); }, 350);
  }
  function retry() { failures.clear(); schedule(); }
  controls.addEventListener("change", schedule);
  window.addEventListener("online", retry);
  window.addEventListener("resize", schedule);
  schedule();
  return {schedule, retry};
}
