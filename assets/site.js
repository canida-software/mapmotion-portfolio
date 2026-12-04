// Enlarged view: opens a poster from the mosaic, with previous/next,
// keyboard arrows, swipe, and a #place-style link for each poster.
(() => {
  const data = JSON.parse(document.getElementById("posters").textContent);
  const posters = data.posters;
  const size = data.size;
  const viewer = document.querySelector(".viewer");
  const [avif, webp] = viewer.querySelectorAll("source");
  const img = viewer.querySelector("img");
  const styleEl = viewer.querySelector(".viewer-style");
  const titleEl = viewer.querySelector(".viewer-title");
  const subEl = viewer.querySelector(".viewer-sub");
  const countEl = viewer.querySelector(".viewer-count");
  let current = -1;
  let opener = null;

  const slug = (p) => p.src.split("/").slice(1).join("-"); // img/venice/sumie -> venice-sumie

  function show(i) {
    current = (i + posters.length) % posters.length;
    const p = posters[current];
    avif.srcset = `${p.src}-${size}.avif`;
    webp.srcset = `${p.src}-${size}.webp`;
    img.src = `${p.src}-${size}.jpg`;
    img.alt = `${p.title} map poster, ${p.style} style`;
    img.width = p.ratio >= 1 ? size : Math.round(size * p.ratio);
    img.height = p.ratio >= 1 ? Math.round(size / p.ratio) : size;
    styleEl.textContent = p.style;
    titleEl.textContent = p.title;
    subEl.textContent = p.subtitle;
    countEl.textContent = `${current + 1} / ${posters.length}`;
    history.replaceState(null, "", `#${slug(p)}`);
    // Warm the neighbours so stepping through feels instant.
    for (const n of [current + 1, current - 1]) {
      const q = posters[(n + posters.length) % posters.length];
      const pre = new Image();
      pre.src = `${q.src}-${size}.jpg`;
    }
  }

  function open(i, from) {
    opener = from || null;
    show(i);
    if (!viewer.open) viewer.showModal();
  }

  function close() {
    if (viewer.open) viewer.close();
  }

  viewer.addEventListener("close", () => {
    history.replaceState(null, "", location.pathname + location.search);
    if (opener) opener.focus();
  });

  document.querySelector(".collection").addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-index]");
    if (btn) open(Number(btn.dataset.index), btn);
  });

  viewer.querySelector(".viewer-prev").addEventListener("click", () => show(current - 1));
  viewer.querySelector(".viewer-next").addEventListener("click", () => show(current + 1));
  viewer.querySelector(".viewer-close").addEventListener("click", close);
  // A click on the dark area around the poster closes the view.
  viewer.addEventListener("click", (e) => {
    if (e.target === viewer || e.target.classList.contains("viewer-stage")) close();
  });

  viewer.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight") { e.preventDefault(); show(current + 1); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); show(current - 1); }
  });

  let touchX = null;
  viewer.addEventListener("touchstart", (e) => { touchX = e.touches[0].clientX; }, { passive: true });
  viewer.addEventListener("touchend", (e) => {
    if (touchX === null) return;
    const dx = e.changedTouches[0].clientX - touchX;
    touchX = null;
    if (Math.abs(dx) > 50) show(current + (dx < 0 ? 1 : -1));
  });

  // Open straight into a poster from a shared link, e.g. #lofoten-bauhaus.
  const fromHash = posters.findIndex((p) => `#${slug(p)}` === location.hash);
  if (fromHash >= 0) open(fromHash, document.querySelector(`button[data-index="${fromHash}"]`));
})();
