/* ==========================================================================
   Ardhangini — Shared Navbar & Footer Partials
   Edit once here, reflected on every page.
   ========================================================================== */

const NAV_LINKS = [
  { href: 'index.html', label: 'Home' },
  { href: 'about.html', label: 'About' },
  { href: 'gallery.html', label: 'Gallery' },
  { href: 'pricing.html', label: 'Pricing' },
  { href: 'contact.html', label: 'Contact' },
];

function currentPage() {
  const path = window.location.pathname.split('/').pop() || 'index.html';
  return path;
}

function renderNavbar() {
  const page = currentPage();
  const links = NAV_LINKS.map(l => `
    <a href="${l.href}" class="nav-link ${page === l.href ? 'active text-[var(--color-maroon-800)] font-medium' : 'text-[var(--color-ink-700)]'}">${l.label}</a>
  `).join('');

  const mobileLinks = NAV_LINKS.map(l => `
    <a href="${l.href}" class="block py-3 text-lg border-b border-[var(--color-ivory-300)] ${page === l.href ? 'text-[var(--color-maroon-800)] font-medium' : 'text-[var(--color-ink-700)]'}">${l.label}</a>
  `).join('');

  const nav = document.createElement('header');
  nav.id = 'site-navbar';
  nav.className = 'fixed top-0 inset-x-0 z-50 py-2';
  nav.innerHTML = `
    <nav class="max-w-7xl mx-auto px-5 md:px-8 flex items-center justify-between">
      <a href="index.html" class="flex items-center gap-2">
        <img src="assets/images/logo.png" alt="Ardhangini logo" class="h-12 sm:h-16 md:h-20 w-auto">
        <span class="font-display text-lg sm:text-xl md:text-2xl tracking-wide text-[var(--color-maroon-800)]">Ardhangini</span>
      </a>
      <div class="hidden md:flex items-center gap-8">
        ${links}
      </div>
      <div class="hidden md:flex items-center gap-3">
        <a href="enquire.html" data-setting="cta_button_url" data-setting-attr="href" class="btn-primary px-5 py-2.5 rounded-full text-sm"><span data-setting="cta_button_text">Book a Consultation</span></a>
      </div>
      <button id="hamburger-btn" aria-label="Open menu" class="md:hidden text-[var(--color-maroon-800)]">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
      </button>
    </nav>
    <div id="mobile-menu" class="md:hidden fixed top-0 right-0 h-screen w-[78%] max-w-xs bg-[var(--color-ivory-100)] z-50 shadow-2xl px-6 pt-6">
      <div class="flex justify-between items-center mb-6">
        <span class="font-display text-xl text-[var(--color-maroon-800)]">Menu</span>
        <button id="close-menu-btn" aria-label="Close menu" class="text-[var(--color-maroon-800)]">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
      ${mobileLinks}
      <a href="enquire.html" data-setting="cta_button_url" data-setting-attr="href" class="btn-primary block text-center mt-6 px-5 py-3 rounded-full text-sm"><span data-setting="cta_button_text">Book a Consultation</span></a>
    </div>
    <div id="menu-backdrop" class="hidden fixed inset-0 bg-black/40 z-40"></div>
  `;
  document.body.prepend(nav);

  const hamburger = document.getElementById('hamburger-btn');
  const closeBtn = document.getElementById('close-menu-btn');
  const menu = document.getElementById('mobile-menu');
  const backdrop = document.getElementById('menu-backdrop');
  function openMenu() { menu.classList.add('open'); backdrop.classList.remove('hidden'); }
  function closeMenu() { menu.classList.remove('open'); backdrop.classList.add('hidden'); }
  hamburger.addEventListener('click', openMenu);
  closeBtn.addEventListener('click', closeMenu);
  backdrop.addEventListener('click', closeMenu);

  window.addEventListener('scroll', () => {
    if (window.scrollY > 40) nav.classList.add('nav-scrolled');
    else nav.classList.remove('nav-scrolled');
  });
}

