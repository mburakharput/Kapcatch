"""Offline layout guards for the Windows downloads page."""
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / 'desktop' / 'kapcatch_qt.py').read_text(encoding='utf-8')
PAGE = SOURCE.split('    def make_downloads(self):', 1)[1].split('    def make_history(self):', 1)[0]


def test_http_direct_download_has_separate_card():
    assert "card('İndirme kuyruğu')" in PAGE
    assert "card('Doğrudan dosya indirme')" in PAGE
    assert 'http_layout.addWidget(self.http_url)' in PAGE


def test_queue_empty_state_and_bounded_height():
    assert 'self.empty_downloads = label(' in PAGE
    assert 'self.active_list.setVisible(False)' in PAGE
    assert 'self.active_list.setFixedHeight(min(360, max(152, active_count * 144 + 8)))' in PAGE
    assert 'self.update_queue_layout(active)' in SOURCE


def test_spinner_and_controls_are_accessible():
    assert 'self.http_connections = QComboBox()' in PAGE
    assert "for count in (1, 2, 4, 8):" in PAGE
    assert 'self.http_connections.setMinimumWidth(145)' in PAGE
    assert "'http_connections': self.http_connections.currentData()" in SOURCE
    assert 'self.http_connections.setMinimumHeight(40)' in PAGE
    assert 'controls.addLayout(first_row)' in PAGE
    assert 'controls.addLayout(second_row)' in PAGE
    assert 'self.pause_http_button.setEnabled(' in PAGE


def test_existing_queue_operations_remain_wired():
    for handler in ('self.resume_interrupted', 'self.cancel', 'self.pause_http',
                    "self.move_pending('up')", "self.move_pending('down')",
                    'self.download_http_file'):
        assert handler in PAGE


def test_queue_progress_is_only_drawn_inside_each_task_card():
    # A former queue-level bar duplicated the selected card's progress below the list.
    assert 'self.progress = QProgressBar()' not in PAGE
    assert 'layout.addWidget(self.progress)' not in PAGE
    assert 'self.progress.setVisible(has_tasks)' not in PAGE
    assert 'self.progress.setValue(first_progress)' not in SOURCE
    card = (Path(__file__).resolve().parents[1] / 'desktop' / 'task_cards.py').read_text(encoding='utf-8')
    assert 'if show_progress:' in card
    assert 'bar = QProgressBar()' in card
    assert 'layout.addWidget(bar)' in card


# Completed-result persistence, card layout, and selected-item rendering.

def test_terminal_tasks_remain_visible_on_downloads_page():
    assert 'self.recent_results = QListWidget()' in SOURCE
    assert "self.recent_results.setItemWidget(recent_entry, TaskCard(task, show_progress=False))" in SOURCE
    assert "self.recent_results_title.setVisible(recent_count > 0)" in SOURCE
    assert 'recent_terminal[-8:]' in SOURCE
    assert "self.empty_downloads.setVisible(not has_tasks and self.recent_results.count() == 0)" in SOURCE

def test_queue_and_history_no_underlying_painted_url():
    assert "entry = QListWidgetItem('')" in SOURCE
    assert 'entry.setData(Qt.ItemDataRole.UserRole, task)' in SOURCE
    assert 'target.setItemWidget(entry, TaskCard(task, show_progress=not terminal))' in SOURCE

def test_card_text_respects_available_width_and_dpi():
    card_source = (Path(__file__).resolve().parents[1] / 'desktop' / 'task_cards.py').read_text(encoding='utf-8')
    assert 'class ElidedLabel(QLabel)' in card_source
    assert 'QFontMetrics(self.font()).elidedText(' in card_source
    assert 'title = ElidedLabel(info["title"])' in card_source
    assert 'detail = ElidedLabel(info["detail"])' in card_source

def test_active_transfer_card_has_enough_height_to_show_progress():
    assert 'entry.setSizeHint(QSize(0, 104 if terminal else 136))' in SOURCE
    assert 'recent_entry.setSizeHint(QSize(0, 104))' in SOURCE

def test_selected_queue_has_no_native_focus_rectangle():
    assert 'QListWidget#activeDownloads, QListWidget#recentDownloadResults { outline:0; }' in SOURCE
    assert 'QListWidget#activeDownloads::item:focus' in SOURCE
