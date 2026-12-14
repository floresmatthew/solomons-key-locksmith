// Dark and light theme switch for the site header.
//
// Loaded in <head> without defer, so a saved choice applies before the page is
// drawn (no flash of the wrong theme). With no saved choice the page follows the
// device's setting. The choice is kept in this browser's localStorage only.
(function () {
  "use strict";

  var STORAGE_KEY = "locksmith-theme";
  var root = document.documentElement;
  var lightQuery = window.matchMedia ? window.matchMedia("(prefers-color-scheme: light)") : null;

  function savedTheme() {
    try {
      var value = window.localStorage.getItem(STORAGE_KEY);
      return value === "dark" || value === "light" ? value : null;
    } catch (e) {
      return null; // storage blocked, e.g. in some private windows
    }
  }

  function saveTheme(theme) {
    try {
      window.localStorage.setItem(STORAGE_KEY, theme);
    } catch (e) {
      // The choice still applies to this page; it just won't be remembered.
    }
  }

  function deviceTheme() {
    return lightQuery && lightQuery.matches ? "light" : "dark";
  }

  function activeTheme() {
    return root.getAttribute("data-theme") || deviceTheme();
  }

  function updateButton() {
    var active = activeTheme();
    root.setAttribute("data-theme-active", active);
    var button = document.querySelector(".theme-toggle");
    if (!button) return;
    var label = active === "dark" ? "Switch to light mode" : "Switch to dark mode";
    button.setAttribute("aria-label", label);
    button.setAttribute("title", label);
  }

  var saved = savedTheme();
  if (saved) root.setAttribute("data-theme", saved);
  root.setAttribute("data-theme-active", activeTheme());

  if (lightQuery && lightQuery.addEventListener) {
    lightQuery.addEventListener("change", updateButton);
  }

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.querySelector(".theme-toggle");
    if (!button) return;
    button.hidden = false;
    updateButton();
    button.addEventListener("click", function () {
      var next = activeTheme() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      saveTheme(next);
      updateButton();
    });
  });
})();
