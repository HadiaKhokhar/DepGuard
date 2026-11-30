// Grayscale only. Recharts cannot read CSS variables, so values are chosen here.
export const SEVERITIES = ['critical', 'high', 'medium', 'low']

export function chartColors(dark) {
  return dark
    ? {
        ink: '#ffffff', grid: '#262626', surface: '#000000',
        fills: { critical: '#ffffff', high: '#d4d4d4', medium: '#737373', low: '#404040', none: '#171717' },
      }
    : {
        ink: '#000000', grid: '#e5e5e5', surface: '#ffffff',
        fills: { critical: '#000000', high: '#262626', medium: '#737373', low: '#d4d4d4', none: '#f5f5f5' },
      }
}

export const CATEGORY_LABELS = {
  vulnerability: 'Vulnerability',
  malicious_package: 'Known malicious package',
  outdated: 'Outdated',
  deprecated: 'Deprecated',
  source: 'Dependency source',
  integrity: 'Integrity',
  provenance: 'Provenance',
  license: 'License',
}

export function pretty(text) {
  return String(text ?? '').replaceAll('_', ' ')
}
