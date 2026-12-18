# Vendored frontend assets

Phase 19 (`D-093`). Replaces the `cdn.jsdelivr.net` URLs that `D-010` pinned,
which `PROJECT_DECISIONS` always intended to self-host "in Phase 19".

## Why

Two problems, one of which was a security control that could not be tightened
while the CDN was in use:

1. **Availability and trust.** The public website is anonymous; an outage or a
   compromised package at a third party takes it down. Script execution from
   `cdn.jsdelivr.net` also had to be allowed in the CSP, which means "we trust
   their build pipeline" was a production dependency.
2. **`unsafe-eval`.** Tailwind's browser build was assumed to need it, so
   `script-src` carried `'unsafe-eval'`. Serving the file from `'self'` allowed
   removing it — the vendored `tailwind-browser-4.3.5.js` contains **zero**
   occurrences of `eval(` or `new Function` (checked, see below).

   **The standard Alpine build did *not* qualify.** `alpinejs@3.17.6` contains
   one `new Function` (its expression evaluator), which a policy without
   `'unsafe-eval'` blocks — so the first vendoring attempt would have broken the
   FAQ accordion on a page that still looked fine. Replaced with
   `@alpinejs/csp@3.17.6`, the build Alpine publishes for exactly this
   constraint: zero `eval`/`new Function`. This is why the CSP build is vendored
   rather than the default one; do not "simplify" it back.

The resulting policy is `script-src 'self'` with no inline and no eval. That is
a materially different guarantee from the previous one, which is the point.

## Files

| File | Source | Size | SHA-256 |
|------|--------|------|---------|
| `htmx-2.0.11.min.js` | `registry.npmjs.org/htmx.org/-/htmx.org-2.0.11.tgz` → `dist/htmx.min.js` | 52,182 B | `d6fdc75f204e6bdefa99b69bf1e6d4ac69b8a364f77929f45c13476b4000f717` |
| `alpine-csp-3.17.6.min.js` | `registry.npmjs.org/@alpinejs/csp/-/csp-3.17.6.tgz` → `dist/cdn.min.js` | 72,652 B | `4f1fac7f289fcd8ef4d00f8d0d99a002afe0bcc98c8807bc585b0992bf7fc892` |
| `tailwind-browser-4.3.5.js` | `registry.npmjs.org/@tailwindcss/browser/-/browser-4.3.5.tgz` → `dist/index.global.js` | 287,414 B | `2d0753619d37bb4452761b874ffc6ae6429e9e051eb26f44c5ac83c7362fc7b1` |
| `chart.js-4.6.3.min.js` | `registry.npmjs.org/chart.js/-/chart.js-4.6.3.tgz` → `dist/chart.umd.min.js` | 222,243 B | `aa7281a46b2bee72d57d87f710ff7d4e085b6c44681b0eb79556dd2513c96ea8` |

`chart.js-4.6.3.LICENSE.md` is Chart.js's MIT license, shipped alongside the
build (the other three predate this convention). The build was grepped before
vendoring: zero `eval(` / `new Function`, so it runs under `script-src 'self'`
— the same trap that ruled out the standard Alpine build above.

These are unmodified upstream build artifacts. Do not hand-edit them: `ruff`
does not lint them, nothing tests them, and a "small fix" here is invisible.

## Updating an asset

```bash
V=2.0.12   # the version you are moving to
curl -sfL "https://registry.npmjs.org/htmx.org/-/htmx.org-$V.tgz" -o /tmp/htmx.tgz
tar xzf /tmp/htmx.tgz -C /tmp && cp /tmp/package/dist/htmx.min.js \
  backend/app/static/vendor/htmx-$V.min.js
sha256sum backend/app/static/vendor/htmx-$V.min.js   # record it above
grep -rn "htmx-" backend/app/templates/             # update the references
# delete the old file, then:
cd backend && ../.venv/bin/python -m pytest tests/test_static_assets.py
```

That test fails if a template still points at a CDN, if a file is smaller than a
real build, if the Alpine build regains `new Function`, or if the CSP regains
`unsafe-eval` or a third-party origin.

## Known limitation

`tailwind-browser-4.3.5.js` is Tailwind's **runtime** build: it scans the DOM
and generates CSS in the browser. It is 287 KB and does work the server could
have done. The correct long-term answer is a build step producing a static
stylesheet, which would also remove the `'unsafe-inline'` requirement for
`style-src`. Not done here because it changes the asset pipeline for every
template, and this phase's goal was to stop depending on a third party — not to
redesign the frontend build. Recorded in `SECURITY_REVIEW.md` §5.
