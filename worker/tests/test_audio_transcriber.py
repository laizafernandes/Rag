import pytest
import os
import tempfile
from worker.app.audio_transcriber import AudioTranscriber
from worker.app.doc_parser import DoclingParser

def test_audio_transcriber_mock():
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        f.write(b"mock audio bytes")
        temp_audio_path = f.name

    try:
        transcriber = AudioTranscriber(api_key="mock-key")
        result = transcriber.transcribe(temp_audio_path)
        assert "Transcrição de Reunião/Gravação:" in result
        assert "Carlos Souza" in result
        assert "Caldeira B4" in result
        assert "NR-13" in result
    finally:
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)

def test_doc_parser_handles_video_mp4():
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
        f.write(b"mock video bytes")
        temp_video_path = f.name

    try:
        parser = DoclingParser()
        result = parser.parse_document(temp_video_path)
        assert "Transcrição" in result
        assert "MP4" in result
    finally:
        if os.path.exists(temp_video_path):
            os.remove(temp_video_path)
