"""Exercise the shipped, offline Three.js bundle in a real WebGL browser."""

from __future__ import annotations

import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from galaga import Algebra, presets
from galaga.models import ConformalModel
from galaga_anywidget import cga3d


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="module")
def browser_page():
    playwright = pytest.importorskip("playwright.sync_api")
    assets = Path(__file__).parents[1] / "galaga_anywidget" / "static"
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_QuietHandler, directory=str(assets)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    with playwright.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch(
                headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
            )
        except playwright.Error as error:
            server.shutdown()
            server.server_close()
            thread.join()
            if os.environ.get("GALAGA_REQUIRE_BROWSER_TESTS") == "1":
                pytest.fail(f"Chromium unavailable: {error}")
            pytest.skip("Install Chromium with make install-browser-tests")
        page = browser.new_page(viewport={"width": 900, "height": 750})
        page.goto(f"http://127.0.0.1:{server.server_port}")
        page.add_style_tag(url="/cga3d.css")
        page.evaluate("""async () => {
            window.viewer = (await import('/cga3d.js')).default;
            window.mount = (state, target = document.body) => {
                window.cleanup?.();
                const listeners = new Map();
                window.widgetModel = {
                    get: key => state[key],
                    on: (event, fn) => listeners.set(event, fn),
                    off: event => listeners.delete(event),
                    change: (key, value) => { state[key] = value; listeners.get(`change:${key}`)?.(); },
                    listenerCount: () => listeners.size,
                };
                window.cleanup = window.viewer.render({model: window.widgetModel, el: target});
            };
        }""")
        try:
            yield page
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            thread.join()


def test_dipole_labels_orbit_zoom_ticks_and_cleanup(browser_page):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False), expr=True)
    p, q = model.up(1, 2, 3).named("P"), model.up(1, 3, 5).named("Q")
    widget = cga3d(model, (p ^ q).named("d"))
    page = browser_page
    errors = []
    page.on("pageerror", lambda error: errors.append(error))
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    root = page.locator(".galaga-cga3d")
    assert page.locator("canvas").count() == 1
    assert page.locator(".galaga-cga3d-object", has_text="P").is_visible()
    assert page.locator(".galaga-cga3d-object", has_text="Q").is_visible()
    assert "d: dipole (P ∧ Q)" in page.locator(".galaga-cga3d-legend").inner_text()
    ticks_before = root.get_attribute("data-tick-step")
    camera_before = root.get_attribute("data-camera")
    canvas = page.locator("canvas").bounding_box()
    x, y = canvas["x"] + canvas["width"] / 2, canvas["y"] + canvas["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 80, y + 30, steps=8)
    page.mouse.up()
    assert root.get_attribute("data-camera") != camera_before
    for _ in range(5):
        page.get_by_role("button", name="Zoom out", exact=True).click()
    assert float(root.get_attribute("data-tick-step")) > float(ticks_before)
    page.get_by_role("button", name="Fit objects").click()
    assert root.get_attribute("data-camera") == camera_before
    assert root.get_attribute("data-tick-step") == ticks_before
    if os.environ.get("GALAGA_CGA3D_SCREENSHOT"):
        root.screenshot(path=os.environ["GALAGA_CGA3D_SCREENSHOT"])
    page.evaluate("window.cleanup()")
    assert page.locator("canvas").count() == 0
    assert page.evaluate("window.widgetModel.listenerCount()") == 0
    assert errors == []


def test_scene_replacement_draws_circle_structure_and_zero_fallback(browser_page):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False), expr=True)
    p, q, r = model.up(1, 0, 0).named("P"), model.up(0, 1, 0).named("Q"), model.up(-1, 0, 0).named("R")
    widget = cga3d(model, (p ^ q ^ r).named("C"))
    page = browser_page
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    assert page.locator(".galaga-cga3d-object", has_text="C center").count() == 1
    for label in ("P", "Q", "R"):
        assert label in page.locator(".galaga-cga3d-labels").inner_text()
    if os.environ.get("GALAGA_CGA3D_SCREENSHOT"):
        page.locator(".galaga-cga3d").screenshot(path=os.environ["GALAGA_CGA3D_SCREENSHOT"].replace("dipole", "circle"))
    page.evaluate("view => window.widgetModel.change('view', view)", {**widget.view, "structure": False})
    assert page.locator(".galaga-cga3d-object", has_text="C center").count() == 0
    assert page.locator("canvas").count() == 1
    widget.set_objects(model.algebra.scalar(0))
    page.evaluate("scene => window.widgetModel.change('scene', scene)", widget.scene)
    page.evaluate("view => window.widgetModel.change('view', view)", widget.view)
    assert "zero" in page.locator(".galaga-cga3d-legend").inner_text()
    assert page.locator(".galaga-cga3d-object").count() == 0
    assert page.locator(".galaga-cga3d-axis").count() > 10
    page.evaluate("window.cleanup()")


