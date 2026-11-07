/**
 * Ayarlar sekmesi.
 */

import React, { useState } from 'react';
import type { UserSettings } from '../../shared/types';
import styles from '../styles/SettingsTab.module.css';

interface SettingsTabProps {
  settings: UserSettings;
  onSave: (settings: Partial<UserSettings>) => void;
}

export function SettingsTab({ settings, onSave }: SettingsTabProps): React.ReactElement {
  const [local, setLocal] = useState<UserSettings>(settings);
  const [saved, setSaved] = useState(false);

  const update = <K extends keyof UserSettings>(key: K, value: UserSettings[K]) => {
    setLocal((prev) => ({ ...prev, [key]: value }));
    setSaved(false);
  };

  const save = () => {
    onSave({
      theme: local.theme,
      minImageWidth: local.minImageWidth,
      minImageHeight: local.minImageHeight,
      filterDecorative: local.filterDecorative,
      deduplicateImages: local.deduplicateImages,
      showNotifications: local.showNotifications,
    });
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className={styles.container}>
      <div className={styles.section}>
        <div className={styles.sectionTitle}>Görünüm</div>

        <label className={styles.field}>
          <span className={styles.label}>Tema</span>
          <select
            value={local.theme}
            onChange={(e) => update('theme', e.target.value as UserSettings['theme'])}
          >
            <option value="system">Sistem varsayılanı</option>
            <option value="light">Açık</option>
            <option value="dark">Koyu</option>
          </select>
        </label>
      </div>

      <div className={styles.section}>
        <div className={styles.sectionTitle}>Görseller</div>

        <label className={styles.field}>
          <span className={styles.label}>Minimum genişlik (px)</span>
          <input
            type="number"
            min={0}
            max={4096}
            value={local.minImageWidth}
            onChange={(e) => update('minImageWidth', parseInt(e.target.value, 10) || 0)}
            className={styles.numInput}
          />
        </label>

        <label className={styles.field}>
          <span className={styles.label}>Minimum yükseklik (px)</span>
          <input
            type="number"
            min={0}
            max={4096}
            value={local.minImageHeight}
            onChange={(e) => update('minImageHeight', parseInt(e.target.value, 10) || 0)}
            className={styles.numInput}
          />
        </label>

        <label className={styles.fieldCheck}>
          <input
            type="checkbox"
            checked={local.filterDecorative}
            onChange={(e) => update('filterDecorative', e.target.checked)}
          />
          <span>Küçük ve dekoratif görselleri filtrele</span>
        </label>

        <label className={styles.fieldCheck}>
          <input
            type="checkbox"
            checked={local.deduplicateImages}
            onChange={(e) => update('deduplicateImages', e.target.checked)}
          />
          <span>Yinelenen görselleri gizle</span>
        </label>
      </div>

      <div className={styles.section}>
        <div className={styles.sectionTitle}>Bildirimler</div>
        <label className={styles.fieldCheck}>
          <input
            type="checkbox"
            checked={local.showNotifications}
            onChange={(e) => update('showNotifications', e.target.checked)}
          />
          <span>İndirme tamamlandığında bildirim göster</span>
        </label>
      </div>

      <div className={styles.footer}>
        <button className={styles.saveBtn} onClick={save}>
          {saved ? '✓ Kaydedildi' : 'Kaydet'}
        </button>
      </div>

      <div className={styles.version}>
        Kapcatch 0.3.0
      </div>
    </div>
  );
}
