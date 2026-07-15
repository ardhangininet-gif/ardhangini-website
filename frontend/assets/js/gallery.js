/* ==========================================================================
   Ardhangini — Lightbox + Gallery utilities (shared across pages)
   ========================================================================== */

/* Fallback list — used only if /api/gallery can't be reached (backend
   offline). Whenever the backend responds, GALLERY_IMAGES is replaced with
   the live, owner-arranged list from the admin panel (see refreshGalleryImages
   below), so any re-ordering, re-categorizing, or new uploads show up
   immediately without editing this file. */
let GALLERY_IMAGES = [
  { src: 'assets/images/2.jpg',  category: 'reception',  alt: 'Elegant reception stage decor with drapes' },
  { src: 'assets/images/3.jpg',  category: 'decor',      alt: 'Marigold and rose floral mandap arrangement' },
  { src: 'assets/images/4.jpg',  category: 'mehendi',    alt: 'Mehendi ceremony seating with floral swing' },
  { src: 'assets/images/5.jpg',  category: 'decor',      alt: 'Grand entrance floral decor installation' },
  { src: 'assets/images/6.jpg',  category: 'haldi',      alt: 'Haldi ceremony yellow floral setup' },
  { src: 'assets/images/7.jpg',  category: 'reception',  alt: 'Reception table centerpiece with candles' },
  { src: 'assets/images/8.jpg',  category: 'candid',     alt: 'Candid moment of the couple during ceremony' },
  { src: 'assets/images/9.jpg',  category: 'decor',      alt: 'Traditional mandap with drapery and lights' },
  { src: 'assets/images/10.jpg', category: 'mehendi',    alt: 'Mehendi decor with hanging marigold strings' },
  { src: 'assets/images/11.jpg', category: 'candid',     alt: 'Candid photography of wedding guests' },
  { src: 'assets/images/12.jpg', category: 'reception',  alt: 'Evening reception decor with string lighting' },
  { src: 'assets/images/13.jpg', category: 'decor',      alt: 'Floral aisle decor leading to the mandap' },
  { src: 'assets/images/14.jpg', category: 'haldi',      alt: 'Haldi setup with yellow and marigold accents' },
  { src: 'assets/images/15.jpg', category: 'candid',     alt: 'Candid portrait during golden hour' },
  { src: 'assets/images/16.jpg', category: 'decor',      alt: 'Ornate stage backdrop with gold detailing' },
  { src: 'assets/images/17.jpg', category: 'mehendi',    alt: 'Mehendi function decor with cushions' },
  { src: 'assets/images/18.jpg', category: 'reception',  alt: 'Reception hall wide shot with decor' },
  { src: 'assets/images/19.jpg', category: 'decor',      alt: 'Close-up of floral and drapery detailing' },
  { src: 'assets/images/20.jpg', category: 'candid',     alt: 'Candid laughter shared between families' },
];

/* Pages that render the gallery grid (gallery.html) call this and re-render
   once the live list arrives; it resolves to true if live data was applied. */
function refreshGalleryImages() {
  return fetch((window.ARDHANGINI_API_BASE || '') + '/api/gallery')
    .then(function (res) { return res.ok ? res.json() : Promise.reject(res); })
    .then(function (images) {
      if (Array.isArray(images) && images.length) {
        GALLERY_IMAGES = images;
        return true;
      }
      return false;
    })
    .catch(function () { return false; });
}

/* Pages with a #filter-tabs element call this to inject the current
   category buttons (Decor/Mehendi/...) after the "All" button, straight from
   the admin-managed category list. Falls back to leaving just "All" if the
   backend is unreachable. */
function refreshGalleryCategories() {
  const tabs = document.getElementById('filter-tabs');
  if (!tabs) return Promise.resolve(false);
  return fetch((window.ARDHANGINI_API_BASE || '') + '/api/gallery-categories')
    .then(function (res) { return res.ok ? res.json() : Promise.reject(res); })
    .then(function (cats) {
      if (!Array.isArray(cats)) return false;
      cats.forEach(function (c) {
        const btn = document.createElement('button');
        btn.dataset.cat = c.slug;
        btn.className = 'filter-btn px-5 py-2 rounded-full text-sm font-medium border border-ivory-300 text-ink-700 hover:border-gold-500';
        btn.textContent = c.name;
        tabs.appendChild(btn);
      });
      return true;
    })
    .catch(function () { return false; });
}

function buildLightboxDOM() {
  if (document.getElementById('lightbox')) return;
  const lb = document.createElement('div');
  lb.id = 'lightbox';
  lb.innerHTML = `
    <button id="lightbox-close" aria-label="Close" class="absolute top-5 right-6 z-10"><svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
    <button id="lightbox-prev" aria-label="Previous image" class="absolute left-3 md:left-8 top-1/2 -translate-y-1/2"><svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="15 18 9 12 15 6"/></svg></button>
    <img id="lightbox-img" src="" alt="">
    <button id="lightbox-next" aria-label="Next image" class="absolute right-3 md:right-8 top-1/2 -translate-y-1/2"><svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="9 18 15 12 9 6"/></svg></button>
  `;
  document.body.appendChild(lb);
}

let LIGHTBOX_SET = [];
let LIGHTBOX_INDEX = 0;

function openLightbox(set, index) {
  LIGHTBOX_SET = set;
  LIGHTBOX_INDEX = index;
  const lb = document.getElementById('lightbox');
  const img = document.getElementById('lightbox-img');
  img.src = LIGHTBOX_SET[LIGHTBOX_INDEX].src;
  img.alt = LIGHTBOX_SET[LIGHTBOX_INDEX].alt;
  lb.classList.add('open');
  document.body.style.overflow = 'hidden';
}

function closeLightbox() {
  document.getElementById('lightbox').classList.remove('open');
  document.body.style.overflow = '';
}

function stepLightbox(delta) {
  LIGHTBOX_INDEX = (LIGHTBOX_INDEX + delta + LIGHTBOX_SET.length) % LIGHTBOX_SET.length;
  const img = document.getElementById('lightbox-img');
  img.src = LIGHTBOX_SET[LIGHTBOX_INDEX].src;
  img.alt = LIGHTBOX_SET[LIGHTBOX_INDEX].alt;
}

function initLightbox() {
  buildLightboxDOM();
  document.getElementById('lightbox-close').addEventListener('click', closeLightbox);
  document.getElementById('lightbox-prev').addEventListener('click', () => stepLightbox(-1));
  document.getElementById('lightbox-next').addEventListener('click', () => stepLightbox(1));
  document.getElementById('lightbox').addEventListener('click', (e) => {
    if (e.target.id === 'lightbox') closeLightbox();
  });
  document.addEventListener('keydown', (e) => {
    const lb = document.getElementById('lightbox');
    if (!lb.classList.contains('open')) return;
    if (e.key === 'Escape') closeLightbox();
    if (e.key === 'ArrowLeft') stepLightbox(-1);
    if (e.key === 'ArrowRight') stepLightbox(1);
  });
}

document.addEventListener('DOMContentLoaded', initLightbox);