def test_positional_objects_render_together_and_can_be_replaced(browser_page):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False), expr=True)
    p, q, r = model.up(1, 0, 0).named("P"), model.up(0, 1, 0).named("Q"), model.up(-1, 0, 0).named("R")
    circle = (p ^ q ^ r).named("C")
    widget = cga3d(model, p, q, r, circle)
    page = browser_page
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    try:
        root = page.locator(".galaga-cga3d")
        rows = page.locator(".galaga-cga3d-legend > div")
        assert rows.count() == 4
        assert [row.inner_text().split(":")[0] for row in rows.all()] == ["P", "Q", "R", "C"]
        assert (
            page.locator(".galaga-cga3d-swatch").evaluate_all(
                "elements => new Set(elements.map(el => getComputedStyle(el).backgroundColor)).size"
            )
            == 4
        )
        for name in ("P", "Q", "R"):
            # Each point appears as an object and as a defining circle point.
            assert root.get_by_text(name, exact=True).count() == 2
        assert root.get_by_text("C center", exact=True).is_visible()
        assert page.locator("canvas").count() == 1
        widget.set_objects((p ^ q).named("d"), circle)
        page.evaluate("scene => window.widgetModel.change('scene', scene)", widget.scene)
        page.evaluate("view => window.widgetModel.change('view', view)", widget.view)
        assert rows.count() == 2
        assert "d: dipole" in rows.nth(0).inner_text()
        assert "C: circle" in rows.nth(1).inner_text()
        assert page.locator("canvas").count() == 1
    finally:
        page.evaluate("window.cleanup()")


def test_field_arrows_render_and_toggle_without_changing_the_camera(browser_page):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    p, q, r = model.up(1, 0, 0), model.up(0, 1, 0), model.up(-1, 0, 0)
    plane = (p ^ q ^ r ^ model.infinity).named("mirror")
    widget = cga3d(model, plane, field=True)
    page = browser_page
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    try:
        root = page.locator(".galaga-cga3d")
        legend = page.locator(".galaga-cga3d-legend")
        assert "field: 32 samples" in legend.inner_text()
        camera = root.get_attribute("data-camera")
        with_field = page.locator("canvas").screenshot()
        if os.environ.get("GALAGA_CGA3D_SCREENSHOT"):
            root.screenshot(path=os.environ["GALAGA_CGA3D_SCREENSHOT"].replace(".png", "-field.png"))
        page.evaluate("view => window.widgetModel.change('view', view)", {**widget.view, "field": False})
        assert "field:" not in legend.inner_text()
        assert root.get_attribute("data-camera") == camera
        assert page.locator("canvas").screenshot() != with_field
        page.evaluate("view => window.widgetModel.change('view', view)", widget.view)
        assert "field: 32 samples" in legend.inner_text()
        assert root.get_attribute("data-camera") == camera
        widget.set_objects(model.algebra.scalar(0))
        page.evaluate("scene => window.widgetModel.change('scene', scene)", widget.scene)
        page.evaluate("view => window.widgetModel.change('view', view)", widget.view)
        assert "0 samples, 32 skipped" in legend.inner_text()
        assert "No finite conformal point images" in legend.inner_text()
        assert page.locator("canvas").count() == 1
    finally:
        page.evaluate("window.cleanup()")


