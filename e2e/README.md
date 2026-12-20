# CareerAtlas browser tests (Playwright)

Real browsers against a real backend on a **throwaway** SQLite database (created in the system
temp folder by `server.py` on every run; your `backend/talentlens.db` is never used).

```bash
cd e2e
npm ci                                   # @playwright/test, version pinned in package.json
npx playwright install chromium firefox webkit
npm test                                 # all 8 projects
npm run test:desktop                     # Chromium, Firefox, WebKit at 1366x900
npm run test:mobile                      # Pixel 7, iPhone 14, iPad Mini
npx playwright show-report               # HTML report
```

Needs the backend installed in `backend/.venv` (or set `E2E_PYTHON` to a Python that has
`backend/requirements-dev.txt`). The server listens on 127.0.0.1:8765 (`E2E_PORT`).

| Project | Engine | Viewport |
|---|---|---|
| chromium-desktop / firefox-desktop / webkit-desktop | all three | 1366x900 |
| mobile-chrome | Chromium (Pixel 7, touch) | 412x839 |
| mobile-safari | WebKit (iPhone 14, touch) | 390x664 |
| small-safari | WebKit (iPhone SE, touch) | 320x568 |
| tablet-safari | WebKit (iPad Mini, touch) | 768x1024 |
| firefox-narrow | Firefox (no mobile emulation available) | 375x812 |

Every test fails on an uncaught JS error, a console error (CSP violations included) or any
5xx response. Retries are disabled on purpose.
