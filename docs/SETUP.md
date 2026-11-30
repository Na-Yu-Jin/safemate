# SafeMate 실행 가이드 (React Native + Expo / FastAPI)

의심 문자 입력 → 스미싱 판정·근거 → 피해 상황 확인 → 맞춤형 대응 안내까지 돌아가는 **모바일 앱**과 서버입니다.
윈도우 노트북에서 코드를 실행하고, 아이폰의 **Expo Go** 앱으로 QR을 찍어 진짜 앱처럼 실행합니다. 맥은 필요 없습니다.

- 앱: React Native + Expo SDK 58, Expo Router → `mobile/`
- 서버: FastAPI → `server/`
- 디자인: 피그마 「SafeMate 앱 데모 화면」 (화면 7개, 포인트 컬러 `#0F7B5F`), `design/` 에 SVG 사본
- 로그인: 없음 (문자 확인에 계정이 필요 없고, 받은 문자를 계정과 묶어 저장하지 않기 위해)
- 협업 방법(브랜치·PR·규칙): [README.md](../README.md)

앱만 켜면 **앱 안의 가짜(mock) 응답**으로 전체 흐름이 돌아갑니다 (서버 없이 모든 화면 확인 가능).
서버를 켜고 앱이 서버를 쓰게 하면(3장) 실제 모델(태경)·RAG(예원)·대응 절차 DB(수빈)·OCR(유진)로 동작합니다.

> **API 형식의 원본은 `server/schemas.py`** 이고, 앱의 `mobile/src/lib/types.ts` 및 팀 API 명세와 항상 같아야 합니다.
> 형식을 바꿀 때는 명세 → `schemas.py` → `types.ts` 를 함께 고칩니다.

> 피그마와 코드는 자동으로 연결되지 않습니다. 대신 **코드를 저장하면 아이폰 화면이 1~2초 안에 바로 바뀝니다** (Fast Refresh).

---

## 0. 폴더 구조

```
safemate/
├─ README.md                    협업 규칙
├─ docs/SETUP.md                이 문서
├─ design/                      피그마 화면 SVG
├─ mobile/                      ← 아이폰에서 돌아가는 앱
│  ├─ src/app/                  화면 (파일 하나 = 화면 하나)
│  │  ├─ _layout.tsx            화면 전환(Stack) 설정
│  │  ├─ index.tsx              [탭] 검사 — 01 문자 입력 / 02 캡처 업로드·인식 확인·수정
│  │  ├─ history.tsx            [탭] 기록 — 이 휴대폰에만 저장된 확인 기록
│  │  ├─ help.tsx               [탭] 도움받기 — 112·118·1332, 확인·차단 서비스
│  │  ├─ analyzing.tsx          03 분석 중 (+ 오류·다시 시도)
│  │  ├─ result.tsx             04·05 판정 결과 (+ "이 판정이 맞았나요?")
│  │  ├─ source.tsx             근거 자세히 보기 (RAG가 찾은 원문 문단)
│  │  ├─ check.tsx              06 피해 상황 확인 (질문 6개)
│  │  ├─ guide.tsx              07 맞춤형 대응 안내
│  │  └─ settings.tsx           앱 정보 · 서비스 개선 참여(데이터 동의) · 기록 지우기
│  ├─ src/components/ui.tsx     TopBar, Button, 하단 탭, 오류 화면 등 공용 UI
│  ├─ src/lib/theme.ts          색 (피그마와 같은 값)
│  ├─ src/lib/types.ts          앱↔서버 데이터 형식 (schemas.py 와 같음)
│  ├─ src/lib/api.ts            서버 호출 (mock ↔ FastAPI 전환, 시간 초과·오류 처리)
│  ├─ src/lib/mock.ts           가짜 판정·설명 + 대응 절차 (서버와 같은 규칙, 아래 DB 사본 사용)
│  ├─ src/lib/response_procedures.json  대응 절차 DB 사본 (server/respond/data 와 같은 파일)
│  ├─ src/lib/mask.ts           개인정보 가리기 (server/common/privacy.py 와 같은 규칙)
│  ├─ src/lib/storage.ts        기기 안 저장 (기록, 참여 동의 여부)
│  └─ app.json                  앱 이름, 아이콘, 사진 접근 권한 문구
├─ model/                       탐지 모델 (태경): best_model_seed42/ (Git LFS 442MB) · predict.py · requirements.txt
└─ server/                      ← FastAPI (기능 하나 = 폴더 하나)
   ├─ main.py                   서버 입구 — 각 폴더의 기능을 연결만 함 (유진)
   ├─ schemas.py                앱과 주고받는 데이터 모양 (API 형식의 원본)
   ├─ ocr/                      /ocr     캡처 → 글자 (유진)            engine.py · cleanup.py · eval/ · README.md
   ├─ detect/                   /detect  스미싱 판정 (태경 모델 연결)  detector.py · preprocess.py · eval/ · README.md
   ├─ rag/                      /explain 근거 설명 (예원)             explainer.py … · chroma_db/ · README.md
   ├─ respond/                  /respond 대응 절차 (수빈)             responder.py · data/ · eval/ · README.md
   ├─ common/                   공용: privacy.py 개인정보 가리기 · db.py 수집 DB · mock_logic.py 예시 응답
   ├─ requirements/             설치 목록: base · dev · ocr · model · rag · all(전부)
   ├─ data/                     수집 DB collected.db 가 생기는 곳 (GitHub 에 안 올라감)
   └─ tests/                    pytest (python -m pytest -q)
```

