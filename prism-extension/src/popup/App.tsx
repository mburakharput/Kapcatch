/**
 * Ana uygulama bileşeni.
 * 
 * Kalıcılık Mimarisi:
 * - Popup açıldığında: storage'dan görevleri yükle
 * - İndir tıklanırsa: service worker'a START_DOWNLOAD mesajı gönder
 * - Popup kapandığında: hiçbir şey iptal etme (görevler devam eder)
 * - Periyodik polling: Her 1 saniye storage'dan ve motor'dan güncelleme al
 */

import React, { useState, useEffect, useCallback, useRef } from 'react';
import { presentMedia } from '../shared/mediaPresentation';
import { isSameMedia } from '../shared/utils';
import { pageVideo } from '../content/connectors/pageVideo';
import { Header } from './components/Header';
import { TabBar } from './components/TabBar';
import { MediaTab } from './components/MediaTab';
import { DownloadsTab } from './components/DownloadsTab';
import { SettingsTab } from './components/SettingsTab';
import { VideoToolsTab } from './components/VideoToolsTab';
import { QualityPicker } from './components/QualityPicker';
import type { MediaItem, DownloadTask, UserSettings } from '../shared/types';
import { DEFAULT_SETTINGS } from '../shared/types';
import styles from './styles/App.module.css';

type Tab = 'media' | 'downloads' | 'tools' | 'settings';

