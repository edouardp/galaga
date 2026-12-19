// Numeric trajectories are independent of Three.js and the animation clock.
export const FIELD_STEP_MS = 100;

function seededRandom(seed) {
  let value = seed >>> 0;
  return () => {
    value = (value + 0x6D2B79F5) >>> 0;
    let bits = value;
    bits = Math.imul(bits ^ (bits >>> 15), bits | 1);
    bits ^= bits + Math.imul(bits ^ (bits >>> 7), bits | 61);
    return ((bits ^ (bits >>> 14)) >>> 0) / 4294967296;
  };
}

function lifetime(random) {
  return 30 + Math.floor(random() * 21);
}

function randomPoint(state) {
  const {center, scale} = state.action.spawn;
  const z = 2 * state.random() - 1;
  const angle = 2 * Math.PI * state.random();
  const radius = scale * (0.5 + 1.5 * state.random());
  const radial = Math.sqrt(Math.max(0, 1 - z * z));
  const direction = [radial * Math.cos(angle), radial * Math.sin(angle), z];
  return direction.map((x, i) => center[i] + radius * x);
}

export function advancePoint(point, action) {
  const factor = action.embedding_factor;
  const input = [1, ...point, factor * point.reduce((sum, x) => sum + x * x, 0)];
  const output = action.matrix.map(row => row.reduce((sum, x, i) => sum + x * input[i], 0));
  const scale = Math.max(...output.map(Math.abs));
  if (!output.every(Number.isFinite) || !(scale > 0) || Math.abs(output[0]) <= action.atol * scale) return null;
  const normalized = output.map(x => x / scale);
  const quadratic = normalized.slice(1, 4).reduce((sum, x) => sum + x * x, 0);
  const nullResidual = quadratic - normalized[0] * normalized[4] / factor;
  if (Math.abs(nullResidual) > action.atol * 10) return null;
  const result = output.slice(1, 4).map(x => x / output[0]);
  return result.every(Number.isFinite) ? result : null;
}

export function createTrajectory(field, trailSteps, seed = 0) {
  const state = {
    action: field.animation,
    initial: field.samples.map(sample => [...sample.start]),
    trailSteps,
    seed,
  };
  resetTrajectory(state);
  return state;
}

export function stepTrajectory(state) {
  const segments = [];
  state.points = state.points.map((point, index) => {
    if (!point || state.remaining[index] === 0) {
      point = randomPoint(state);
      state.sources[index] = [...point];
      state.lifetimes[index] = lifetime(state.random);
      state.remaining[index] = state.lifetimes[index];
      if (state.targets) state.targets[index] = advancePoint(point, state.action);
      state.recycled++;
    }
    let next;
    if (state.targets) {
      const target = state.targets[index];
      const source = state.sources[index];
      const progress = (state.lifetimes[index] - state.remaining[index] + 1) / state.lifetimes[index];
      next = target ? source.map((x, i) => x + progress * (target[i] - x)) : null;
    } else {
      next = advancePoint(point, state.action);
    }
    if (next) segments.push({start: point, end: next});
    state.remaining[index]--;
    return next;
  });
  state.history.unshift(segments);
  state.history.length = Math.min(state.history.length, state.trailSteps);
  state.steps++;
}

export function resetTrajectory(state) {
  state.random = seededRandom(state.seed);
  state.points = state.initial.map(point => [...point]);
  state.sources = state.initial.map(point => [...point]);
  state.lifetimes = state.points.map(() => lifetime(state.random));
  state.remaining = [...state.lifetimes];
  state.targets = state.action.mode === "interpolate" ? state.points.map(point => advancePoint(point, state.action)) : null;
  state.history = [];
  state.steps = 0;
  state.recycled = 0;
}

export function trailOpacity(age, trailSteps) {
  return Math.max(0, 1 - age / trailSteps);
}