---

## 1. 처음 한 번만: 설치

### 1-1. 노트북: Node.js
1. https://nodejs.org 에서 **LTS** 버전을 설치합니다 (설치 화면은 기본값으로 '다음').
2. **새로** 연 터미널(PowerShell)에서 확인합니다.
   ```powershell
   node -v    # v22.13 이상이면 OK (v24도 OK)
   ```

### 1-2. 코드 받기
Git 설치와 저장소 clone, 내 브랜치로 옮기기는 [README.md](../README.md) 1번을 따라 합니다.
- 저장소는 **짧고 OneDrive 밖인 경로**에 받으세요. OneDrive 안에서는 `node_modules` 동기화 때문에 느려지거나 오류가 납니다.
- VS Code에서 `파일 → 폴더 열기`로 받은 `safemate` 폴더를 열고, `터미널 → 새 터미널`로 PowerShell을 엽니다.

### 1-3. 아이폰: Expo Go
App Store에서 **Expo Go** 를 설치합니다. 로그인은 안 해도 됩니다. (안드로이드는 Play 스토어의 Expo Go, 앱 안의 QR 스캔 사용)

---

## 2. 아이폰에서 실행

1. 노트북과 아이폰을 **같은 와이파이**에 연결합니다.
2. 터미널에서 (safemate 폴더 기준):
   ```powershell
   cd mobile
   npm install          # 처음 한 번 (2~3분). package.json 이 바뀌었을 때도 다시 실행
   npx expo start
   ```
3. 터미널에 **QR 코드**가 뜹니다. 아이폰 **기본 카메라 앱**으로 QR을 찍고, 뜨는 알림을 누르면 Expo Go에서 앱이 열립니다.
4. 처음 실행할 때 윈도우에 **"Windows 보안 경고 – Node.js"** 창이 뜨면 **개인 네트워크에 체크 → 액세스 허용**.
5. 아이폰에서 사진을 처음 고를 때 '사진 접근' 허용 창이 뜨면 허용합니다.

끄려면 터미널에서 `Ctrl + C`.

### 코드를 고치면
- `src/app/` 안의 파일을 고치고 **저장(Ctrl + S)** 하면 아이폰 화면이 바로 바뀝니다.
- 이상하게 멈추면 터미널에서 `r` 을 누르거나, 아이폰을 흔들어 나오는 메뉴에서 **Reload**.
- 노트북 브라우저로도 보고 싶으면 터미널에서 `w` (모양이 아이폰과 조금 다를 수 있어요).

