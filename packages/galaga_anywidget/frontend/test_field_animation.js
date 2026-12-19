import assert from "node:assert/strict";
import test from "node:test";
import {advancePoint, createTrajectory, stepTrajectory, resetTrajectory, trailOpacity} from "./field_animation.js";

const identity = Array.from({length: 5}, (_, i) => Array.from({length: 5}, (_, j) => Number(i === j)));
const action = (matrix, factor = 0.5) => ({matrix, embedding_factor: factor, atol: 1e-9, spawn: {center: [0, 0, 0], scale: 1}});
const close = (actual, expected) => actual.forEach((x, i) => assert.ok(Math.abs(x - expected[i]) < 1e-8, `${actual} != ${expected}`));

test("conformal matrix trajectories preserve rotation, identity and reverse flow", () => {
  for (const factor of [0.5, 0.25, -0.25]) {
    const angle = 0.1, c = Math.cos(angle), s = Math.sin(angle);
    const rotation = identity.map(row => [...row]);
    rotation[1][1] = rotation[2][2] = c;
    rotation[1][2] = -s; rotation[2][1] = s;
    const backward = rotation[0].map((_, i) => rotation.map(row => row[i]));
    let point = [2, 3, 4];
    close(advancePoint(point, action(identity, factor)), point);
    for (let step = 0; step < 20; step++) point = advancePoint(point, action(rotation, factor));
    close(point, [2 * Math.cos(2) - 3 * Math.sin(2), 2 * Math.sin(2) + 3 * Math.cos(2), 4]);
    for (let step = 0; step < 20; step++) point = advancePoint(point, action(backward, factor));
    close(point, [2, 3, 4]);
  }
});

test("translations use the model's embedding factor, not a fixed null-pair sign", () => {
  for (const factor of [0.5, 0.25, -0.25]) {
    const translation = identity.map(row => [...row]);
    translation[1][0] = 0.2;
    translation[4][0] = factor * 0.2 ** 2;
    translation[4][1] = 2 * factor * 0.2;
    let point = [1, 2, 3];
    for (let step = 0; step < 100; step++) point = advancePoint(point, action(translation, factor));
    close(point, [21, 2, 3]);
  }
});

test("trails fade by age, drop expired segments and reset to independent seed copies", () => {
  const translation = identity.map(row => [...row]);
  translation[1][0] = 0.2; translation[4][0] = 0.02; translation[4][1] = 0.2;
  const field = {samples: [{start: [0, 0, 0]}, {start: [1, 2, 3]}], animation: action(translation)};
  const state = createTrajectory(field, 10);
  for (let step = 0; step < 20; step++) stepTrajectory(state);
  assert.equal(state.history.length, 10);
  assert.equal(state.history.flat().length, 20);
  close(state.history[0][0].end, [4, 0, 0]);
  close(state.history[9][0].start, [2, 0, 0]);
  assert.equal(trailOpacity(0, 10), 1);
  assert.ok(Math.abs(trailOpacity(9, 10) - 0.1) < 1e-12);
  assert.equal(trailOpacity(10, 10), 0);
  resetTrajectory(state);
  assert.equal(state.steps, 0);
  assert.deepEqual(state.history, []);
  assert.deepEqual(state.points, field.samples.map(sample => sample.start));
  state.points[0][0] = 99;
  assert.equal(state.initial[0][0], 0);
  assert.equal(field.samples[0].start[0], 0);
});

test("retired trails fade independently while replacement points start without connecting to them", () => {
  const translation = identity.map(row => [...row]);
  translation[1][0] = 0.2; translation[4][0] = 0.02; translation[4][1] = 0.2;
  const field = {samples: [{start: [100, 0, 0]}], animation: action(translation)};
  field.animation.spawn = {center: [1, 2, 3], scale: 2};
  const state = createTrajectory(field, 10);
  state.remaining[0] = 30;
  // Zero draws select the shell's south pole, minimum radius and 30-step life.
  state.random = () => 0;
  for (let step = 0; step < 30; step++) stepTrajectory(state);
  close(state.points[0], [106, 0, 0]);
  assert.equal(state.remaining[0], 0);
  assert.equal(state.recycled, 0);
  const retired = state.history[0][0];
  stepTrajectory(state);
  assert.equal(state.recycled, 1);
  close(state.history[0][0].start, [1, 2, 2]);
  close(state.history[0][0].end, [1.2, 2, 2]);
  assert.equal(state.remaining[0], 29);
  assert.equal(state.history[1][0], retired);
  assert.equal(trailOpacity(1, 10), 0.9);
  for (let step = 0; step < 9; step++) stepTrajectory(state);
  assert.ok(!state.history.flat().includes(retired));
  assert.ok(state.history.flat().every(segment => segment.start[0] < 10));
});

