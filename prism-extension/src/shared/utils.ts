import type { MediaItem, MediaType } from './types';

/**
 * URL'den deterministik, kısa bir kimlik üretir.
 * Aynı URL her zaman aynı ID'yi verir.
 */
export function urlToId(url: string): string {
  // Basit, çakışmaya dayanıklı hash (FNV-1a benzeri, tarayıcı içi)
  let hash = 2166136261;
  for (let i = 0; i < url.length; i++) {
    hash ^= url.charCodeAt(i);
    hash = (hash * 16777619) >>> 0;
  }
  return hash.toString(36);
}

/**
 * URL'den dosya adı çıkarır; gerekirse temizler.
 */
export function filenameFromUrl(url: string, fallback = 'media'): string {
  try {
    const u = new URL(url);
    const parts = u.pathname.split('/').filter(Boolean);
    const last = parts[parts.length - 1] ?? fallback;
    return sanitizeFilename(decodeURIComponent(last)) || fallback;
  } catch {
    return fallback;
  }
}

/**
 * Tehlikeli dosya yolu karakterlerini temizler.
 */
export function sanitizeFilename(name: string): string {
  // Windows + Unix tehlikeli karakterler
  return name
    .replace(/[\\/:*?"<>|]/g, '_')
    .replace(/\.\./g, '_')
    .replace(/^\./, '_')
    .trim()
    .slice(0, 200);
}

/**
 * MIME türünden medya tipini çıkarır.
 */
export function mimeToMediaType(mime: string): MediaType | null {
  const m = mime.toLowerCase();
  if (m.startsWith('video/')) return 'video';
  if (m.startsWith('audio/')) return 'audio';
  if (m.startsWith('image/')) return 'image';
  // HLS / DASH
  if (m.includes('mpegurl') || m.includes('dash+xml')) return 'video';
  return null;
}

/**
 * URL uzantısından medya tipini tahmin eder.
 */
export function extensionToMediaType(url: string): MediaType | null {
  const lower = url.split('?')[0].toLowerCase();
  if (/\.(mp4|webm|mkv|mov|avi|flv|m4v|ogv|3gp|ts|m3u8|mpd)(\?|$)/.test(lower)) return 'video';
  if (/\.(mp3|ogg|wav|flac|aac|m4a|opus|weba)(\?|$)/.test(lower)) return 'audio';
  if (/\.(jpg|jpeg|png|gif|webp|svg|avif|bmp|ico|tiff?)(\?|$)/.test(lower)) return 'image';
  return null;
}

/**
 * Bytes'ı okunabilir formata çevirir.
 */
export function formatBytes(bytes: number): string {
  if (bytes < 0) return '—';
  if (bytes === 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  return `${(bytes / Math.pow(1024, i)).toFixed(1)} ${units[Math.min(i, units.length - 1)]}`;
}

/**
 * İndirme hızını formatlar (bytes/s → okunabilir).
 */
export function formatSpeed(bytesPerSec: number): string {
  return `${formatBytes(bytesPerSec)}/s`;
}

/**
 * İki MediaItem aynı kaynağa mı işaret ediyor?
 * Sorgu parametrelerini normalize ederek karşılaştırır.
 */
export function isSameMedia(a: MediaItem, b: MediaItem): boolean {
  if (a.id === b.id) return true;
  try {
    const ua = new URL(a.url);
    const ub = new URL(b.url);
    // These parameters identify distinct posts/videos, rather than download tokens.
    for (const key of ['v', 'video_id', 'id', 'clip', 'fbid', 'story_fbid']) {
      if (ua.searchParams.get(key) !== ub.searchParams.get(key)) return false;
    }
    ua.search = '';
    ub.search = '';
    return ua.href === ub.href;
  } catch {
    return false;
  }
}

/**
 * URL'nin güvenli (http/https) olup olmadığını kontrol eder.
 */
export function isSafeUrl(url: string): boolean {
  try {
    const u = new URL(url);
    return u.protocol === 'http:' || u.protocol === 'https:';
  } catch {
    return false;
  }
}

/** A single media file that the browser can save without format conversion. */
export function directMediaExtension(item: MediaItem): string | undefined {
  if (!item.downloadable || item.url === item.pageUrl || !isSafeUrl(item.url)) return;
  const url = new URL(item.url);
  if (url.username || url.password) return;
  const pattern = item.type === 'video' ? /\.(mp4|webm|mkv|mov|avi|m4v|ogv|3gp)$/i :
    item.type === 'audio' ? /\.(mp3|ogg|wav|flac|aac|m4a|opus|weba)$/i : null;
  return pattern?.exec(url.pathname)?.[1].toLowerCase();
}

/**
 * srcset string'inden en yüksek çözünürlüklü URL'yi döndürür.
 */
export function bestFromSrcset(srcset: string): string | null {
  if (!srcset.trim()) return null;
  const entries = srcset
    .split(',')
    .map((s) => s.trim().split(/\s+/))
    .filter((parts) => parts.length >= 1 && parts[0]);

  // w veya x tanımlayıcısına göre sırala
  entries.sort((a, b) => {
    const wa = parseFloat(a[1] ?? '0');
    const wb = parseFloat(b[1] ?? '0');
    return wb - wa;
  });

  return entries[0]?.[0] ?? null;
}
