# server/rag — `/explain` (공식 자료 근거 위험 설명)

담당: 예원 · 브랜치: `yewon`

문자 내용, 판정(`smishing`/`suspicious`), 피해 상황 답(`user_status`)을 받아 **공식 기관 자료를 검색**하고, 그 자료만 근거로 **위험한 이유**를 만들어 돌려줍니다. 대응 절차는 만들지 않습니다 (`/respond` 담당).

## 폴더 구성

| 파일 | 내용 |
| --- | --- |
| `__init__.py` | 서버에서 부르는 함수: `explain()`, `warmup()`, `RagUnavailable` |
| `explainer.py` | 검색 DB·임베딩·Gemini 불러오기, 검색, 생성 (재시도·시간 제한 포함) |
| `stages.py` | `user_status` → 검색 단계(s0~s7) 변환 |
| `prompts.py` | Gemini 프롬프트 |
| `postprocess.py` | 응답 형식 변환, 근거 검증, 대응 문구 제거, 링크·전화번호 판단 |
| `chroma_db/` | 검색 DB (공식 자료 14개 문서, 82개 청크, 단계 라벨 s0~s7) |
| `tests/` | DB·Gemini 없이 도는 규칙 테스트 |

## 설치

RAG 전용 패키지는 `server/requirements/rag.txt` 에 있습니다 (`requirements/ocr.txt` 와 같은 방식).

```bash
cd server
pip install -r requirements/base.txt -r requirements/rag.txt
```

처음 실행할 때 임베딩 모델 `BAAI/bge-m3`(약 2.3GB)를 Hugging Face에서 자동으로 받습니다. 모델 파일은 깃에 올리지 않습니다.

## 환경변수

| 이름 | 필수 | 설명 |
| --- | --- | --- |
| `GOOGLE_API_KEY` | 필수 | Gemini API 키. **깃·코드에 넣지 말고** `.env` 또는 터미널에서 설정. 키는 예원이 개인 메시지로 전달 |
| `SAFEMATE_CHROMA_DIR` | 선택 | 검색 DB 폴더. 기본값 `server/rag/chroma_db` |
| `SAFEMATE_RAG_MODEL` | 선택 | 기본값 `gemini-3.1-flash-lite` |
| `SAFEMATE_RAG_DEADLINE` | 선택 | 한 번 호출에 쓰는 최대 시간(초). 기본값 25 (앱 대기 30초) |

윈도우 PowerShell에서 임시로 설정:
```powershell
$env:GOOGLE_API_KEY = "받은 키"
```

## 서버 연결 (`server/main.py`)

`main.py` 의 `/explain` TODO 자리에 아래만 넣으면 됩니다. 요청·응답 형식은 `schemas.py` 의 `ExplainRequest` / `ExplainResponse` 그대로이고, `user_status`(`UserStatus` 모델)도 그대로 넘기면 됩니다.

```python
from fastapi import HTTPException
from rag import explain as rag_explain, warmup as rag_warmup, RagUnavailable

@app.on_event("startup")
def _rag_startup():
    try:
        rag_warmup()          # bge-m3·DB를 미리 불러와 첫 요청이 느려지지 않게
    except RagUnavailable as e:
        print("RAG 준비 실패:", e)   # 서버는 계속 켜짐. /explain만 503

@app.post("/explain", response_model=ExplainResponse)
def explain_endpoint(req: ExplainRequest):      # async 말고 def (무거운 작업이라 스레드에서 실행)
    try:
        return rag_explain(req.text, req.verdict, req.user_status)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RagUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))
```

## 입력 / 출력

입력
- `text`: 문자 원문
- `verdict`: `smishing` 또는 `suspicious` (`safe`면 호출하지 않음)
- `user_status`: 질문 전 `null`, 질문 후 6개 답 (`yes`/`no`/`unknown`)

출력 (API 문서 5-4)
```json
{
  "reasons": [{"title": "...", "detail": "...", "source_ids": ["kca-smishing-2021-03#1"]}],
  "sources": [{"id": "kca-smishing-2021-03#1", "org": "한국소비자원", "title": "...",
               "url": "...", "excerpt": "원문 그대로", "score": 0.66, "published": "2021-03-09"}]
}
```
- 모든 `reasons[].source_ids` 는 `sources[].id` 에 있습니다.
- 근거를 찾지 못하거나 위험 신호가 없는 `suspicious` 문자면 `reasons`, `sources` 모두 빈 배열입니다.

오류
- 422: `verdict`가 `safe`이거나 `text`가 비어 있음 (스키마상 `safe`도 받을 수 있어서 함수에서 막음)
- 503: API 키 없음, 검색 DB 없음, Gemini가 시간 안에 응답하지 않음

## 처리 순서

1. `user_status` → 검색 단계 (질문 전 s0 / 모두 아니오 s0·s1 / 예·모르겠어요인 질문의 단계 추가)
2. Gemini로 문자 유형·요구 행동 분석, 링크·전화번호 포함 여부는 정규식으로 확정 (분석이 실패해도 계속 진행)
3. 검색: 질문 전 s0에서 5개 / 질문 후 s0에서 2개 + 사용자 피해 단계에서 3개
4. Gemini로 위험 이유 생성 (근거 자료 번호 포함, JSON)
5. 후처리: 없는 근거 번호 제거, 근거 없는 이유 제거, 대응 안내 문장 제거, 문자에 링크가 없는데(사용자도 링크를 눌렀다고 답하지 않음) 링크를 이유로 쓴 것 제거
6. `suspicious`인데 링크·전화번호·요구 행동이 있는 문자가 빈 배열이면 한 번만 다시 생성

Gemini를 한 번 호출에 2번(6번 재생성 시 3번) 부릅니다. 429·503이 나면 남은 시간 안에서 재시도합니다.
호출마다 `SAFEMATE_RAG_DEADLINE`까지 남은 시간만큼만 기다리고, 생성에 쓸 시간이 부족하면 유형 분석을 건너뛰고 정규식 결과만 씁니다.

## 테스트

```bash
cd server
python -m pytest -q
```
`rag/tests` 는 DB·Gemini·인터넷 없이 단계 변환(729개 조합), 링크·전화번호 판단, 대응 문구 제거, 응답 형식, 링크 지어냄 제거, suspicious 빈 배열 재생성, 시간 제한을 확인합니다.

## 평가 (2차, 11/13)

테스트 케이스 33개 기준: 문자 유형 정확도 97.0%, 링크 판단 100%, 검색 Hit@5 100%(질문 전·후), Recall@5 0.745, MRR 0.813, 근거 없는 숫자 0, 대응 문구 혼입 0%, 응답 시간 중앙값 약 4초.
