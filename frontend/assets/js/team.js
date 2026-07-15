/* ==========================================================================
   Ardhangini — Team section (About page)
   Fetches team members from /api/team (managed in the admin panel) and
   renders them. If the backend is offline, the static markup already in
   the page is left untouched as a fallback.
   ========================================================================== */
(function () {
  const grid = document.getElementById('team-grid');
  if (!grid) return;

  function cardHTML(member) {
    return `
      <div class="reveal text-center visible basis-[30%] max-w-[30%] lg:basis-[15%] lg:max-w-[15%]">
        <div class="img-zoom rounded-full overflow-hidden w-16 h-16 sm:w-24 sm:h-24 lg:w-32 lg:h-32 mx-auto mb-3 md:mb-5">
          <img src="${member.src}" alt="${member.name} — ${member.title}" class="w-full h-full object-cover">
        </div>
        <h3 class="font-display text-sm sm:text-lg lg:text-xl text-maroon-800">${member.name}</h3>
        <p class="text-gold-600 text-[11px] sm:text-xs lg:text-sm">${member.title}</p>
      </div>
    `;
  }

  fetch((window.ARDHANGINI_API_BASE || '') + '/api/team')
    .then(function (res) { return res.ok ? res.json() : Promise.reject(res); })
    .then(function (members) {
      if (!Array.isArray(members) || members.length === 0) return;
      grid.innerHTML = members.map(cardHTML).join('');
    })
    .catch(function () { /* backend offline — static fallback markup stays as-is */ });
})();
