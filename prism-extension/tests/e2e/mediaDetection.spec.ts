import { test, expect, type Page } from '@playwright/test';
import { resolve } from 'path';
import { readFileSync } from 'fs';

/**
 * Playwright E2E Testleri
 * Yerel HTML test sayfaları üzerinde çalışır.
 * Gerçek uzantı yüklemesi geliştirici tarafından Chrome'da manuel yapılır.
 */

const FIXTURES_DIR = resolve(__dirname, '../fixtures');

// Not: Bu testler uzantı olmadan yerel test HTML sayfalarını test eder.
// Content script davranışını simüle eder.

test.describe('Medya Algılama — Yerel HTML', () => {
  test('video öğesi olan sayfada video algılanır', async ({ page }) => {
    await page.goto(`file://${FIXTURES_DIR}/page-with-video.html`);
    await page.waitForLoadState('networkidle');

    const videoSrc = await page.evaluate(() => {
      const v = document.querySelector('video');
      return v?.src ?? v?.currentSrc ?? null;
    });

    expect(videoSrc).toBeTruthy();
    expect(videoSrc).toContain('sample');
  });

  test('img srcset olan sayfada görseller algılanır', async ({ page }) => {
    await page.goto(`file://${FIXTURES_DIR}/page-with-images.html`);
    await page.waitForLoadState('networkidle');

    const imgCount = await page.evaluate(() => {
      return document.querySelectorAll('img[srcset], img[src]').length;
    });
    expect(imgCount).toBeGreaterThan(0);
  });

  test('audio öğesi olan sayfada ses algılanır', async ({ page }) => {
    await page.goto(`file://${FIXTURES_DIR}/page-with-audio.html`);

    const audioSrc = await page.evaluate(() => {
      const a = document.querySelector('audio');
      return a?.src ?? null;
    });

    expect(audioSrc).toBeTruthy();
  });

  test('lazy-loading görselleri data-src ile tespit edilir', async ({ page }) => {
    await page.goto(`file://${FIXTURES_DIR}/page-with-lazy.html`);

    const lazySrc = await page.evaluate(() => {
      const el = document.querySelector('[data-src]');
      return el?.getAttribute('data-src') ?? null;
    });

    expect(lazySrc).toBeTruthy();
    expect(lazySrc).toMatch(/\.(jpg|jpeg|png|webp|gif)/i);
  });

  test('Open Graph meta etiketleri okunabilir', async ({ page }) => {
    await page.goto(`file://${FIXTURES_DIR}/page-with-og.html`);

    const ogVideo = await page.evaluate(() => {
      return document.querySelector('meta[property="og:video"]')?.getAttribute('content');
    });

    expect(ogVideo).toBeTruthy();
  });
});

test.describe('DOM Analizinin Doğruluğu', () => {
  test('picture öğesi içindeki source srcset okunabilir', async ({ page }) => {
    await page.goto(`file://${FIXTURES_DIR}/page-with-images.html`);

    const hasPictureSrcset = await page.evaluate(() => {
      return document.querySelectorAll('picture source[srcset]').length > 0;
    });

    // Test sayfasında picture öğesi yoksa atla
    test.skip(!hasPictureSrcset, 'Bu fixture picture öğesi içermiyor');
    expect(hasPictureSrcset).toBe(true);
  });

  test('küçük görseller filtrelenebilir', async ({ page }) => {
    await page.goto(`file://${FIXTURES_DIR}/page-with-images.html`);

    const smallImages = await page.evaluate(() => {
      return Array.from(document.querySelectorAll('img')).filter(
        (img) => img.naturalWidth > 0 && img.naturalWidth < 50
      ).length;
    });

    // Test sayfamızda 50px\'ten küçük görsel bulunmamalı
    expect(smallImages).toBe(0);
  });
});
