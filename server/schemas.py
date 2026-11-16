"""앱과 서버가 주고받는 데이터 형식 (mobile/src/lib/types.ts 와 똑같이 맞춘다)."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

Verdict = Literal["smishing", "suspicious", "safe"]
Level = Literal["low", "medium", "high"]
Answer = Literal["yes", "no", "unknown"]
InputMethod = Literal["paste", "ocr"]
SenderType = Literal["none", "mobile", "landline", "business", "international", "other"]


# POST /detect — 스미싱 판정 (탐지 모델)
class DetectRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)
    sender: Optional[str] = None


class DetectResponse(BaseModel):
    verdict: Verdict
    score: float = Field(..., ge=0, le=1, description="스미싱일 확률")
    level: Level
    model: str = Field(..., description='판정한 모델 이름. 예: "tfidf-lr", "klue-roberta"')


# 피해 상황 답 6개 (Q1~Q6). '모르겠어요'(unknown)는 '예'로 본다.
# /respond 요청(평평한 필드)과 /explain 의 user_status(객체)가 같은 필드를 쓴다.
class UserStatus(BaseModel):
    clicked_url: Answer = Field(..., description="Q1 의심 문자 링크를 눌렀나요?")
    installed_app: Answer = Field(..., description="Q2 문자나 안내를 따라 앱을 설치했나요? (설치 파일만 받은 경우는 아니요)")
    entered_personal_info: Answer = Field(..., description="Q3 개인정보(이름·주민등록번호·주소·사이트 로그인)를 입력했나요?")
    entered_financial_info: Answer = Field(..., description="Q4 금융정보(계좌·카드·금융 비밀번호·OTP·인증번호)를 입력했나요?")
    lost_money: Answer = Field(..., description="Q5 이체·출금으로 돈이 빠져나갔나요? (소액·카드결제는 Q6)")
    micropayment_damage: Answer = Field(..., description="Q6 모르는 휴대폰 소액결제나 카드 결제가 생겼나요?")


# POST /explain — 위험 이유와 공식 근거 (RAG + LLM)
class ExplainRequest(BaseModel):
    text: str
    verdict: Verdict = Field(..., description="smishing 또는 suspicious. safe 면 앱이 부르지 않는다")
    user_status: Optional[UserStatus] = Field(
        None, description="피해 상황 답 6개. null(질문 전)이면 단계 s0, 객체면 6개 답으로 단계를 계산해 검색")


class Reason(BaseModel):
    title: str
    detail: str
    source_ids: Optional[list[str]] = Field(None, description="이 이유가 기대는 근거(Source.id) 목록")


class Source(BaseModel):
    id: Optional[str] = Field(None, description='근거 구분용. 예: "kisa-2024-03#2" (문서#청크)')
    org: str
    title: str
    url: Optional[str] = None
    excerpt: Optional[str] = Field(None, description="RAG가 찾아온 원문 문단 (고치지 않고 그대로)")
    score: Optional[float] = Field(None, ge=0, le=1, description="검색 유사도")
    published: Optional[str] = Field(None, description="문서 날짜 YYYY-MM-DD")


class ExplainResponse(BaseModel):
    reasons: list[Reason]
    sources: list[Source]


# POST /respond — 피해 상태에 맞는 대응 절차 (수빈님 공식 절차 DB, respond_db.py)
DamageState = UserStatus  # 예전 이름 (코드 호환용)


class Step(BaseModel):
    id: str
    when: Literal["now", "today"]
    title: str
    detail: str
    source: str
    url: Optional[str] = None


class CallButton(BaseModel):
    label: str
    number: str


class RespondResponse(BaseModel):
    situation: list[str]
    steps: list[Step]
    calls: list[CallButton]


# POST /ocr — 캡처 이미지에서 문자 읽기 (multipart/form-data, field: image)
class OcrResponse(BaseModel):
    text: str
    confidence: float
    engine: Optional[str] = None
    sender: Optional[str] = Field(None, description="캡처 위쪽에서 찾은 발신번호 (있으면)")


# POST /collect — 동의한 사용자만. 개인정보를 가린 문자를 서비스 개선용으로 저장
class CollectRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)
    sender_type: SenderType = "none"
    input_method: InputMethod
    verdict: Verdict
    score: float = Field(..., ge=0, le=1)
    model: str = Field(..., max_length=64)
    app_version: Optional[str] = Field(None, max_length=32)


class CollectResponse(BaseModel):
    id: str


# POST /collect/{id}/feedback — "판정이 맞았나요?"
class FeedbackRequest(BaseModel):
    label: Literal["correct", "wrong"]
    user_label: Literal["smishing", "normal"]
