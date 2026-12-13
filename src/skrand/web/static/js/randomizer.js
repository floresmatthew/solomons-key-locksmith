// The randomizer page: runs Locksmith's Python core in the browser with Pyodide.
//
// The ROM is read from the player's file into memory and handed to Python here;
// it is never uploaded. The only server calls are loading Pyodide and the core,
// and asking for a new seed code.
(function () {
  "use strict";

  var root = document.getElementById("randomizer");
  if (!root) return;

  var form = document.getElementById("settings");
  var fileInput = document.getElementById("rom-file");
  var dropzone = document.getElementById("dropzone");
  var romStatus = document.getElementById("rom-status");
  var status = document.getElementById("status");
  var seedInput = document.getElementById("seed");
  var generateButton = document.getElementById("generate");
  var description = document.getElementById("preset-description");

  var rom = null; // Uint8Array of the player's ROM, once it checks out
  var romName = "";
  var pythonReady = null; // a promise for the loaded Pyodide
  var downloadUrls = [];

  function show(element, text, kind) {
    element.textContent = text;
    element.className = "status" + (kind ? " status--" + kind : "");
  }

  function selectedPreset() {
    var checked = form.querySelector('input[name="preset"]:checked');
    return checked ? checked.value : "";
  }

  function updateDescription() {
    var checked = form.querySelector('input[name="preset"]:checked');
    description.textContent = checked ? checked.getAttribute("data-description") : "";
  }

  function loadScript(src) {
    return new Promise(function (resolve, reject) {
      var script = document.createElement("script");
      script.src = src;
      script.onload = resolve;
      script.onerror = function () { reject(new Error("Could not load " + src)); };
      document.head.appendChild(script);
    });
  }

  // Load Pyodide and the core once, the first time they are needed.
  function python() {
    if (pythonReady) return pythonReady;
    var indexUrl = root.getAttribute("data-pyodide-url");
    pythonReady = loadScript(indexUrl + "pyodide.js")
      .then(function () { return window.loadPyodide({ indexURL: indexUrl }); })
      .then(function (py) {
        return fetch(root.getAttribute("data-core-url"))
          .then(function (response) {
            if (!response.ok) throw new Error("Could not load the randomizer code.");
            return response.arrayBuffer();
          })
          .then(function (archive) {
            py.unpackArchive(archive, "zip", { extractDir: "/home/pyodide/locksmith" });
            py.runPython([
              "import sys",
              "sys.path.insert(0, '/home/pyodide/locksmith')",
              "from js import Uint8Array",
              "from skrand.core.rom import check_rom",
              "from skrand.core.randomizer import GenerationError, generate",
              "def to_js_bytes(data):",
              "    array = Uint8Array.new(len(data))",
              "    array.assign(data)",
              "    return array",
            ].join("\n"));
            return py;
          });
      });
    pythonReady.catch(function () { pythonReady = null; });
    return pythonReady;
  }

  function checkRom(file) {
    rom = null;
    generateButton.disabled = true;
    show(romStatus, "Checking " + file.name + "…");
    var bytes;
    file.arrayBuffer()
      .then(function (buffer) {
        bytes = new Uint8Array(buffer);
        show(romStatus, "Loading the randomizer (the first time takes a few seconds)…");
        return python();
      })
      .then(function (py) {
        py.globals.set("rom_input", bytes);
        var result = py.runPython([
          "check = check_rom(rom_input.to_bytes())",
          "[check.supported, check.known.name if check.known else '', ' '.join(check.problems), check.crc32]",
        ].join("\n")).toJs();
        py.globals.delete("rom_input");
        if (result[0]) {
          rom = bytes;
          romName = result[1];
          show(romStatus, result[1] + " · CRC32 " + result[3] + " · checked in your browser.", "ok");
          generateButton.disabled = false;
        } else {
          show(romStatus, result[2] + " (CRC32 " + result[3] + ")", "error");
        }
      })
      .catch(function (error) {
        show(romStatus, error.message || String(error), "error");
      });
  }

  function newSeed() {
    return fetch(root.getAttribute("data-seed-api"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ preset: selectedPreset() }),
    }).then(function (response) {
      if (!response.ok) throw new Error("Could not get a new seed from the site.");
      return response.json();
    }).then(function (body) {
      seedInput.value = body.seed_code;
      return body.seed_code;
    });
  }

  function offerDownload(link, bytes, filename, type) {
    var url = URL.createObjectURL(new Blob([bytes], { type: type }));
    downloadUrls.push(url);
    link.href = url;
    link.setAttribute("download", filename);
  }

  function generateRom(event) {
    event.preventDefault();
    if (!rom) return;
    generateButton.disabled = true;
    show(status, "Generating…");
    var seedPromise = seedInput.value.trim() ? Promise.resolve(seedInput.value.trim()) : newSeed();
    Promise.all([seedPromise, python()])
      .then(function (values) {
        var seed = values[0], py = values[1];
        py.globals.set("rom_input", rom);
        py.globals.set("seed_input", seed);
        py.globals.set("preset_input", selectedPreset());
        var output;
        try {
          output = py.runPython([
            "try:",
            "    result = generate(rom_input.to_bytes(), seed_input, preset_input)",
            "    output = [True, result.seed_code, to_js_bytes(result.rom), to_js_bytes(result.patch),",
            "              [[s, l] for s, l in result.moved]]",
            "except GenerationError as error:",
            "    output = [False, str(error)]",
            "output",
          ].join("\n")).toJs({ depth: 3 });
        } finally {
          ["rom_input", "seed_input", "preset_input"].forEach(function (name) { py.globals.delete(name); });
        }
        if (!output[0]) throw new Error(output[1]);
        var seedCode = output[1];
        downloadUrls.forEach(URL.revokeObjectURL);
        downloadUrls = [];
        var base = "SolomonsKey-" + seedCode;
        var romLink = document.getElementById("download-rom");
        offerDownload(romLink, output[2], base + ".nes", "application/octet-stream");
        offerDownload(document.getElementById("download-patch"), output[3], base + ".bps", "application/octet-stream");

        document.getElementById("result-seed").textContent = seedCode;
        var presetLabel = form.querySelector('input[name="preset"]:checked + span');
        document.getElementById("result-preset").textContent = presetLabel ? presetLabel.textContent : "";
        var list = document.getElementById("result-levels");
        list.textContent = "";
        if (output[4].length === 0) {
          var none = document.createElement("li");
          none.textContent = "No levels moved: this is the original game.";
          list.appendChild(none);
        }
        output[4].forEach(function (pair) {
          var item = document.createElement("li");
          item.textContent = "Level " + pair[0] + " is now original level " + pair[1];
          list.appendChild(item);
        });
        document.getElementById("result").hidden = false;
        show(status, "Done. Your patched ROM is downloading.", "ok");
        romLink.click();
      })
      .catch(function (error) {
        show(status, error.message || String(error), "error");
      })
      .then(function () {
        generateButton.disabled = !rom;
      });
  }

  fileInput.addEventListener("change", function () {
    if (fileInput.files.length) checkRom(fileInput.files[0]);
  });
  ["dragenter", "dragover"].forEach(function (name) {
    dropzone.addEventListener(name, function (event) {
      event.preventDefault();
      dropzone.classList.add("dropzone--active");
    });
  });
  ["dragleave", "drop"].forEach(function (name) {
    dropzone.addEventListener(name, function () { dropzone.classList.remove("dropzone--active"); });
  });
  dropzone.addEventListener("drop", function (event) {
    event.preventDefault();
    if (event.dataTransfer.files.length) checkRom(event.dataTransfer.files[0]);
  });
  form.addEventListener("change", function (event) {
    if (event.target.name === "preset") updateDescription();
  });
  document.getElementById("random-seed").addEventListener("click", function () {
    newSeed().catch(function (error) { show(status, error.message, "error"); });
  });
  form.addEventListener("submit", generateRom);
  updateDescription();
})();
