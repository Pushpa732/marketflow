(function () {
  "use strict";

  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* 1. A shadow under the header once the page is scrolled. */
  var header = document.querySelector(".mf-header");
  function updateHeader() {
    if (header) { header.classList.toggle("is-scrolled", window.scrollY > 8); }
  }
  if (header) {
    updateHeader();
    window.addEventListener("scroll", updateHeader, { passive: true });
  }

  /* 2. Product pictures: the shimmer placeholder stays until the picture has loaded. */
  document.querySelectorAll(".mf-product-media img").forEach(function (image) {
    var box = image.closest(".mf-product-media");
    function finished() {
      image.classList.remove("is-loading");
      if (box) { box.classList.remove("mf-skeleton"); }
    }
    if (image.complete && image.naturalWidth > 0) {
      finished();
    } else {
      image.classList.add("is-loading");
      image.addEventListener("load", finished);
      image.addEventListener("error", finished);
    }
  });

  /* 3. Sections below the fold fade in as they scroll into view.
        Sections that are already visible are never hidden, so a failure here never hides content. */
  var sections = document.querySelectorAll(".mf-reveal");
  if ("IntersectionObserver" in window && !reduceMotion) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.remove("mf-pending");
          entry.target.classList.add("mf-revealed");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.1 });

    sections.forEach(function (section) {
      if (section.getBoundingClientRect().top < window.innerHeight) { return; }
      section.classList.add("mf-pending");
      observer.observe(section);
    });
  }
})();