/**
 * formatting.js — Indian number system utilities
 *
 * Indian format: ₹1,23,45,678  (first group 3 digits, then groups of 2)
 * Abbreviations: ₹1.23 L (Lakh = 1,00,000), ₹1.23 Cr (Crore = 1,00,00,000)
 */

/**
 * Format a number as Indian currency with full comma notation.
 * e.g. 1234567 → "₹12,34,567"
 */
export function formatCurrency(num) {
  if (num === null || num === undefined || isNaN(num)) return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(Math.round(num));
}

/**
 * Format a large number with L/Cr abbreviations for compact display.
 * e.g. 12345678 → "₹1.23 Cr"  |  123456 → "₹1.23 L"  |  9999 → "₹9,999"
 */
export function formatCompact(num) {
  if (num === null || num === undefined || isNaN(num)) return '—';
  const abs = Math.abs(num);
  const sign = num < 0 ? '-' : '';
  if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(2)} Cr`;
  if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(2)} L`;
  return `${sign}₹${Math.round(abs).toLocaleString('en-IN')}`;
}

/**
 * Format a percentage with a sign prefix.
 * e.g. 12.345 → "+12.35%"  |  -5.1 → "-5.10%"
 */
export function formatPct(num, decimals = 2) {
  if (num === null || num === undefined || isNaN(num)) return '—';
  const sign = num >= 0 ? '+' : '';
  return `${sign}${num.toFixed(decimals)}%`;
}

/**
 * Format a plain percentage without a sign (for form labels, etc.)
 * e.g. 12.345 → "12.35% p.a."
 */
export function formatPctPA(num) {
  if (num === null || num === undefined || isNaN(num)) return '—';
  return `${num.toFixed(2)}% p.a.`;
}

/**
 * Tooltip formatter for Recharts — shows compact INR values.
 */
export function chartCurrencyFormatter(value) {
  return [formatCompact(value), ''];
}

/**
 * Downsample an array to at most `maxPoints` items, always keeping the last.
 * Used to thin out monthly chart data for cleaner rendering.
 */
export function downsample(arr, maxPoints = 72) {
  if (!arr || arr.length <= maxPoints) return arr;
  const step = Math.ceil(arr.length / maxPoints);
  const result = arr.filter((_, i) => i % step === 0);
  if (result[result.length - 1] !== arr[arr.length - 1]) {
    result.push(arr[arr.length - 1]);
  }
  return result;
}

/**
 * Format a date string "2020-01-31" → "Jan '20"
 */
export function formatDateShort(dateStr) {
  if (!dateStr) return '';
  const d = new Date(dateStr);
  return d.toLocaleDateString('en-IN', { month: 'short', year: '2-digit' });
}

/**
 * Trigger a CSV file download in the browser.
 * @param {string}   filename  e.g. "sip_result.csv"
 * @param {string[]} headers   Column headers row
 * @param {Array[]}  rows      Array of value arrays (one per data row)
 */
export function downloadCSV(filename, headers, rows) {
  const escape = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  const csv = [headers, ...rows].map((r) => r.map(escape).join(',')).join('\n');
  // \ufeff BOM makes Excel open UTF-8 correctly on Windows
  const blob = new Blob(['\ufeff' + csv], { type: 'text/csv;charset=utf-8;' });
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}
