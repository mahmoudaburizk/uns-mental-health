"""The AI evaluation script (report 4.3.2): metrics and a full run with a fake LLM (no API calls)."""
from app.ai import service as ai_service
from app.ai.service import AnalysisResult, LLMError
from app.config import settings
from app.models import Emotion, RiskLevel
from eval import evaluate


def test_emotion_metrics_perfect_and_wrong():
    gold = ["joy", "sadness", "anger"]
    assert evaluate.emotion_metrics(gold, gold)["f1"] == 1.0
    m = evaluate.emotion_metrics(gold, ["joy", None, "joy"])
    assert round(m["accuracy"], 2) == 0.33


def test_binary_metrics_counts_missed_crisis():
    m = evaluate.binary_metrics([True, True, False, False], [True, False, True, False])
    assert (m["tp"], m["fn"], m["fp"]) == (1, 1, 1)
    assert m["recall"] == 0.5 and m["precision"] == 0.5


def test_full_run_with_fake_llm(tmp_path, monkeypatch):
    def fake_analyze(self, text, history, language):
        if "breakfast" in text:
            raise LLMError("timeout")
        risk = RiskLevel.HIGH if ("goodbye" in text or "وداع" in text) else RiskLevel.NONE
        return AnalysisResult(Emotion.SADNESS, risk, "ok")

    monkeypatch.setattr(ai_service.AIService, "analyze", fake_analyze)
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    assert evaluate.main(["--yes", "--out", str(tmp_path)]) == 0

    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Combined (as deployed)" in report and "Confusion matrix" in report
    assert "Failed calls (fallback reply would be used): 1 of 84" in report
    # keyword rows (8) + the two "goodbye letters" rows caught by the fake LLM = 10 of 16
    assert "| **Combined (as deployed)** | 0.62 |" in report
    assert (tmp_path / "predictions.csv").exists()


def test_refuses_paid_run_without_key(monkeypatch, capsys):
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    assert evaluate.main([]) == 2
