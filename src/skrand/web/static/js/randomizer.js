// The randomizer page.
//
// The ROM is read from the player's file into memory and checked here; it is
// never uploaded. Only its checksum goes to the server, which sends back a BPS
// patch built from known addresses. This page applies the patch, fills in the
// finished ROM's checksum, offers both files, and reports that checksum.
(function () {
  "use strict";

  var root = document.getElementById("randomizer");
  if (!root) return;
  var Bps = window.LocksmithBps;

  var HEADER_SIZE = 16, ROM_SIZE = 65552, MAPPER = 3;
  var knownRoms = JSON.parse(root.getAttribute("data-known-roms"));

  var form = document.getElementById("settings");
  var fileInput = document.getElementById("rom-file");
  var dropzone = document.getElementById("dropzone");
  var romStatus = document.getElementById("rom-status");
  var status = document.getElementById("status");
  var seedInput = document.getElementById("seed");
  var generateButton = document.getElementById("generate");
  var description = document.getElementById("preset-description");

  var rom = null; // Uint8Array of the player's ROM, once it checks out
  var romCrc = "";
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

  // Story 1: size, header, mapper and checksum, all in the browser.
  function problemsWith(bytes, crc) {
    var problems = [];
    if (bytes.length !== ROM_SIZE) {
      problems.push("The file is " + bytes.length.toLocaleString("en-US") + " bytes; Solomon's Key is " +
        ROM_SIZE.toLocaleString("en-US") + " bytes.");
    }
    if (bytes[0] !== 0x4E || bytes[1] !== 0x45 || bytes[2] !== 0x53 || bytes[3] !== 0x1A) {
      problems.push("The file has no NES header.");
    } else {
      var mapper = (bytes[6] >> 4) | (bytes[7] & 0xF0);
      if (mapper !== MAPPER) problems.push("The header says mapper " + mapper + "; Solomon's Key uses mapper 3.");
    }
    if (!problems.length && !knownRoms[crc]) {
      problems.push("This ROM is not one Locksmith supports, or it has been modified.");
    }
    return problems;
  }

  // A file chosen on this page goes through the site's shared ROM panel
  // (static/js/rom.js) when it is there, so the header shows it too and the
  // ROM is kept in this browser across visits; the panel then hands
  // the bytes back through the "locksmith:rom" event.
  function checkRom(file) {
    if (window.Locksmith && window.Locksmith.loadFile) {
      show(romStatus, "Checking " + file.name + "…");
      window.Locksmith.loadFile(file);
      return;
    }
    file.arrayBuffer().then(function (buffer) {
      checkBytes(file.name, new Uint8Array(buffer));
    }).catch(function (error) {
      show(romStatus, error.message || String(error), "error");
    });
  }

  function checkBytes(name, bytes) {
    rom = null;
    generateButton.disabled = true;
    show(romStatus, "Checking " + name + "…");
    Promise.resolve().then(function () {
      var crc = Bps.hex(Bps.crc32(bytes));
      var problems = problemsWith(bytes, crc);
      if (problems.length) {
        show(romStatus, problems.join(" ") + " (CRC32 " + crc + ")", "error");
        return;
      }
      rom = bytes;
      romCrc = crc;
      var noHeader = Bps.hex(Bps.crc32(bytes, HEADER_SIZE));
      show(romStatus, knownRoms[crc] + " · CRC32 " + crc + " (" + noHeader + " without header) · checked in your browser.", "ok");
      generateButton.disabled = false;
    }).catch(function (error) {
      show(romStatus, error.message || String(error), "error");
    });
  }

  function base64ToBytes(text) {
    var binary = atob(text);
    var bytes = new Uint8Array(binary.length);
    for (var i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    return bytes;
  }

  function offerDownload(link, bytes, filename) {
    var url = URL.createObjectURL(new Blob([bytes], { type: "application/octet-stream" }));
    downloadUrls.push(url);
    link.href = url;
    link.setAttribute("download", filename);
  }

  function showResult(body) {
    document.getElementById("result-seed").textContent = body.seed_code;
    document.getElementById("result-preset").textContent = body.preset_name;
    var list = document.getElementById("result-levels");
    list.textContent = "";
    if (!body.moved.length) {
      var none = document.createElement("li");
      none.textContent = "No levels moved: this is the original game.";
      list.appendChild(none);
    }
    body.moved.forEach(function (pair) {
      var item = document.createElement("li");
      item.textContent = "Level " + pair[0] + " is now original level " + pair[1];
      list.appendChild(item);
    });
    document.getElementById("result").hidden = false;
  }

  function generateRom(event) {
    event.preventDefault();
    if (!rom) return;
    generateButton.disabled = true;
    show(status, "Asking the site for the patch…");
    fetch(root.getAttribute("data-generate-url"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ preset: selectedPreset(), seed_code: seedInput.value.trim(), rom_crc: romCrc }),
    })
      .then(function (response) {
        return response.json().then(function (body) {
          if (!response.ok) throw new Error(body.error || "The site could not make a patch.");
          return body;
        });
      })
      .then(function (body) {
        var patch = base64ToBytes(body.patch);
        var patched = Bps.apply(rom, patch, Boolean(body.target_crc));
        var targetCrc = Bps.crc32(patched);
        var finished = Bps.finalize(patch, targetCrc);

        downloadUrls.forEach(URL.revokeObjectURL);
        downloadUrls = [];
        var base = "SolomonsKey-" + body.seed_code;
        var romLink = document.getElementById("download-rom");
        offerDownload(romLink, patched, base + ".nes");
        offerDownload(document.getElementById("download-patch"), finished, base + ".bps");
        seedInput.value = body.seed_code;
        showResult(body);

        var note = body.reused && body.preset !== selectedPreset()
          ? " This seed already existed with the " + body.preset_name + " preset, so that is what you got."
          : "";
        show(status, "Done. Your patched ROM is downloading." + note, "ok");
        romLink.click();

        // Complete the stored patch for everyone else who uses this seed.
        if (!body.target_crc) {
          fetch(body.report_url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ crc: Bps.hex(targetCrc) }),
          }).catch(function () { /* the download already worked; nothing to tell the player */ });
        }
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
    fileInput.value = "";
  });
  // A ROM loaded anywhere on the page: the header's ROM panel, this page's drop
  // zone, or one remembered from an earlier visit.
  window.addEventListener("locksmith:rom", function (event) {
    if (event.detail) {
      checkBytes(event.detail.name, event.detail.bytes);
    } else {
      rom = null;
      generateButton.disabled = true;
      show(romStatus, "");
    }
  });
  window.addEventListener("locksmith:rom-message", function (event) {
    show(romStatus, event.detail, rom ? "" : "error");
  });
  if (window.Locksmith && window.Locksmith.rom && window.Locksmith.rom()) {
    checkBytes(window.Locksmith.rom().name, window.Locksmith.rom().bytes);
  }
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
  form.addEventListener("submit", generateRom);
  updateDescription();
})();
