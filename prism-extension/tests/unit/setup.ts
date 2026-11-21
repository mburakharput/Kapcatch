/**
 * Vitest birim testi kurulum dosyası.
 * chrome.* API mock'larını tanımlar.
 */

import { vi } from 'vitest';

// Chrome API mock
const mockStorage: Record<string, unknown> = {};

const chromeMock = {
  storage: {
    local: {
      get: vi.fn(async (keys: string | string[]) => {
        const result: Record<string, unknown> = {};
        const arr = Array.isArray(keys) ? keys : [keys];
        for (const k of arr) {
          if (k in mockStorage) result[k] = mockStorage[k];
        }
        return result;
      }),
      set: vi.fn(async (items: Record<string, unknown>) => {
        Object.assign(mockStorage, items);
      }),
    },
  },
  downloads: {
    download: vi.fn((_options: unknown, cb: (id: number) => void) => cb(42)),
    pause: vi.fn(),
    resume: vi.fn(),
    cancel: vi.fn(),
    onChanged: { addListener: vi.fn() },
  },
  runtime: {
    sendMessage: vi.fn(),
    // Native Messaging is present in Chrome/Edge but absent from jsdom.
    // Default to a clear failed bridge; individual tests mock host replies.
    sendNativeMessage: vi.fn((_host: string, _message: unknown,
      callback: (reply: {ok: boolean; error: string}) => void) =>
      callback({ok: false, error: 'Mock Native Host bağlı değil'})),
    onMessage: { addListener: vi.fn(), removeListener: vi.fn() },
    lastError: undefined as { message: string } | undefined,
  },
  tabs: {
    query: vi.fn((_q: unknown, cb: (tabs: { id: number }[]) => void) =>
      cb([{ id: 1 }])
    ),
    sendMessage: vi.fn(),
  },
};

Object.defineProperty(globalThis, 'chrome', {
  value: chromeMock,
  writable: true,
});
