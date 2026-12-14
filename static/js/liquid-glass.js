/* ==========================================================================
   Liquid Glass Pointer Sheen (Pure Vanilla JS, ~25 lines, zero dependencies)
   Tracks cursor coordinates over glass cards to softly refract specular light.
   ========================================================================== */
(function () {
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        return;
    }
    const selector = ".card, .kpi-card, .hero, .dashboard-hero-card";
    document.addEventListener(
        "pointermove",
        function (event) {
            const surface = event.target.closest(selector);
            if (!surface) return;
            const rect = surface.getBoundingClientRect();
            const x = ((event.clientX - rect.left) / Math.max(rect.width, 1)) * 100;
            const y = ((event.clientY - rect.top) / Math.max(rect.height, 1)) * 100;
            surface.style.setProperty("--gx", x.toFixed(1) + "%");
            surface.style.setProperty("--gy", y.toFixed(1) + "%");
        },
        { passive: true }
    );
})();
