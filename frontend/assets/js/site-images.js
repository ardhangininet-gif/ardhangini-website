/* ==========================================================================
   Ardhangini — Site Images
   Fetches the admin-managed image slots (hero collage photos, story-section
   photos, etc.) from /api/site-images and applies them to any element on the
   page tagged with data-image-key="<key>". If the backend is offline, or a
   key has no override yet, the photo already in the page's HTML is left
   untouched as the default.
   ========================================================================== */
(function () {
  function apply(images) {
    document.querySelectorAll('[data-image-key]').forEach(function (el) {
      const key = el.getAttribute('data-image-key');
      const src = images[key];
      if (!src) return;
      if (el.tagName === 'IMG') {
        el.src = src;
      } else {
        el.style.backgroundImage = "url('" + src + "')";
      }
    });
  }

  fetch((window.ARDHANGINI_API_BASE || '') + '/api/site-images')
    .then(function (res) { return res.ok ? res.json() : Promise.reject(res); })
    .then(function (images) { apply(images || {}); })
    .catch(function () { /* backend offline — page keeps its default photos */ });
})();
