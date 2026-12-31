(() => {
  "use strict";

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Copy button
  document.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const text = btn.dataset.copy || "";
      const label = btn.querySelector("span");
      const original = label ? label.textContent : "Copy";

      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
        } else {
          const ta = document.createElement("textarea");
          ta.value = text;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          ta.remove();
        }
        btn.classList.add("copied");
        if (label) label.textContent = "Đã copy";
        setTimeout(() => {
          btn.classList.remove("copied");
          if (label) label.textContent = original;
        }, 1800);
      } catch {
        if (label) label.textContent = "Lỗi";
        setTimeout(() => {
          if (label) label.textContent = original;
        }, 1500);
      }
    });
  });

  // Reveal on scroll with stagger
  const revealItems = document.querySelectorAll(".reveal");

  if (reduceMotion || !("IntersectionObserver" in window)) {
    revealItems.forEach((el) => el.classList.add("in"));
  } else {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("in");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -8% 0px" }
    );

    revealItems.forEach((el) => {
      const group = el.closest("[data-stagger]");
      if (group) {
        const siblings = Array.from(group.querySelectorAll(".reveal"));
        const index = siblings.indexOf(el);
        if (index >= 0) {
          el.style.setProperty("--d", `${Math.min(index, 6) * 100}ms`);
        }
      }
      observer.observe(el);
    });
  }

  // Subtle tilt on hero device
  const heroArt = document.querySelector(".hero-art");
  const device = document.querySelector(".device");
  const canHover = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

  if (heroArt && device && canHover && !reduceMotion) {
    let rafId = null;
    let targetX = 0;
    let targetY = 0;

    const apply = () => {
      device.style.transform = `rotateY(${targetX}deg) rotateX(${-targetY}deg)`;
      rafId = null;
    };

    heroArt.addEventListener("pointermove", (event) => {
      const rect = heroArt.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width - 0.5;
      const y = (event.clientY - rect.top) / rect.height - 0.5;
      targetX = x * 9;
      targetY = y * 9;
      if (!rafId) rafId = requestAnimationFrame(apply);
    });

    heroArt.addEventListener("pointerleave", () => {
      targetX = 0;
      targetY = 0;
      if (!rafId) rafId = requestAnimationFrame(apply);
    });
  }
})();
