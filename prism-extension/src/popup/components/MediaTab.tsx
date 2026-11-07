/**
 * Medya sekmesi — video, ses ve görselleri listeler.
 */

import React, { useState, useMemo } from 'react';
import type { MediaItem, UserSettings } from '../../shared/types';
import { MediaRow } from './MediaRow';
import { ImageGallery } from './ImageGallery';
import styles from '../styles/MediaTab.module.css';

interface MediaTabProps {
  items: MediaItem[];
  scanning: boolean;
  settings: UserSettings;
  onDownload: (item: MediaItem) => void;
}

type FilterType = 'all' | 'video' | 'shorts' | 'audio' | 'image';

export function MediaTab({
  items,
  scanning,
  settings,
  onDownload,
}: MediaTabProps): React.ReactElement {
  const [filter, setFilter] = useState<FilterType>('all');

  const videos = useMemo(() => items.filter((i) => i.type === 'video' && !i.isShort), [items]);
  const shorts = useMemo(() => items.filter(i => i.type==='video' && i.isShort), [items]);
  const audios = useMemo(() => items.filter((i) => i.type === 'audio'), [items]);
  const images = useMemo(() => {
    let imgs = items.filter((i) => i.type === 'image');
    if (settings.filterDecorative) {
      imgs = imgs.filter(
        (i) =>
          (!i.width || i.width >= settings.minImageWidth) &&
          (!i.height || i.height >= settings.minImageHeight)
      );
    }
    return imgs;
  }, [items, settings]);

  const filtered = useMemo(() => {
    switch (filter) {
      case 'video': return videos;
      case 'shorts': return shorts;
      case 'audio': return audios;
      case 'image': return images;
      default: return items;
    }
  }, [filter, items, videos, shorts, audios, images]);

  if (scanning && items.length === 0 && filter !== 'image') {
    return (
      <div className={styles.empty}>
        <div className={styles.spinner} />
        <span>Sayfa taranıyor…</span>
      </div>
    );
  }

  if (!scanning && items.length === 0 && filter !== 'image') {
    return (
      <div className={styles.empty}>
        <span className={styles.emptyIcon}>🔍</span>
        <span>Bu sayfada algılanmış medya yok.</span>
        <span className={styles.hint}>Sayfa tamamen yüklendikten sonra yeniden tarayın.</span>
      </div>
    );
  }

  return (
    <div className={styles.container}>
      {/* Filtre çubuğu */}
      <div className={styles.filterBar}>
        {([
          ['all', 'Tümü', items.length],
          ['video', '▶ Video', videos.length],
          ['shorts', 'Shorts', shorts.length],
          ['audio', '♪ Ses', audios.length],
          ['image', '🖼 Görseller', images.length],
        ] as [FilterType, string, number][]).map(([type, label, count]) => (
          <button
            key={type}
            className={`${styles.filterBtn} ${filter === type ? styles.active : ''}`}
            onClick={() => setFilter(type)}
          >
            {label}
            {count > 0 && <span className={styles.count}>{count}</span>}
          </button>
        ))}
      </div>

      {/* Medya listesi */}
      <div className={styles.list}>
        {filter === 'image' ? (
          <ImageGallery images={images} onDownload={onDownload} />
        ) : (
          filtered.map((item) => (
            <MediaRow key={item.id} item={item} onDownload={onDownload} />
          ))
        )}
        {filtered.length === 0 && filter !== 'image' && (
          <div className={styles.filterEmpty}>
            Bu kategoride medya bulunamadı.
          </div>
        )}
      </div>
    </div>
  );
}
