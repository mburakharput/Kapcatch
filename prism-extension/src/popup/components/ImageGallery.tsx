/**
 * Görsel galerisi — küçük resimler, çoklu seçim, toplu indirme.
 */

import React, { useState, useCallback } from 'react';
import type { MediaItem } from '../../shared/types';
import { MediaPreview } from './MediaPreview';
import styles from '../styles/ImageGallery.module.css';

interface ImageGalleryProps {
  images: MediaItem[];
  onDownload: (item: MediaItem) => void;
}

export function ImageGallery({ images, onDownload }: ImageGalleryProps): React.ReactElement {
  const [selected, setSelected] = useState<Map<string,MediaItem>>(new Map());
  const [archiveError,setArchiveError] = useState('');
  const [bulkDownloading, setBulkDownloading] = useState(false);

  const toggleSelect = useCallback((image: MediaItem) => {
    setSelected((prev) => {
      const next = new Map(prev);
      if (next.has(image.id)) next.delete(image.id);
      else next.set(image.id,image);
      return next;
    });
  }, []);

  const selectAll = () =>
    setSelected(new Map([...selected,...images.filter((i) => i.downloadable).map((i): [string,MediaItem] => [i.id,i])]));
  const clearAll = () => setSelected(new Map());

  const downloadSelected = async () => {
    if (bulkDownloading) return;
    setBulkDownloading(true);
    try {
      setArchiveError('');
      const toDownload = Array.from(selected.values()).filter(item=>item.downloadable);
      const response = await chrome.runtime.sendMessage({
        type:'ARCHIVE_IMAGES',payload:{images:toDownload,userConfirmed:true},
      });
      if (response?.error || response?.task?.status!=='completed') {
        throw new Error(response?.error || response?.task?.error || 'ZIP hazırlanamadı');
      }
      clearAll();
    } catch(error) {
      setArchiveError(error instanceof Error ? error.message : String(error));
    } finally {
      setBulkDownloading(false);
    }
  };

  const displayedImages=[...images,...Array.from(selected.values()).filter(
    chosen=>!images.some(image=>image.id===chosen.id)
  )];
  if (displayedImages.length === 0) {
    return (
      <div className={styles.empty}>Bu kategoride görsel bulunamadı.</div>
    );
  }

  const downloadableCount = images.filter((i) => i.downloadable).length;

  return (
    <div className={styles.container}>
      <p>Gönderi ve flood görsellerini işaretleyin. Kaydırdıkça liste güncellenir; işaretlediğiniz görseller korunur.</p>
      {archiveError && <p role="alert">{archiveError}</p>}
      {/* Araç çubuğu */}
      <div className={styles.toolbar}>
        <span className={styles.selCount}>
          {selected.size > 0 ? `${selected.size} seçili` : `${images.length} görsel`}
        </span>
        <div className={styles.toolbarActions}>
          <button className={styles.toolBtn} onClick={selectAll} disabled={bulkDownloading}>
            Tümünü seç ({downloadableCount})
          </button>
          {selected.size > 0 && (
            <>
              <button className={styles.toolBtn} onClick={clearAll} disabled={bulkDownloading}>
                Temizle
              </button>
              <button
                className={styles.downloadAllBtn}
                onClick={downloadSelected}
                disabled={bulkDownloading}
              >
                {bulkDownloading ? 'ZIP hazırlanıyor…' : `↓ ${selected.size} görseli ZIP indir`}
              </button>
            </>
          )}
        </div>
      </div>

      {/* Izgara */}
      <div className={styles.grid}>
        {displayedImages.map((img) => {
          const isSelected = selected.has(img.id);
          return (
            <div
              key={img.id}
              className={`${styles.cell} ${isSelected ? styles.selected : ''} ${!img.downloadable ? styles.disabled : ''}`}
              onClick={() => img.downloadable && toggleSelect(img)}
              title={img.label || img.pageTitle || img.filename}
              role="checkbox"
              aria-checked={isSelected}
              tabIndex={0}
              onKeyDown={(e) => {if((e.key === ' ' || e.key==='Enter') && img.downloadable){e.preventDefault();toggleSelect(img);}}}
            >
              <MediaPreview item={img} imageClass={styles.img} fallbackClass={styles.noThumb} />
              <span className={styles.caption}>{img.label || img.pageTitle || img.filename}</span>
              {isSelected && (
                <div className={styles.checkOverlay}>✓</div>
              )}
              {img.width && img.height && (
                <div className={styles.dimBadge}>
                  {img.width}×{img.height}
                </div>
              )}
              {/* Tek indirme butonu */}
              {img.downloadable && !isSelected && (
                <button
                  className={styles.quickDl}
                  onClick={(e) => {
                    e.stopPropagation();
                    onDownload(img);
                  }}
                  title="İndir"
                >
                  ↓
                </button>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
