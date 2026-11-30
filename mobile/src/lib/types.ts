// 앱과 서버가 주고받는 데이터 형식 (server/schemas.py 와 똑같이 맞춘다)

// suspicious = 점수가 애매해 모델이 판단을 보류한 문자 (앱에서는 "주의 필요")
export type Verdict = "smishing" | "suspicious" | "safe";
export type Level = "low" | "medium" | "high";
export type InputMethod = "paste" | "ocr";

// POST /detect — 스미싱 판정 (탐지 모델)
export interface DetectRequest {
  text: string;
  sender?: string;
}
export interface DetectResponse {
  verdict: Verdict;
  score: number; // 0~1, 스미싱일 확률
  level: Level;
  model: string; // 어떤 모델이 판정했는지 (예: "mock-rule", "tfidf-lr", "klue-roberta")
}

// POST /explain — 위험 이유와 공식 근거 (RAG + LLM)
export interface ExplainRequest {
  text: string;
  verdict: Verdict; // smishing 또는 suspicious (safe 면 부르지 않는다)
  user_status?: UserStatus | null; // 질문 전엔 null(단계 s0), 질문 뒤엔 6개 답을 담아 다시 부른다
}
export interface Reason {
  title: string;
  detail: string;
  source_ids?: string[]; // 이 이유가 기대는 근거(Source.id) 목록
}
export interface Source {
  id?: string; // 근거 구분용 (예: "kisa-2024-03#2")
  org: string; // 발행 기관
  title: string; // 문서 제목
  url?: string; // 원문 주소
  excerpt?: string; // RAG가 찾아온 원문 문단 (그대로)
  score?: number; // 검색 점수 0~1 (앱에는 숫자 대신 검색 순위로 보여 준다)
  published?: string; // 문서 날짜 (YYYY-MM-DD)
}
export interface ExplainResponse {
  reasons: Reason[];
  sources: Source[];
}

// POST /respond — 피해 상태에 맞는 대응 절차 (수빈님 공식 절차 DB에서 선택)
export type Answer = "yes" | "no" | "unknown";
// 피해 상황 답 6개 (Q1~Q6). '모르겠어요'(unknown)는 '예'로 본다.
// /respond 요청과 /explain 의 user_status 가 같은 필드를 쓴다 (팀 문서 4-3).
export interface UserStatus {
  // 질문 문구는 response_procedures.json 의 input.fields 와 같다
  clicked_url: Answer; // Q1 의심 문자 링크를 눌렀나요?
  installed_app: Answer; // Q2 문자나 안내를 따라 앱을 설치했나요? (설치 파일만 받은 경우는 아니요)
  entered_personal_info: Answer; // Q3 개인정보(이름·주민등록번호·주소·사이트 로그인)를 입력했나요?
  entered_financial_info: Answer; // Q4 금융정보(계좌·카드·금융 비밀번호·OTP·인증번호)를 입력했나요?
  lost_money: Answer; // Q5 이체·출금으로 돈이 빠져나갔나요? (소액·카드결제는 Q6)
  micropayment_damage: Answer; // Q6 모르는 휴대폰 소액결제나 카드 결제가 생겼나요? (절차 DB v0.3)
}
export type DamageState = UserStatus; // 예전 이름 (코드 호환용)

export interface Step {
  id: string;
  when: "now" | "today";
  title: string;
  detail: string;
  source: string;
  url?: string; // 절차를 실행하는 공식 페이지 (있으면 화면에 버튼으로 보여 준다)
}
export interface CallButton {
  label: string;
  number: string;
}
export interface RespondResponse {
  situation: string[];
  steps: Step[];
  calls: CallButton[];
}

// POST /ocr — 캡처 이미지에서 문자 읽기 (multipart/form-data, field: image)
export interface OcrResponse {
  text: string;
  confidence: number;
  engine?: string; // "easyocr" | "google" | "mock"
  sender?: string; // 캡처 위쪽에서 찾은 발신번호 (있으면)
}

// POST /collect — 사용자가 동의한 경우에만, 개인정보를 가린 문자를 서비스 개선용으로 저장
export interface CollectRequest {
  text: string; // 앱에서 한 번 가린 뒤 보낸다 (서버도 한 번 더 가린다)
  sender_type: SenderType; // 발신번호 자체는 보내지 않는다
  input_method: InputMethod;
  verdict: Verdict;
  score: number;
  model: string;
  app_version?: string;
}
export interface CollectResponse {
  id: string;
}
export type SenderType = "none" | "mobile" | "landline" | "business" | "international" | "other";

// POST /collect/{id}/feedback — "판정이 맞았나요?" 응답
export type FeedbackLabel = "correct" | "wrong";
export type UserLabel = "smishing" | "normal"; // 사용자가 말해 준 실제 정답
export interface FeedbackRequest {
  label: FeedbackLabel;
  user_label: UserLabel;
}
