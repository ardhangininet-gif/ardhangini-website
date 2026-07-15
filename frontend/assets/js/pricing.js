/* ==========================================================================
   Ardhangini — Pricing packages (Pricing page)
   Fetches packages from /api/packages (managed in the admin panel: name,
   price, guest info, and every feature line) and renders them. If the
   backend is offline, the static markup already in the page is left
   untouched as a fallback.
   ========================================================================== */
(function () {
  const grid = document.getElementById('pricing-grid');
  if (!grid) return;

  function featureRow(feature, highlighted) {
    const included = feature.included;
    const tick = included
      ? `<svg class="${highlighted ? 'text-gold-400' : 'text-gold-500'} flex-shrink-0" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 6L9 17l-5-5"/></svg>`
      : `<svg class="${highlighted ? 'text-white/20' : 'text-ivory-300'} flex-shrink-0" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`;
    const textClass = included ? '' : (highlighted ? 'text-ivory-300' : 'text-ink-500');
    return `<li class="flex gap-2 ${textClass}">${tick}${escapeHTML(feature.text)}</li>`;
  }

  function escapeHTML(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  function cardHTML(pkg) {
    const features = (pkg.features || []).map(f => featureRow(f, pkg.highlighted)).join('');
    if (pkg.highlighted) {
      return `
        <div class="reveal relative border-2 border-gold-500 rounded-lg p-8 bg-maroon-900 text-ivory-100 service-card md:-translate-y-4 shadow-2xl">
          ${pkg.badge ? `<span class="absolute -top-4 left-1/2 -translate-x-1/2 bg-gold-500 text-maroon-900 text-xs font-semibold uppercase tracking-wide px-4 py-1.5 rounded-full">${escapeHTML(pkg.badge)}</span>` : ''}
          <h3 class="font-display text-3xl text-gold-300 mb-1 mt-2">${escapeHTML(pkg.name)}</h3>
          <p class="text-ivory-300 text-sm mb-6">${escapeHTML(pkg.subtitle || '')}</p>
          <p class="font-display text-4xl text-ivory-100 mb-1">₹${escapeHTML(pkg.price || '')}<span class="text-base text-ivory-300 font-body"> onward</span></p>
          <p class="text-xs text-ivory-300 mb-7">${escapeHTML(pkg.guest_info || '')}</p>
          <ul class="space-y-3 text-sm text-ivory-200 mb-9">${features}</ul>
          <a href="enquire.html?package=${encodeURIComponent(pkg.name)}" class="block text-center py-3.5 rounded-full font-medium bg-gold-500 text-maroon-900 hover:bg-gold-400 transition-colors">${escapeHTML(pkg.cta_label || 'Book This Package')}</a>
        </div>`;
    }
    return `
      <div class="reveal border border-ivory-300 rounded-lg p-8 bg-ivory-100 service-card">
        <h3 class="font-display text-3xl text-maroon-800 mb-1">${escapeHTML(pkg.name)}</h3>
        <p class="text-ink-500 text-sm mb-6">${escapeHTML(pkg.subtitle || '')}</p>
        <p class="font-display text-4xl text-maroon-800 mb-1">₹${escapeHTML(pkg.price || '')}<span class="text-base text-ink-500 font-body"> onward</span></p>
        <p class="text-xs text-ink-500 mb-7">${escapeHTML(pkg.guest_info || '')}</p>
        <ul class="space-y-3 text-sm text-ink-700 mb-9">${features}</ul>
        <a href="enquire.html?package=${encodeURIComponent(pkg.name)}" class="btn-outline block text-center py-3.5 rounded-full font-medium">${escapeHTML(pkg.cta_label || 'Book This Package')}</a>
      </div>`;
  }

  fetch((window.ARDHANGINI_API_BASE || '') + '/api/packages')
    .then(function (res) { return res.ok ? res.json() : Promise.reject(res); })
    .then(function (packages) {
      if (!Array.isArray(packages) || packages.length === 0) return;
      grid.innerHTML = packages.map(cardHTML).join('');
      grid.classList.remove('items-start');
      grid.classList.add('items-start');
      grid.querySelectorAll('.reveal').forEach(el => el.classList.add('visible'));
    })
    .catch(function () { /* backend offline — static fallback markup stays as-is */ });
})();