function renderFooter() {
  const footer = document.createElement('footer');
  footer.className = 'bg-[var(--color-maroon-900)] text-[var(--color-ivory-200)] pt-16 pb-8 mt-24';
  footer.innerHTML = `
    <div class="max-w-7xl mx-auto px-5 md:px-8 grid grid-cols-1 md:grid-cols-4 gap-10">
      <div>
        <div class="flex items-center gap-2.5 mb-4">
          <img src="assets/images/logo.png" alt="Ardhangini logo" class="h-10 w-auto">
          <span class="font-display text-2xl text-[var(--color-gold-300)]">Ardhangini</span>
        </div>
        <p class="text-sm text-[var(--color-ivory-300)] leading-relaxed">Crafting timeless weddings and events with heartfelt detail — decor, planning, and photography woven into one seamless celebration.</p>
        <div class="flex gap-4 mt-5">
          <a href="#" data-setting="instagram_url" target="_blank" rel="noopener" data-setting-keep-label aria-label="Instagram" class="hover:text-[var(--color-gold-300)] transition-colors"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="2" y="2" width="20" height="20" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1"/></svg></a>
          <a href="#" data-setting="facebook_url" target="_blank" rel="noopener" data-setting-keep-label aria-label="Facebook" class="hover:text-[var(--color-gold-300)] transition-colors"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/></svg></a>
          <a href="#" data-setting="pinterest_url" target="_blank" rel="noopener" data-setting-keep-label aria-label="Pinterest" class="hover:text-[var(--color-gold-300)] transition-colors"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="10"/><path d="M12 7v10M9 17c1-3 1.5-5 1.5-7A2.5 2.5 0 0 1 13 7.5c1.5 0 2.5 1 2.5 3 0 2-1 4.5-3 4.5"/></svg></a>
          <a href="#" data-setting="whatsapp_number" data-setting-keep-label aria-label="WhatsApp" class="hover:text-[var(--color-gold-300)] transition-colors"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 11.5a8.5 8.5 0 0 1-12.9 7.3L3 20l1.3-5A8.5 8.5 0 1 1 21 11.5z"/></svg></a>
        </div>
      </div>
      <div>
        <h4 class="font-display text-lg text-[var(--color-gold-300)] mb-4">Quick Links</h4>
        <ul class="space-y-2 text-sm text-[var(--color-ivory-300)]">
          <li><a href="about.html" class="hover:text-[var(--color-gold-300)] transition-colors">About Us</a></li>
          <li><a href="gallery.html" class="hover:text-[var(--color-gold-300)] transition-colors">Gallery</a></li>
          <li><a href="pricing.html" class="hover:text-[var(--color-gold-300)] transition-colors">Pricing</a></li>
          <li><a href="enquire.html" class="hover:text-[var(--color-gold-300)] transition-colors">Enquire</a></li>
          <li><a href="contact.html" class="hover:text-[var(--color-gold-300)] transition-colors">Contact</a></li>
        </ul>
      </div>
      <div>
        <h4 class="font-display text-lg text-[var(--color-gold-300)] mb-4">Legal</h4>
        <ul class="space-y-2 text-sm text-[var(--color-ivory-300)]">
          <li><a href="policy.html" class="hover:text-[var(--color-gold-300)] transition-colors">Privacy Policy</a></li>
          <li><a href="terms.html" class="hover:text-[var(--color-gold-300)] transition-colors">Terms &amp; Conditions</a></li>
        </ul>
      </div>
      <div>
        <h4 class="font-display text-lg text-[var(--color-gold-300)] mb-4">Stay in the Loop</h4>
        <p class="text-sm text-[var(--color-ivory-300)] mb-3">Seasonal decor ideas and real weddings, occasionally in your inbox.</p>
        <form id="newsletter-form" class="flex gap-2">
          <input type="email" required placeholder="Your email" class="flex-1 min-w-0 bg-transparent border border-[var(--color-ivory-300)] rounded-full px-4 py-2 text-sm placeholder:text-[var(--color-ivory-300)] focus:outline-none focus:border-[var(--color-gold-400)]">
          <button type="submit" class="bg-[var(--color-gold-500)] text-[var(--color-maroon-900)] rounded-full px-4 py-2 text-sm font-medium hover:bg-[var(--color-gold-400)] transition-colors">Join</button>
        </form>
        <p id="newsletter-msg" class="text-xs text-[var(--color-gold-300)] mt-2 hidden">Thank you for subscribing!</p>
      </div>
    </div>
    <div class="max-w-7xl mx-auto px-5 md:px-8 mt-12 pt-6 border-t border-white/10 flex flex-col md:flex-row justify-between items-center gap-3 text-xs text-[var(--color-ivory-300)]">
      <p>&copy; ${new Date().getFullYear()} Ardhangini. All rights reserved.</p>
      <p><span data-setting="address">Kolkata, West Bengal</span> &middot; <a href="#" data-setting="email" class="hover:text-[var(--color-gold-300)]">ddutta.net@gmail.com</a> &middot; <a href="#" data-setting="phone_number" class="hover:text-[var(--color-gold-300)]">+91 98XXX XXXXX</a></p>
    </div>
  `;
  document.body.appendChild(footer);
  if (window.ardhanginiApplySettings) window.ardhanginiApplySettings(footer);

  const nlForm = document.getElementById('newsletter-form');
  nlForm.addEventListener('submit', (e) => {
    e.preventDefault();
    document.getElementById('newsletter-msg').classList.remove('hidden');
    nlForm.reset();
  });
}

function initRevealAnimations() {
  const items = document.querySelectorAll('.reveal');
  const io = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('visible');
        io.unobserve(entry.target);
      }
    });
  }, { threshold: 0.15 });
  items.forEach(el => io.observe(el));
}

document.addEventListener('DOMContentLoaded', () => {
  renderNavbar();
  renderFooter();
  initRevealAnimations();
  if (window.ardhanginiApplySettings) window.ardhanginiApplySettings(document);
});
