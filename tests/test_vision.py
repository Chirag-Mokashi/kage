"""Tests for kage.vision — subprocess-isolated Vision OCR caller (Cycle 43 Slice B)."""
import sys
from unittest.mock import patch, MagicMock


def test_ocr_window_quartz_exception_returns_empty():
    mock_quartz = MagicMock()
    mock_quartz.CGWindowListCopyWindowInfo.side_effect = Exception("fail")
    with patch.dict(sys.modules, {"Quartz": mock_quartz, "Quartz.CoreGraphics": mock_quartz}):
        from kage.vision import ocr_window
        result = ocr_window(42)
    assert result == ""


def test_ocr_window_no_matching_pid_returns_empty():
    mock_quartz = MagicMock()
    window_dict = {
        mock_quartz.kCGWindowOwnerPID: 999,
        mock_quartz.kCGWindowLayer: 0,
        "kCGWindowBounds": {},
        mock_quartz.kCGWindowNumber: 1,
    }
    mock_quartz.CGWindowListCopyWindowInfo.return_value = [window_dict]
    with patch.dict(sys.modules, {"Quartz": mock_quartz, "Quartz.CoreGraphics": mock_quartz}):
        from kage.vision import ocr_window
        result = ocr_window(42)
    assert result == ""


def test_ocr_window_screencapture_failure_returns_empty():
    mock_quartz = MagicMock()
    window_dict = {
        mock_quartz.kCGWindowOwnerPID: 42,
        mock_quartz.kCGWindowLayer: 0,
        "kCGWindowBounds": {"Width": 100, "Height": 100},
        mock_quartz.kCGWindowNumber: 5,
    }
    mock_quartz.CGWindowListCopyWindowInfo.return_value = [window_dict]
    with patch.dict(sys.modules, {"Quartz": mock_quartz, "Quartz.CoreGraphics": mock_quartz}):
        from kage.vision import ocr_window
        with patch("kage.vision.subprocess.run", return_value=MagicMock(returncode=1)):
            with patch("kage.vision.tempfile.NamedTemporaryFile", return_value=MagicMock(name="/tmp/test.png", close=MagicMock())):
                result = ocr_window(42)
    assert result == ""


def test_ocr_window_ocr_subprocess_returns_text():
    mock_quartz = MagicMock()
    window_dict = {
        mock_quartz.kCGWindowOwnerPID: 42,
        mock_quartz.kCGWindowLayer: 0,
        "kCGWindowBounds": {"Width": 100, "Height": 100},
        mock_quartz.kCGWindowNumber: 5,
    }
    mock_quartz.CGWindowListCopyWindowInfo.return_value = [window_dict]
    with patch.dict(sys.modules, {"Quartz": mock_quartz, "Quartz.CoreGraphics": mock_quartz}):
        from kage.vision import ocr_window
        with patch("kage.vision.tempfile.NamedTemporaryFile", return_value=MagicMock(name="/tmp/test.png", close=MagicMock())):
            with patch("kage.vision.subprocess.run", side_effect=[MagicMock(returncode=0), MagicMock(returncode=0, stdout=b"Hello\nWorld\n")]):
                with patch("kage.vision.Path", return_value=MagicMock(exists=MagicMock(return_value=True))):
                    with patch("kage.vision.os.unlink", MagicMock()):
                        result = ocr_window(42)
    assert result == "Hello\nWorld"