### 안 될 때
| 증상 | 해결 |
| --- | --- |
| PowerShell에서 `npm.ps1 ... 스크립트를 실행할 수 없으므로` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 실행 후 `Y`, 다시 시도 |
| QR을 찍었는데 계속 로딩 / "Could not connect" | 윈도우 `설정 → 네트워크 및 인터넷 → Wi-Fi → (연결된 와이파이) → 네트워크 프로필 유형`을 **개인**으로. 또는 방화벽에서 Node.js의 '개인' 허용 |
| 학교·카페 와이파이 | 기기끼리 통신을 막는 경우가 많아요. ① `npx expo start --tunnel` (처음에 설치 물어보면 `Y`), 또는 ② **아이폰 개인용 핫스팟**을 켜고 노트북을 거기에 연결한 뒤 `npx expo start` |
| Expo Go에서 "incompatible with this version" | App Store에서 Expo Go를 최신으로 업데이트 |
| 이상한 오류가 계속 남음 | `npx expo start -c` (캐시 지우고 실행) |

### 데모 흐름
1. 문자 입력 화면에서 **예시 넣기** → **분석하기** (한 번 더 누르면 정상 문자 예시로 바뀜)
2. 결과 화면 → **피해 상황 확인하기**
3. Q1 예, Q2 예, 나머지 아니요 → **대응 방법 보기**
4. 캡처 탭: 아무 사진이나 고르면 mock OCR이 예시 문자를 읽어 와요. 인식된 글자는 고칠 수 있어요. (서버를 켜면 실제 OCR)
5. 결과 화면 아래 **이 판정이 맞았나요?**, 공식 근거를 누르면 **근거 자세히 보기**
6. 하단 탭 **기록**(지난 결과 다시 보기), **도움받기**(바로 전화), 오른쪽 위 톱니바퀴 **앱 정보**

녹화는 아이폰 제어 센터의 **화면 기록** 버튼으로 합니다.

---

## 3. FastAPI 서버