test("lifetimes include 30 and 50 steps, stay independent, and recycling remains bounded", () => {
  const field = {samples: Array.from({length: 32}, (_, i) => ({start: [i, 0, 0]})), animation: action(identity)};
  const state = createTrajectory(field, 10);
  assert.ok(state.remaining.every(steps => steps >= 30 && steps <= 50));
  assert.ok(new Set(state.remaining).size > 1);
  const originalRemaining = [...state.remaining];
  state.remaining.fill(0);
  state.random = () => 1 - Number.EPSILON;
  stepTrajectory(state);
  assert.ok(state.remaining.every(steps => steps === 49)); // 50, including the new step
  state.remaining.fill(0);
  state.random = () => 0;
  stepTrajectory(state);
  assert.ok(state.remaining.every(steps => steps === 29)); // 30, including the new step
  resetTrajectory(state);
  assert.deepEqual(state.remaining, originalRemaining);
  const duplicate = createTrajectory(field, 10);
  for (let step = 0; step < 1000; step++) {
    stepTrajectory(state);
    stepTrajectory(duplicate);
    assert.equal(state.points.length, 32);
    assert.ok(state.history.length <= 10);
    assert.ok(state.history.flat().length <= 320);
  }
  assert.ok(state.recycled > 600);
  assert.deepEqual(state.points, duplicate.points);
  assert.deepEqual(state.history, duplicate.history);
  for (const point of state.points) {
    const radius = Math.hypot(...point);
    assert.ok(radius >= 0.5 - 1e-9 && radius <= 2 + 1e-9);
  }
});

test("infinite, non-null and non-finite images stop without linking across a pole", () => {
  const pole = identity.map(row => [...row]);
  pole[0] = [0, 0, 0, 0, 0];
  const nonNull = identity.map(row => [...row]);
  nonNull[4][0] = 1;
  const nonFinite = identity.map(row => [...row]);
  nonFinite[1][1] = Infinity;
  for (const matrix of [pole, nonNull, nonFinite]) {
    assert.equal(advancePoint([1, 2, 3], action(matrix)), null);
    const state = createTrajectory({samples: [{start: [1, 2, 3]}], animation: action(matrix)}, 10);
    stepTrajectory(state);
    assert.deepEqual(state.points, [null]);
    assert.deepEqual(state.history, [[]]);
    for (let step = 0; step < 20; step++) stepTrajectory(state);
    assert.equal(state.history.length, 10);
    assert.ok(state.history.every(batch => batch.length === 0));
    resetTrajectory(state);
    assert.deepEqual(state.points, [[1, 2, 3]]);
  }
});

test("interpolated reflections advance to one fixed image, reach it exactly, then retire", () => {
  const reflection = identity.map(row => [...row]);
  reflection[1][1] = -1;
  const field = {samples: [{start: [3, 2, 1]}], animation: {...action(reflection), mode: "interpolate"}};
  const state = createTrajectory(field, 10);
  const steps = state.lifetimes[0];
  assert.ok(steps >= 30 && steps <= 50);
  for (let step = 1; step <= steps; step++) {
    stepTrajectory(state);
    close(state.points[0], [3 - 6 * step / steps, 2, 1]);
  }
  close(state.points[0], [-3, 2, 1]);
  const retired = state.history[0][0];
  stepTrajectory(state);
  assert.equal(state.recycled, 1);
  assert.equal(state.history[1][0], retired);
  close(state.history[0][0].start, state.sources[0]);
  assert.ok(Math.hypot(...state.sources[0]) <= 2);
  resetTrajectory(state);
  assert.equal(state.lifetimes[0], steps);
  close(state.targets[0], [-3, 2, 1]);
});

test("sphere inversion interpolation uses the actual target, not repeated inversions", () => {
  const inversion = identity.map(row => [...row]);
  // In role coordinates with factor 1/2, swap origin and infinity coefficients.
  inversion[0] = [0, 0, 0, 0, 2];
  inversion[4] = [0.5, 0, 0, 0, 0];
  const field = {samples: [{start: [2, 0, 0]}], animation: {...action(inversion), mode: "interpolate"}};
  const state = createTrajectory(field, 10);
  close(state.targets[0], [0.5, 0, 0]);
  const steps = state.lifetimes[0];
  for (let step = 1; step <= steps; step++) {
    stepTrajectory(state);
    close(state.points[0], [2 - 1.5 * step / steps, 0, 0]);
  }
});
