/**
 * Depolama servisi — chrome.storage.local üzerinde çalışır.
 * Service worker yeniden başladığında indirme durumu korunur.
 * 
 * Kalıcılık Mimarisi:
 * - prism_downloads (eski sürümlerle uyumlu kalıcı anahtar): Etkin görevler (pending, in_progress, paused)
 * - prism_history (eski sürümlerle uyumlu kalıcı anahtar): Tamamlanan görevler (completed, failed, cancelled)
 * - prism_settings (eski sürümlerle uyumlu kalıcı anahtar): Kullanıcı ayarları
 * - prism_motor_health (eski sürümlerle uyumlu kalıcı anahtar): Motor sağlık durumu cache'i
 */

import type { DownloadTask, UserSettings } from '../shared/types';
import { DEFAULT_SETTINGS } from '../shared/types';

const KEYS = {
  DOWNLOADS: 'prism_downloads',
  HISTORY: 'prism_history',
  SETTINGS: 'prism_settings',
  MOTOR_HEALTH: 'prism_motor_health',
} as const;

const MAX_HISTORY = 200;

export interface MotorHealthStatus {
  isConnected: boolean;
  lastCheck: number; // timestamp
  errorMessage?: string;
}

export class StorageService {
  async getDownloads(): Promise<DownloadTask[]> {
    const result = await chrome.storage.local.get(KEYS.DOWNLOADS);
    return (result[KEYS.DOWNLOADS] as DownloadTask[]) ?? [];
  }

  async saveDownload(task: DownloadTask): Promise<void> {
    const downloads = await this.getDownloads();
    const idx = downloads.findIndex((d) => d.id === task.id);

    if (idx >= 0) {
      downloads[idx] = task;
    } else {
      downloads.push(task);
    }

    // Tamamlananları geçmişe taşı
    const active = downloads.filter(
      (d) => d.status === 'in_progress' || d.status === 'pending' || d.status === 'paused'
    );
    const finished = downloads.filter(
      (d) =>
        d.status === 'completed' ||
        d.status === 'failed' ||
        d.status === 'cancelled'
    );

    await chrome.storage.local.set({ [KEYS.DOWNLOADS]: active });
    await this.appendHistory(finished);
  }

  async getDownloadById(taskId: string): Promise<DownloadTask | null> {
    const downloads = await this.getDownloads();
    return downloads.find((d) => d.id === taskId) ?? null;
  }

  async updateDownloadProgress(
    taskId: string,
    updates: Partial<DownloadTask>
  ): Promise<void> {
    const task = await this.getDownloadById(taskId);
    if (!task) return;
    
    const updated = { ...task, ...updates };
    await this.saveDownload(updated);
  }

  private async appendHistory(tasks: DownloadTask[]): Promise<void> {
    if (tasks.length === 0) return;
    const result = await chrome.storage.local.get(KEYS.HISTORY);
    const history: DownloadTask[] = result[KEYS.HISTORY] ?? [];
    const merged = [...tasks, ...history].slice(0, MAX_HISTORY);
    await chrome.storage.local.set({ [KEYS.HISTORY]: merged });
  }

  async getHistory(): Promise<DownloadTask[]> {
    const result = await chrome.storage.local.get(KEYS.HISTORY);
    return (result[KEYS.HISTORY] as DownloadTask[]) ?? [];
  }

  async clearHistory(): Promise<void> {
    await chrome.storage.local.set({ [KEYS.HISTORY]: [] });
  }

  async getSettings(): Promise<UserSettings> {
    const result = await chrome.storage.local.get(KEYS.SETTINGS);
    return { ...DEFAULT_SETTINGS, ...(result[KEYS.SETTINGS] as Partial<UserSettings>) };
  }

  async saveSettings(settings: Partial<UserSettings>): Promise<void> {
    const current = await this.getSettings();
    await chrome.storage.local.set({
      [KEYS.SETTINGS]: { ...current, ...settings },
    });
  }

  async getMotorHealth(): Promise<MotorHealthStatus> {
    const result = await chrome.storage.local.get(KEYS.MOTOR_HEALTH);
    return (result[KEYS.MOTOR_HEALTH] as MotorHealthStatus) ?? {
      isConnected: true,
      lastCheck: Date.now(),
    };
  }

  async saveMotorHealth(status: MotorHealthStatus): Promise<void> {
    await chrome.storage.local.set({
      [KEYS.MOTOR_HEALTH]: { ...status, lastCheck: Date.now() },
    });
  }
}
