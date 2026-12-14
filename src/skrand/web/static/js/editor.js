// Level editor (story 8, first part): blocks, start, key and door on the
// 16 x 12 grid, with undo, redo, problem checks and a draft JSON file.
(function () {
  "use strict";

  var COLS = 16;
  var ROWS = 12;
  var FORMAT = "locksmith-level";
  var VERSION = 0; // draft, until docs/level_format.md exists
  var CHARS = { empty: ".", breakable: "B", solid: "W" };
  var FROM_CHAR = { ".": "empty", "B": "breakable", "W": "solid" };
  var MARKERS = { start: "S", key: "K", door: "D" };

  var root = document.querySelector("[data-editor]");
  if (!root) return;
  var gridEl = root.querySelector("[data-grid]");
  var problemsEl = root.querySelector("[data-problems]");
  var messageEl = root.querySelector("[data-editor-message]");
  var undoButton = root.querySelector("[data-undo]");
  var redoButton = root.querySelector("[data-redo]");

  var tool = "breakable";
  var level = blankLevel();
  var undoStack = [];
  var redoStack = [];
  var painting = false;
  var strokeStarted = false;

  function blankLevel() {
    var tiles = [];
    for (var y = 0; y < ROWS; y++) {
      var row = [];
      // The rightmost column stays solid so Dana cannot wrap around (spec rule).
      for (var x = 0; x < COLS; x++) row.push(x === COLS - 1 ? "solid" : "empty");
      tiles.push(row);
    }
    return { tiles: tiles, start: null, key: null, door: null };
  }

  function copy(value) { return JSON.parse(JSON.stringify(value)); }
  function same(a, b) { return a && b && a.x === b.x && a.y === b.y; }

  // History ----------------------------------------------------------------------

  function remember() {
    undoStack.push(copy(level));
    if (undoStack.length > 200) undoStack.shift();
    redoStack = [];
  }

  function undo() {
    if (!undoStack.length) return;
    redoStack.push(copy(level));
    level = undoStack.pop();
    draw();
  }

  function redo() {
    if (!redoStack.length) return;
    undoStack.push(copy(level));
    level = redoStack.pop();
    draw();
  }

  // Editing ----------------------------------------------------------------------

  function apply(x, y) {
    if (MARKERS[tool]) {
      if (same(level[tool], { x: x, y: y })) return;
      if (!strokeStarted) { remember(); strokeStarted = true; }
      level[tool] = { x: x, y: y };
    } else {
      if (level.tiles[y][x] === tool) return;
      if (!strokeStarted) { remember(); strokeStarted = true; }
      level.tiles[y][x] = tool;
    }
    draw();
  }

  function cellFromEvent(event) {
    var target = document.elementFromPoint(event.clientX, event.clientY);
    if (!target || !target.dataset || target.dataset.x === undefined) return null;
    return { x: Number(target.dataset.x), y: Number(target.dataset.y) };
  }

  // Checks -----------------------------------------------------------------------

  function problems() {
    var list = [];
    ["start", "key", "door"].forEach(function (name) {
      var at = level[name];
      if (!at) { list.push("Place the " + name + "."); return; }
      if (level.tiles[at.y][at.x] === "solid") list.push("The " + name + " is on a solid block.");
    });
    if (same(level.key, level.door)) list.push("The key and the door share a tile.");
    if (same(level.start, level.key) || same(level.start, level.door)) list.push("The start shares a tile with the key or the door.");
    for (var y = 0; y < ROWS; y++) {
      if (level.tiles[y][COLS - 1] !== "solid") {
        list.push("The rightmost column must stay solid, or Dana can wrap around (row " + y + ").");
        break;
      }
    }
    return list;
  }

  // Drawing ----------------------------------------------------------------------

  function buildGrid() {
    for (var y = 0; y < ROWS; y++) {
      for (var x = 0; x < COLS; x++) {
        var cell = document.createElement("button");
        cell.type = "button";
        cell.className = "cell";
        cell.dataset.x = x;
        cell.dataset.y = y;
        cell.setAttribute("role", "gridcell");
        gridEl.appendChild(cell);
      }
    }
  }

  function draw() {
    gridEl.querySelectorAll(".cell").forEach(function (cell) {
      var x = Number(cell.dataset.x);
      var y = Number(cell.dataset.y);
      var tile = level.tiles[y][x];
      var marker = null;
      Object.keys(MARKERS).forEach(function (name) { if (same(level[name], { x: x, y: y })) marker = name; });
      cell.className = "cell t-" + tile + (marker ? " m-" + marker : "");
      cell.textContent = marker ? MARKERS[marker] : "";
      cell.setAttribute("aria-label", "Column " + x + ", row " + y + ": " + tile + (marker ? ", " + marker : ""));
    });
    problemsEl.textContent = "";
    problems().forEach(function (text) {
      var li = document.createElement("li");
      li.className = "bad";
      li.textContent = text;
      problemsEl.appendChild(li);
    });
    undoButton.disabled = !undoStack.length;
    redoButton.disabled = !redoStack.length;
  }

  function showMessage(text) {
    messageEl.textContent = text || "";
    messageEl.hidden = !text;
  }

  // Files ------------------------------------------------------------------------

  function toJson() {
    return {
      format: FORMAT,
      version: VERSION,
      blocks: level.tiles.map(function (row) {
        return row.map(function (tile) { return CHARS[tile]; }).join("");
      }),
      start: level.start,
      key: level.key,
      door: level.door
    };
  }

  function position(value, name) {
    if (value === null || value === undefined) return null;
    if (typeof value !== "object" || !Number.isInteger(value.x) || !Number.isInteger(value.y) ||
        value.x < 0 || value.x >= COLS || value.y < 0 || value.y >= ROWS) {
      throw new Error("The " + name + " position is off the grid.");
    }
    return { x: value.x, y: value.y };
  }

  function fromJson(data) {
    if (!data || data.format !== FORMAT) throw new Error("This is not a Locksmith level file.");
    if (data.version !== VERSION) throw new Error("This level file is format version " + data.version + "; this editor reads version " + VERSION + ".");
    if (!Array.isArray(data.blocks) || data.blocks.length !== ROWS) throw new Error("The blocks must be " + ROWS + " rows.");
    var tiles = data.blocks.map(function (row, y) {
      if (typeof row !== "string" || row.length !== COLS) throw new Error("Row " + y + " must be " + COLS + " characters.");
      return row.split("").map(function (ch, x) {
        if (!FROM_CHAR[ch]) throw new Error("Row " + y + ", column " + x + " has an unknown character '" + ch + "'.");
        return FROM_CHAR[ch];
      });
    });
    return {
      tiles: tiles,
      start: position(data.start, "start"),
      key: position(data.key, "key"),
      door: position(data.door, "door")
    };
  }

  function save() {
    var blob = new Blob([JSON.stringify(toJson(), null, 2) + "\n"], { type: "application/json" });
    var link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "level.json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
  }

  function load(file) {
    if (!file) return;
    file.text().then(function (text) {
      var loaded = fromJson(JSON.parse(text));
      remember();
      level = loaded;
      showMessage("");
      draw();
    }).catch(function (error) {
      showMessage(error instanceof SyntaxError ? "The file is not valid JSON." : error.message);
    });
  }

  // Wiring -----------------------------------------------------------------------

  root.querySelectorAll("[data-tool]").forEach(function (button) {
    button.addEventListener("click", function () {
      tool = button.dataset.tool;
      root.querySelectorAll("[data-tool]").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === button));
      });
    });
  });

  gridEl.addEventListener("pointerdown", function (event) {
    var cell = cellFromEvent(event);
    if (!cell) return;
    event.preventDefault();
    painting = !MARKERS[tool]; // markers are placed once, blocks can be dragged
    strokeStarted = false;
    apply(cell.x, cell.y);
  });
  gridEl.addEventListener("pointermove", function (event) {
    if (!painting) return;
    var cell = cellFromEvent(event);
    if (cell) apply(cell.x, cell.y);
  });
  window.addEventListener("pointerup", function () { painting = false; strokeStarted = false; });
  gridEl.addEventListener("keydown", function (event) {
    if ((event.key === "Enter" || event.key === " ") && event.target.dataset.x !== undefined) {
      event.preventDefault();
      strokeStarted = false;
      apply(Number(event.target.dataset.x), Number(event.target.dataset.y));
    }
  });

  undoButton.addEventListener("click", undo);
  redoButton.addEventListener("click", redo);
  document.addEventListener("keydown", function (event) {
    if (!(event.ctrlKey || event.metaKey)) return;
    var key = event.key.toLowerCase();
    if (key === "z" && !event.shiftKey) { event.preventDefault(); undo(); }
    else if (key === "y" || (key === "z" && event.shiftKey)) { event.preventDefault(); redo(); }
  });
  root.querySelector("[data-save]").addEventListener("click", save);
  var loadInput = root.querySelector("[data-load]");
  loadInput.addEventListener("change", function () { load(loadInput.files[0]); loadInput.value = ""; });
  root.querySelector("[data-clear]").addEventListener("click", function () {
    remember();
    level = blankLevel();
    showMessage("");
    draw();
  });

  buildGrid();
  draw();
})();
