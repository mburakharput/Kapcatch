/**
 * StorageService birim testleri.
 */

import { describe, it, expect, beforeEach, vi } from 'vitest';
import { StorageService } from '../../src/background/storageService';
import type { DownloadTask } from '../../src/shared/types';

// chrome mock setup.ts'den geliyor

describe('StorageService', () => {
  let storage: StorageService;

  beforeEach(() => {
    storage = new StorageService();
    vi.clearAllMocks();
    // Storage'ı temizle
    (chrome.storage.local.get as ReturnType<typeof vi.fn>).mockResolvedValue({});
    (chrome.storage.local.set as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
  });

  const makeTask = (overrides: Partial<DownloadTask> = {}): DownloadTask => ({
    id: 'task_1',
    mediaId: 'media_1',
    url: 'https://example.com/video.mp4',
    filename: 'video.mp4',
    status: 'in_progress',
    startedAt: Date.now(),
    bytesReceived: 0,
    totalBytes: -1,
    ...overrides,
  });

  it('getDownloads boş array döndürür başlangıçta', async () => {
    const result = await storage.getDownloads();
    expect(result).toEqual([]);
  });

  it('aktif görevi kaydeder', async () => {
    const task = makeTask({ status: 'in_progress' });
    (chrome.storage.local.get as ReturnType<typeof vi.fn>).mockResolvedValue({});

    await storage.saveDownload(task);
    expect(chrome.storage.local.set).toHaveBeenCalled();
  });

  it('tamamlanan görevi geçmişe taşır', async () => {
    const task = makeTask({ status: 'completed' });
    (chrome.storage.local.get as ReturnType<typeof vi.fn>).mockResolvedValue({});

    await storage.saveDownload(task);

    const setCalls = (chrome.storage.local.set as ReturnType<typeof vi.fn>).mock.calls;
    // İlk çağrı aktif görevler (boş), ikinci geçmiş
    expect(setCalls.length).toBeGreaterThanOrEqual(1);
  });

  it('ayarları kayıt ve okuma', async () => {
    const mockSettings = { theme: 'dark' as const };
    (chrome.storage.local.get as ReturnType<typeof vi.fn>).mockResolvedValue({
      prism_settings: mockSettings,
    });

    const result = await storage.getSettings();
    expect(result.theme).toBe('dark');
  });

  it('DEFAULT_SETTINGS ile eksik alanları tamamlar', async () => {
    (chrome.storage.local.get as ReturnType<typeof vi.fn>).mockResolvedValue({
      prism_settings: { theme: 'light' },
    });

    const result = await storage.getSettings();
    expect(result.theme).toBe('light');
    expect(result.minImageWidth).toBeDefined();
    expect(result.filterDecorative).toBeDefined();
  });
});