Python 3.10 이상이 필요합니다 (https://www.python.org, 설치 화면에서 **Add python.exe to PATH 체크**).

```powershell
cd server
py -m venv .venv
.venv\Scripts\Activate.ps1          # 앞에 (.venv) 가 붙으면 성공
pip install -r requirements/base.txt   # 기본만. 모델·OCR·RAG 까지 전부는 requirements/all.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

- `--host 0.0.0.0` 이 있어야 아이폰에서 노트북 서버에 접속할 수 있어요.
- 처음 실행할 때 **Python** 방화벽 허용 창이 뜨면 개인 네트워크 허용.
- 노트북 브라우저에서 http://127.0.0.1:8000/docs 를 열면 모든 API를 바로 시험해 볼 수 있습니다. **각자 자기 API가 명세대로 응답하는지 여기서 먼저 확인**합니다.
- 서버를 켤 때 터미널에 `OCR: … / 탐지: … / 설명: …` 이 찍힙니다. `mock` 이 있으면 그 기능은 아직 예시 응답입니다 → 탐지 3-3, 설명 3-4, OCR 3-6.
  같은 내용을 http://127.0.0.1:8000/health 에서도 볼 수 있어요.

### 앱이 서버를 쓰게 하기
1. `mobile` 폴더에 `.env` 파일을 만들고 한 줄을 넣습니다. (`.env.example` 참고)
   ```
   EXPO_PUBLIC_USE_SERVER=1
   ```
2. 앱을 껐다가 `npx expo start -c` 로 다시 켭니다.

서버 주소는 **QR에 담긴 노트북 IP를 자동으로** 씁니다 (`http://노트북IP:8000`). 그래서 같은 와이파이나 핫스팟일 때 동작합니다.
`--tunnel` 모드에서는 자동으로 못 찾으니 핫스팟을 쓰거나, `.env` 에 `EXPO_PUBLIC_API_URL=http://노트북IP:8000` 을 직접 적으세요.
`.env` 를 지우고 다시 켜면 mock 모드로 돌아갑니다.

### 3-1. API 목록과 담당

| 메서드 | 경로 | 하는 일 | 담당 | 상태 |
| --- | --- | --- | --- | --- |
| GET | `/health` | 서버 확인 | 앱·서버 | 완료 |
| POST | `/ocr` | 캡처 이미지에서 문자 읽기 | 앱·서버 | 완료 (EasyOCR) |
| POST | `/detect` | 스미싱 판정 | 모델 (태경) | M4b 연결 (3-3). 모델 파일·패키지가 없으면 mock |
| POST | `/explain` | 위험 이유와 공식 근거 | RAG (예원) | RAG 연결 (3-4). 패키지·API 키가 없으면 mock |
| POST | `/respond` | 피해 상황별 대응 절차 | 대응 절차 (수빈) | 공식 절차 DB v0.3 연결 (3-5) |
| POST | `/collect` | 동의한 사용자의 문자 저장 | 앱·서버 | 완료 (3-7) |
| POST | `/collect/{id}/feedback` | "판정이 맞았나요?" 답 저장 | 앱·서버 | 완료 |
| GET | `/admin/stats`, `/admin/export.csv` | 수집 통계와 CSV (토큰 필요) | 앱·서버 | 완료 |

- `/ocr` 만 multipart, 나머지는 모두 JSON입니다.
- 선택 필드는 값이 없으면 `null`. 오류는 FastAPI 기본 형식 `{"detail": ...}` 이고, 필수 필드가 없거나 값이 틀리면 422입니다.
- 경로 접두사(`/api/v1`), `request_id`, 통합 API(`/analyze`)는 쓰지 않습니다.
- **입출력 형식(`schemas.py`)만 지키면 앱 화면은 손대지 않아도 됩니다.** 각자 코드는 자기 폴더(`detect/`, `rag/`, `respond/`, `ocr/`)에 있고, `main.py` 는 그 함수를 부르기만 합니다.

### 3-2. 앱 호출 순서와 대기 시간

```
(캡처일 때) /ocr → 사용자가 인식된 글자 확인·수정
→ /detect
→ safe 이면 여기서 끝 ("위험 낮음")
→ smishing / suspicious 이면 /explain (user_status: null)
→ 피해 상황 질문 6개
→ /respond (6개 답)  +  /explain 재호출 (같은 6개 답을 user_status 로)
→ 결과 화면 (절차를 먼저 보여 주고, /explain 재호출 결과는 '내 상황에서 조심할 점'에 이어서 표시)
```

| API | 앱 대기 시간 | 넘으면 |
| --- | --- | --- |
| `/detect` | 15초 | "응답이 너무 늦어요" 화면 |
| `/explain` | 30초 | 재호출이 늦거나 실패해도 대응 절차는 그대로 보임 |
| `/respond` | 15초 | "응답이 너무 늦어요" 화면 |
| `/ocr` | 60초 | 다시 올리기 또는 직접 입력 안내 |

공통 값:

| 이름 | 값 |
| --- | --- |
| `Verdict` | `smishing` / `suspicious` / `safe` |
| `Level` | `low` / `medium` / `high` |
| `Answer` | `yes` / `no` / `unknown` (`unknown` 은 `yes` 와 같게 처리) |
| `InputMethod` | `paste` / `ocr` |
| `SenderType` | `none` / `mobile` / `landline` / `business` / `international` / `other` (번호 자체는 보내지 않음) |

### 3-3. `/detect` 붙일 때 (모델)

```json
// 요청
{ "text": "[Web발신]\n[한빛택배] ... http://hanbit-dlvr.xyz/k2Rx", "sender": "010-4821-7730" }
// 응답
{ "verdict": "smishing", "score": 0.93, "level": "high", "model": "m4b-klue-roberta-s42" }
```

- 요청 `text` 는 1~1000자, **마스킹 전 원문**입니다. 모델은 URL을 `[URL]`, 전화번호를 `[PHONE]` 으로 바꾼 데이터로 학습했으므로, `/detect` 안에서 학습 때와 같은 규칙의 `mask_text(text) -> str` 로 전처리한 뒤 추론합니다.
  ⚠ 태경님 `predict.py` 주석은 "전처리 없이 그대로" 넣으라고 되어 있어 확인이 필요합니다. 서버 점수가 노트북 예측(`predictions_seed42.csv`)과 같은지로 확인합니다.
- `score` 는 0~1 스미싱 확률이며, 모델 출력을 온도 T 로 보정한 값입니다. 판정은 `server/detect/hold_band.json` 의 구간 lo·hi 로 나눕니다:
  `score ≥ hi` → `smishing`(high), `lo ≤ score < hi` → `suspicious`(medium, 앱 "주의 필요" = 판단 보류), `score < lo` → `safe`(low).
  지금 값은 **lo 0.05 / hi 0.8, T = 1.71** 입니다 (시드 42 모델 기준. 비용 가정 놓침 20 : 오경고 5 : 확인 수고 1 에서 정함. 자세한 내용은 `server/detect/README.md`).
  lo·hi 와 T 는 한 묶음이라 모델을 바꾸면 함께 다시 구해 `hold_band.json` 만 바꿉니다. 이 파일이 없으면 0.5 기준 두 가지 판정만 합니다.
  (초기에는 valid 예측에서 보류 비율 3% 를 덮는 구간을 고르는 방식이었고, 그 도구가 `detect/eval/choose_hold_band.py` 입니다. 지금 실행하면 `hold_band.json` 을 덮어쓰니 주의합니다.)
- `model` 값은 `모델번호-구성-시드` 로 고정합니다. 지금 서빙: `m4b-klue-roberta-s42`. `/collect` 에도 그대로 저장되어 모델별 평가에 씁니다 (64자 이하).
- **모델 파일**: 태경님이 저장소 `model/best_model_seed42/` 에 **Git LFS** 로 올렸습니다 (`model.safetensors` 442MB). 서버가 이 폴더를 자동으로 씁니다.
  ```powershell
  git lfs install          # 처음 한 번 (Git for Windows 에 들어 있음)
  git lfs pull             # 모델 파일 받기. 받기 전에는 135바이트짜리 안내 파일만 있음
  cd server
  pip install -r requirements/model.txt    # torch 2.14.1, transformers 5.23.0 (태경님 환경과 같게)
  ```
  다른 모델을 시험할 때만 `$env:SAFEMATE_MODEL_DIR="모델 폴더"` 로 바꿉니다. 모델 파일·패키지가 없으면 서버는 mock 규칙으로 돌고 시작 로그에 이유를 남깁니다.
- LFS 는 무료 저장·다운로드 한도가 있으니 모델을 자주 바꿔 올리지 않습니다 (GitHub `Settings → Billing` 에서 사용량 확인).

### 3-4. `/explain` 붙일 때 (RAG)

```json
// 요청
{ "text": "...", "verdict": "smishing", "user_status": null }
// 응답
{
  "reasons": [
    { "title": "택배사를 사칭하고 있어요", "detail": "...", "source_ids": ["kisa-2023-09#2"] }
  ],
  "sources": [
    { "id": "kisa-2023-09#2", "org": "KISA", "title": "...", "url": "https://...",
      "excerpt": "(검색된 문단 원문)", "score": 0.82, "published": "2023-09-13" }
  ]
}
```

- `safe` 일 때는 앱이 부르지 않습니다.
- `user_status` 가 `null` 이면 질문 전이라 **s0** 만, 6개 답 객체가 오면 아래 규칙으로 단계를 계산해 검색합니다. 단계 계산은 서버 안에서만 하고 앱은 단계를 몰라도 됩니다.

  | 입력 | 검색 단계 |
  | --- | --- |
  | `user_status` 가 `null` | s0 |
  | 6개 모두 `no` | s0, s1 |
  | Q1 `yes`/`unknown` | s0, s2 |
  | Q2 `yes`/`unknown` | + s3 |
  | Q3 `yes`/`unknown` | + s4 |
  | Q4 `yes`/`unknown` | + s5 |
  | Q5 `yes`/`unknown` | + s6 |
  | Q6 `yes`/`unknown` | + s7 |

  문자 본문의 "결제 완료" 같은 내용은 발신자의 주장이라 단계에 쓰지 않습니다.
- `sources[].id` 는 `문서id#청크번호` (예: `kisa-2023-09#2`). `reasons[].source_ids` 의 값은 모두 `sources[].id` 에 있어야 합니다.
- `excerpt` 는 검색된 문단 원문 그대로, `score` 는 검색 유사도(0~1)입니다. 채우면 앱 '근거 자세히 보기'에 그대로 나옵니다.
- `/explain` 은 **위험 이유와 근거만** 돌려주고 대응 행동 문구는 만들지 않습니다 (대응은 `/respond`).
- 근거를 못 찾으면 `reasons`·`sources` 를 빈 배열로 → 앱이 118·112 안내를 보여 줍니다.

**켜는 법** (자세한 내용은 `server/rag/README.md`)
```powershell
cd server
pip install -r requirements/base.txt -r requirements/rag.txt
$env:GOOGLE_API_KEY="예원님에게 받은 키"      # 깃·코드에 넣지 않기
uvicorn main:app --host 0.0.0.0 --port 8000      # 처음엔 임베딩 모델 bge-m3(약 2.3GB) 다운로드로 오래 걸림
```
- 시작 로그·`/health` 의 `explain` 이 `rag` 면 RAG, `mock (...)` 이면 괄호 안이 이유입니다 (패키지·키 없음 등). mock 이어도 앱 흐름은 그대로 돕니다.
- `SAFEMATE_EXPLAIN=rag` 로 켜면 mock 으로 넘어가지 않고 503 을 돌려줍니다 (평가할 때). 오류: `safe`·빈 문자 422, 키·DB 문제·Gemini 시간 초과 503.

### 3-5. `/respond` 와 피해 상황 질문 (대응 절차)

```json
// 요청 (6개 모두 필수)
{ "clicked_url": "yes", "installed_app": "yes", "entered_personal_info": "no",
  "entered_financial_info": "no", "lost_money": "no", "micropayment_damage": "no" }
// 응답
{
  "situation": ["링크 클릭", "앱 설치"],
  "steps": [ { "id": "isolate_device", "when": "now", "title": "의심 앱 설치 여부를 확인하고 필요하면 통신을 차단하세요",
               "detail": "...", "source": "한국인터넷진흥원(KISA)", "url": "https://..." } ],
  "calls": [ { "label": "118 상담", "number": "118" } ]
}
```

| 질문 | 필드 | 뜻 |
| --- | --- | --- |
| Q1 | `clicked_url` | 문자의 링크를 눌렀음 |
| Q2 | `installed_app` | 문자나 안내를 따라 앱을 설치했음 (설치 파일만 받았으면 아니요) |
| Q3 | `entered_personal_info` | 개인정보(이름, 주민번호, 주소, 아이디, 비밀번호)를 입력했음 |
| Q4 | `entered_financial_info` | 금융정보(계좌, 카드, OTP, 인증번호)를 입력했음 |
| Q5 | `lost_money` | 이체·출금 등 실제 금전 피해가 발생했음 (소액·카드결제는 Q6) |
| Q6 | `micropayment_damage` | 모르는 휴대폰 소액결제나 카드 결제가 생겼음 |

- 같은 6개 답을 `/explain` 의 `user_status` 로도 보냅니다.
- `situation`: 화면 위 상황 태그. `unknown` 이면 `링크 클릭?` 처럼 `?`, 피해가 없으면 `["피해 없음"]`.
- `steps[]`: `when` 은 `now`(지금 바로) / `today`(오늘 안), `now` 가 먼저, 중복 없음. `url` 이 있으면 앱에 바로가기 버튼이 생깁니다.
- `calls[]`: 전화 버튼. 돈을 보냈으면 112가 맨 앞.
- 절차 문구는 **공식 절차 DB에서만 고르고** LLM이 새로 만들지 않습니다.

**절차 DB와 선택 코드 (수빈)**: `server/respond/data/response_procedures.json` v0.3.0 (절차 16개, 공식 출처 11개)와 `server/respond/responder.py`.
- 선택: 공통 절차 + 질문별로 '예'(또는 '모르겠어요')인 절차를 합치고 → 중복 절차 빼기(suppress) → `now` → `today`, `order` 순.
- Q6 은 결제 종류를 따로 묻지 않아 휴대폰 소액결제 대응과 카드 부정결제 대응(카드사 연락·보상 신청, 112)을 함께 안내합니다. 자세한 근거는 `server/README-response.md`.
- 전화 버튼: 112(금전·카드 피해) → 118 순. 112가 있으면 앱에서 빨간 버튼으로 먼저 보여 줍니다.
- `main.py` 는 `responder.respond()` 결과에서 원문 링크 주소만 휴대폰에서 열리게 인코딩합니다 (한글이 든 주소).
- 절차 DB를 바꾸면 `mobile/src/lib/response_procedures.json` 에도 같은 파일을 복사합니다 (앱 데모 모드용. 다르면 pytest 가 실패).

### 3-6. 실제 OCR 켜기
```powershell
pip install -r requirements/ocr.txt     # PyTorch 포함 약 1GB, 처음 한 번
```
- 설치 후 서버를 다시 켜면 EasyOCR(한국어+영어)로 읽습니다. 첫 요청 때 모델(약 100MB)을 자동으로 받아서 1~2분 걸리고, 그다음부터 캡처 한 장에 노트북 CPU 기준 5~10초 정도예요.
- 응답: `text`, `confidence`(OCR 신뢰도 — 탐지 `score` 와 다른 값), `engine`(`easyocr`/`google`/`mock`), `sender`(캡처 위쪽 발신번호, 없으면 `null`).
- 오류: 이미지가 아니면 400, 10MB 초과 413, 읽기 실패 500.
- 상태 표시줄(시간·배터리), "문자 메시지" 같은 화면 글자는 빼고, 밑줄 친 링크를 잘못 읽는 경우(`httpll...`, `xyz` 앞 점 빠짐)와 줄 끝에서 잘린 링크는 자동으로 고칩니다.
- 정확도 개선 스위치(원본 해상도·다크 모드 반전·흐린 부분 다시 읽기·링크 줄 잇기)와 측정 방법은 `server/ocr/README.md`.
- 앱은 인식 결과를 사용자가 확인·수정한 뒤 **수정본**을 `/detect` 에 보냅니다.
- 더 정확하게 하려면 Google Cloud Vision: `$env:OCR_ENGINE="google"`, `$env:GOOGLE_VISION_API_KEY="키"` 를 넣고 서버를 켭니다 (월 1,000건 무료). 키는 GitHub에 올리지 않습니다.
- 캡처 사진은 메모리에서만 읽고 **저장하지 않습니다.**

### 3-7. 서비스 개선용 데이터 수집 (동의한 사용자만)
- 앱 **앱 정보 → 서비스 개선 참여**를 켠 사용자만 보냅니다. 기본은 꺼져 있습니다.
- 보내는 것: 개인정보(이름·전화번호·계좌번호·카드번호·주민번호·이메일·주소·인증번호)를 가린 문자, 링크는 **도메인만** (경로는 `[경로]`), `verdict`·`score`·`model`(`/detect` 응답값 그대로), "맞았나요?" 답, 발신번호 **종류**.
- 보내지 않는 것: 캡처 사진, 발신번호 자체, 기기 정보. 날짜도 '일'까지만 저장합니다. 앱에서 한 번, 서버에서 한 번 더 가립니다.
- 한계: "김민수 앞으로"처럼 '님·씨' 없이 쓴 이름은 못 가립니다. 내려받은 뒤 한 번 훑어보세요.
- 저장 위치: `server/data/collected.db` (GitHub에 안 올라감)
- 사용자가 누른 정답이라 편향이 있으므로 **최종 test 세트에는 넣지 않고** 보조 평가에만 씁니다.
- 내려받는 법:
  ```powershell
  $env:SAFEMATE_ADMIN_TOKEN="아무-긴-비밀값"      # 서버 켜기 전에
  uvicorn main:app --reload --host 0.0.0.0 --port 8000
  ```
  `http://127.0.0.1:8000/admin/stats?token=...` (건수·사용자가 말한 정확도),
  `http://127.0.0.1:8000/admin/export.csv?token=...` (`&only_labeled=true` 면 정답 있는 것만).
  토큰은 헤더 `X-Admin-Token` 으로도 보낼 수 있습니다. 환경변수가 없으면 403, 토큰이 틀리면 401.
  `user_label` 열이 사용자가 알려 준 정답이고, 같은 문자는 `text_hash` 로 중복을 걸러 주세요.

### 3-8. 테스트와 평가
```powershell
pip install -r requirements/dev.txt
python -m pytest -q                       # API 형식·개인정보 가리기·피해 상황 답 729가지·대응 안내 정답표·OCR 정리 규칙
python respond/eval/eval_respond.py -v            # 대응 안내 평가 (작업성공률·오절차비율·필수 누락률)
python respond/eval/eval_respond.py --url http://127.0.0.1:8000   # 켜 둔 서버의 /respond 평가
python respond/eval/build_cases.py                # 정답표 다시 만들기 (build_cases.py 의 RULES 를 고쳤을 때만)
```
- 정답표 `respond/eval/respond_cases.json` (71케이스 = 예/아니요 64 + 하나만 '모르겠어요' 6 + 전부 '모르겠어요' 1)은 `eval/build_cases.py` 가 만듭니다.
  절차 DB의 선택 규칙을 가져다 쓰지 않고 공식 자료가 질문별로 말하는 '꼭 할 절차 / 해도 되는 절차 / 틀리거나 중복인 절차'를 따로 적은 것입니다. **작성자 분리: 정답표 유진, 절차 DB 수빈.**
- 채점: 필수 절차 누락, 오절차, 전화 버튼, 돈·카드 피해면 112 와 지급정지가 맨 앞(앱을 설치했으면 '통신 차단'만 그보다 앞 허용 — 전화 가로채기 앱), `now` 가 `today` 보다 앞, '모르겠어요' 개수만큼 `?` 표시.
- 절차 DB v0.3 결과(11/16): 작업성공률 100% (71/71), 오절차비율 0%, 필수 누락률 0%.
- 보류 구간: `python detect/eval/choose_hold_band.py predictions_seed42.csv` (3-3). 모델 전처리 확인: `python detect/eval/check_preprocess.py 학습데이터.csv`.

### 3-9. OCR 결과 CSV (OCR 평가용)
캡처를 한 폴더에 모아 한 번에 읽고 CSV로 저장합니다. 이미지는 복사·저장하지 않습니다.
```powershell
python ocr/eval/ocr_batch.py 캡처폴더 --out ocr_results.csv
python ocr/eval/ocr_batch.py 캡처폴더 --answers 정답.csv --out ocr_results.csv   # 정답(file,text)이 있으면 글자 오류율까지
python ocr/eval/ocr_batch.py 캡처폴더 --answers 정답.csv --compare             # 예전 처리 vs 지금 처리
python ocr/eval/make_synthetic_caps.py 학습데이터.csv caps                       # 정답을 아는 평가용 캡처 90장 만들기
```
- 열: `file, status, engine, ocr_confidence, sender, ocr_text, answer_text, cer, url_ok`
- `status`: success / partial(신뢰도 0.6 미만) / empty / failed / unsupported
- `url_ok`: 정답 속 링크 도메인이 인식 결과에도 그대로 있는지 (판별에 가장 중요한 부분)

---

## 참고
- 앱만 켠 mock 모드의 판정·설명·'근거 자세히 보기' 문단은 **데모용 예시**입니다. 실제 값은 서버를 켜고 3장대로 연결했을 때 나옵니다.
- 기록은 이 휴대폰(AsyncStorage)에만 최근 50건까지 저장됩니다.
- Expo Go 없이 아이폰에 진짜 앱으로 설치하려면 Apple 개발자 계정(연 $99)과 EAS 빌드가 필요합니다. 수업 데모에는 Expo Go로 충분합니다.
- 글꼴은 아이폰 기본 글꼴(Apple SD Gothic Neo)을 씁니다. 피그마는 Noto Sans KR로 되어 있어 글자 모양만 조금 달라요.
