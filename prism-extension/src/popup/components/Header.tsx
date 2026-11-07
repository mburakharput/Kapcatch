import React from 'react';
import styles from '../styles/Header.module.css';

interface HeaderProps {
  scanning: boolean;
  onRescan: () => void;
  mediaCount: number;
  motorConnected?: boolean;
}

export function Header({ scanning, onRescan, mediaCount, motorConnected }: HeaderProps): React.ReactElement {
  return (
    <header className={styles.header}>
      <div className={styles.logo}>
        <img className={styles.logoIcon} src="/icons/icon48.png" alt=""/>
        <span className={styles.logoText}>Kapcatch</span>
      </div>
      <div className={styles.actions}>
        <span className={styles.badge} style={{color:motorConnected?"#34d399":"#fbbf24"}}>{motorConnected?"● Motor bağlı":"○ Motor kontrol"}</span>
        {mediaCount > 0 && (
          <span className={styles.badge}>{mediaCount} medya</span>
        )}
        <button
          className={styles.rescanBtn}
          onClick={onRescan}
          disabled={scanning}
          title="Sayfayı yeniden tara"
          aria-label="Sayfayı yeniden tara"
        >
          <span className={scanning ? styles.spinning : ''}>↻</span>
        </button>
      </div>
    </header>
  );
}
