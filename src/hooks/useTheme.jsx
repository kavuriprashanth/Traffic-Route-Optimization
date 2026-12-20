import { useEffect, useMemo, useState } from 'react';
import { ThemeContext } from './themeContext.js';

const STORAGE_KEY = 'meridian-theme';

function getInitialTheme() {
  if (typeof document !== 'undefined') {
    const preset = document.documentElement.dataset.theme;
    if (preset === 'dark' || preset === 'light') return preset;
  }
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === 'dark' || saved === 'light') return saved;
  } catch {
    // ignore storage errors
  }
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
    return 'dark';
  }
  return 'light';
}

function applyThemeToDom(theme) {
  if (typeof document === 'undefined') return;
  document.documentElement.dataset.theme = theme;
  document.documentElement.classList.toggle('dark', theme === 'dark');
  document.documentElement.style.colorScheme = theme;
}

export function ThemeProvider({ children }) {
  const [theme, setThemeState] = useState(getInitialTheme);

  useEffect(() => {
    applyThemeToDom(theme);
  }, [theme]);

  useEffect(() => {
    // Follow OS theme only if the user has not explicitly saved a preference.
    if (typeof window === 'undefined' || !window.matchMedia) return undefined;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = (event) => {
      try {
        if (localStorage.getItem(STORAGE_KEY)) return;
      } catch {
        return;
      }
      setThemeState(event.matches ? 'dark' : 'light');
    };
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  const value = useMemo(() => {
    const setTheme = (next) => {
      setThemeState(next);
      try {
        localStorage.setItem(STORAGE_KEY, next);
      } catch {
        // ignore storage errors
      }
    };
    const isDark = theme === 'dark';
    return {
      theme,
      isDark,
      setTheme,
      toggleTheme: () => setTheme(isDark ? 'light' : 'dark'),
      chartColors: {
        grid: isDark ? '#273449' : '#E3E8EE',
        tick: isDark ? '#94A3B8' : '#5B6675',
        tooltipBg: isDark ? '#111827' : '#FFFFFF',
        tooltipBorder: isDark ? '#273449' : '#E3E8EE',
        tooltipText: isDark ? '#F1F5F9' : '#1F2937',
        accent: isDark ? '#3B82F6' : '#1A73E8',
      },
    };
  }, [theme]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}
