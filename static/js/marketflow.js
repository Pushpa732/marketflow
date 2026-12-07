(function () {
  "use strict";

  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- 1. Animated counters ----------
     <span data-counter="1210.50" data-decimals="2" data-prefix="৳ ">৳ 1210.50</span>
     The real number is already in the page. JavaScript only animates it. */
  function formatNumber(value, decimals) {
    return value.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  }

  function runCounter(element) {
    var target = parseFloat(element.getAttribute("data-counter"));
    if (isNaN(target)) { return; }
    var decimals = parseInt(element.getAttribute("data-decimals") || "0", 10);
    var prefix = element.getAttribute("data-prefix") || "";

    if (reduceMotion) {
      element.textContent = prefix + formatNumber(target, decimals);
      return;
    }

    var duration = 900;
    var startTime = null;
    function step(timestamp) {
      if (startTime === null) { startTime = timestamp; }
      var progress = Math.min((timestamp - startTime) / duration, 1);
      var eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = prefix + formatNumber(target * eased, decimals);
      if (progress < 1) { window.requestAnimationFrame(step); }
    }
    window.requestAnimationFrame(step);
  }

  var counters = document.querySelectorAll("[data-counter]");
  if ("IntersectionObserver" in window && !reduceMotion) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          runCounter(entry.target);
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.3 });
    counters.forEach(function (element) { observer.observe(element); });
  } else {
    counters.forEach(runCounter);
  }

  /* ---------- 2. Progress bar while the next page loads ---------- */
  var bar = document.getElementById("mf-progress");
  var stopTimer = null;

  function startProgress() {
    if (!bar) { return; }
    bar.classList.remove("is-active");
    void bar.offsetWidth; // restart the animation
    bar.classList.add("is-active");
    window.clearTimeout(stopTimer);
    stopTimer = window.setTimeout(stopProgress, 8000); // safety: downloads never leave the page
  }

  function stopProgress() {
    if (bar) { bar.classList.remove("is-active"); }
  }

  document.addEventListener("click", function (event) {
    var link = event.target.closest ? event.target.closest("a[href]") : null;
    if (!link || event.defaultPrevented || event.button !== 0) { return; }
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) { return; }
    if (link.target && link.target !== "_self") { return; }
    if (link.hasAttribute("download") || link.hasAttribute("data-no-progress")) { return; }
    if ((link.getAttribute("href") || "").charAt(0) === "#") { return; }
    if (link.origin !== window.location.origin) { return; }
    if (link.href.indexOf("export=") !== -1) { return; } // file downloads stay on the page
    startProgress();
  });

  /* ---------- 3. Loading state for forms that ask for it: <form data-loading> ---------- */
  document.addEventListener("submit", function (event) {
    var form = event.target;
    window.setTimeout(function () {
      if (event.defaultPrevented) { return; } // for example a "Are you sure?" that was cancelled
      startProgress();
      if (!form.hasAttribute || !form.hasAttribute("data-loading")) { return; }
      var button = form.querySelector('button[type="submit"]');
      if (!button) { return; }
      button.setAttribute("data-original", button.innerHTML);
      button.disabled = true;
      button.innerHTML =
        '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>' +
        (button.getAttribute("data-loading-text") || "Please wait...");
    }, 0);
  });

  // Coming back with the browser's Back button must not show a stuck bar or a stuck button.
  window.addEventListener("pageshow", function () {
    stopProgress();
    document.querySelectorAll("button[data-original]").forEach(function (button) {
      button.innerHTML = button.getAttribute("data-original");
      button.disabled = false;
      button.removeAttribute("data-original");
    });
  });
})();