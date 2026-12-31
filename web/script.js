(() => {
  "use strict";

  const root = document.documentElement;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const canHover = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

  /* ------------------------------------------------------------------ */
  /* Footer year                                                         */
  /* ------------------------------------------------------------------ */
  const yearEl = document.getElementById("year");
  if (yearEl) yearEl.textContent = String(new Date().getFullYear());

  /* ------------------------------------------------------------------ */
  /* Header state · scroll progress · scrollspy                          */
  /* ------------------------------------------------------------------ */
  const header = document.getElementById("siteHeader");
  const progressBar = document.getElementById("progressBar");
  const navLinks = Array.from(document.querySelectorAll(".nav-links a[data-nav]"));
  const navSections = navLinks
    .map((link) => document.getElementById(link.dataset.nav))
    .filter(Boolean);

  const onScroll = () => {
    const y = window.scrollY || window.pageYOffset || 0;

    if (header) header.classList.toggle("is-scrolled", y > 8);

    if (progressBar) {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      const ratio = max > 0 ? Math.min(1, Math.max(0, y / max)) : 0;
      progressBar.style.transform = `scaleX(${ratio})`;
    }

    const probe = y + window.innerHeight * 0.32;
    let current = "";
    navSections.forEach((section) => {
      const top = section.getBoundingClientRect().top + y;
      if (top <= probe) current = section.id;
    });

    navLinks.forEach((link) => {
      const active = link.dataset.nav === current;
      link.classList.toggle("is-active", active);
      if (active) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    });
  };

  let scrollTicking = false;
  const requestScroll = () => {
    if (scrollTicking) return;
    scrollTicking = true;
    requestAnimationFrame(() => {
      scrollTicking = false;
      onScroll();
    });
  };
  window.addEventListener("scroll", requestScroll, { passive: true });
  window.addEventListener("resize", requestScroll);
  onScroll();

  /* ------------------------------------------------------------------ */
  /* Mobile menu                                                         */
  /* ------------------------------------------------------------------ */
  const navToggle = document.getElementById("navToggle");
  const mobileMenu = document.getElementById("mobileMenu");

  const setMenu = (open) => {
    if (!navToggle || !mobileMenu) return;
    navToggle.setAttribute("aria-expanded", String(open));
    navToggle.setAttribute("aria-label", open ? "Đóng menu" : "Mở menu");
    mobileMenu.hidden = !open;
  };

  if (navToggle && mobileMenu) {
    navToggle.addEventListener("click", () => {
      setMenu(navToggle.getAttribute("aria-expanded") !== "true");
    });

    mobileMenu.addEventListener("click", (event) => {
      if (event.target.closest("a")) setMenu(false);
    });

    document.addEventListener("click", (event) => {
      if (navToggle.getAttribute("aria-expanded") !== "true") return;
      if (navToggle.contains(event.target) || mobileMenu.contains(event.target)) return;
      setMenu(false);
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && navToggle.getAttribute("aria-expanded") === "true") {
        setMenu(false);
        navToggle.focus();
      }
    });

    window.addEventListener("resize", () => {
      if (window.innerWidth > 980) setMenu(false);
    });
  }

  /* ------------------------------------------------------------------ */
  /* Reveal on scroll + stagger                                          */
  /* ------------------------------------------------------------------ */
  const revealItems = Array.from(document.querySelectorAll(".reveal"));

  if (reduceMotion || !("IntersectionObserver" in window)) {
    revealItems.forEach((el) => el.classList.add("in"));
  } else {
    revealItems.forEach((el) => {
      const group = el.closest("[data-stagger]");
      if (group) {
        const siblings = Array.from(group.querySelectorAll(".reveal"));
        const index = siblings.indexOf(el);
        if (index >= 0) el.style.setProperty("--d", `${Math.min(index, 7) * 80}ms`);
      }
    });

    const revealObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("in");
          revealObserver.unobserve(entry.target);
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -6% 0px" }
    );

    revealItems.forEach((el) => revealObserver.observe(el));
  }

  /* ------------------------------------------------------------------ */
  /* Animated counters (hero stats)                                      */
  /* ------------------------------------------------------------------ */
  const counters = Array.from(document.querySelectorAll("[data-count]"));

  const runCounter = (el) => {
    if (el.dataset.done) return;
    el.dataset.done = "1";

    const target = Number(el.dataset.count);
    const prefix = el.dataset.prefix || "";
    const suffix = el.dataset.suffix || "";
    if (!Number.isFinite(target)) return;

    if (reduceMotion) {
      el.textContent = `${prefix}${target}${suffix}`;
      return;
    }

    const duration = 1100;
    const start = performance.now();
    const step = (now) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = `${prefix}${Math.round(target * eased)}${suffix}`;
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };

  if (counters.length) {
    if (reduceMotion || !("IntersectionObserver" in window)) {
      counters.forEach((el) => {
        el.dataset.done = "1";
      });
    } else {
      const statsEl = document.querySelector(".hero-stats");
      if (statsEl) {
        const counterObserver = new IntersectionObserver(
          (entries) => {
            entries.forEach((entry) => {
              if (!entry.isIntersecting) return;
              counters.forEach(runCounter);
              counterObserver.disconnect();
            });
          },
          { threshold: 0.35 }
        );
        counterObserver.observe(statsEl);
      } else {
        counters.forEach(runCounter);
      }
    }
  }

  /* ------------------------------------------------------------------ */
  /* Copy-to-clipboard buttons                                           */
  /* ------------------------------------------------------------------ */
  const copyText = async (text) => {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "-9999px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    ta.setSelectionRange(0, ta.value.length);
    const ok = document.execCommand("copy");
    ta.remove();
    if (!ok) throw new Error("copy failed");
  };

  document.querySelectorAll(".copy-btn").forEach((btn) => {
    const label = btn.querySelector(".copy-label");
    const original = label ? label.textContent : "Copy";
    let timer = null;

    btn.addEventListener("click", async () => {
      try {
        await copyText(btn.dataset.copy || "");
        btn.classList.add("copied");
        if (label) label.textContent = "Đã copy!";
      } catch {
        if (label) label.textContent = "Lỗi copy";
      }

      clearTimeout(timer);
      timer = setTimeout(() => {
        btn.classList.remove("copied");
        if (label) label.textContent = original;
      }, 2000);
    });
  });

  /* ------------------------------------------------------------------ */
  /* Hero tilt (pointer-driven)                                          */
  /* ------------------------------------------------------------------ */
  const stage = document.querySelector(".hero-stage");

  if (stage && canHover && !reduceMotion) {
    let rafId = null;
    let nx = 0;
    let ny = 0;
    let active = false;

    const applyTilt = () => {
      rafId = null;
      if (!active) {
        stage.style.setProperty("--rx", "0deg");
        stage.style.setProperty("--ry", "0deg");
        stage.style.setProperty("--px", "0");
        stage.style.setProperty("--py", "0");
        return;
      }
      stage.style.setProperty("--ry", `${(nx * 9).toFixed(2)}deg`);
      stage.style.setProperty("--rx", `${(-ny * 7).toFixed(2)}deg`);
      stage.style.setProperty("--px", nx.toFixed(3));
      stage.style.setProperty("--py", ny.toFixed(3));
    };

    const scheduleTilt = () => {
      if (!rafId) rafId = requestAnimationFrame(applyTilt);
    };

    stage.addEventListener("pointermove", (event) => {
      const rect = stage.getBoundingClientRect();
      nx = Math.max(-0.5, Math.min(0.5, (event.clientX - rect.left) / rect.width - 0.5));
      ny = Math.max(-0.5, Math.min(0.5, (event.clientY - rect.top) / rect.height - 0.5));
      if (!active) {
        active = true;
        stage.classList.add("is-tilting");
      }
      scheduleTilt();
    });

    const leaveStage = () => {
      active = false;
      stage.classList.remove("is-tilting");
      scheduleTilt();
    };
    stage.addEventListener("pointerleave", leaveStage);
    stage.addEventListener("pointercancel", leaveStage);
  }

  /* ------------------------------------------------------------------ */
  /* Live Vietnam clock + next schedule highlight                        */
  /* ------------------------------------------------------------------ */
  const vnTimeEl = document.getElementById("vnTime");
  const vnDateEl = document.getElementById("vnDate");
  const hourHand = document.querySelector(".hand-hour");
  const minHand = document.querySelector(".hand-min");
  const secHand = document.querySelector(".hand-sec");
  const schedMorning = document.querySelector('[data-sched="morning"]');
  const schedNight = document.querySelector('[data-sched="night"]');

  if (vnTimeEl) {
    const timeFmt = new Intl.DateTimeFormat("vi-VN", {
      timeZone: "Asia/Ho_Chi_Minh",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    });
    const dateFmt = new Intl.DateTimeFormat("vi-VN", {
      timeZone: "Asia/Ho_Chi_Minh",
      weekday: "long",
      day: "2-digit",
      month: "2-digit",
    });

    const toObject = (parts) => {
      const out = {};
      parts.forEach((part) => {
        out[part.type] = part.value;
      });
      return out;
    };

    const setHand = (el, deg) => {
      if (el) el.style.transform = `rotate(${deg}deg)`;
    };

    const updateSchedule = (hour, minute) => {
      if (!schedMorning || !schedNight) return;
      const nowMinutes = hour * 60 + minute;
      const morningNext = nowMinutes <= 6 * 60 + 15 || nowMinutes > 22 * 60;

      const setRow = (row, isNext) => {
        row.classList.toggle("is-next", isNext);
        const pill = row.querySelector(".status-pill");
        if (pill) pill.innerHTML = `<i></i> ${isNext ? "Kế tiếp" : "Hằng ngày"}`;
      };

      setRow(schedMorning, morningNext);
      setRow(schedNight, !morningNext);
    };

    const tickClock = () => {
      const now = new Date();
      const t = toObject(timeFmt.formatToParts(now));
      const d = toObject(dateFmt.formatToParts(now));

      const hour = Number(t.hour) % 24;
      const minute = Number(t.minute);
      const second = Number(t.second);

      vnTimeEl.textContent = `${t.hour}:${t.minute}:${t.second}`;
      if (vnDateEl) vnDateEl.textContent = `${d.weekday}, ${d.day}/${d.month} · GMT+7`;

      setHand(hourHand, (hour % 12) * 30 + minute * 0.5 + second * (0.5 / 60));
      setHand(minHand, minute * 6 + second * 0.1);
      setHand(secHand, second * 6);

      updateSchedule(hour, minute);
    };

    tickClock();
    window.setInterval(tickClock, 1000);
  }

  /* ------------------------------------------------------------------ */
  /* Slash-command tabs                                                  */
  /* ------------------------------------------------------------------ */
  document.querySelectorAll('.cmd-tabs[role="tablist"]').forEach((list) => {
    const tabs = Array.from(list.querySelectorAll('[role="tab"]'));

    const activate = (tab, focus) => {
      tabs.forEach((item) => {
        const selected = item === tab;
        item.setAttribute("aria-selected", String(selected));
        item.tabIndex = selected ? 0 : -1;
        const panel = document.getElementById(item.getAttribute("aria-controls"));
        if (panel) panel.hidden = !selected;
      });
      if (focus) tab.focus();
    };

    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => activate(tab, false));
      tab.addEventListener("keydown", (event) => {
        let nextIndex = index;
        if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
        else if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
        else if (event.key === "Home") nextIndex = 0;
        else if (event.key === "End") nextIndex = tabs.length - 1;
        else return;
        event.preventDefault();
        activate(tabs[nextIndex], true);
      });
    });

    const initial = tabs.find((tab) => tab.getAttribute("aria-selected") === "true") || tabs[0];
    if (initial) activate(initial, false);
  });

  /* ------------------------------------------------------------------ */
  /* Bento spotlight hover                                               */
  /* ------------------------------------------------------------------ */
  if (canHover && !reduceMotion) {
    document.querySelectorAll(".bento-card").forEach((card) => {
      card.addEventListener("pointermove", (event) => {
        const rect = card.getBoundingClientRect();
        card.style.setProperty("--mx", `${(((event.clientX - rect.left) / rect.width) * 100).toFixed(1)}%`);
        card.style.setProperty("--my", `${(((event.clientY - rect.top) / rect.height) * 100).toFixed(1)}%`);
      });
    });
  }

  // Keep the `root` reference handy for future theming hooks.
  void root;
})();
