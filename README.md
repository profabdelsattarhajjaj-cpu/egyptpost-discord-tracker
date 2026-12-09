# QORVA website

A responsive, single-page agency website built with plain HTML, CSS and JavaScript. No build step or package installation is required.

## Run locally

Open `index.html` in a browser, or serve this directory with any static file server.

## What's included

- A high-contrast editorial hero with animated orbital artwork and scroll progress.
- Six service sections with individual colour systems and purpose-built CSS visuals: AI, cybersecurity, web/software, data, SEO and infrastructure.
- Capability gallery with working category filters. All gallery items are labelled as studies/concepts, not client case studies.
- Scroll-triggered reveals, motion details, responsive navigation and reduced-motion support.
- A four-stage delivery process, studio positioning and accessible FAQ accordion.
- A three-step project brief form with validation.

## Before publishing

1. Confirm the final brand name, positioning and service list.
2. Add the real business email in `script.js` in the `QORVA_EMAIL` setting (currently blank). The form currently opens a prefilled email draft; it does not send or store submissions.
3. Add the real domain to canonical and social metadata when known.
4. Add only approved team biographies, client names, testimonials, project screenshots and measurable results. The current interface uses original CSS concept visuals and does not claim client outcomes.
5. Connect the form to a backend or form provider if you want enquiries delivered automatically.

## Files

- `index.html` — page structure, copy, metadata and form.
- `styles.css` — visual system, responsive layouts, illustrations and animation.
- `script.js` — navigation, scroll effects, gallery filters, FAQ and enquiry flow.


## Motion and contact settings

- The opening QORVA sequence is built into the page and can be skipped. It respects `prefers-reduced-motion`.
- Four self-contained animated SVG illustrations live in `assets/` and are used in the capabilities section. They scale responsively and add motion without loading third-party image services.
- The project brief accepts multiple service selections.
- Contact channel URLs and the destination email are intentionally not fabricated. Set `QORVA_EMAIL` in `script.js` and add verified WhatsApp / LinkedIn URLs to the contact options before publishing.
