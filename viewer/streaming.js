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
  const chunks = {view(ref, Type) {
    const [, offset, count, stride] = ref;
    if (!stride) return new Type(buffer, start + offset, count);
    const bytes = new Uint8Array(buffer, start + offset, count * Type.BYTES_PER_ELEMENT);
    const result = new Type(count), raw = new Uint8Array(result.buffer);
    const width = stride * Type.BYTES_PER_ELEMENT;
    let src = 0;
    for (let plane = 0; plane < width; plane++) {
      for (let i = plane; i < raw.length; i += width) raw[i] = bytes[src++];
    }
    for (let i = stride; i < count; i++) result[i] += result[i - stride];
    return result;
  }};
  return {scene, chunks};
}

async function readOpeningPack(onRetry) {
  for (let attempt = 0; ; attempt++) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 90000);
    try {
      return await readScenePack("overview-v2.gz", controller.signal);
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

function streamViewDetails({targets, camera, controls, focus, paused, changed, report}) {
  const frustum = new THREE.Frustum(), matrix = new THREE.Matrix4();
  const textures = targets.filter(t => t.texture), models = targets.filter(t => !t.texture);
  const mobile = matchMedia("(pointer: coarse)").matches;
  const priorityCount = mobile ? {ground:6, buildings:8} : {ground:14, buildings:24};
  const complete = new Set(), pending = new Set(), failures = new Map();
  let queue = [], near = [], timer = 0, retryTimer = 0, streak = 0, resumeAt = 0;

  async function install(target) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 90000);
    try {
      if (target.texture) await target.load(controller.signal);
      else {
        const pack = await readScenePack("nearby/" + target.file, controller.signal);
        target.upgrade(pack);
        // The original has replaced the base, so release its decoder closure.
        target.upgrade = null;
      }
      complete.add(target);
      failures.delete(target);
      streak = 0;
      changed(target);
    } catch (error) {
      const tries = (failures.get(target)?.tries || 0) + 1;
      failures.set(target, {tries, after:Date.now() + Math.min(60000, 3000 * 2 ** Math.min(tries - 1, 5))});
      // A broken connection should not launch hundreds of unsuccessful fetches.
      if (++streak >= 3) { resumeAt = Date.now() + 3000; streak = 0; }
    } finally {
      clearTimeout(timeout);
      pending.delete(target);
      pump();
    }
  }

  function pump() {
    clearTimeout(retryTimer);
    const now = Date.now(), offline = !navigator.onLine;
    let nextRetry = Infinity;
    if (!offline && !paused()) {
      if (resumeAt > now) nextRetry = resumeAt;
      else for (const target of queue) {
        if (pending.size >= 2) break;
        if (complete.has(target) || pending.has(target)) continue;
        const failure = failures.get(target);
        if (failure && failure.after > now) {
          nextRetry = Math.min(nextRetry, failure.after);
          continue;
        }
        pending.add(target);
        install(target);
      }
    }
    if (Number.isFinite(nextRetry)) retryTimer = setTimeout(pump, Math.max(0, nextRetry - Date.now()));
    report({count:complete.size, total:targets.length, nearReady:near.length > 0 && near.every(t => complete.has(t)),
            failed:failures.size > 0, offline});
  }

  function refresh() {
    camera.updateMatrixWorld();
    frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const focusId = focus();
    const ranked = models.map(t => {
      const direct = focusId && t.ids.has(focusId);
      const distance = Math.max(1, camera.position.distanceTo(t.bounds.center) - t.bounds.radius);
      const nearFocus = controls.target.distanceTo(t.bounds.center);
      const score = direct ? Infinity : t.bounds.radius * (t.landmark ? 2 : 1) / (distance * (1 + nearFocus / 500));
      return {t, score, visible: direct || frustum.intersectsSphere(t.bounds)};
    }).sort((a,b) => Number(b.visible) - Number(a.visible) || b.score - a.score);

    const visible = ranked.filter(r => r.visible).map(r => r.t);
    const ground = visible.filter(t => t.surface).slice(0, priorityCount.ground);
    const buildings = visible.filter(t => !t.surface).slice(0, priorityCount.buildings);
    near = [];
    for (let i = 0; i < Math.max(ground.length, buildings.length, textures.length); i++) {
      if (buildings[i]) near.push(buildings[i]);
      if (ground[i]) near.push(ground[i]);
      if (textures[i]) near.push(textures[i]);
    }
    // These are priorities, not a residency limit. A settled camera proceeds
    // through the rest of the view, then distant and off-screen shadow casters.
    const priority = new Set(near);
    queue = near.concat(ranked.map(r => r.t).filter(t => !priority.has(t)));
    pump();
  }

  function schedule() {
    if (timer || complete.size === targets.length) return;
    timer = setTimeout(() => { timer = 0; refresh(); }, 250);
  }
  function retry() { failures.clear(); resumeAt = 0; streak = 0; schedule(); }
  controls.addEventListener("change", schedule);
  window.addEventListener("online", retry);
  window.addEventListener("offline", pump);
  window.addEventListener("resize", schedule);
  document.addEventListener("visibilitychange", schedule);
  schedule();
  return {schedule, retry};
}
