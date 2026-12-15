# AI Employee frontend

React 19 + Vite. See the [main README](../README.md) for setup, configuration and screenshots.

```bash
npm ci
npm run dev     # http://localhost:3000, expects the API on port 9000
npm run lint
npm run build
```

- `src/index.css`: theme tokens; `[data-theme='dark']` overrides them
- `src/App.css`: layout, components and the load animations (off under `prefers-reduced-motion`)
- `src/api.js`: every API call, with automatic JWT refresh
