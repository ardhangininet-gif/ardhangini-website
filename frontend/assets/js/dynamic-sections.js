/* ==========================================================================
   Ardhangini — Dynamic Sections
   Fetches admin-created sections from /api/sections and renders each one
   inside #dynamic-sections. If no sections exist yet, nothing is rendered.
   ========================================================================== */
(function () {
  const container = document.getElementById('dynamic-sections');
  if (!container) return;

  fetch((window.ARDHANGINI_API_BASE || '') + '/api/sections')
    .then(function (res) { return res.json(); })
    .then(function (sections) {
      if (!Array.isArray(sections) || sections.length === 0) return;
      sections.forEach(function (s) {
        const section = document.createElement('section');
        section.className = 'py-16 md:py-24 bg-ivory-100';
        section.setAttribute('data-section-slug', s.slug);
        section.innerHTML =
          '<div class="max-w-3xl mx-auto px-5 md:px-8 text-center reveal">' +
            '<h2 class="font-display text-4xl text-maroon-800 mb-6">' + escapeHtml(s.title) + '</h2>' +
            '<div class="text-ink-700 leading-relaxed">' + s.content + '</div>' +
          '</div>';
        container.appendChild(section);
      });
    })
    .catch(function () { /* backend offline — silently show nothing */ });

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str || '';
    return div.innerHTML;
  }
})();
