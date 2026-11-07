/**
 * Tek indirme satırı — ilerleme çubuğu, hız, durum.
 */

import React from 'react';
import type { DownloadTask, DownloadStatus } from '../../shared/types';
import { formatBytes } from '../../shared/utils';
import styles from '../styles/DownloadRow.module.css';

interface DownloadRowProps {
  task: DownloadTask;
}

const STATUS_LABEL: Record<DownloadStatus, string> = {
  idle: 'Bekliyor',
  pending: 'Başlatılıyor',
  in_progress: 'İndiriliyor',
  paused: 'Duraklatıldı',
  completed: 'Tamamlandı',
  failed: 'Başarısız',
  cancelled: 'İptal edildi',
};

const STATUS_ICON: Record<DownloadStatus, string> = {
  idle: '⏳',
  pending: '⏳',
  in_progress: '↓',
  paused: '⏸',
  completed: '✓',
  failed: '✕',
  cancelled: '✕',
};

export function DownloadRow({ task }: DownloadRowProps): React.ReactElement {
  const progress = task.progressPercent != null ? task.progressPercent :
    task.totalBytes > 0
      ? Math.min(100, (task.bytesReceived / task.totalBytes) * 100)
      : -1;

  const isActive = task.status === 'in_progress' || task.status === 'paused' || task.status === 'pending';
  const isComplete = task.status === 'completed';
  const isFailed = task.status === 'failed' || task.status === 'cancelled';

  const handlePauseResume = () => {
    if (task.status === 'in_progress') {
      chrome.runtime.sendMessage({ type: 'PAUSE_DOWNLOAD', payload: task.id });
    } else if (task.status === 'paused') {
      chrome.runtime.sendMessage({ type: 'RESUME_DOWNLOAD', payload: task.id });
    }
  };

  const handleCancel = () => {
    chrome.runtime.sendMessage({ type: 'CANCEL_DOWNLOAD', payload: task.id });
  };

  return (
    <div className={`${styles.row} ${styles[task.status]}`}>
      {/* Durum ikonu */}
      <div
        className={`${styles.statusIcon} ${isComplete ? styles.complete : ''} ${isFailed ? styles.failed : ''}`}
      >
        {STATUS_ICON[task.status]}
      </div>

      {/* Dosya bilgisi */}
      <div className={styles.info}>
        <div className={styles.filename} title={task.filename}>
          {task.filename}
        </div>

        {/* İlerleme çubuğu */}
        {isActive && (
          <div className={styles.progressBar}>
            <div
              className={styles.progressFill}
              style={{ width: progress >= 0 ? `${progress}%` : '0%', opacity: progress >= 0 ? 1 : 0.55 }}
            />
          </div>
        )}

        <div className={styles.details}>
          <span className={`${styles.statusLabel} ${styles['s_' + task.status]}`}>
            {task.phase && isActive ? (({queued:'Kuyrukta',video:'Video indiriliyor',audio:'Ses indiriliyor',downloading:'Video / ses indiriliyor',processing:'Birleştiriliyor / dönüştürülüyor',awaiting_confirmation:'Devam Et onayı bekleniyor'} as Record<string,string>)[task.phase] || task.phase) : STATUS_LABEL[task.status]}
          </span>
          {task.qualityLabel && <span className={styles.bytes}>{task.qualityLabel}</span>}
          {task.bytesReceived > 0 && (
            <span className={styles.bytes}>
              {isComplete ? 'Dosya: ' : 'İndirilen: '}{formatBytes(task.bytesReceived)}
              {!isComplete && task.totalBytes > 0 ? ` / ${formatBytes(task.totalBytes)}` : ''}
            </span>
          )}
          {task.speed && isActive && <span className={styles.bytes}>{task.speed}</span>}
          {task.eta && isActive && <span className={styles.bytes}>Kalan: {task.eta}</span>}
          {progress >= 0 && isActive && task.phase !== 'processing' && (
            <span className={styles.percent}>{progress.toFixed(0)}%</span>
          )}
          {task.error && (
            <span className={styles.error} title={task.error}>
              {task.error.slice(0, 40)}
            </span>
          )}
        </div>
      </div>

      {/* Kontrol düğmeleri */}
      {isActive && (task.chromeDownloadId != null || task.motorTaskId) && (
        <div className={styles.controls}>
          {(task.chromeDownloadId != null || (task.motorTaskId && task.status === 'paused')) && (
            <button
              className={styles.ctrlBtn}
              onClick={handlePauseResume}
              title={task.status === 'paused' ? 'Devam et' : 'Duraklat'}
            >
              {task.status === 'paused' ? '▶' : '⏸'}
            </button>
          )}
          <button
            className={`${styles.ctrlBtn} ${styles.cancelBtn}`}
            onClick={handleCancel}
            title="İptal et"
          >
            ✕
          </button>
        </div>
      )}
    </div>
  );
}
