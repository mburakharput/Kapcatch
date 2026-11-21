/**
 * Tek bir medya satırı (kompakt tasarım).
 * Thumbnail (96×72px), başlık (2 satır), kalite seçici (YouTube), İndir düğmesi.
 */

import React, { useState } from 'react';
import type { MediaItem } from '../../shared/types';
import { formatBytes } from '../../shared/utils';
import { MediaPreview } from './MediaPreview';
import styles from '../styles/MediaRow.module.css';

interface MediaRowProps {
  item: MediaItem;
  onDownload: (item: MediaItem) => void;
}

const TYPE_LABEL: Record<MediaItem['type'], string> = {
  video: 'Video',
  audio: 'Ses',
  image: 'Görsel',
};

export function MediaRow({ item, onDownload }: MediaRowProps): React.ReactElement {
  const [downloading, setDownloading] = useState(false);
  const [showFormatMenu, setShowFormatMenu] = useState(false);
  const [selectedFormat, setSelectedFormat] = useState<MediaItem['selectedFormat']>(item.selectedFormat);

  const handleDownload = async () => {
    if (downloading) return;
    setDownloading(true);
    try {
      onDownload(item);
      setShowFormatMenu(false);
    } finally {
      setDownloading(false);
    }
  };

  const ext = item.filename.split('.').pop()?.toUpperCase() ?? '—';
  const resolution =
    item.width && item.height ? `${item.width}×${item.height}` : null;

  // YouTube kalite seçimi
  const hasFormats = item.availableFormats && item.availableFormats.length > 0;
  const selectedFormatObj = hasFormats
    ? item.availableFormats?.find((f) => f.itag === selectedFormat)
    : null;

  // Başlık 2 satırda gösterilsin (overflow hidden)
  const title = item.pageTitle || item.label || item.filename;

  return (
    <div className={styles.row}>
      {/* Küçük resim / ikon (96×72) */}
      <div className={styles.thumb}>
        <MediaPreview item={item} imageClass={styles.thumbImg} fallbackClass={styles.thumbIcon} />
      </div>

      {/* Meta bilgi */}
      <div className={styles.meta}>
        <div className={styles.title} title={title}>
          {title}
        </div>
        <div className={styles.details}>
          <span className={`${styles.badge} ${styles[item.type]}`}>
            {item.isShort ? 'Shorts' : TYPE_LABEL[item.type]}
          </span>
          <span className={styles.detail}>{ext}</span>
          {resolution && <span className={styles.detail}>{resolution}</span>}
          {item.sizeBytes != null && (
            <span className={styles.detail}>{formatBytes(item.sizeBytes)}</span>
          )}
        </div>

        {/* YouTube kalite seçici */}
        {hasFormats && (
          <div className={styles.formatSelector}>
            <button
              className={styles.formatBtn}
              onClick={() => setShowFormatMenu(!showFormatMenu)}
              title="Kalite seç"
            >
              {selectedFormatObj?.qualityLabel || 'Kalite Seç'}
              {selectedFormatObj?.hasAudio && '🔊' || ''}
              ▼
            </button>
            {showFormatMenu && (
              <div className={styles.formatMenu}>
                {item.availableFormats?.map((format) => (
                  <button
                    key={format.itag}
                    className={`${styles.formatOption} ${selectedFormat === format.itag ? styles.selected : ''}`}
                    onClick={() => {
                      setSelectedFormat(format.itag);
                      setShowFormatMenu(false);
                    }}
                  >
                    <span>{format.qualityLabel}</span>
                    <span className={styles.formatMeta}>
                      {format.hasAudio && '🔊 '}
                      {format.fps && `${format.fps}fps ` || ''}
                      {format.bitrate && `${Math.round(format.bitrate / 1000)}kbps`}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {!item.downloadable && (
          <div className={styles.notDownloadable}>
            ⚠ {item.notDownloadableReason ?? 'Doğrudan indirilemez'}
          </div>
        )}
      </div>

      {/* İndirme düğmesi — büyük ve görünür */}
      <button
        className={styles.dlBtn}
        onClick={handleDownload}
        disabled={downloading}
        title={
          true
            ? 'Kalite ve biçim seç'
            : (item.notDownloadableReason ?? 'Doğrudan indirilemez')
        }
        aria-label="İndir"
      >
        {downloading ? (
          <span className={styles.dlSpinner} />
        ) : (
          <span>⬇</span>
        )}
      </button>
    </div>
  );
}
