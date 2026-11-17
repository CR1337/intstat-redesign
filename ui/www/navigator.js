// Datennavigator: draws the boxes and lines the server sends (modules/navigator.py) as SVG.
// Clicks go back to the server as one input; dragging moves the view, the mouse wheel zooms.
(function () {
  const SVG = "http://www.w3.org/2000/svg";
  // keep in sync with ui/erd.py
  const HEADER = 26;
  const LINE = 18;
  const PADDING = 8;
  const MARGIN = 40;
  const views = {}; // per canvas: {key, viewBox, svg, boxes, moved}

  function el(name, attrs, parent) {
    const node = document.createElementNS(SVG, name);
    Object.entries(attrs || {}).forEach(function ([key, value]) {
      node.setAttribute(key, value);
    });
    if (parent) {
      parent.appendChild(node);
    }
    return node;
  }

  function text(parent, x, y, content, cls, anchor) {
    const node = el("text", { x: x, y: y, class: cls || "", "text-anchor": anchor || "start" }, parent);
    node.textContent = content;
    return node;
  }

  function tip(parent, content) {
    if (content) {
      el("title", {}, parent).textContent = content;
    }
  }

  function clickable(node, canvasId, input, act) {
    if (!act) {
      return;
    }
    node.classList.add("clickable");
    node.addEventListener("click", function (event) {
      event.stopPropagation();
      if (views[canvasId].moved) {
        return; // the end of a drag, not a click
      }
      Shiny.setInputValue(input, Object.assign({ n: Date.now() + Math.random() }, act), { priority: "event" });
    });
  }

  function drawBox(parent, box, canvasId, input) {
    const g = el("g", { class: "nav-box " + (box.cls || ""), transform: "translate(" + box.x + "," + box.y + ")" }, parent);
    tip(g, box.tip);
    el("rect", { class: "nav-box-body", width: box.w, height: box.h, rx: 4 }, g);
    const head = el("g", { class: "nav-box-head" }, g);
    el("rect", { width: box.w, height: HEADER, rx: 4 }, head);
    el("rect", { y: HEADER - 4, width: box.w, height: 4 }, head); // square lower corners
    text(head, 10, 17, box.title, "nav-box-title");
    if (box.badge) {
      text(head, box.w - 10, 17, box.badge, "nav-box-badge", "end");
    }
    clickable(head, canvasId, input, box.act);
    (box.lines || []).forEach(function (line, i) {
      const y = HEADER + PADDING / 2 + LINE * (i + 1) - 5;
      const node = text(g, 10, y, line.text, "nav-line " + (line.cls || ""));
      clickable(node, canvasId, input, line.act);
    });
  }

  // from the edge of one box to the edge of the other, vertically if they are above each other
  function path(a, b) {
    const ax = a.x + a.w / 2, ay = a.y + a.h / 2, bx = b.x + b.w / 2, by = b.y + b.h / 2;
    if (Math.abs(by - ay) > (a.h + b.h) / 2) {
      const down = by > ay;
      const y1 = down ? a.y + a.h : a.y, y2 = down ? b.y : b.y + b.h;
      const bend = (y2 - y1) / 2;
      return { d: "M" + ax + "," + y1 + " C" + ax + "," + (y1 + bend) + " " + bx + "," + (y2 - bend) + " " + bx + "," + y2, x: bx, y: down ? y2 - 10 : y2 + 14 };
    }
    const right = bx > ax;
    const x1 = right ? a.x + a.w : a.x, x2 = right ? b.x : b.x + b.w;
    const bend = (x2 - x1) / 2;
    return { d: "M" + x1 + "," + ay + " C" + (x1 + bend) + "," + ay + " " + (x2 - bend) + "," + by + " " + x2 + "," + by, x: (x1 + x2) / 2, y: (ay + by) / 2 };
  }

  function drawEdge(parent, a, b, edge) {
    if (!a || !b) {
      return;
    }
    const line = path(a, b);
    const g = el("g", { class: "nav-edge " + (edge.cls || "") }, parent);
    tip(g, edge.tip);
    el("path", { d: line.d, class: "nav-edge-hit" }, g);
    el("path", { d: line.d, class: "nav-edge-line" }, g);
    if (edge.label) {
      // next to the box the line ends at, so the labels of lines leaving one box don't overlap
      text(g, line.x, line.y, edge.label, "nav-edge-label", "middle");
    }
  }

  // the drawing plus a margin; never zoomed in beyond its natural size
  function bounds(boxes, canvas) {
    const xs = boxes.map(function (b) { return b.x; });
    const ys = boxes.map(function (b) { return b.y; });
    const x2 = boxes.map(function (b) { return b.x + b.w; });
    const y2 = boxes.map(function (b) { return b.y + b.h; });
    const x = Math.min.apply(null, xs) - MARGIN, y = Math.min.apply(null, ys) - MARGIN;
    const w = Math.max.apply(null, x2) + MARGIN - x, h = Math.max.apply(null, y2) + MARGIN - y;
    const minW = (canvas && canvas.clientWidth) || 0, minH = (canvas && canvas.clientHeight) || 0;
    const fullW = Math.max(w, minW), fullH = Math.max(h, minH);
    return { x: x - (fullW - w) / 2, y: y - (fullH - h) / 2, w: fullW, h: fullH };
  }

  function apply(view) {
    const b = view.viewBox;
    view.svg.setAttribute("viewBox", b.x + " " + b.y + " " + b.w + " " + b.h);
  }

  // a point on the screen in drawing coordinates
  function toDrawing(svg, clientX, clientY) {
    const point = svg.createSVGPoint();
    point.x = clientX;
    point.y = clientY;
    return point.matrixTransform(svg.getScreenCTM().inverse());
  }

  // the drag in progress, if any; window listeners exist once for all drawings
  let drag = null;

  window.addEventListener("mousemove", function (event) {
    if (!drag) {
      return;
    }
    const view = drag.view;
    if (Math.abs(event.clientX - drag.x) + Math.abs(event.clientY - drag.y) > 4) {
      view.moved = true;
      view.svg.classList.add("moving");
    }
    if (view.moved) {
      // measure in the view the drag started with, so the drawing follows the mouse exactly
      view.viewBox = drag.box;
      apply(view);
      const now = toDrawing(view.svg, event.clientX, event.clientY);
      view.viewBox = { x: drag.box.x - (now.x - drag.at.x), y: drag.box.y - (now.y - drag.at.y), w: drag.box.w, h: drag.box.h };
      apply(view);
    }
  });

  window.addEventListener("mouseup", function () {
    if (!drag) {
      return;
    }
    const view = drag.view;
    drag = null;
    view.svg.classList.remove("moving");
    // the click that ends a drag comes right after mouseup
    setTimeout(function () { view.moved = false; }, 0);
  });

  function enableMoving(view) {
    const svg = view.svg;
    svg.addEventListener("mousedown", function (event) {
      drag = { view: view, x: event.clientX, y: event.clientY, box: Object.assign({}, view.viewBox), at: toDrawing(svg, event.clientX, event.clientY) };
      view.moved = false;
    });
    svg.addEventListener("wheel", function (event) {
      event.preventDefault();
      const factor = event.deltaY > 0 ? 1.15 : 1 / 1.15;
      const at = toDrawing(svg, event.clientX, event.clientY);
      const b = view.viewBox;
      view.viewBox = { x: at.x - (at.x - b.x) * factor, y: at.y - (at.y - b.y) * factor, w: b.w * factor, h: b.h * factor };
      apply(view);
    }, { passive: false });
  }

  function draw(canvasId, data) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) {
      return;
    }
    const previous = views[canvasId];
    canvas.innerHTML = "";
    const svg = el("svg", { class: "nav-erd", width: "100%", height: "100%" }, canvas);
    const world = el("g", {}, svg);
    const boxes = {};
    data.boxes.forEach(function (b) { boxes[b.id] = b; });
    views[canvasId] = {
      key: data.key,
      svg: svg,
      boxes: data.boxes,
      moved: false,
      // a new filter keeps the view where it was, a new record is shown whole
      viewBox: previous && previous.key === data.key ? previous.viewBox : bounds(data.boxes, canvas),
    };
    // lines first, so the boxes cover their ends
    data.edges.forEach(function (e) { drawEdge(world, boxes[e.from], boxes[e.to], e); });
    data.boxes.forEach(function (b) { drawBox(world, b, canvasId, data.input); });
    apply(views[canvasId]);
    enableMoving(views[canvasId]);
  }

  function fit(canvasId) {
    const view = views[canvasId];
    if (view) {
      view.viewBox = bounds(view.boxes, document.getElementById(canvasId));
      apply(view);
    }
  }

  window.IntstatNavigator = { draw: draw, fit: fit };
})();
