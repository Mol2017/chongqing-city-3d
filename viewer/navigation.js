// The time and distance tables include the closing segment. Absolute simulation time
// reproduces a camera shot without depending on frame rate or the other ships.
function riverCircuit(route) {
  const points = route.points, n = points.length;
  const headings = points.map((p, i) => {
    const a = points[(i+n-1)%n], b = points[(i+1)%n];
    return Math.atan2(b[1]-a[1], b[0]-a[0]);
  });
  const times = [0], lengths = [0], turns = [];
  for (let i=0; i<n; i++) {
    const j = (i+1)%n, a = points[i], b = points[j];
    const distance = Math.hypot(b[0]-a[0], b[1]-a[1]);
    const turn = Math.atan2(Math.sin(headings[j]-headings[i]), Math.cos(headings[j]-headings[i]));
    const speed = route.speed / Math.sqrt(1 + .62 * route.length * Math.abs(turn) / distance);
    turns.push(turn);
    lengths.push(lengths[i]+distance);
    times.push(times[i]+distance/speed);
  }
  function sample(table, value, out) {
    const total = table[n], s = ((value%total)+total)%total;
    let low = 0, high = n;
    while (high-low > 1) {
      const mid = (low+high) >> 1;
      if (table[mid] <= s) low = mid; else high = mid;
    }
    const f = (s-table[low])/(table[low+1]-table[low]);
    const a = points[low], b = points[(low+1)%n];
    out.x = a[0] + (b[0]-a[0])*f;
    out.y = a[1] + (b[1]-a[1])*f;
    out.heading = headings[low]+turns[low]*f;
    out.distance = lengths[low]+(lengths[low+1]-lengths[low])*f;
    return out;
  }
  return {
    pose: (t,out) => sample(times,t + route.departure*times[n],out),
    along: (s,out) => sample(lengths,s,out),
    period: times[n]
  };
}

function riverTraffic() {
  const ships = [];
  const bounds = Array.from({length:5}, () => new THREE.Vector4());
  const trail = Array.from({length:30}, () => new THREE.Vector2());
  const history = {};
  return {
    bounds, trail,
    add(route,pivot,group) {
      ships.push({route, circuit:riverCircuit(route), pivot, group, pose:{}});
    },
    update(time) {
      ships.forEach(({route,circuit,pivot,group,pose}, i) => {
        circuit.pose(time,pose);
        pivot.position.x = pose.x;
        pivot.position.z = -pose.y;
        pivot.rotation.y = pose.heading - route.heading*Math.PI/180;
        if (i >= bounds.length) return;
        const reach = Math.min(210,route.length*1.85);
        for (let j=0; j<6; j++) {
          circuit.along(pose.distance-reach*j/5,history);
          const stern = route.length*.47;
          trail[6*i+j].set(history.x-stern*Math.cos(history.heading),
                           history.y-stern*Math.sin(history.heading));
        }
        bounds[i].set(trail[6*i].x,trail[6*i].y,group.visible ? reach : 0,route.beam);
      });
    }
  };
}
