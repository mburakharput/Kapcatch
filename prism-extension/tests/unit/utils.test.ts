/**
 * Birim testleri — paylaşılan yardımcı işlevler.
 */

import { describe, it, expect } from 'vitest';
import {
  urlToId,
  filenameFromUrl,
  sanitizeFilename,
  mimeToMediaType,
  extensionToMediaType,
  formatBytes,
  formatSpeed,
  isSameMedia,
  isSafeUrl,
  bestFromSrcset,
} from '../../src/shared/utils';
import type { MediaItem } from '../../src/shared/types';

describe('urlToId', () => {
  it('aynı URL için aynı ID üretir', () => {
    const url = 'https://example.com/video.mp4';
    expect(urlToId(url)).toBe(urlToId(url));
  });

  it('farklı URL\'ler için farklı ID üretir', () => {
    expect(urlToId('https://a.com/1.mp4')).not.toBe(urlToId('https://a.com/2.mp4'));
  });
});

describe('filenameFromUrl', () => {
  it('URL yolundan dosya adı çıkarır', () => {
    expect(filenameFromUrl('https://example.com/videos/my-video.mp4')).toBe('my-video.mp4');
  });

  it('sorgu parametrelerini yoksayar', () => {
    expect(filenameFromUrl('https://cdn.com/img.jpg?v=1&w=800')).toBe('img.jpg');
  });

  it('URL yoksa fallback döndürür', () => {
    expect(filenameFromUrl('', 'default')).toBe('default');
  });

  it('URL encode edilmiş karakterleri çözer', () => {
    expect(filenameFromUrl('https://ex.com/m%C3%BCzik.mp3')).toBe('müzik.mp3');
  });
});

describe('sanitizeFilename', () => {
  it('tehlikeli karakterleri temizler', () => {
    expect(sanitizeFilename('my/file:name?.txt')).toBe('my_file_name_.txt');
  });

  it('çift nokta saldırısını engeller', () => {
    expect(sanitizeFilename('../etc/passwd')).toBe('__etc_passwd');
  });

  it('200 karakteri geçmez', () => {
    const long = 'a'.repeat(300);
    expect(sanitizeFilename(long).length).toBe(200);
  });
});

describe('mimeToMediaType', () => {
  it('video MIME türlerini tanır', () => {
    expect(mimeToMediaType('video/mp4')).toBe('video');
    expect(mimeToMediaType('video/webm')).toBe('video');
  });

  it('audio MIME türlerini tanır', () => {
    expect(mimeToMediaType('audio/mpeg')).toBe('audio');
    expect(mimeToMediaType('audio/ogg')).toBe('audio');
  });

  it('image MIME türlerini tanır', () => {
    expect(mimeToMediaType('image/jpeg')).toBe('image');
    expect(mimeToMediaType('image/webp')).toBe('image');
  });

  it('HLS manifestini video olarak tanır', () => {
    expect(mimeToMediaType('application/x-mpegurl')).toBe('video');
    expect(mimeToMediaType('application/vnd.apple.mpegurl')).toBe('video');
  });

  it('bilinmeyeni null döndürür', () => {
    expect(mimeToMediaType('text/html')).toBeNull();
    expect(mimeToMediaType('application/json')).toBeNull();
  });
});

describe('extensionToMediaType', () => {
  it('video uzantılarını tanır', () => {
    expect(extensionToMediaType('https://ex.com/v.mp4')).toBe('video');
    expect(extensionToMediaType('https://ex.com/v.webm')).toBe('video');
    expect(extensionToMediaType('https://ex.com/v.m3u8')).toBe('video');
    expect(extensionToMediaType('https://ex.com/v.mpd')).toBe('video');
  });

  it('audio uzantılarını tanır', () => {
    expect(extensionToMediaType('https://ex.com/s.mp3')).toBe('audio');
    expect(extensionToMediaType('https://ex.com/s.flac')).toBe('audio');
  });

  it('image uzantılarını tanır', () => {
    expect(extensionToMediaType('https://ex.com/i.jpg')).toBe('image');
    expect(extensionToMediaType('https://ex.com/i.avif')).toBe('image');
  });

  it('sorgu parametreli URL\'leri tanır', () => {
    expect(extensionToMediaType('https://ex.com/v.mp4?token=abc')).toBe('video');
  });

  it('bilinmeyeni null döndürür', () => {
    expect(extensionToMediaType('https://ex.com/page.html')).toBeNull();
    expect(extensionToMediaType('https://ex.com/api/data')).toBeNull();
  });
});

