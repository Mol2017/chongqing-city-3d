// The coarse scene is self-contained; all requests after it are optional.
async function readScenePack(url, signal, cache = "default") {
  return decodeScenePack(await fetchScenePack(url, signal, cache));
}

async function fetchScenePack(url, signal, cache, priority = "auto") {
  const response = await fetch(url, {signal, cache, priority});
  if (!response.ok) throw new Error(url + " " + response.status);
  return response.arrayBuffer();
}

async function decodeScenePack(buffer) {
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
  const chunks = {view(ref, Type, base = 0) {
    const [, offset, count, stride] = ref;
    const bytes = new Uint8Array(buffer, start + base + offset, count * Type.BYTES_PER_ELEMENT);
    const result = new Type(count), raw = new Uint8Array(result.buffer);
    const width = stride * Type.BYTES_PER_ELEMENT;
    let src = 0;
    for (let plane = 0; plane < width; plane++) {
      for (let i = plane; i < raw.length; i += width) raw[i] = bytes[src++];
    }
    // Undo ZigZag first, then integrate each channel in its native integer
    // type. Typed-array wraparound also handles negative deltas at 0/65535.
    for (let i = 0; i < count; i++) {
      const code = result[i];
      const delta = (code >>> 1) ^ -(code & 1);
      result[i] = delta + (i < stride ? 0 : result[i - stride]);
    }
    return result;
  }};
  return {scene, chunks};
}

