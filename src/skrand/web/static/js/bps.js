// CRC32 and BPS patch application, run in the browser.
//
// The twin of skrand/core/bps.py's applier: the server builds patches (it never
// sees a ROM) and the player's browser applies them to the ROM in memory.
// Exposed as window.LocksmithBps.
(function () {
  "use strict";

  var TABLE = (function () {
    var table = new Uint32Array(256);
    for (var n = 0; n < 256; n++) {
      var c = n;
      for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
      table[n] = c >>> 0;
    }
    return table;
  })();

  function crc32(bytes, start, end) {
    var crc = 0xFFFFFFFF;
    for (var i = start || 0, stop = end === undefined ? bytes.length : end; i < stop; i++) {
      crc = TABLE[(crc ^ bytes[i]) & 0xFF] ^ (crc >>> 8);
    }
    return (crc ^ 0xFFFFFFFF) >>> 0;
  }

  function hex(value) {
    return ("00000000" + value.toString(16).toUpperCase()).slice(-8);
  }

  function readU32(bytes, at) {
    return (bytes[at] | bytes[at + 1] << 8 | bytes[at + 2] << 16 | bytes[at + 3] << 24) >>> 0;
  }

  function writeU32(bytes, at, value) {
    bytes[at] = value & 0xFF;
    bytes[at + 1] = value >>> 8 & 0xFF;
    bytes[at + 2] = value >>> 16 & 0xFF;
    bytes[at + 3] = value >>> 24 & 0xFF;
  }

  function fail(message) {
    throw new Error(message);
  }

  // Apply a BPS patch. With verifyTarget false, the finished file's checksum is
  // not checked (a server-made patch may not carry it yet).
  function apply(source, patch, verifyTarget) {
    if (patch.length < 16 || patch[0] !== 0x42 || patch[1] !== 0x50 || patch[2] !== 0x53 || patch[3] !== 0x31) {
      fail("This is not a BPS patch.");
    }
    var end = patch.length - 12;
    if (crc32(patch, 0, patch.length - 4) !== readU32(patch, patch.length - 4)) {
      fail("The patch is damaged (its checksum does not match).");
    }
    if (crc32(source) !== readU32(patch, end)) {
      fail("This patch is for a different ROM (the source checksum does not match).");
    }
    var position = 4;
    function number() {
      var value = 0, shift = 1;
      for (;;) {
        if (position >= end) fail("The patch ends early.");
        var x = patch[position++];
        value += (x & 0x7F) * shift;
        if (x & 0x80) return value;
        shift *= 128;
        value += shift;
      }
    }
    var sourceSize = number();
    var targetSize = number();
    var metadataSize = number(); // read first: `position += number()` would use the old position
    position += metadataSize;
    if (sourceSize !== source.length) fail("This patch is for a file of a different size.");

    var target = new Uint8Array(targetSize);
    var out = 0, sourceRelative = 0, targetRelative = 0;
    while (position < end) {
      var data = number();
      var mode = data % 4, length = Math.floor(data / 4) + 1;
      if (out + length > targetSize) fail("The patch writes past the end of the file.");
      if (mode === 0) {
        if (out + length > source.length) fail("The patch reads past the end of the source.");
        target.set(source.subarray(out, out + length), out);
        out += length;
      } else if (mode === 1) {
        if (position + length > end) fail("The patch ends early.");
        target.set(patch.subarray(position, position + length), out);
        position += length;
        out += length;
      } else {
        var offset = number();
        var delta = offset % 2 ? -Math.floor(offset / 2) : Math.floor(offset / 2);
        if (mode === 2) {
          sourceRelative += delta;
          if (sourceRelative < 0 || sourceRelative + length > source.length) fail("The patch copies from outside the source.");
          target.set(source.subarray(sourceRelative, sourceRelative + length), out);
          sourceRelative += length;
          out += length;
        } else {
          targetRelative += delta;
          if (targetRelative < 0 || targetRelative >= out) fail("The patch copies from outside the output.");
          for (var i = 0; i < length; i++) target[out++] = target[targetRelative++];
        }
      }
    }
    if (out !== targetSize) fail("The patch did not produce a file of the expected size.");
    if (verifyTarget && crc32(target) !== readU32(patch, end + 4)) {
      fail("The patched file's checksum does not match.");
    }
    return target;
  }

  // Fill in the finished file's checksum and recompute the patch's own, so the
  // downloaded patch is a standard BPS file other tools accept.
  function finalize(patch, targetCrc) {
    var out = new Uint8Array(patch);
    writeU32(out, out.length - 8, targetCrc);
    writeU32(out, out.length - 4, crc32(out, 0, out.length - 4));
    return out;
  }

  window.LocksmithBps = { crc32: crc32, hex: hex, apply: apply, finalize: finalize };
})();
