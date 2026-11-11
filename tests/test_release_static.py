from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def test_manifest_brand_and_version():
    manifest=(ROOT/'prism-extension/src/manifest.ts').read_text(encoding='utf-8')
    assert "Kapcatch" in manifest
    assert "version: '0.4.0'" in manifest
    assert (ROOT/'prism-extension/public/icons/icon128.png').is_file()

def test_native_protocol_kept_for_existing_windows_installations():
    text=(ROOT/'native-messaging/native_host.py').read_text(encoding='utf-8')
    assert "'com.prism.manager'" in (ROOT/'prism-extension/src/background/nativeMessenger.ts').read_text(encoding='utf-8')
    assert "kind == 'formats'" in text
    assert "'output_format': media.get('output_format', 'mp4')" in text

def test_audio_and_quality_path():
    chooser=(ROOT/'prism-extension/src/popup/components/QualityPicker.tsx').read_text(encoding='utf-8')
    motor=(ROOT/'prism-engine/core/media_engine.py').read_text(encoding='utf-8')
    assert "'GET_MEDIA_FORMATS'" in chooser
    assert "'mp3'" in chooser and "'m4a'" in chooser
    assert "libmp3lame" in motor and "run_ffmpeg" in motor
    assert "height={max_height}" in motor

def test_progress_path_is_real_not_simulated():
    proc=(ROOT/'prism-engine/core/process_manager.py').read_text(encoding='utf-8')
    assert "'--progress-template'" in proc
    assert "'PRISM_PROGRESS:'" in proc
    assert "progress_callback({'phase':phase" in proc