def test_rotor_field_strength_and_return_to_direct_action(browser_page):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    p, q = model.up(1, 0, 0), model.up(0, 1, 0)
    dipole = (p ^ q).named("d")
    widget = cga3d(model, dipole, field=True, field_strength=0.1)
    page = browser_page
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    try:
        legend = page.locator(".galaga-cga3d-legend")
        assert "rotor field (strength 0.1): 32 samples" in legend.inner_text()
        assert "d: dipole" in legend.inner_text()
        moving = page.locator("canvas").screenshot()
        if os.environ.get("GALAGA_CGA3D_SCREENSHOT"):
            page.locator(".galaga-cga3d").screenshot(
                path=os.environ["GALAGA_CGA3D_SCREENSHOT"].replace(".png", "-rotor-field.png")
            )
        widget.set_objects(dipole, field_strength=0)
        page.evaluate("scene => window.widgetModel.change('scene', scene)", widget.scene)
        page.evaluate("view => window.widgetModel.change('view', view)", widget.view)
        assert "rotor field (strength 0): 32 samples" in legend.inner_text()
        assert page.locator("canvas").screenshot() != moving
        widget.set_objects(dipole, field_strength=None)
        page.evaluate("scene => window.widgetModel.change('scene', scene)", widget.scene)
        page.evaluate("view => window.widgetModel.change('view', view)", widget.view)
        assert "field: 32 samples" in legend.inner_text()
        assert "rotor field" not in legend.inner_text()
        widget.set_objects(p.named("P"), field_strength=0.1)
        page.evaluate("scene => window.widgetModel.change('scene', scene)", widget.scene)
        page.evaluate("view => window.widgetModel.change('view', view)", widget.view)
        assert "P: round point" in legend.inner_text()
        assert "Rotor fields require a bivector generator" in legend.inner_text()
        assert page.locator(".galaga-cga3d-object", has_text="P").is_visible()
        assert page.locator("canvas").count() == 1
    finally:
        page.evaluate("window.cleanup()")


