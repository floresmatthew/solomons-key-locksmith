// The ROM panel (stories 1 and 2). The ROM is read and checked here, in the
// browser; it is never sent to the server. Every loaded ROM is kept in this
// browser's IndexedDB until the player forgets it, so it survives refreshes and
// new sessions, and it is checked again every time it is loaded.
(function () {
  "use strict";

  var HEADER_SIZE = 16;
  var MAX_FILE_SIZE = 1024 * 1024; // a NES ROM is far smaller
  var DB_NAME = "locksmith";
  var STORE = "rom";
  var KEY = "current";

  var knownRoms = JSON.parse(document.getElementById("known-roms").textContent);
  var state = { status: "empty", name: null, bytes: null, info: null, remembered: false };

  // Checksums ------------------------------------------------------------------

  var CRC_TABLE = (function () {
    var table = new Uint32Array(256);
    for (var n = 0; n < 256; n++) {
      var c = n;
      for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
      table[n] = c >>> 0;
    }
    return table;
  })();

  function crc32(bytes) {
    var crc = 0xFFFFFFFF;
    for (var i = 0; i < bytes.length; i++) crc = CRC_TABLE[(crc ^ bytes[i]) & 0xFF] ^ (crc >>> 8);
    return ((crc ^ 0xFFFFFFFF) >>> 0).toString(16).toUpperCase().padStart(8, "0");
  }

  function sha1(bytes) {
    // crypto.subtle only exists on https pages and on localhost.
    if (!window.crypto || !window.crypto.subtle) return Promise.resolve(null);
    return window.crypto.subtle.digest("SHA-1", bytes).then(function (digest) {
      return Array.prototype.map.call(new Uint8Array(digest), function (b) {
        return b.toString(16).padStart(2, "0");
      }).join("");
    }, function () { return null; });
  }

  function hasHeader(bytes) {
    return bytes.length > HEADER_SIZE && bytes[0] === 0x4E && bytes[1] === 0x45 &&
      bytes[2] === 0x53 && bytes[3] === 0x1A;
  }

  function analyze(bytes) {
    var body = hasHeader(bytes) ? bytes.subarray(HEADER_SIZE) : bytes;
    var info = {
      size: bytes.length,
      header: hasHeader(bytes),
      crc32: crc32(bytes),
      crc32NoHeader: hasHeader(bytes) ? crc32(body) : null
    };
    // Known ROMs are listed by the whole file's CRC32 (core/rom.py).
    info.known = knownRoms.find(function (rom) { return rom.crc32 === info.crc32; }) || null;
    info.supported = Boolean(info.known && info.known.supported);
    return Promise.all([sha1(bytes), info.header ? sha1(body) : Promise.resolve(null)])
      .then(function (hashes) {
        info.sha1 = hashes[0];
        info.sha1NoHeader = hashes[1];
        return info;
      });
  }

  // Browser storage --------------------------------------------------------------

  function openDb() {
    return new Promise(function (resolve, reject) {
      if (!window.indexedDB) { reject(new Error("no IndexedDB")); return; }
      var request = indexedDB.open(DB_NAME, 1);
      request.onupgradeneeded = function () { request.result.createObjectStore(STORE); };
      request.onsuccess = function () { resolve(request.result); };
      request.onerror = function () { reject(request.error); };
    });
  }

  function withStore(mode, action) {
    return openDb().then(function (db) {
      return new Promise(function (resolve, reject) {
        var tx = db.transaction(STORE, mode);
        var request = action(tx.objectStore(STORE));
        tx.oncomplete = function () { db.close(); resolve(request && request.result); };
        tx.onerror = tx.onabort = function () { db.close(); reject(tx.error); };
      });
    });
  }

  function saveRom(name, bytes) {
    return withStore("readwrite", function (store) {
      return store.put({ name: name, bytes: bytes.buffer.slice(0), savedAt: Date.now() }, KEY);
    });
  }

  function loadSavedRom() {
    return withStore("readonly", function (store) { return store.get(KEY); });
  }

  function deleteSavedRom() {
    return withStore("readwrite", function (store) { return store.delete(KEY); });
  }

  // Rendering --------------------------------------------------------------------

  function statusText(info) {
    if (info.supported) return info.known.name + " loaded";
    if (info.known) return info.known.name + " is recognized but not supported yet. Patching stays blocked.";
    return "This ROM is unknown or modified, so patching stays blocked. The US release of Solomon's Key is supported.";
  }

  function pillText() {
    if (state.status !== "loaded") return "No ROM loaded · Load ROM";
    if (state.info.supported) return state.info.known.name + " loaded";
    return "Unsupported ROM · Change";
  }

  function checksumRows(info) {
    var rows = [
      ["File", state.name + " (" + info.size.toLocaleString() + " bytes" + (info.header ? ", with header" : ", no header") + ")"],
      ["CRC32", info.crc32]
    ];
    if (info.header) rows.push(["CRC32 without header", info.crc32NoHeader]);
    rows.push(["SHA-1", info.sha1 || "needs a secure (https) page"]);
    if (info.header) rows.push(["SHA-1 without header", info.sha1NoHeader || "needs a secure (https) page"]);
    if (state.remembered) rows.push(["Stored", "in this browser only"]);
    return rows;
  }

  function render() {
    document.querySelectorAll("[data-rom-panel]").forEach(function (panel) {
      var loaded = state.status === "loaded";
      panel.querySelector('[data-rom-when="empty"]').hidden = loaded;
      panel.querySelector('[data-rom-when="loaded"]').hidden = !loaded;
      if (loaded) {
        var status = panel.querySelector("[data-rom-status]");
        status.textContent = statusText(state.info);
        status.className = "rom-status rom-status--" + (state.info.supported ? "ok" : "bad");
        var list = panel.querySelector("[data-rom-checksums]");
        list.textContent = "";
        checksumRows(state.info).forEach(function (row) {
          var dt = document.createElement("dt");
          var dd = document.createElement("dd");
          dt.textContent = row[0];
          dd.textContent = row[1];
          list.append(dt, dd);
        });
      }
    });
    document.querySelectorAll("[data-rom-pill]").forEach(function (pill) {
      pill.dataset.state = state.status !== "loaded" ? "empty" : state.info.supported ? "ready" : "unknown";
      pill.querySelector("[data-rom-pill-text]").textContent = pillText();
    });
    document.querySelectorAll("[data-needs-rom]").forEach(function (el) {
      el.hidden = !(state.status === "loaded" && state.info.supported);
    });
    document.querySelectorAll("[data-without-rom]").forEach(function (el) {
      el.hidden = state.status === "loaded" && state.info.supported;
    });
  }

  function showMessage(text) {
    document.querySelectorAll("[data-rom-message]").forEach(function (el) {
      el.textContent = text || "";
      el.hidden = !text;
    });
    if (text) window.dispatchEvent(new CustomEvent("locksmith:rom-message", { detail: text }));
  }

  function publish() {
    render();
    window.dispatchEvent(new CustomEvent("locksmith:rom", { detail: window.Locksmith.rom() }));
  }

  // Loading ----------------------------------------------------------------------

  function useBytes(name, bytes, remembered) {
    return analyze(bytes).then(function (info) {
      state = { status: "loaded", name: name, bytes: bytes, info: info, remembered: remembered };
      publish();
    });
  }

  function readFile(file) {
    showMessage("");
    if (!file) return;
    if (file.size > MAX_FILE_SIZE) {
      showMessage("That file is too large to be a NES ROM.");
      return;
    }
    file.arrayBuffer().then(function (buffer) {
      var bytes = new Uint8Array(buffer);
      var stored = saveRom(file.name, bytes).then(function () { return true; }, function () {
        showMessage("This browser cannot store the ROM (storage is off or full, as in a private window). It is loaded for this visit only.");
        return false;
      });
      return stored.then(function (remembered) { return useBytes(file.name, bytes, remembered); });
    }).catch(function () {
      showMessage("The file could not be read.");
    });
  }

  function forget() {
    deleteSavedRom().catch(function () {}).then(function () {
      state = { status: "empty", name: null, bytes: null, info: null, remembered: false };
      showMessage("");
      publish();
    });
  }

  function wirePanel(panel) {
    var input = panel.querySelector("[data-rom-input]");
    var drop = panel.querySelector("[data-rom-drop]");
    input.addEventListener("change", function () {
      readFile(input.files[0]);
      input.value = "";
    });
    drop.addEventListener("dragover", function (event) {
      event.preventDefault();
      drop.classList.add("dropzone--active");
    });
    drop.addEventListener("dragleave", function () { drop.classList.remove("dropzone--active"); });
    drop.addEventListener("drop", function (event) {
      event.preventDefault();
      drop.classList.remove("dropzone--active");
      readFile(event.dataTransfer.files[0]);
    });
    panel.querySelector("[data-rom-change]").addEventListener("click", function () { input.click(); });
    panel.querySelector("[data-rom-forget]").addEventListener("click", forget);
  }

  function wireDialog() {
    var dialog = document.querySelector("[data-rom-dialog]");
    document.querySelectorAll("[data-rom-pill]").forEach(function (pill) {
      pill.addEventListener("click", function () {
        if (dialog && dialog.showModal) dialog.showModal();
      });
    });
    if (!dialog) return;
    dialog.querySelector("[data-rom-dialog-close]").addEventListener("click", function () { dialog.close(); });
    window.addEventListener("locksmith:rom", function () {
      if (dialog.open && state.status === "loaded" && state.info.supported) dialog.close();
    });
  }

  window.Locksmith = window.Locksmith || {};
  window.Locksmith.rom = function () {
    return state.status === "loaded"
      ? { name: state.name, bytes: state.bytes, info: state.info, supported: state.info.supported }
      : null;
  };
  // For pages with a drop zone of their own (the randomizer): load a file into
  // the shared panel, which keeps it in this browser like any other.
  window.Locksmith.loadFile = readFile;

  document.querySelectorAll("[data-rom-panel]").forEach(wirePanel);
  wireDialog();
  render();

  loadSavedRom().then(function (saved) {
    if (saved && saved.bytes && state.status === "empty") {
      return useBytes(saved.name, new Uint8Array(saved.bytes), true);
    }
  }).catch(function () {
    // No storage here (for example a private window): the panel asks for the file.
  });
})();