async function readOpeningPack(onRetry) {
  for (let attempt = 0; ; attempt++) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 90000);
    try {
      return await readScenePack("overview-v4.gz", controller.signal, attempt ? "reload" : "default");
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
  const assets = targets.filter(t => t.load), models = targets.filter(t => !t.load);
  const bundles = new Map();
  for (const model of models) {
    if (!bundles.has(model.file)) bundles.set(model.file, {file:model.file, bytes:model.bytes, members:[]});
    bundles.get(model.file).members.push(model);
  }
  // Rank individual objects as before. A file shared by several objects takes
  // the priority of its most visible member and is downloaded only once.
  function downloadFor(target) {
    return target.load ? target : bundles.get(target.file);
  }
  const total = bundles.size + assets.length;
  // A tiny tile should not move the progress indicator as far as a landmark.
  // Only model and traffic packs have known sizes. Textures still gate 100%.
  const totalBytes = [...bundles.values(), ...assets].reduce((n, t) => n + (t.bytes || 0), 0);
  let loadedBytes = 0;
  const mobile = matchMedia("(pointer: coarse)").matches;
  const priorityCount = mobile ? {ground:6, buildings:8} : {ground:14, buildings:24};
  const complete = new Set(), pending = new Set(), failures = new Map();
  let queue = [], near = [], timer = 0, retryTimer = 0, streak = 0, resumeAt = 0;

  const concurrency = mobile ? 3 : 4;

  // On a slow link, a busy rendering thread can leave the network idle.
  // Allow compressed responses to arrive ahead of decoding once the view
  // is sharp. Keep the original number of in-memory decoders.
  const byteLimit = 2 * 1024 * 1024;
  const waiting = [];
  let decoding = 0, pendingBytes = 0, foreground = 0;
  async function unpack(buffer) {
    if (decoding < concurrency) decoding++;
    else await new Promise(resolve => waiting.push(resolve));
    try {
      return await decodeScenePack(buffer);
    } finally {
      if (waiting.length) waiting.shift()();
      else decoding--;
    }
  }

  async function install(target, background) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 90000);
    try {
      if (target.load) await target.load(controller.signal, failures.has(target));
      else {
        // Detail filenames are content hashes. Bypass a bad cached response
        // on retry but keep successful transfers across repeat visits.
        const cache = failures.has(target) ? "reload" : "force-cache";
        const buffer = await fetchScenePack("nearby/" + target.file, controller.signal,
                                            cache, background ? "low" : "auto");
        clearTimeout(timeout);
        const pack = await unpack(buffer);
        for (const model of target.members) {
          if (!model.upgrade) continue;
          const [base, scene] = pack.scene[model.key];
          const chunks = {view:(ref, Type) => pack.chunks.view(ref, Type, base)};
          model.upgrade({scene, chunks});
          model.upgrade = null;
          changed(model);
        }
      }
      complete.add(target);
      loadedBytes += target.bytes || 0;
      failures.delete(target);
      streak = 0;
    } catch (error) {
      const tries = (failures.get(target)?.tries || 0) + 1;
      failures.set(target, {tries, after:Date.now() + Math.min(60000, 3000 * 2 ** Math.min(tries - 1, 5))});
      // A broken connection should not launch hundreds of unsuccessful fetches.
      if (++streak >= 3) { resumeAt = Date.now() + 3000; streak = 0; }
    } finally {
      clearTimeout(timeout);
      if (!background) foreground--;
      pending.delete(target);
      pendingBytes -= target.bytes || 0;
      pump();
    }
  }

  function pump() {
    clearTimeout(retryTimer);
    const now = Date.now(), offline = !navigator.onLine;
    const nearReady = near.length > 0 && near.every(t => complete.has(t));
    const background = nearReady && !failures.size && !navigator.connection?.saveData;
    let nextRetry = Infinity;
    if (!offline && !paused()) {
      if (resumeAt > now) nextRetry = resumeAt;
      else for (const target of queue) {
        if (complete.has(target) || pending.has(target)) continue;
        // A pan can make a new file urgent while low-priority transfers
        // are still in flight. Reserve the foreground slots for these.
        if (background) {
          if (pending.size >= 18) break;
        } else if (near.includes(target) ? foreground >= concurrency : pending.size >= concurrency) break;
        // Always let one large file through when no other work is pending.
        if (background && pending.size && pendingBytes + target.bytes > byteLimit) break;
        const failure = failures.get(target);
        if (failure && failure.after > now) {
          nextRetry = Math.min(nextRetry, failure.after);
          continue;
        }
        if (!background) foreground++;
        pending.add(target);
        pendingBytes += target.bytes || 0;
        install(target, background);
      }
    }
    if (Number.isFinite(nextRetry)) retryTimer = setTimeout(pump, Math.max(0, nextRetry - Date.now()));
    report({count:complete.size, total, progress:loadedBytes / (totalBytes || 1),
            nearReady,
            failed:failures.size > 0, offline});
    if (complete.size === total) {
      clearTimeout(timer);
      controls.removeEventListener("change", schedule);
      window.removeEventListener("online", retry);
      window.removeEventListener("offline", pump);
      window.removeEventListener("resize", schedule);
      document.removeEventListener("visibilitychange", schedule);
    }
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
    const buildings = [];
    const seen = new Set();
    for (const t of visible) {
      if (t.surface || seen.has(t.key)) continue;
      seen.add(t.key);
      buildings.push(t);
      if (buildings.length === priorityCount.buildings) break;
    }
    near = [];
    for (let i = 0; i < Math.max(ground.length, buildings.length, assets.length); i++) {
      if (buildings[i]) near.push(buildings[i]);
      if (ground[i]) near.push(ground[i]);
      if (assets[i]) near.push(assets[i]);
    }
    // These are priorities, not a residency limit. A settled camera proceeds
    // through the rest of the view, then distant and off-screen shadow casters.
    near = [...new Set(near.map(downloadFor))];
    queue = [...new Set([...near, ...ranked.map(r => downloadFor(r.t))])];
    pump();
  }

  function schedule() {
    if (timer || complete.size === total) return;
    timer = setTimeout(() => { timer = 0; refresh(); }, 250);
  }
  function retry() {
    for (const failure of failures.values()) failure.after = 0;
    resumeAt = 0; streak = 0; schedule();
  }
  controls.addEventListener("change", schedule);
  window.addEventListener("online", retry);
  window.addEventListener("offline", pump);
  window.addEventListener("resize", schedule);
  document.addEventListener("visibilitychange", schedule);
  schedule();
  return {schedule, retry};
}
