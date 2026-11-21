/**
 * Paylaşılan tip tanımları — tüm katmanlar bu dosyayı kullanır
 */

export type MediaType = 'video' | 'audio' | 'image';

export type MediaSource = 'dom' | 'network' | 'connector';

export type DownloadStatus =
  | 'idle'
  | 'pending'
  | 'in_progress'
  | 'paused'
  | 'completed'
  | 'failed'
  | 'cancelled';

export interface YouTubeFormat {
  itag: number;
  mimeType: string;
  quality: 'hd' | 'sd' | 'audio';
  qualityLabel: string;
  fps?: number;
  bitrate?: number;
  hasAudio: boolean;
  hasVideo: boolean;
  url?: string;
}

export interface MediaItem {
  isShort?: boolean;
  /** Benzersiz, deterministik kimlik (URL'den türetilir) */
  id: string;
  url: string;
  type: MediaType;
  source: MediaSource;
  /** Sayfa başlığından veya meta veriden türetilen dosya adı */
  filename: string;
  /** MIME türü — bilinmiyorsa boş string */
  mimeType: string;
  /** Piksel cinsinden genişlik (görseller ve video için) */
  width?: number;
  /** Piksel cinsinden yükseklik */
  height?: number;
  /** Bayt cinsinden boyut — bilinmiyorsa undefined */
  sizeBytes?: number;
  /** Küçük resim (data URL veya blob URL) */
  thumbnailUrl?: string;
  /** Bağlayıcı tarafından eklenen insan okunabilir etiket */
  label?: string;
  /** Sayfanın URL'si */
  pageUrl: string;
  /** Sayfanın başlığı */
  pageTitle: string;
  /** Tespit zamanı (Unix ms) */
  detectedAt: number;
  /** Doğrudan indirilebilir mi? (DRM, CORS kısıtlaması yoksa true) */
  downloadable: boolean;
  /** Neden indirilemediğine dair açıklama */
  notDownloadableReason?: string;
  /** YouTube videoları için kullanılabilir formatlar */
  availableFormats?: YouTubeFormat[];
  /** Seçili YouTube format (default: en iyi HD + ses) */
  selectedFormat?: string | number;
  outputDir?: string;
  userConfirmed?: boolean;
  outputFormat?: 'mp4' | 'mkv' | 'webm' | 'mp3' | 'm4a';
  maxHeight?: number;
  audioBitrate?: 128 | 192 | 256 | 320;
}

export interface MediaFormatVariant {
  formatId:string;codec:string;fps?:number;dynamicRange?:string;
  extension?:string;sizeBytes?:number;sizeIsEstimate?:boolean;
  hasAudio?:boolean;directMp4?:boolean;
}
export interface MediaFormatOption {
  height:number;fps?:number;approximateSize?:number;
  directMp4?:boolean;variants?:MediaFormatVariant[];
}
export interface MediaFormatsResponse { title?: string; formats: MediaFormatOption[]; error?: string; }

export interface DownloadTask {
  id: string;
  mediaId: string;
  url: string;
  filename: string;
  status: DownloadStatus;
  /** chrome.downloads API'sinden gelen id */
  chromeDownloadId?: number;
  motorTaskId?: string;
  progressPercent?: number;
  phase?: string;
  speed?: string;
  eta?: string;
  outputFormat?: string;
  qualityLabel?: string;
  startedAt: number;
  completedAt?: number;
  /** İndirilen bayt */
  bytesReceived: number;
  /** Toplam bayt — bilinmiyorsa -1 */
  totalBytes: number;
  error?: string;
}

export interface StoredState {
  downloads: DownloadTask[];
  /** Son 200 indirilen öğe */
  history: DownloadTask[];
  /** Kullanıcı ayarları */
  settings: UserSettings;
}

export interface UserSettings {
  defaultFolder?: string;
  lastFolder?: string;
  folderMode?: 'default' | 'last' | 'ask';
  theme: 'light' | 'dark' | 'system';
  /** İndirme klasörü (chrome.downloads varsayılanı kullanılır, bu yalnızca alt klasördür) */
  downloadSubfolder: string;
  /** Küçük görselleri filtrele (piksel) */
  minImageWidth: number;
  minImageHeight: number;
  /** Dekoratif/ikon görselleri gizle */
  filterDecorative: boolean;
  /** Görsellerde çift URL'yi filtrele */
  deduplicateImages: boolean;
  /** Bildirim göster */
  showNotifications: boolean;
}

export const DEFAULT_SETTINGS: UserSettings = {
  theme: 'system',
  downloadSubfolder: '',
  minImageWidth: 100,
  minImageHeight: 100,
  filterDecorative: true,
  deduplicateImages: true,
  showNotifications: true,
};

// ---- Mesaj tipleri (popup ↔ background ↔ content) ----

export type MessageType =
  | 'DEFAULT_FOLDER'
  | 'ARCHIVE_IMAGES'
  | 'PICK_FOLDER'
  | 'VALIDATE_FOLDER'
  | 'VIDEO_CONTROL'
  | 'VIDEO_TOOL'
  | 'SCAN_PAGE'
  | 'PAGE_MEDIA_FOUND'
  | 'START_DOWNLOAD'
  | 'PAUSE_DOWNLOAD'
  | 'RESUME_DOWNLOAD'
  | 'CANCEL_DOWNLOAD'
  | 'GET_DOWNLOADS'
  | 'GET_HISTORY'
  | 'GET_MOTOR_HEALTH'
  | 'GET_MEDIA_FORMATS'
  | 'DOWNLOAD_PROGRESS'
  | 'DOWNLOAD_COMPLETE'
  | 'DOWNLOAD_FAILED'
  | 'GET_SETTINGS'
  | 'SAVE_SETTINGS'
  | 'CLEAR_HISTORY';

export interface Message<T = unknown> {
  type: MessageType;
  payload?: T;
  tabId?: number;
}

export interface ScanPagePayload {
  tabId: number;
}

export interface StartDownloadPayload {
  mediaItem: MediaItem;
  /** Kullanıcının özelleştirdiği dosya adı */
  customFilename?: string;
  /** YouTube formatı için seçili itag */
  selectedFormat?: string | number;
  outputDir?: string;
  userConfirmed?: boolean;
  original?: boolean;
  outputFormat?: 'mp4' | 'mkv' | 'webm' | 'mp3' | 'm4a';
  maxHeight?: number;
  audioBitrate?: 128 | 192 | 256 | 320;
}


export interface MediaFormatsResponse { title?: string; formats: MediaFormatOption[]; error?: string; }

export interface DownloadProgressPayload {
  taskId: string;
  bytesReceived: number;
  totalBytes: number;
  status: DownloadStatus;
}
