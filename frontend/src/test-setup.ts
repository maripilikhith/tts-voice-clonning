import '@testing-library/jest-dom/vitest'
// Node 26 exposes an unrelated server-side Web Storage getter. Use jsdom's
// browser storage so tests exercise the same API as the actual application.
Object.defineProperty(globalThis, 'localStorage', {value:window.localStorage,configurable:true})
