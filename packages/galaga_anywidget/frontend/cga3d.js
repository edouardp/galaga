import * as THREE from "three";
import {OrbitControls} from "three/addons/controls/OrbitControls.js";
import {axisTicks, cartesianAxes, fitDistance, tickLabel, trailDepthRange, trailDepthMix, trailGrey} from "./view_math.js";
import {createTrajectory, stepTrajectory, resetTrajectory, trailOpacity, FIELD_STEP_MS} from "./field_animation.js";

function disposeGroup(group) {
  group.traverse(object => {
    object.geometry?.dispose();
    const materials = Array.isArray(object.material) ? object.material : [object.material];
    for (const material of materials) material?.dispose();
  });
  group.clear();
}

export default {
  render({model, el}) {
    const root = document.createElement("section");
    root.className = "galaga-cga3d";
    const toolbar = document.createElement("div");
    toolbar.className = "galaga-cga3d-toolbar";
    const instructions = document.createElement("span");
    instructions.textContent = "Drag to orbit · wheel to zoom";
    toolbar.append(instructions);
    const viewport = document.createElement("div");
    viewport.className = "galaga-cga3d-viewport";
    const labels = document.createElement("div");
    labels.className = "galaga-cga3d-labels";
    const legend = document.createElement("div");
    legend.className = "galaga-cga3d-legend";
    root.append(toolbar, viewport, legend);
    el.append(root);

    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({antialias: true, alpha: true});
    } catch {
      viewport.textContent = "3D rendering needs a browser with WebGL2 enabled.";
      return () => root.remove();
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearColor(0xf8fafc, 1);
    renderer.domElement.setAttribute("aria-label", "Interactive three-dimensional conformal geometry");
    viewport.append(renderer.domElement, labels);
    const scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight(0xffffff, 0x64748b, 2));
    const light = new THREE.DirectionalLight(0xffffff, 2);
    light.position.set(3, 6, 5);
    scene.add(light);
    const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 10000);
    camera.up.set(0, 0, 1);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = false;
    controls.enablePan = false;
    const objects = new THREE.Group();
    const axes = new THREE.Group();
    const trails = new THREE.Group();
    scene.add(objects, axes, trails);
    let annotations = [];
    let view = model.get("view");
    let items = model.get("scene");
    let width = 640, height = 427, initialDistance = 1;
    let axisSignature = "", objectExtent = 0, disposed = false;
    let trajectories = [], playing = false, animationFrame = null, lastTime = null, elapsed = 0;

    const playButton = document.createElement("button");
    const resetButton = document.createElement("button");
    playButton.type = resetButton.type = "button";
    resetButton.textContent = "Reset";
    resetButton.setAttribute("aria-label", "Reset field animation");
    toolbar.append(playButton, resetButton);

    function animationStatus() {
      const available = view.animate && view.field && trajectories.length > 0;
      playButton.hidden = resetButton.hidden = !view.animate;
      playButton.disabled = resetButton.disabled = !available;
      playButton.textContent = playing ? "Pause" : "Play";
      playButton.setAttribute("aria-label", playing ? "Pause field animation" : "Play field animation");
      root.dataset.playing = String(playing);
      root.dataset.animationStep = String(Math.max(0, ...trajectories.map(({state}) => state.steps)));
      root.dataset.trailSegments = String(trajectories.reduce((sum, {state}) => sum + state.history.reduce((n, batch) => n + batch.length, 0), 0));
      root.dataset.activePoints = String(trajectories.reduce((sum, {state}) => sum + state.points.filter(Boolean).length, 0));
      root.dataset.recycledPoints = String(trajectories.reduce((sum, {state}) => sum + state.recycled, 0));
    }

    function updateTrails() {
      for (const {state, layers} of trajectories) {
        layers.forEach((layer, age) => {
          const segments = state.history[age] || [];
          const attribute = layer.geometry.getAttribute("position");
          segments.forEach((segment, index) => {
            attribute.setXYZ(2 * index, ...segment.start);
            attribute.setXYZ(2 * index + 1, ...segment.end);
          });
          attribute.needsUpdate = true;
          layer.geometry.setDrawRange(0, segments.length * 2);
          layer.material.opacity = trailOpacity(age, state.trailSteps);
        });
      }
      animationStatus();
    }

    function updateTrailColours() {
      const position = camera.position.toArray();
      const range = trailDepthRange(position, controls.target.toArray(), view.span);
      for (const {state, layers, colour, grey} of trajectories) {
        layers.forEach((layer, age) => {
          const attribute = layer.geometry.getAttribute("color");
          for (const [index, segment] of (state.history[age] || []).entries()) {
            const mix = trailDepthMix(segment.start, segment.end, position, range);
            const red = colour[0] + mix * (grey - colour[0]);
            const green = colour[1] + mix * (grey - colour[1]);
            const blue = colour[2] + mix * (grey - colour[2]);
            attribute.setXYZ(2 * index, red, green, blue);
            attribute.setXYZ(2 * index + 1, red, green, blue);
          }
          attribute.needsUpdate = true;
        });
      }
    }

    function initAnimation() {
      stopClock();
      playing = false;
      disposeGroup(trails);
      trajectories = [];
      if (view.animate && view.field) {
        for (const item of items) {
          if (!item.field?.animation) continue;
          const state = createTrajectory(item.field, view.trail_steps);
          const colour = new THREE.Color(item.color).toArray();
          const grey = trailGrey(colour);
          const layers = Array.from({length: state.trailSteps}, () => {
            const geometry = new THREE.BufferGeometry();
            geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(state.points.length * 6), 3).setUsage(THREE.DynamicDrawUsage));
            geometry.setAttribute("color", new THREE.BufferAttribute(new Float32Array(state.points.length * 6), 3).setUsage(THREE.DynamicDrawUsage));
            geometry.setDrawRange(0, 0);
            const layer = new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({vertexColors: true, transparent: true, depthWrite: false}));
            layer.frustumCulled = false;
            trails.add(layer);
            return layer;
          });
          trajectories.push({state, layers, colour, grey});
        }
      }
      updateTrails();
      playing = trajectories.some(({state}) => state.points.some(Boolean));
      animationStatus();
      startClock();
    }

    function stopClock() {
      if (animationFrame !== null) cancelAnimationFrame(animationFrame);
      animationFrame = null;
      lastTime = null;
      elapsed = 0;
    }
    function startClock() {
      if (!disposed && playing && !document.hidden && animationFrame === null) animationFrame = requestAnimationFrame(tick);
    }
    function tick(time) {
      animationFrame = null;
      if (disposed || !playing || document.hidden) { lastTime = null; return; }
      if (lastTime !== null) elapsed += Math.min(time - lastTime, 250);
      lastTime = time;
      let advanced = false;
      while (elapsed >= FIELD_STEP_MS) {
        for (const {state} of trajectories) stepTrajectory(state);
        elapsed -= FIELD_STEP_MS;
        advanced = true;
      }
      if (advanced) {
        updateTrails();
        animationStatus();
        repaint();
      }
      startClock();
    }
    function togglePlaying() {
      playing = !playing;
      stopClock();
      animationStatus();
      startClock();
    }
    function resetAnimation() {
      stopClock();
      for (const {state} of trajectories) resetTrajectory(state);
      updateTrails();
      repaint();
      startClock();
    }
    function visibilityChanged() {
      stopClock();
      startClock();
    }
    playButton.addEventListener("click", togglePlaying);
    resetButton.addEventListener("click", resetAnimation);
    document.addEventListener("visibilitychange", visibilityChanged);

    const vector = coordinates => new THREE.Vector3(...coordinates);
    function annotate(text, position, color, role = "object") {
      const element = document.createElement("span");
      element.textContent = text;
      element.className = `galaga-cga3d-label galaga-cga3d-${role}`;
      element.style.color = color;
      element.dataset.role = role;
      labels.append(element);
      annotations.push({element, position: position.clone(), role});
    }
    function removeLabels(role) {
      annotations = annotations.filter(label => {
        if (label.role === role) { label.element.remove(); return false; }
        return true;
      });
    }
    function line(group, points, color, dashed = false) {
      const geometry = new THREE.BufferGeometry().setFromPoints(points);
      const options = {color, transparent: group !== axes, opacity: group === axes ? 1 : 0.75, depthWrite: false};
      const material = dashed
        ? new THREE.LineDashedMaterial({...options, dashSize: objectExtent / 30, gapSize: objectExtent / 50})
        : new THREE.LineBasicMaterial(options);
      const result = new THREE.Line(geometry, material);
      if (dashed) result.computeLineDistances();
      group.add(result);
      return result;
    }
    function marker(position, color, label, radius) {
      const material = new THREE.MeshPhongMaterial({color, transparent: true, opacity: 0.75, depthWrite: false});
      const sphere = new THREE.Mesh(new THREE.SphereGeometry(radius, 16, 12), material);
      sphere.position.copy(position);
      objects.add(sphere);
      if (label) annotate(label, position.clone().addScalar(radius * 1.5), color);
    }
    function surface(geometry, color, center, quaternion) {
      const mesh = new THREE.Mesh(geometry, new THREE.MeshPhongMaterial({
        color, side: THREE.DoubleSide, transparent: true, opacity: view.opacity, depthWrite: false,
      }));
      mesh.position.copy(center);
      if (quaternion) mesh.quaternion.copy(quaternion);
      objects.add(mesh);
      return mesh;
    }
    function frameQuaternion(directions) {
      const u = vector(directions[0]), v = vector(directions[1]);
      const normal = new THREE.Vector3().crossVectors(u, v).normalize();
      return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(u, v, normal));
    }
    function drawField(item, extent) {
      if (!view.field) return;
      if (view.animate && item.field?.animation) return;
      for (const sample of item.field?.samples || []) {
        const start = vector(sample.start), end = vector(sample.end);
        marker(start, "#64748b", null, extent / 220);
        const direction = end.clone().sub(start);
        const distance = direction.length();
        if (distance <= extent * 1e-10) continue;
        line(objects, [start, end], item.color);
        const headLength = Math.min(distance * 0.25, extent * 0.035);
        direction.normalize();
        const head = new THREE.Mesh(
          new THREE.ConeGeometry(headLength * 0.35, headLength, 8),
          new THREE.MeshBasicMaterial({color: item.color, transparent: true, opacity: 0.7, depthWrite: false}),
        );
        head.position.copy(end).addScaledVector(direction, -headLength / 2);
        head.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction);
        objects.add(head);
      }
    }
    function drawObjects(extent) {
      disposeGroup(objects);
      removeLabels("object");
      objectExtent = extent;
      const markerRadius = extent / 85;
      for (const item of items) {
        drawField(item, extent);
        const geometry = item.geometry;
        if (!geometry) continue;
        const center = vector(geometry.center), color = item.color;
        const sourcePoints = item.source_points || [];
        if (geometry.type === "point") {
          marker(center, color, item.label, markerRadius);
          continue;
        }
        if (geometry.type === "dipole") {
          const endpoints = geometry.endpoints.map(vector);
          line(objects, endpoints, color);
          endpoints.forEach((point, index) => {
            const sources = sourcePoints.filter(source => vector(source.position).distanceTo(point) <= Math.max(geometry.radius, 1) * 1e-7);
            const label = sources.length ? sources.map(source => source.label).join(" / ") : `endpoint ${index + 1}`;
            marker(point, color, label, markerRadius);
          });
          annotate(item.label, center, color);
        } else if (geometry.type === "circle") {
          const radius = geometry.radius;
          if (radius === 0) { marker(center, color, item.label, markerRadius); continue; }
          surface(new THREE.CircleGeometry(radius, 96), color, center, frameQuaternion(geometry.directions));
          const u = vector(geometry.directions[0]), v = vector(geometry.directions[1]);
          const rim = Array.from({length: 97}, (_, index) => {
            const angle = index * 2 * Math.PI / 96;
            return center.clone().addScaledVector(u, radius * Math.cos(angle)).addScaledVector(v, radius * Math.sin(angle));
          });
          line(objects, rim, color);
          if (view.structure) {
            marker(center, color, `${item.label} center`, markerRadius * 0.6);
            line(objects, [center, rim[0]], color, true);
          }
          annotate(item.label, center.clone().lerp(rim[12], 1.08), color);
        } else if (geometry.type === "sphere") {
          const radius = geometry.radius;
          if (radius === 0) { marker(center, color, item.label, markerRadius); continue; }
          surface(new THREE.SphereGeometry(radius, 48, 32), color, center);
          if (view.structure) {
            marker(center, color, `${item.label} center`, markerRadius * 0.6);
            for (const direction of [[1, 0, 0], [0, 1, 0], [0, 0, 1]]) {
              line(objects, [center, center.clone().addScaledVector(vector(direction), radius)], color, true);
            }
          }
          annotate(item.label, center.clone().add(new THREE.Vector3(0, 0, radius)), color);
        } else if (geometry.type === "line") {
          const direction = vector(geometry.directions[0]);
          const anchor = center.clone().addScaledVector(direction, controls.target.clone().sub(center).dot(direction));
          line(objects, [anchor.clone().addScaledVector(direction, -2 * extent), anchor.clone().addScaledVector(direction, 2 * extent)], color);
          annotate(item.label, anchor, color);
        } else if (geometry.type === "plane") {
          const u = vector(geometry.directions[0]), v = vector(geometry.directions[1]);
          const offset = controls.target.clone().sub(center);
          const anchor = center.clone().addScaledVector(u, offset.dot(u)).addScaledVector(v, offset.dot(v));
          const mesh = surface(new THREE.PlaneGeometry(3 * extent, 3 * extent), color, anchor, frameQuaternion(geometry.directions));
          const edges = new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry), new THREE.LineBasicMaterial({color, transparent: true, opacity: 0.5}));
          edges.position.copy(mesh.position); edges.quaternion.copy(mesh.quaternion);
          objects.add(edges);
          annotate(item.label, anchor, color);
        }
        if (view.structure && geometry.type !== "dipole") {
          for (const source of sourcePoints) marker(vector(source.position), color, source.label, markerRadius);
        }
      }
    }

    function drawAxes(extent) {
      const center = controls.target.toArray();
      const ranges = cartesianAxes(center, extent * 0.65);
      const signature = JSON.stringify(ranges);
      if (signature === axisSignature) return;
      axisSignature = signature;
      disposeGroup(axes);
      removeLabels("axis");
      const color = "#000000";
      ranges.forEach((range, axis) => {
        // Keep the other two coordinates zero, even when the origin is offscreen.
        line(axes, [vector(range.start), vector(range.end)], color);
        const titlePosition = new THREE.Vector3();
        titlePosition.setComponent(axis, (range.ticks.at(-1) ?? 0) + range.step * 0.5);
        annotate(["x", "y", "z"][axis], titlePosition, color, "axis");
        const ticks = range.ticks.includes(0) ? range.ticks : [0, ...range.ticks];
        for (const tick of ticks) {
          const position = [0, 0, 0]; position[axis] = tick;
          const tip = [...position]; tip[(axis + 1) % 3] += range.step * 0.06;
          line(axes, [vector(position), vector(tip)], color);
          const labelPosition = vector(position);
          labelPosition.setComponent((axis + 1) % 3, labelPosition.getComponent((axis + 1) % 3) - range.step * 0.12);
          annotate(tickLabel(tick), labelPosition, color, "axis");
        }
      });
    }

    function updateLegend() {
      legend.replaceChildren();
      for (const item of items) {
        const row = document.createElement("div");
        const swatch = document.createElement("span");
        swatch.className = "galaga-cga3d-swatch";
        swatch.style.backgroundColor = item.color;
        const text = document.createElement("span");
        const expression = item.source_names.length ? ` (${item.source_names.join(" ∧ ")})` : "";
        const field = view.field && item.field;
        const fieldName = view.field_strength == null ? "field" : `rotor field (strength ${view.field_strength})`;
        const fieldText = field
          ? ` · ${fieldName}: ${field.samples.length} samples${field.skipped ? `, ${field.skipped} skipped` : ""}${field.animation?.mode === "interpolate" ? " · interpolated transition" : ""}${field.message ? ` — ${field.message}` : ""}`
          : "";
        text.textContent = `${item.label}: ${item.kind}${expression}${item.message ? ` — ${item.message}` : ""}${fieldText}`;
        row.append(swatch, text); legend.append(row);
      }
    }

    function repaint() {
      if (disposed) return;
      const distance = camera.position.distanceTo(controls.target);
      if (!(distance > 0)) return;
      const extent = distance * Math.tan(camera.fov * Math.PI / 360);
      if (Math.abs(extent - objectExtent) > extent * 0.03) drawObjects(extent);
      drawAxes(extent);
      updateTrailColours();
      renderer.render(scene, camera);
      for (const annotation of annotations) {
        const projected = annotation.position.clone().project(camera);
        const visible = projected.z > -1 && projected.z < 1 && Math.abs(projected.x) < 1.05 && Math.abs(projected.y) < 1.05;
        annotation.element.hidden = !visible;
        annotation.element.style.left = `${(projected.x + 1) * width / 2}px`;
        annotation.element.style.top = `${(1 - projected.y) * height / 2}px`;
      }
      // Expose useful semantic state for accessibility and browser regression tests.
      root.dataset.camera = camera.position.toArray().join(",");
      root.dataset.tickStep = String(axisTicks(controls.target.x, extent).step);
    }

    function fit() {
      const center = vector(view.center);
      initialDistance = fitDistance(view.span, camera.aspect, camera.fov);
      controls.target.copy(center);
      camera.position.copy(center).addScaledVector(new THREE.Vector3(1.4, -1.8, 1.2).normalize(), initialDistance);
      camera.near = Math.max(view.span * 1e-6, Number.EPSILON);
      camera.far = Math.max(initialDistance * 10000, view.span * 10000);
      controls.minDistance = initialDistance * 0.005;
      controls.maxDistance = initialDistance * 1000;
      camera.updateProjectionMatrix();
      controls.update();
      drawObjects(initialDistance * Math.tan(camera.fov * Math.PI / 360));
      repaint();
    }
    function zoom(factor) {
      const offset = camera.position.clone().sub(controls.target);
      const next = Math.max(controls.minDistance, Math.min(controls.maxDistance, offset.length() * factor));
      camera.position.copy(controls.target).add(offset.setLength(next));
      controls.update(); repaint();
    }
    for (const [text, name, action] of [["−", "Zoom out", () => zoom(1.4)], ["+", "Zoom in", () => zoom(1 / 1.4)], ["Fit", "Fit objects", fit]]) {
      const button = document.createElement("button");
      button.type = "button"; button.textContent = text;
      button.setAttribute("aria-label", name);
      button.addEventListener("click", action); toolbar.append(button);
    }
    const inlineAnchor = document.createComment("CGA3D inline position");
    root.before(inlineAnchor);
    const dialog = document.createElement("dialog");
    dialog.className = "galaga-cga3d-dialog";
    dialog.setAttribute("aria-label", "Expanded conformal geometry viewer");
    // Native modal dialogs enter the browser's top layer without leaving
    // their DOM scope. Keep AnyWidget/Marimo shadow-root styles available.
    el.append(dialog);
    const expandButton = document.createElement("button");
    expandButton.type = "button";
    expandButton.textContent = "⛶";
    expandButton.title = "Expand viewer";
    expandButton.setAttribute("aria-label", "Expand viewer");
    expandButton.setAttribute("aria-expanded", "false");
    toolbar.append(expandButton);
    let expanded = false;
    function restoreInline() {
      if (!expanded || dialog.open) return;
      expanded = false;
      inlineAnchor.after(root);
      expandButton.textContent = "⛶";
      expandButton.title = "Expand viewer";
      expandButton.setAttribute("aria-label", "Expand viewer");
      expandButton.setAttribute("aria-expanded", "false");
      resize({preserveCamera: true});
      expandButton.focus({preventScroll: true});
    }
    function toggleExpanded() {
      if (expanded) { dialog.close(); restoreInline(); return; }
      dialog.append(root);
      expanded = true;
      expandButton.textContent = "×";
      expandButton.title = "Close expanded viewer";
      expandButton.setAttribute("aria-label", "Close expanded viewer");
      expandButton.setAttribute("aria-expanded", "true");
      dialog.showModal();
      resize({preserveCamera: true});
      expandButton.focus({preventScroll: true});
    }
    function cancelExpanded(event) {
      event.preventDefault();
      dialog.close();
      restoreInline();
    }
    expandButton.addEventListener("click", toggleExpanded);
    dialog.addEventListener("close", restoreInline);
    dialog.addEventListener("cancel", cancelExpanded);
    function resize({preserveCamera = false} = {}) {
      width = expanded ? viewport.clientWidth : Math.min(view.width, Math.max(viewport.clientWidth, 240));
      height = expanded ? viewport.clientHeight : view.aspect_ratio ? Math.round(width / view.aspect_ratio) : view.height;
      if (!expanded) viewport.style.height = `${height}px`;
      if (!(width > 0 && height > 0)) return;
      renderer.setSize(width, height);
      const nextAspect = width / height;
      const distanceScale = preserveCamera || expanded ? 1 : Math.min(1, camera.aspect) / Math.min(1, nextAspect);
      if (distanceScale !== 1) {
        camera.position.sub(controls.target).multiplyScalar(distanceScale).add(controls.target);
        controls.minDistance *= distanceScale; controls.maxDistance *= distanceScale;
        initialDistance *= distanceScale;
      }
      camera.aspect = nextAspect;
      camera.updateProjectionMatrix(); repaint();
    }
    function sync() {
      view = model.get("view"); items = model.get("scene");
      root.style.maxWidth = `${view.width}px`;
      initAnimation(); updateLegend(); resize(); fit();
    }
    controls.addEventListener("change", repaint);
    model.on("change:scene", sync);
    model.on("change:view", sync);
    const observer = new ResizeObserver(() => resize());
    observer.observe(viewport);
    sync();
    return () => {
      disposed = true;
      stopClock();
      playButton.removeEventListener("click", togglePlaying);
      resetButton.removeEventListener("click", resetAnimation);
      document.removeEventListener("visibilitychange", visibilityChanged);
      observer.disconnect();
      model.off("change:scene", sync); model.off("change:view", sync);
      controls.removeEventListener("change", repaint); controls.dispose();
      disposeGroup(objects); disposeGroup(axes); disposeGroup(trails);
      renderer.dispose(); renderer.forceContextLoss(); root.remove();
      expandButton.removeEventListener("click", toggleExpanded);
      dialog.removeEventListener("close", restoreInline);
      dialog.removeEventListener("cancel", cancelExpanded);
      if (dialog.open) dialog.close();
      dialog.remove(); inlineAnchor.remove();
    };
  },
};
