# Calibo AI Academy branding

The original workspace retains a synthetic screenshot gallery and browser print PDFs under `phase3-local/branding/`. These local review artifacts are excluded from Git.

## Artwork

The supplied file had a duplicate PNG extension. The master was renamed to the requested filename without re-encoding. All assets live in [frontend/public/branding](../frontend/public/branding/).

| Asset | Purpose | Size |
| --- | --- | --- |
| [calibo-logo.png](../frontend/public/branding/calibo-logo.png) | Unchanged original, including background and margins | 1628 × 966 |
| [calibo-logo.svg](../frontend/public/branding/calibo-logo.svg) | Two traced paths on a transparent square canvas | 1,871 bytes |
| [calibo-logo-transparent.png](../frontend/public/branding/calibo-logo-transparent.png) | Transparent export of the trace | 1600 × 1600 |
| [calibo-logo.webp](../frontend/public/branding/calibo-logo.webp) | Compact raster export | 256 × 256 |
| [favicon.png](../frontend/public/branding/favicon.png) | Browser tab icon | 64 × 64 |
| [apple-touch-icon.png](../frontend/public/branding/apple-touch-icon.png) | Apple home screen | 180 × 180 |
| [icon-192.png](../frontend/public/branding/icon-192.png), [icon-512.png](../frontend/public/branding/icon-512.png) | Mobile manifest icons | 192 × 192, 512 × 512 |

The vector uses the predominant navy and teal samples from the original artwork. It preserves the silhouette with 99.7% intersection over union against the source foreground mask at the original scale. The vector simplifies minor colour variations in the raster. The app uses the SVG for sharp small sizes and print. Browser checks found no master PNG requests. The favicon and home screen icons have white backing for contrast.

## Implementation

- `frontend/src/components/CaliboLogo.tsx` supports numeric size, standard, inverse and print variants, optional text and an optional subtitle. Fixed dimensions reserve space. The symbol has alternative text when displayed alone. The adjacent name supplies the accessible text otherwise.
- `Access.tsx`, `Layout.tsx`, `Workspace.tsx` and `src/App.tsx` cover login, recovery, all role sidebars, mobile headers and drawers, loading and session restoration.
- `src/styles/branding.css`, `src/styles/system.css` and `src/main.tsx` provide responsive sizing, dark surface contrast and print styling.
- `src/pages/shared/ReportsPage.tsx` and `src/components/Records.tsx` add a print action and a branded report header. Printing includes all matching rows from the loaded report. Excel and CSV exports are unchanged.
- `frontend/index.html` and `frontend/public/site.webmanifest` reference the browser and mobile icons.

## Verification

The production build passed, with the existing large deferred ApexCharts chunk warning. The production preview and local development server both loaded the logo, favicon and manifest. The isolated workflow suite passed. The automated accessibility scan reported no violations under the configured rules for 32 desktop views. This does not establish full WCAG conformance.

The branding suite checked all three portals at 1440 × 900, 390 × 844 and 360 × 800 in headless Edge, including light and dark surfaces, collapsed navigation, drawers, authentication, loading and report printing. It checked square image dimensions, text fit, page overflow, master image requests and icon decoding. Physical phone installation and physical printer output were not tested.

Run `npm run branding`, `npm test`, `npm run scan` and `npm run build` in `frontend` on Windows with Edge and the backend virtual environment installed. The browser harness uses `frontend/branding.mjs`, `browser.mjs`, `verify.py` and `package.json`. No new application dependencies were required.