@pytest.mark.parametrize("source", ["generator", "composed"])
def test_animated_fields_have_bounded_trails_and_allow_camera_motion(browser_page, source):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    e1, e2, _ = model.euclidean_basis_vectors(expr=False)
    value = e1 ^ e2 if source == "generator" else model.dual(e2) * model.dual(e1)
    strength = 0.8 if source == "generator" else None
    widget = cga3d(model, value, field=True, field_strength=strength, animate=True, trail_steps=10)
    page = browser_page
    page.evaluate("""() => {
        window.realRAF = window.requestAnimationFrame;
        window.realCancelRAF = window.cancelAnimationFrame;
        window.drawModes = [];
        window.realDrawArrays = WebGL2RenderingContext.prototype.drawArrays;
        window.realDrawElements = WebGL2RenderingContext.prototype.drawElements;
        window.realBufferSubData = WebGL2RenderingContext.prototype.bufferSubData;
        for (const method of ['drawArrays', 'drawElements']) {
            const original = WebGL2RenderingContext.prototype[method];
            WebGL2RenderingContext.prototype[method] = function(mode, ...args) {
                window.drawModes.push(mode);
                return original.call(this, mode, ...args);
            };
        }
        window.frames = new Map();
        let next = 0;
        window.requestAnimationFrame = callback => { const id = ++next; window.frames.set(id, callback); return id; };
        window.cancelAnimationFrame = id => window.frames.delete(id);
        window.frameAt = time => {
            const callbacks = [...window.frames.values()]; window.frames.clear();
            callbacks.forEach(callback => callback(time));
        };
    }""")
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    try:
        root = page.locator(".galaga-cga3d")
        assert root.get_attribute("data-playing") == "true"
        assert root.get_attribute("data-animation-step") == "0"
        assert root.get_attribute("data-active-points") == "32"
        camera = root.get_attribute("data-camera")
        page.evaluate("() => { for (let i = 0; i <= 15; i++) window.frameAt(i * 100); }")
        assert root.get_attribute("data-animation-step") == "15"
        assert root.get_attribute("data-trail-segments") == "320"
        assert root.get_attribute("data-camera") == camera
        # A pure generator has no object surface: all draws must be lines,
        # never point sprites, spheres or arrowhead meshes on its trails.
        modes = page.evaluate("window.drawModes")
        assert modes
        assert set(modes) <= {1, 3}  # WebGL LINES and LINE_STRIP
        # Orbit while points continue advancing; each step keeps that perspective.
        canvas = page.locator("canvas")
        bounds = canvas.bounding_box()
        x, y = bounds["x"] + bounds["width"] / 2, bounds["y"] + bounds["height"] / 2
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 70, y + 25, steps=5)
        page.mouse.up()
        moved_camera = root.get_attribute("data-camera")
        assert moved_camera != camera
        page.evaluate("window.frameAt(1600)")
        assert root.get_attribute("data-animation-step") == "16"
        assert root.get_attribute("data-camera") == moved_camera
        page.get_by_role("button", name="Zoom in", exact=True).click()
        zoomed_camera = root.get_attribute("data-camera")
        assert zoomed_camera != moved_camera
        page.evaluate("window.frameAt(1700)")
        assert root.get_attribute("data-camera") == zoomed_camera
        page.get_by_role("button", name="Pause field animation", exact=True).click()
        assert page.evaluate("window.frames.size") == 0
        paused = root.get_attribute("data-animation-step")
        page.evaluate("window.frameAt(3000)")
        assert root.get_attribute("data-animation-step") == paused
        # In this surface-free scene, the only 192-float uploads after a
        # paused camera move are the 32-segment colour buffers. Positions
        # and age opacity stay fixed while depth colours are recomputed.
        page.evaluate("""() => {
            window.colourUploads = [];
            WebGL2RenderingContext.prototype.bufferSubData = function(target, offset, data, ...rest) {
                if (data instanceof Float32Array && data.length === 192) window.colourUploads.push([...data]);
                return window.realBufferSubData.call(this, target, offset, data, ...rest);
            };
        }""")
        page.get_by_role("button", name="Zoom out", exact=True).click()
        first_colours = page.evaluate("window.colourUploads")
        assert first_colours
        assert all(0 <= channel <= 1 for colours in first_colours for channel in colours)
        page.evaluate("window.colourUploads = []")
        page.get_by_role("button", name="Zoom out", exact=True).click()
        second_colours = page.evaluate("window.colourUploads")
        assert second_colours
        assert first_colours != second_colours
        assert root.get_attribute("data-animation-step") == paused
        assert root.get_attribute("data-trail-segments") == "320"
        zoomed_camera = root.get_attribute("data-camera")
        if os.environ.get("GALAGA_CGA3D_SCREENSHOT"):
            root.screenshot(path=os.environ["GALAGA_CGA3D_SCREENSHOT"].replace(".png", "-animation.png"))
        page.get_by_role("button", name="Reset field animation", exact=True).click()
        assert root.get_attribute("data-animation-step") == "0"
        assert root.get_attribute("data-trail-segments") == "0"
        assert root.get_attribute("data-camera") == zoomed_camera
        page.get_by_role("button", name="Play field animation", exact=True).click()
        page.evaluate("() => { window.frameAt(3100); window.frameAt(3200); }")
        assert root.get_attribute("data-animation-step") == "1"
        assert root.get_attribute("data-trail-segments") == "32"
        # Hidden-tab time must not become a burst of steps on return.
        page.evaluate("""() => {
            Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
        assert page.evaluate("window.frames.size") == 0
        page.evaluate("window.frameAt(20000)")
        assert root.get_attribute("data-animation-step") == "1"
        page.evaluate("""() => {
            delete document.hidden;
            document.dispatchEvent(new Event('visibilitychange'));
            window.frameAt(20000);
        }""")
        assert root.get_attribute("data-animation-step") == "1"
        page.evaluate("window.frameAt(20100)")
        assert root.get_attribute("data-animation-step") == "2"
        # Fit and expansion affect the camera, not the trajectory state.
        page.get_by_role("button", name="Expand viewer", exact=True).click()
        page.evaluate("window.frameAt(20200)")
        assert root.get_attribute("data-animation-step") == "3"
        page.get_by_role("button", name="Close expanded viewer", exact=True).click()
        recycling_camera = root.get_attribute("data-camera")
        page.evaluate("() => { for (let i = 1; i <= 60; i++) window.frameAt(20200 + i * 100); }")
        assert root.get_attribute("data-animation-step") == "63"
        assert 32 <= int(root.get_attribute("data-recycled-points")) <= 64
        assert root.get_attribute("data-active-points") == "32"
        assert root.get_attribute("data-trail-segments") == "320"
        assert root.get_attribute("data-camera") == recycling_camera
        widget.set_objects(value, animate=False)
        page.evaluate("scene => window.widgetModel.change('scene', scene)", widget.scene)
        page.evaluate("view => window.widgetModel.change('view', view)", widget.view)
        assert page.evaluate("window.frames.size") == 0
        assert root.get_attribute("data-trail-segments") == "0"
        assert page.get_by_role("button", name="Play field animation", exact=True).count() == 0
        widget.set_objects(value, animate=True)
        page.evaluate("scene => window.widgetModel.change('scene', scene)", widget.scene)
        page.evaluate("view => window.widgetModel.change('view', view)", widget.view)
        assert page.evaluate("window.frames.size") == 1
    finally:
        page.evaluate("""() => {
            window.cleanup();
            delete document.hidden;
            window.requestAnimationFrame = window.realRAF;
            window.cancelAnimationFrame = window.realCancelRAF;
            WebGL2RenderingContext.prototype.drawArrays = window.realDrawArrays;
            WebGL2RenderingContext.prototype.drawElements = window.realDrawElements;
            WebGL2RenderingContext.prototype.bufferSubData = window.realBufferSubData;
        }""")
    assert page.evaluate("window.frames.size") == 0
    assert page.locator("canvas").count() == 0


@pytest.mark.parametrize("kind", ["plane", "sphere"])
def test_interpolated_reflections_and_inversions_show_transitions_and_recycle(browser_page, kind):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    e1, *_ = model.euclidean_basis_vectors(expr=False)
    value = model.dual(e1) if kind == "plane" else model.dual(model.origin + 1 / (2 * model.null_pair) * model.infinity)
    widget = cga3d(model, value.named(kind), field=True, animate="interpolate")
    page = browser_page
    page.evaluate("""() => {
        window.realRAF = window.requestAnimationFrame;
        window.realCancelRAF = window.cancelAnimationFrame;
        window.frames = new Map();
        let next = 0;
        window.requestAnimationFrame = callback => { const id = ++next; window.frames.set(id, callback); return id; };
        window.cancelAnimationFrame = id => window.frames.delete(id);
        window.frameAt = time => {
            const callbacks = [...window.frames.values()]; window.frames.clear();
            callbacks.forEach(callback => callback(time));
        };
    }""")
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    try:
        root = page.locator(".galaga-cga3d")
        assert "interpolated transition" in page.locator(".galaga-cga3d-legend").inner_text()
        assert page.get_by_role("button", name="Pause field animation", exact=True).is_enabled()
        camera = root.get_attribute("data-camera")
        initial_canvas = page.locator("canvas").screenshot()
        page.evaluate("() => { for (let i = 0; i <= 25; i++) window.frameAt(i * 100); }")
        assert root.get_attribute("data-animation-step") == "25"
        assert root.get_attribute("data-trail-segments") == "320"
        assert root.get_attribute("data-recycled-points") == "0"
        assert page.locator("canvas").screenshot() != initial_canvas
        if os.environ.get("GALAGA_CGA3D_SCREENSHOT"):
            root.screenshot(path=os.environ["GALAGA_CGA3D_SCREENSHOT"].replace(".png", f"-{kind}-transition.png"))
        page.evaluate("() => { for (let i = 26; i <= 60; i++) window.frameAt(i * 100); }")
        assert int(root.get_attribute("data-recycled-points")) >= 32
        assert root.get_attribute("data-active-points") == "32"
        assert root.get_attribute("data-camera") == camera
        page.get_by_role("button", name="Pause field animation", exact=True).click()
        page.get_by_role("button", name="Reset field animation", exact=True).click()
        assert root.get_attribute("data-trail-segments") == "0"
        assert root.get_attribute("data-recycled-points") == "0"
        assert root.get_attribute("data-playing") == "false"
    finally:
        page.evaluate("""() => {
            window.cleanup();
            window.requestAnimationFrame = window.realRAF;
            window.cancelAnimationFrame = window.realCancelRAF;
        }""")
    assert page.evaluate("window.frames.size") == 0


def test_animation_disables_controls_for_unsupported_generators(browser_page):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    widget = cga3d(model, model.up(1, 2, 3), field=True, field_strength=0.1, animate=True)
    page = browser_page
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    try:
        assert page.get_by_role("button", name="Play field animation", exact=True).is_disabled()
        assert page.get_by_role("button", name="Reset field animation", exact=True).is_disabled()
        assert page.locator(".galaga-cga3d").get_attribute("data-playing") == "false"
        assert "bivector generator" in page.locator(".galaga-cga3d-legend").inner_text()
    finally:
        page.evaluate("window.cleanup()")


def test_black_axes_responsive_aspect_ratio_and_explicit_height(browser_page):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    widget = cga3d(model, model.up(1, 2, 3), width=900)
    page = browser_page
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    labels = page.locator(".galaga-cga3d-axis")
    assert labels.count() > 10
    assert labels.evaluate_all("elements => elements.every(el => getComputedStyle(el).color === 'rgb(0, 0, 0)')")
    size = page.locator("canvas").bounding_box()
    assert size["width"] / size["height"] == pytest.approx(1.5, abs=0.01)
    try:
        page.set_viewport_size({"width": 420, "height": 750})
        page.wait_for_function("document.querySelector('canvas').clientWidth < 420")
        smaller = page.locator("canvas").bounding_box()
        assert smaller["width"] < size["width"]
        assert smaller["height"] < size["height"]
        assert smaller["width"] / smaller["height"] == pytest.approx(1.5, abs=0.01)
        fixed = cga3d(model, width=600, height=300)
        page.evaluate("view => window.widgetModel.change('view', view)", fixed.view)
        assert page.locator("canvas").bounding_box()["height"] == 300
    finally:
        page.evaluate("window.cleanup()")
        page.set_viewport_size({"width": 900, "height": 750})


@pytest.mark.parametrize("options", [{"width": 360}, {"width": 480, "height": 240}])
def test_expand_close_escape_preserve_canvas_and_camera_and_clean_up(browser_page, options):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False), expr=True)
    circle = model.up(2.1, 2.3, 4.7) ^ model.up(1.1, 3.3, 4.7) ^ model.up(0.1, 2.3, 4.7)
    widget = cga3d(model, circle, **options)
    page = browser_page
    page.evaluate("state => window.mount(state)", {"view": widget.view, "scene": widget.scene})
    root = page.locator(".galaga-cga3d")
    inline_size = page.locator("canvas").bounding_box()
    assert "up(2.1, 2.3, 4.7)" in page.locator(".galaga-cga3d-labels").inner_text()
    expand = page.get_by_role("button", name="Expand viewer", exact=True)
    assert expand.inner_text() == "⛶"
    assert expand.get_attribute("title") == "Expand viewer"
    assert expand.get_attribute("aria-expanded") == "false"
    page.get_by_role("button", name="Zoom in", exact=True).click()
    camera_before = root.get_attribute("data-camera")
    page.evaluate("window.originalCanvas = document.querySelector('canvas')")
    page.get_by_role("button", name="Expand viewer", exact=True).click()
    dialog = page.get_by_role("dialog", name="Expanded conformal geometry viewer")
    assert dialog.is_visible()
    close = page.get_by_role("button", name="Close expanded viewer", exact=True)
    assert close.inner_text() == "×"
    assert close.get_attribute("title") == "Close expanded viewer"
    assert close.get_attribute("aria-expanded") == "true"
    assert dialog.bounding_box() == {"x": 0, "y": 0, "width": 900, "height": 750}
    expanded_size = page.locator("canvas").bounding_box()
    assert expanded_size["width"] > 850
    assert expanded_size["height"] > 600
    assert root.get_attribute("data-camera") == camera_before
    assert page.evaluate("document.querySelector('canvas') === window.originalCanvas")
    page.get_by_role("button", name="Zoom out", exact=True).click()
    camera_after = root.get_attribute("data-camera")
    assert camera_after != camera_before
    page.get_by_role("button", name="Close expanded viewer", exact=True).click()
    page.wait_for_function("!document.querySelector('dialog').open")
    assert page.locator("canvas").bounding_box() == inline_size
    assert root.get_attribute("data-camera") == camera_after
    assert expand.inner_text() == "⛶"
    assert expand.get_attribute("title") == "Expand viewer"
    assert expand.get_attribute("aria-expanded") == "false"
    assert page.get_by_role("button", name="Expand viewer", exact=True).evaluate("el => el === document.activeElement")
    page.get_by_role("button", name="Expand viewer", exact=True).click()
    try:
        page.set_viewport_size({"width": 500, "height": 650})
        page.wait_for_function("document.querySelector('canvas').clientWidth < 500")
        assert dialog.bounding_box()["width"] == 500
        assert root.get_attribute("data-camera") == camera_after
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog').open")
        assert root.get_attribute("data-camera") == camera_after
        page.get_by_role("button", name="Expand viewer", exact=True).click()
        page.evaluate("window.cleanup()")
        assert page.locator("canvas").count() == 0
        assert page.locator("dialog").count() == 0
        assert page.evaluate("window.widgetModel.listenerCount()") == 0
    finally:
        page.evaluate("window.cleanup()")
        page.set_viewport_size({"width": 900, "height": 750})


@pytest.mark.parametrize("style_mode", ["element", "adopted"])
def test_expansion_retains_shadow_scoped_styles_and_viewport_size(browser_page, style_mode):
    """Marimo installs AnyWidget CSS in its owning shadow root, not globally."""
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False), expr=True)
    p, q, r = model.up(1, 2, 3).named("P"), model.up(1, 3, 5).named("Q"), model.up(3, 2, 1).named("R")
    widget = cga3d(model, p ^ q ^ r, width=480)
    page = browser_page
    page.evaluate(
        """async mode => {
        window.cleanup?.();
        window.globalSheets = Array.from(document.styleSheets);
        window.globalSheets.forEach(sheet => { sheet.disabled = true; });
        window.shadowHost = document.createElement('div');
        shadowHost.style.cssText = 'width: 500px; overflow: hidden; transform: translateZ(0)';
        document.body.append(shadowHost);
        window.widgetScope = shadowHost.attachShadow({mode: 'open'});
        const css = await (await fetch('/cga3d.css')).text();
        if (mode === 'adopted') {
            const sheet = new CSSStyleSheet();
            sheet.replaceSync(css);
            widgetScope.adoptedStyleSheets = [sheet];
        } else {
            const style = document.createElement('style');
            style.textContent = css;
            widgetScope.append(style);
        }
    }""",
        style_mode,
    )
    try:
        page.evaluate("state => window.mount(state, window.widgetScope)", {"view": widget.view, "scene": widget.scene})
        root = page.locator(".galaga-cga3d")
        inline_size = page.locator("canvas").bounding_box()
        camera = root.get_attribute("data-camera")
        page.evaluate("window.originalCanvas = widgetScope.querySelector('canvas')")
        page.get_by_role("button", name="Expand viewer", exact=True).click()
        dialog = page.get_by_role("dialog", name="Expanded conformal geometry viewer")
        assert dialog.bounding_box() == {"x": 0, "y": 0, "width": 900, "height": 750}
        assert page.locator("canvas").bounding_box()["width"] > 850
        assert page.locator("canvas").bounding_box()["height"] > 600
        assert root.get_attribute("data-camera") == camera
        assert page.evaluate("widgetScope.querySelector('canvas') === originalCanvas")
        assert page.evaluate("widgetScope.querySelector('dialog').getRootNode() === widgetScope")
        assert root.evaluate("el => getComputedStyle(el).display") == "flex"
        assert page.locator(".galaga-cga3d-labels").evaluate("el => getComputedStyle(el).position") == "absolute"
        assert page.locator(".galaga-cga3d-toolbar").evaluate("el => getComputedStyle(el).display") == "flex"
        for label in ("P", "Q", "R"):
            assert root.get_by_text(label, exact=True).is_visible()
        if os.environ.get("GALAGA_CGA3D_SCREENSHOT"):
            dialog.screenshot(path=os.environ["GALAGA_CGA3D_SCREENSHOT"].replace(".png", f"-expanded-{style_mode}.png"))
        page.keyboard.press("Escape")
        assert page.locator("canvas").bounding_box() == inline_size
        assert root.get_attribute("data-camera") == camera
        page.get_by_role("button", name="Expand viewer", exact=True).click()
        page.evaluate("window.cleanup()")
        assert page.locator("dialog").count() == 0
        assert page.locator("canvas").count() == 0
        assert page.evaluate("window.widgetModel.listenerCount()") == 0
    finally:
        page.evaluate("""() => {
            window.cleanup?.();
            window.shadowHost?.remove();
            window.globalSheets.forEach(sheet => { sheet.disabled = false; });
        }""")
