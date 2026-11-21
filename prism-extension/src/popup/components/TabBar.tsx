import React from 'react';
import { PlatformIcon } from './PlatformIcon';
import styles from '../styles/TabBar.module.css';

type Tab = 'media' | 'downloads' | 'tools' | 'settings';

interface TabBarProps {
  activeTab: Tab;
  onTabChange: (tab: Tab) => void;
  activeDownloadCount: number;
  mediaCount: number;
  pageUrl?: string;
}

const TABS: { id: Tab; label: string; icon: string }[] = [
  { id: 'media', label: 'Medya', icon: '▤' },
  { id: 'downloads', label: 'İndirmeler', icon: '↓' },
  { id: 'tools', label: 'Araçlar', icon: '✂' },
  { id: 'settings', label: 'Ayarlar', icon: '⚙' },
];

export function TabBar({
  activeTab,
  onTabChange,
  activeDownloadCount,
  pageUrl,
}: TabBarProps): React.ReactElement {
  return (
    <nav className={styles.tabBar} role="tablist">
      {TABS.map((tab) => (
        <button
          key={tab.id}
          role="tab"
          aria-selected={activeTab === tab.id}
          className={`${styles.tab} ${activeTab === tab.id ? styles.active : ''}`}
          onClick={() => onTabChange(tab.id)}
        >
          <span className={styles.icon}>{tab.id === 'media' ? <PlatformIcon url={pageUrl}/> : tab.icon}</span>
          <span>{tab.label}</span>
          {tab.id === 'downloads' && activeDownloadCount > 0 && (
            <span className={styles.pill}>{activeDownloadCount}</span>
          )}
        </button>
      ))}
    </nav>
  );
}
