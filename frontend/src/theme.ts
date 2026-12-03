import {useLayoutEffect, useState} from 'react'

export type Theme = 'light' | 'dark'
const storageKey = 'voice-studio-theme'

export function readTheme(): Theme {
  try {
    return localStorage.getItem(storageKey) === 'dark' ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme
  // Keep native Chrome controls and the page palette on the same theme.
  document.documentElement.style.colorScheme = theme === 'dark' ? 'dark' : 'only light'
  document.querySelector('meta[name="theme-color"]')?.setAttribute(
    'content', theme === 'dark' ? '#17161c' : '#f7f7fa',
  )
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(readTheme)
  useLayoutEffect(() => {
    applyTheme(theme)
    try {
      localStorage.setItem(storageKey, theme)
    } catch {
      // Switching still works when browser storage is unavailable.
    }
  }, [theme])
  return {dark: theme === 'dark', toggleTheme: () => setTheme(value => value === 'dark' ? 'light' : 'dark')}
}
