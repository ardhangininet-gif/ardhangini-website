/* ==========================================================================
   Ardhangini — Backend Config
   The frontend and backend now run on the SAME server (one port), so the API
   is always same-origin — no separate URL needed.
   ========================================================================== */
window.ARDHANGINI_API_BASE = '';

/* Fetches editable site settings (phone, whatsapp, email, address, socials,
   prices...) from the admin panel and applies them across the page. Any
   element can opt in with a data-setting="key" attribute.

   The navbar and footer are injected later by partials.js (on
   DOMContentLoaded), separately from this fetch — so which one finishes
   first isn't guaranteed. window.ardhanginiApplySettings() is exposed so
   partials.js can re-run this against the newly-injected nodes once they
   exist, regardless of which finished first. */
(function () {
  let cachedSettings = null;

  function applySettings(root) {
    if (!cachedSettings) return;
    const settings = cachedSettings;
    const scope = root || document;

    scope.querySelectorAll('[data-setting]').forEach(function (el) {
      const key = el.getAttribute('data-setting');
      const value = settings[key];
      if (value === undefined || value === null || value === '') return;

      if (el.hasAttribute('data-setting-attr')) {
        el.setAttribute(el.getAttribute('data-setting-attr'), value);
      } else if (el.tagName === 'A' && el.hasAttribute('href')) {
        if (key === 'whatsapp_number') {
          const existing = el.getAttribute('href') || '';
          const msg = existing.includes('text=') ? existing.split('text=')[1] : '';
          el.setAttribute('href', 'https://wa.me/' + value + (msg ? '?text=' + msg : ''));
        } else if (key === 'phone_number') {
          el.setAttribute('href', 'tel:' + value.replace(/\s+/g, ''));
        } else if (key === 'email') {
          el.setAttribute('href', 'mailto:' + value);
        } else {
          el.setAttribute('href', value);
        }
        if (!el.hasAttribute('data-setting-keep-label')) el.textContent = value;
      } else {
        el.textContent = value;
      }
    });

    const mapFrame = scope.querySelector('[data-setting-map]');
    if (mapFrame && settings.address) {
      mapFrame.src = 'https://www.google.com/maps?q=' + encodeURIComponent(settings.address) + '&output=embed';
    }
  }

  // Exposed so partials.js can re-apply settings to the navbar/footer it
  // injects after this file has already fetched (or is still fetching).
  window.ardhanginiApplySettings = applySettings;

  fetch(window.ARDHANGINI_API_BASE + '/api/settings')
    .then(function (res) { return res.ok ? res.json() : Promise.reject(res); })
    .then(function (settings) {
      cachedSettings = settings;
      applySettings(document);
    })
    .catch(function () { /* backend offline — page falls back to static defaults */ });
})();