describe('formatBytes', () => {
  it('baytları formatlar', () => {
    expect(formatBytes(0)).toBe('0 B');
    expect(formatBytes(1024)).toBe('1.0 KB');
    expect(formatBytes(1048576)).toBe('1.0 MB');
    expect(formatBytes(1073741824)).toBe('1.0 GB');
  });

  it('bilinmeyen boyutu tire gösterir', () => {
    expect(formatBytes(-1)).toBe('—');
  });
});

describe('formatSpeed', () => {
  it('hızı formatlar', () => {
    expect(formatSpeed(1024)).toBe('1.0 KB/s');
    expect(formatSpeed(0)).toBe('0 B/s');
  });
});

describe('isSameMedia', () => {
  const makeItem = (url: string): MediaItem => ({
    id: urlToId(url),
    url,
    type: 'video',
    source: 'dom',
    filename: 'test.mp4',
    mimeType: 'video/mp4',
    pageUrl: 'https://example.com',
    pageTitle: 'Test',
    detectedAt: Date.now(),
    downloadable: true,
  });

  it('aynı URL için true döndürür', () => {
    const item = makeItem('https://ex.com/v.mp4');
    expect(isSameMedia(item, item)).toBe(true);
  });

  it('farklı sorgu parametreli aynı dosyayı tanır', () => {
    const a = makeItem('https://ex.com/v.mp4?t=1');
    const b = makeItem('https://ex.com/v.mp4?t=2');
    expect(isSameMedia(a, b)).toBe(true);
  });

  it('farklı dosyaları ayırt eder', () => {
    const a = makeItem('https://ex.com/a.mp4');
    const b = makeItem('https://ex.com/b.mp4');
    expect(isSameMedia(a, b)).toBe(false);
  });
});

describe('isSafeUrl', () => {
  it('http/https URL\'leri güvenli sayar', () => {
    expect(isSafeUrl('https://example.com/video.mp4')).toBe(true);
    expect(isSafeUrl('http://example.com/audio.mp3')).toBe(true);
  });

  it('diğer protokolleri güvensiz sayar', () => {
    expect(isSafeUrl('javascript:void(0)')).toBe(false);
    expect(isSafeUrl('data:image/png;base64,abc')).toBe(false);
    expect(isSafeUrl('file:///etc/passwd')).toBe(false);
  });

  it('geçersiz URL\'leri reddeder', () => {
    expect(isSafeUrl('not-a-url')).toBe(false);
    expect(isSafeUrl('')).toBe(false);
  });
});

describe('bestFromSrcset', () => {
  it('en yüksek genişliği seçer', () => {
    const srcset = 'img-300.jpg 300w, img-600.jpg 600w, img-1200.jpg 1200w';
    expect(bestFromSrcset(srcset)).toBe('img-1200.jpg');
  });

  it('2x değerini tercih eder', () => {
    const srcset = 'img-1x.jpg 1x, img-2x.jpg 2x';
    expect(bestFromSrcset(srcset)).toBe('img-2x.jpg');
  });

  it('boş srcset için null döndürür', () => {
    expect(bestFromSrcset('')).toBeNull();
  });

  it('tek girişli srcset için URL döndürür', () => {
    expect(bestFromSrcset('only.jpg')).toBe('only.jpg');
  });
});
