/**
 * İndirmeler sekmesi — aktif ve tamamlanan indirmeler.
 * 
 * Yapı:
 * - "Aktif" sekmesi: pending, in_progress, paused görevler
 * - "Geçmiş" sekmesi: completed, failed, cancelled görevler
 */

import React, { useState } from 'react';
import type { DownloadTask } from '../../shared/types';
import { DownloadRow } from './DownloadRow';
import styles from '../styles/DownloadsTab.module.css';

interface DownloadsTabProps {
  downloads: DownloadTask[];
  history?: DownloadTask[];
}

type View = 'active' | 'history';

export function DownloadsTab({ downloads, history = [] }: DownloadsTabProps): React.ReactElement {
  const [view, setView] = useState<View>('active');

  const active = downloads.filter(
    (d) => d.status === 'in_progress' || d.status === 'pending' || d.status === 'paused'
  );
  const historyItems = history;

  const shown = view === 'active' ? active : historyItems;

  const clearHistory = async () => {
    await new Promise<void>((resolve) => {
      chrome.runtime.sendMessage({ type: 'CLEAR_HISTORY' }, () => resolve());
    });
  };

  return (
    <div className={styles.container}>
      <div className={styles.subTabBar}>
        <button
          className={`${styles.subTab} ${view === 'active' ? styles.active : ''}`}
          onClick={() => setView('active')}
        >
          Aktif {active.length > 0 && <span className={styles.cnt}>{active.length}</span>}
        </button>
        <button
          className={`${styles.subTab} ${view === 'history' ? styles.active : ''}`}
          onClick={() => setView('history')}
        >
          Geçmiş {historyItems.length > 0 && <span className={styles.cnt}>{historyItems.length}</span>}
        </button>
        {view === 'history' && historyItems.length > 0 && (
          <button className={styles.clearBtn} onClick={clearHistory}>
            Temizle
          </button>
        )}
      </div>

      <div className={styles.list}>
        {shown.length === 0 ? (
          <div className={styles.empty}>
            {view === 'active' ? (
              <>
                <span className={styles.emptyIcon}>⬇</span>
                <span>Aktif indirme yok.</span>
              </>
            ) : (
              <>
                <span className={styles.emptyIcon}>🗂</span>
                <span>İndirme geçmişi boş.</span>
              </>
            )}
          </div>
        ) : (
          shown.map((task) => <DownloadRow key={task.id} task={task} />)
        )}
      </div>
    </div>
  );
}
