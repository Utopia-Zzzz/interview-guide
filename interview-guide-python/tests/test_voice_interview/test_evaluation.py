"""Voice interview evaluation unit tests."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.modules.voice_interview.schemas import (
    CreateSessionRequest, EvaluationStatusResponse, VoiceEvaluationDetail, VoiceAnswerDetail,
)
from app.modules.voice_interview.models import (
    VoiceInterviewSessionEntity, VoiceInterviewMessageEntity, VoiceInterviewEvaluationEntity,
)
from app.modules.voice_interview.service import VoiceInterviewService


class TestVoiceInterviewServiceEvaluation:
    """测试语音面试评估服务逻辑。"""

    @pytest.fixture
    def service(self):
        return VoiceInterviewService()

    @pytest.fixture
    def mock_db(self):
        return AsyncMock()

    @pytest.fixture
    def sample_session(self):
        return VoiceInterviewSessionEntity(
            id=1,
            session_id="test-uuid-123",
            role_type="TECH",
            status="IN_PROGRESS",
            current_phase="TECH",
            evaluate_status="PENDING",
            difficulty="MEDIUM",
        )

    @pytest.mark.asyncio
    async def test_get_evaluation_returns_pending_when_no_session(self, service, mock_db):
        with patch("app.modules.voice_interview.service.find_by_session_id", new=AsyncMock(return_value=None)):
            result = await service.get_evaluation(mock_db, "nonexistent")
            assert result.evaluateStatus == "PENDING"
            assert result.evaluation is None

    @pytest.mark.asyncio
    async def test_get_evaluation_returns_completed_with_detail(self, service, mock_db, sample_session):
        import json
        sample_session.evaluate_status = "COMPLETED"

        eval_entity = VoiceInterviewEvaluationEntity(
            id=1,
            session_id=1,
            overall_score=85,
            overall_feedback="表现良好",
            question_evaluations_json=json.dumps([
                {"question": "Q1", "category": "TECH", "userAnswer": "A1",
                 "score": 85, "feedback": "good", "referenceAnswer": "ref1"}
            ]),
            strengths_json=json.dumps(["技术扎实"]),
            improvements_json=json.dumps(["表达需改进"]),
        )

        with patch("app.modules.voice_interview.service.find_by_session_id", new=AsyncMock(return_value=sample_session)):
            with patch("app.modules.voice_interview.service.find_evaluation_by_session_db_id", new=AsyncMock(return_value=eval_entity)):
                result = await service.get_evaluation(mock_db, "test-uuid-123")
                assert result.evaluateStatus == "COMPLETED"
                assert result.evaluation is not None
                assert result.evaluation.overallScore == 85
                assert result.evaluation.totalQuestions == 1
                assert len(result.evaluation.strengths) == 1
                assert len(result.evaluation.answers) == 1
                assert result.evaluation.answers[0].score == 85

    @pytest.mark.asyncio
    async def test_get_evaluation_returns_pending_status(self, service, mock_db, sample_session):
        sample_session.evaluate_status = "PENDING"
        with patch("app.modules.voice_interview.service.find_by_session_id", new=AsyncMock(return_value=sample_session)):
            result = await service.get_evaluation(mock_db, "test-uuid-123")
            assert result.evaluateStatus == "PENDING"
            assert result.evaluation is None

    @pytest.mark.asyncio
    async def test_get_evaluation_returns_error_when_failed(self, service, mock_db, sample_session):
        sample_session.evaluate_status = "FAILED"
        sample_session.evaluate_error = "评估超时"
        with patch("app.modules.voice_interview.service.find_by_session_id", new=AsyncMock(return_value=sample_session)):
            result = await service.get_evaluation(mock_db, "test-uuid-123")
            assert result.evaluateStatus == "FAILED"
            assert result.evaluateError == "评估超时"
            assert result.evaluation is None