export function App(): React.ReactElement {
  const [activeTab, setActiveTab] = useState<Tab>('media');
  const [mediaItems, setMediaItems] = useState<MediaItem[]>([]);
  const [downloads, setDownloads] = useState<DownloadTask[]>([]);
  const [history, setHistory] = useState<DownloadTask[]>([]);
  const [settings, setSettings] = useState<UserSettings>(DEFAULT_SETTINGS);
  const [scanning, setScanning] = useState(false);
  const [tabId, setTabId] = useState<number | null>(null);
  const [activePage, setActivePage] = useState<{url:string; title:string}|null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pickerItem, setPickerItem] = useState<MediaItem | null>(null);
  const [motorConnected, setMotorConnected] = useState(false);
  const pollIntervalRef = useRef<number | null>(null);

  // Aktif sekme ID'sini al
  useEffect(() => {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs[0]?.id) setTabId(tabs[0].id);
      if (tabs[0]?.url) setActivePage({url:tabs[0].url, title:tabs[0].title || 'Video'});
    });
  }, []);

  // A live port receives viewport snapshots while the popup is open.
  useEffect(()=>{
    if(!tabId)return;
    const port=chrome.tabs.connect(tabId,{name:'kapcatch-media'});
    const receive=(snapshot:{items?:MediaItem[];pageUrl?:string;pageTitle?:string})=>{
      if(!snapshot.pageUrl || !Array.isArray(snapshot.items))return;
      setMediaItems(presentMedia(snapshot.items,snapshot.pageUrl));
      setActivePage({url:snapshot.pageUrl,title:snapshot.pageTitle || ''});
    };
    port.onMessage.addListener(receive);
    port.onDisconnect.addListener(()=>{void chrome.runtime.lastError;});
    return ()=>{port.onMessage.removeListener(receive);port.disconnect();};
  },[tabId]);

  // Ayarları yükle
  useEffect(() => {
    const loadSettings = async () => {
      const resp = await new Promise<{ settings?: UserSettings }>(resolve => {
        chrome.runtime.sendMessage({ type: 'GET_SETTINGS' }, resolve);
      });
      if (resp?.settings) setSettings(resp.settings);
    };
    loadSettings();
  }, []);

  // İndirmeleri ve geçmişi yükle
  const loadDownloads = useCallback(async () => {
    const resp = await new Promise<{ downloads?: DownloadTask[], history?: DownloadTask[], motorHealth?: {isConnected:boolean} }>(resolve => {
      chrome.runtime.sendMessage({ type: 'GET_DOWNLOADS' }, resolve);
    });
    if (resp?.downloads) setDownloads(resp.downloads);
    if (resp?.history) setHistory(resp.history);
    if (resp?.motorHealth) setMotorConnected(resp.motorHealth.isConnected);
  }, []);

  // İlk yüklemede ve popup açıldığında görevleri yükle
  useEffect(() => {
    loadDownloads();
  }, [loadDownloads]);

  // Periyodik polling: Her 1 saniye motor'dan durumları sor
  useEffect(() => {
    if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
    
    pollIntervalRef.current = window.setInterval(() => {
      loadDownloads().catch(e => console.error('Polling hatası:', e));
    }, 1000);

    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
      }
    };
  }, [loadDownloads]);

  // İndirme ilerleme bildirimlerini dinle (motor'dan)
  useEffect(() => {
    const listener = (message: { type: string; payload?: unknown }) => {
      if (message.type === 'DOWNLOAD_PROGRESS') {
        loadDownloads().catch(e => console.error('Progress listener hatası:', e));
      }
    };
    chrome.runtime.onMessage.addListener(listener);
    return () => chrome.runtime.onMessage.removeListener(listener);
  }, [loadDownloads]);

  // Tema uygula
  useEffect(() => {
    const html = document.documentElement;
    if (settings.theme === 'system') {
      html.removeAttribute('data-theme');
    } else {
      html.setAttribute('data-theme', settings.theme);
    }
  }, [settings.theme]);

  const scanPage = useCallback(async () => {
    if (!tabId || scanning) return;
    setScanning(true);
    setError(null);
    try {
      const resp = await new Promise<{ items?: MediaItem[]; error?: string }>(
        (resolve) => {
          chrome.runtime.sendMessage(
            { type: 'SCAN_PAGE', payload: { tabId } },
            resolve
          );
        }
      );
      const candidate = activePage ? pageVideo(activePage.url, activePage.title) : null;
      const items = resp?.items || [];
      const matchingItem = candidate && items.some(item => isSameMedia(item, candidate) ||
        (item.type === candidate.type && item.pageUrl === candidate.pageUrl));
      setMediaItems(presentMedia(candidate && !matchingItem ? [...items, candidate] : items, activePage?.url || items[0]?.pageUrl || 'https://example.org'));
      if (resp?.error && !candidate) setError(resp.error);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Tarama başarısız');
    } finally {
      setScanning(false);
    }
  }, [tabId, scanning, activePage]);

  // Sayfa açıldığında otomatik tara
  useEffect(() => {
    if (tabId) scanPage();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tabId]);

  const handleDownload = useCallback((item: MediaItem) => {
    setPickerItem(item);
    setError(null);
  }, []);

  const confirmDownload = async (payload: {outputFormat?:'mp4'|'mkv'|'webm'|'mp3'|'m4a'; maxHeight?:number; audioBitrate?:128|192|256|320;outputDir?:string;original?:boolean;customFilename?:string; selectedFormat?:string}) => {
    if (!pickerItem) return;
    const resp = await new Promise<{task?: DownloadTask; error?: string}>(resolve => {
      chrome.runtime.sendMessage({type:'START_DOWNLOAD', payload:{mediaItem:pickerItem,...payload,userConfirmed:true}}, resolve);
    });
    if (resp?.error || !resp?.task || resp.task.status === 'failed') {
      setError(resp?.error || resp?.task?.error || 'İndirme başlatılamadı');
      return;
    }
    setPickerItem(null);
    setActiveTab('downloads');
    await loadDownloads();
  };

  const handleSaveSettings = useCallback(
    async (newSettings: Partial<UserSettings>) => {
      const merged = { ...settings, ...newSettings };
      setSettings(merged);
      await new Promise<void>((resolve) => {
        chrome.runtime.sendMessage(
          { type: 'SAVE_SETTINGS', payload: newSettings },
          () => resolve()
        );
      });
    },
    [settings]
  );

  const activeDownloads = downloads.filter(
    (d) => d.status === 'in_progress' || d.status === 'pending' || d.status === 'paused'
  );

  return (
    <div className={styles.app}>
      <Header
        motorConnected={motorConnected}
        scanning={scanning}
        onRescan={scanPage}
        mediaCount={mediaItems.length}
      />

      <TabBar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        activeDownloadCount={activeDownloads.length}
        mediaCount={mediaItems.length}
        pageUrl={activePage?.url}
      />

      {pickerItem && <QualityPicker item={pickerItem} onClose={() => setPickerItem(null)} onConfirm={confirmDownload}/>}
      <div className={styles.content}>
        {error && (
          <div className={styles.errorBanner}>
            ⚠ {error}
          </div>
        )}

        {activeTab === 'media' && (
          <MediaTab
            items={mediaItems}
            scanning={scanning}
            settings={settings}
            onDownload={handleDownload}
          />
        )}
        {activeTab === 'downloads' && (
          <DownloadsTab downloads={downloads} history={history} />
        )}
        {activeTab === 'tools' && <VideoToolsTab tabId={tabId} currentPageUrl={activePage?.url} detectedVideos={mediaItems.filter(item=>item.type==='video')} completedVideos={[...downloads,...history].filter(task=>task.status==='completed' && !!task.motorTaskId)} />}
        {activeTab === 'settings' && (
          <SettingsTab settings={settings} onSave={handleSaveSettings} />
        )}
      </div>
    </div>
  );
}
