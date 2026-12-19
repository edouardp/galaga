// Camera and axis maths are independent of WebGL, so edge cases stay testable.
export function fitDistance(span, aspect, fov = 45) {
  return span / Math.tan(fov * Math.PI / 360) / Math.min(1, aspect);
}

export function tickStep(halfExtent, count = 8) {
  const raw = 2 * halfExtent / count;
  const power = 10 ** Math.floor(Math.log10(raw));
  const fraction = raw / power;
  const nice = fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10;
  return nice * power;
}

export function axisTicks(center, halfExtent) {
  const step = tickStep(halfExtent);
  const start = Math.ceil((center - halfExtent) / step);
  const end = Math.floor((center + halfExtent) / step);
  const ticks = [];
  for (let index = start; index <= end && ticks.length < 20; index++) {
    const value = index * step;
    ticks.push(Math.abs(value) < step * 1e-10 ? 0 : value);
  }
  return {step, ticks};
}

export function cartesianAxes(center, halfExtent) {
  return center.map((coordinate, axis) => {
    const range = axisTicks(coordinate, halfExtent);
    const start = [0, 0, 0], end = [0, 0, 0];
    start[axis] = Math.min(0, range.ticks[0] ?? 0);
    end[axis] = Math.max(0, range.ticks.at(-1) ?? 0);
    return {...range, start, end};
  });
}

export function tickLabel(value) {
  if (value === 0) return "0";
  if (Math.abs(value) < 1e-4 || Math.abs(value) >= 1e6) {
    return Number(value.toPrecision(5)).toExponential().replace("e+", "e");
  }
  return String(Number(value.toPrecision(8)));
}

export function trailDepthRange(camera, target, span) {
  const distance = Math.hypot(...camera.map((x, i) => x - target[i]));
  const halfSpan = span / 2;
  return [Math.max(0, distance - halfSpan), distance + halfSpan];
}

export function trailDepthMix(start, end, camera, [near, far]) {
  const distance = Math.hypot(...start.map((x, i) => (x + end[i]) / 2 - camera[i]));
  return Math.max(0, Math.min(1, (distance - near) / Math.max(far - near, Number.EPSILON)));
}

// Inputs are linear RGB, so neutral grey has the same relative luminance
// in all channels. Keep distant trails at 50% of their own foreground colour.
export function trailGrey(colour) {
  return 0.5 * (0.2126 * colour[0] + 0.7152 * colour[1] + 0.0722 * colour[2]);
}
