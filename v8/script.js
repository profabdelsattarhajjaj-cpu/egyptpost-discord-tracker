(() => {
  // Add the real inbox here before publishing. Leave blank while the address is undecided.
  const QORVA_EMAIL = '';
  const header = document.querySelector('.site-header');
  const toggle = document.querySelector('.menu-toggle');
  const nav = document.querySelector('.main-nav');
  const progress = document.querySelector('.scroll-progress span');
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const intro = document.querySelector('.intro-loader');
  const skipIntro = document.querySelector('.skip-intro');
  const closeIntro = () => {
    document.body.classList.remove('is-loading');
    intro?.classList.add('is-done');
    window.setTimeout(() => intro?.remove(), 900);
    skipIntro?.remove();
  };
  if (intro) {
    if (reduceMotion) closeIntro();
    else {
      const finishIntro = window.setTimeout(closeIntro, 2350);
      skipIntro?.addEventListener('click', () => { window.clearTimeout(finishIntro); closeIntro(); });
    }
  }

  toggle?.addEventListener('click', () => {
    const open = toggle.getAttribute('aria-expanded') !== 'true';
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    nav?.classList.toggle('open', open);
  });
  nav?.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
    nav.classList.remove('open');
    toggle?.setAttribute('aria-expanded', 'false');
    toggle?.setAttribute('aria-label', 'Open menu');
  }));

  const updateScroll = () => {
    const max = document.documentElement.scrollHeight - window.innerHeight;
    progress.style.width = `${max > 0 ? (window.scrollY / max) * 100 : 0}%`;
    header?.classList.toggle('scrolled', window.scrollY > 20);
  };
  window.addEventListener('scroll', updateScroll, { passive: true });
  updateScroll();

  const revealTargets = document.querySelectorAll('.reveal, .service-panel');
  if ('IntersectionObserver' in window && !reduceMotion) {
    const revealObserver = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          revealObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -35px 0px' });
    revealTargets.forEach(target => revealObserver.observe(target));
  } else revealTargets.forEach(target => target.classList.add('is-visible'));

  // Capability filters are real filters, not decorative tabs.
  const filterButtons = document.querySelectorAll('.cap-filter button');
  const capabilityCards = document.querySelectorAll('.cap-card');
  filterButtons.forEach(button => button.addEventListener('click', () => {
    filterButtons.forEach(item => item.classList.toggle('active', item === button));
    const filter = button.dataset.filter;
    capabilityCards.forEach(card => {
      card.hidden = filter !== 'all' && card.dataset.category !== filter;
    });
  }));

  // FAQ behaves as an accordion: opening one closes the others.
  document.querySelectorAll('.faq-list details').forEach(detail => {
    detail.addEventListener('toggle', () => {
      if (detail.open) document.querySelectorAll('.faq-list details').forEach(other => {
        if (other !== detail) other.open = false;
      });
    });
  });

  // Three-step project brief with validation before moving forward.
  const form = document.querySelector('#briefForm');
  if (form) {
    const steps = [...form.querySelectorAll('.form-step')];
    const stepLabel = form.querySelector('#formStep');
    const feedback = form.querySelector('#formFeedback');
    let current = 1;
    const showStep = next => {
      current = Math.max(1, Math.min(3, next));
      steps.forEach(step => step.classList.toggle('active', Number(step.dataset.step) === current));
      stepLabel.textContent = `0${current} / 03`;
      feedback.textContent = '';
    };
    const serviceChecks = [...form.querySelectorAll('input[name="service"]')];
    const selectedCount = form.querySelector('.selected-count');
    const updateSelectedCount = () => {
      const total = serviceChecks.filter(input => input.checked).length;
      if (selectedCount) selectedCount.textContent = `${total} ${total === 1 ? 'area' : 'areas'} selected`;
    };
    serviceChecks.forEach(input => input.addEventListener('change', updateSelectedCount));
    updateSelectedCount();
    form.querySelectorAll('[data-next]').forEach(button => button.addEventListener('click', () => {
      if (current === 1 && !form.querySelector('input[name="service"]:checked')) {
        feedback.textContent = 'Select at least one area to continue.';
        return;
      }
      if (current === 2 && !form.querySelector('#projectDetails').value.trim()) {
        feedback.textContent = 'Add a sentence or two about the project.';
        return;
      }
      showStep(current + 1);
    }));
    form.querySelectorAll('[data-back]').forEach(button => button.addEventListener('click', () => showStep(current - 1)));
    form.addEventListener('submit', event => {
      event.preventDefault();
      const name = form.querySelector('#clientName');
      const email = form.querySelector('#clientEmail');
      if (!name.reportValidity() || !email.reportValidity()) return;
      const service = serviceChecks.filter(input => input.checked).map(input => input.value).join(', ') || 'Not specified';
      const details = form.querySelector('#projectDetails').value.trim();
      const contactMethod = form.querySelector('#contactMethod')?.value || 'Email';
      const contactHandle = form.querySelector('#contactHandle')?.value.trim() || 'Not provided';
      const subject = encodeURIComponent(`QORVA project enquiry — ${service}`);
      const body = encodeURIComponent(`Hi QORVA,\n\nI'm ${name.value.trim()}.\nEmail: ${email.value.trim()}\nProject: ${service}\nPreferred contact: ${contactMethod}\nContact detail: ${contactHandle}\n\nA little about it:\n${details}\n\nSent from the QORVA website.`);
      feedback.textContent = 'Your email app will open with the project brief ready. Review it before sending.';
      window.location.href = `mailto:${encodeURIComponent(QORVA_EMAIL)}?subject=${subject}&body=${body}`;
    });
  }

  // Animate the dashboard figure when it enters view.
  const count = document.querySelector('.count-up');
  if (count && 'IntersectionObserver' in window && !reduceMotion) {
    const countObserver = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        const target = Number(count.dataset.count || 0);
        const start = performance.now();
        const duration = 1100;
        const tick = now => {
          const t = Math.min(1, (now - start) / duration);
          const eased = 1 - Math.pow(1 - t, 3);
          count.textContent = String(Math.round(target * eased));
          if (t < 1) requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);
        countObserver.disconnect();
      });
    }, { threshold: .5 });
    countObserver.observe(count);
  } else if (count) count.textContent = count.dataset.count || '0';

  // Small pointer response on the hero stage; disabled for touch and reduced-motion users.
  const stage = document.querySelector('.hero-stage');
  if (stage && !reduceMotion && window.matchMedia('(pointer:fine)').matches) {
    stage.addEventListener('pointermove', event => {
      const rect = stage.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width - .5;
      const y = (event.clientY - rect.top) / rect.height - .5;
      stage.style.setProperty('--pointer-x', `${x * 14}px`);
      stage.style.setProperty('--pointer-y', `${y * 10}px`);
      stage.style.setProperty('--orbit-x', `${x * -5}px`);
      stage.style.setProperty('--orbit-y', `${y * -3.5}px`);
    });
    stage.addEventListener('pointerleave', () => {
      stage.style.setProperty('--pointer-x', '0px');
      stage.style.setProperty('--pointer-y', '0px');
      stage.style.setProperty('--orbit-x', '0px');
      stage.style.setProperty('--orbit-y', '0px');
    });
  }
})();
