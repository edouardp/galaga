import assert from "node:assert/strict";
import test from "node:test";
import {axisTicks, cartesianAxes, fitDistance, tickLabel, tickStep, trailDepthRange, trailDepthMix, trailGrey} from "./view_math.js";

test("framing is scale invariant and accounts for portrait viewports", () => {
  const distance = fitDistance(10, 1);
  assert.ok(Math.abs(10 / (2 * distance * Math.tan(Math.PI / 8)) - 0.5) < 1e-12);
  assert.equal(fitDistance(20, 1), 2 * distance);
  assert.equal(fitDistance(10, 0.5), 2 * distance);
});

test("ticks adapt from microscopic to astronomical scenes", () => {
  for (const extent of [1e-8, 0.1, 5, 50, 1e8]) {
    const {step, ticks} = axisTicks(0, extent);
    assert.ok(ticks.includes(0));
    assert.ok(ticks.length >= 3 && ticks.length <= 11);
    assert.ok(ticks.every(value => Math.abs(value) <= extent));
    assert.ok(ticks.every(value => Math.abs(value / step - Math.round(value / step)) < 1e-10));
    assert.ok(tickStep(extent * 10) >= step * 5);
  }
});

test("translated coordinates keep their true tick values", () => {
  const {ticks} = axisTicks(100, 5);
  assert.ok(ticks.every(value => value >= 95 && value <= 105));
  assert.ok(ticks.includes(100));
});

test("Cartesian axes extend to the origin instead of following a translated window", () => {
  for (const center of [[1, 1, 1], [-1, -1, -1], [100, -200, 300], [0, 0, 0]]) {
    for (const extent of [0.1, 2, 1000]) {
      cartesianAxes(center, extent).forEach(({start, end, ticks}, axis) => {
        assert.ok(start[axis] <= 0 && end[axis] >= 0);
        for (let coordinate = 0; coordinate < 3; coordinate++) {
          if (coordinate !== axis) {
            assert.equal(start[coordinate], 0);
            assert.equal(end[coordinate], 0);
          }
        }
        assert.equal(start[axis], Math.min(0, ticks[0]));
        assert.equal(end[axis], Math.max(0, ticks.at(-1)));
      });
    }
  }
  assert.ok(cartesianAxes([1, 1, 1], 0.1).every(({start}) => start.every(value => value === 0)));
  assert.ok(cartesianAxes([-1, -1, -1], 0.1).every(({end}) => end.every(value => value === 0)));
});

test("labels avoid binary noise and negative zero", () => {
  assert.equal(tickLabel(0.30000000000000004), "0.3");
  assert.equal(tickLabel(-0), "0");
  assert.equal(tickLabel(1e-8), "1e-8");
  assert.equal(tickLabel(1e9), "1e9");
});

test("trail depth depends on the current camera, with clamped linear interpolation", () => {
  const target = [0, 0, 0], camera = [0, 0, 10];
  const range = trailDepthRange(camera, target, 10);
  assert.deepEqual(range, [5, 15]);
  const segment = z => [[-1, 0, z], [1, 0, z]];
  assert.equal(trailDepthMix(...segment(8), camera, range), 0);
  assert.equal(trailDepthMix(...segment(5), camera, range), 0);
  assert.equal(trailDepthMix(...segment(0), camera, range), 0.5);
  assert.equal(trailDepthMix(...segment(-5), camera, range), 1);
  assert.equal(trailDepthMix(...segment(-8), camera, range), 1);
  const opposite = [0, 0, -10];
  assert.equal(trailDepthMix(...segment(5), opposite, trailDepthRange(opposite, target, 10)), 1);
  // Zoom and translated scenes use the same world-distance calculation.
  const zoomed = [0, 0, 3];
  assert.deepEqual(trailDepthRange(zoomed, target, 10), [0, 8]);
  assert.equal(trailDepthMix(...segment(2), zoomed, trailDepthRange(zoomed, target, 10)), 1 / 8);
  for (const scale of [1e-8, 1, 1e8]) {
    const shiftedCamera = [100, -200, 300 + 10 * scale];
    const shiftedTarget = [100, -200, 300];
    const point = [100, -200, 300 + 5 * scale];
    const mix = trailDepthMix(point, point, shiftedCamera, trailDepthRange(shiftedCamera, shiftedTarget, 10 * scale));
    assert.ok(Math.abs(mix) < 1e-6);
  }
});

test("each field's distant grey has 50% of its foreground luminance in linear RGB", () => {
  for (const colour of [[0, 0, 1], [1, 0, 0], [0, 1, 0], [0.1, 0.3, 0.8], [0, 0, 0], [1, 1, 1]]) {
    const luminance = ([r, g, b]) => 0.2126 * r + 0.7152 * g + 0.0722 * b;
    const grey = trailGrey(colour);
    assert.ok(Math.abs(luminance([grey, grey, grey]) - 0.5 * luminance(colour)) < 1e-12);
    const mix = 0.4;
    const blended = colour.map(channel => channel + mix * (grey - channel));
    assert.ok(Math.abs(luminance(blended) - (1 - 0.5 * mix) * luminance(colour)) < 1e-12);
  }
});
