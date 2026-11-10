# SafeMate 앱 데모 (React Native + Expo)

의심 문자 입력 → 스미싱 판정·근거 → 피해 상황 확인 → 맞춤형 대응 안내까지 돌아가는 **모바일 앱** 뼈대입니다.
윈도우 노트북에서 코드를 실행하고, 아이폰의 **Expo Go** 앱으로 QR을 찍어 진짜 앱처럼 실행합니다. 맥은 필요 없습니다.

- 앱: React Native + Expo SDK 58, Expo Router — 폴더 `mobile/`
- 서버: FastAPI — 폴더 `server/`
- 디자인: 피그마 「SafeMate 앱 데모 화면」 https://www.figma.com/design/EiUrRaSCDDFdLzMsltMiqw (화면 7개, 포인트 컬러 `#0F7B5F`)
- 로그인: 없음 (문자 확인에 계정이 필요 없고, 받은 문자를 계정과 묶어 저장하지 않기 위해)

지금은 **앱 안의 가짜(mock) 응답**으로 전체 흐름이 돌아갑니다. 서버 없이 앱만 켜도 모든 화면을 볼 수 있습니다.

> 피그마와 코드는 자동으로 연결되지 않습니다. 피그마는 설계도이고, 코드는 그 화면을 보고 똑같이 짠 것입니다.
> 대신 **코드를 저장하면 아이폰 화면이 1~2초 안에 바로 바뀝니다** (Fast Refresh).

---

## 0. 폴더 구조

```
safemate/
├─ mobile/                      ← 아이폰에서 돌아가는 앱
│  ├─ src/app/                  화면 (파일 하나 = 화면 하나)
│  │  ├─ _layout.tsx            화면 전환(Stack) 설정
│  │  ├─ index.tsx              [탭] 검사 — 01 문자 입력 / 02 캡처 업로드·인식 확인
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
│  ├─ src/lib/types.ts          앱↔서버 데이터 형식
│  ├─ src/lib/api.ts            서버 호출 (mock ↔ FastAPI 전환, 시간 초과·오류 처리)
│  ├─ src/lib/mock.ts           가짜 판정·설명 + 대응 절차 (서버와 같은 규칙)
│  ├─ src/lib/mask.ts           개인정보 가리기 (server/privacy.py 와 같은 규칙)
│  ├─ src/lib/storage.ts        기기 안 저장 (기록, 참여 동의 여부)
│  └─ app.json                  앱 이름, 아이콘, 사진 접근 권한 문구
└─ server/                      ← FastAPI
   ├─ main.py                   엔드포인트 + 담당자 TODO 자리
   ├─ schemas.py                Pydantic 데이터 형식 (types.ts와 같음)
   ├─ mock_logic.py             가짜 판정·설명 + 절차 DB로 대응 안내
   ├─ data/procedures.json      대응 절차 DB (공식 자료 출처·확인 여부 포함)
   ├─ ocr_engine.py             캡처 → 글자 (EasyOCR / Google Vision / mock)
   ├─ privacy.py                개인정보 가리기
   ├─ db.py                     서비스 개선용 수집 DB (SQLite 파일 하나)
   ├─ eval/                     대응 안내 평가 (정답표 70케이스 + 채점 스크립트)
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

### 1-2. 아이폰: Expo Go
App Store에서 **Expo Go** 를 설치합니다. 로그인은 안 해도 됩니다.

### 1-3. 코드 편집기와 압축 풀 위치
- VS Code에서 `파일 → 폴더 열기`로 `safemate` 폴더를 열고, `터미널 → 새 터미널`로 PowerShell을 엽니다.
- 압축은 `C:\dev\safemate` 처럼 **짧고 OneDrive 밖인 경로**에 푸세요. OneDrive 안에서는 `node_modules` 동기화 때문에 느려지거나 오류가 납니다.

---

## 2. 아이폰에서 실행

1. 노트북과 아이폰을 **같은 와이파이**에 연결합니다.
2. 터미널에서:
   ```powershell
   cd C:\dev\safemate\mobile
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

### 데모 흐름 (발표 시나리오와 같음)
1. 문자 입력 화면에서 **예시 넣기** → **분석하기** (한 번 더 누르면 정상 문자 예시로 바뀜)
2. 결과 화면 → **피해 상황 확인하기**
3. Q1 예, Q2 예, Q3 아니요, Q4 아니요 → **대응 방법 보기**
4. 캡처 탭: 아무 사진이나 고르면 mock OCR이 예시 문자를 읽어 와요. (서버를 켜면 실제 OCR)
5. 결과 화면 아래 **이 판정이 맞았나요?**, 공식 근거를 누르면 **근거 자세히 보기**
6. 하단 탭 **기록**(지난 결과 다시 보기), **도움받기**(바로 전화), 오른쪽 위 톱니바퀴 **앱 정보**

녹화는 아이폰 제어 센터의 **화면 기록** 버튼으로 합니다.

---

## 3. FastAPI 서버 연결 (팀원 모델을 붙일 때)

Python 3.10 이상이 필요합니다 (https://www.python.org, 설치 화면에서 **Add python.exe to PATH 체크**).

```powershell
cd C:\dev\safemate\server
py -m venv .venv
.venv\Scripts\Activate.ps1          # 앞에 (.venv) 가 붙으면 성공
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

- `--host 0.0.0.0` 이 있어야 아이폰에서 노트북 서버에 접속할 수 있어요.
- 처음 실행할 때 **Python** 방화벽 허용 창이 뜨면 개인 네트워크 허용.
- 노트북 브라우저에서 http://127.0.0.1:8000/docs 를 열면 API를 바로 시험해 볼 수 있습니다.
- 서버를 켤 때 터미널에 `OCR 엔진: ...` 이 찍힙니다. `mock` 이면 아래 3-1을 보세요.

그다음 앱이 이 서버를 쓰게 합니다.

1. `mobile` 폴더에 `.env` 파일을 만들고 한 줄을 넣습니다. (`.env.example` 참고)
   ```
   EXPO_PUBLIC_USE_SERVER=1
   ```
2. 앱을 껐다가 `npx expo start -c` 로 다시 켭니다.

서버 주소는 **QR에 담긴 노트북 IP를 자동으로** 씁니다 (`http://노트북IP:8000`). 그래서 같은 와이파이나 핫스팟일 때 동작합니다.
`--tunnel` 모드에서는 자동으로 못 찾으니 핫스팟을 쓰거나, `.env` 에 `EXPO_PUBLIC_API_URL=http://노트북IP:8000` 을 직접 적으세요.
`.env` 를 지우고 다시 켜면 mock 모드로 돌아갑니다.

### 담당자가 바꿀 자리 (`server/main.py`)
| API | 하는 일 | 상태 |
| --- | --- | --- |
| `POST /detect` | 스미싱 판정 | **TODO(모델)** TF-IDF+LR → KLUE-RoBERTa 로 `score` 계산 |
| `POST /explain` | 위험 이유 + 공식 근거 | **TODO(RAG+LLM, 예원)** `user_status` 가 null 이면 질문 전(단계 s0), 6개 답이 오면 팀 문서 4-4 규칙으로 단계를 계산해 검색. 앱은 질문 뒤 다시 부른다. 근거가 없으면 `reasons`·`sources` 를 빈 배열로 → 앱이 118·112 안내를 보여 줌. `Source` 에 `id`(`문서id#청크번호`)·`excerpt`·`score` 를 채우면 앱 '근거 자세히 보기'에 그대로 나옴 |
| `POST /respond` | 피해 상태별 대응 절차 | 완료: 질문 6개 답 → 상황 번호(0~7) → `data/procedures.json` 절차 DB에서 규칙으로 선택 (Response Agent로 바꿔도 이 DB 안에서만 고르게). 응답의 `tags` 로 RAG 문서를 거를 수 있음 |
| `POST /ocr` | 캡처 → 문자 | 완료: EasyOCR (아래 3-1) |
| `POST /collect` | 동의한 사용자의 문자 저장 | 완료: 개인정보를 가린 뒤 SQLite에 저장 (아래 3-2) |

**입출력 형식(`schemas.py`)만 지키면 앱 화면은 손대지 않아도 됩니다.** 형식을 바꿀 때는 `server/schemas.py` 와 `mobile/src/lib/types.ts` 를 같이 고치세요.

### 3-1. 실제 OCR 켜기
```powershell
pip install -r requirements-ocr.txt     # PyTorch 포함 약 1GB, 처음 한 번
```
- 설치 후 서버를 다시 켜면 EasyOCR(한국어+영어)로 읽습니다. 첫 요청 때 모델(약 100MB)을 자동으로 받아서 1~2분 걸리고, 그다음부터 캡처 한 장에 노트북 CPU 기준 5~10초 정도예요.
- 캡처 위쪽의 상태 표시줄(시간·배터리), "문자 메시지" 같은 화면 글자는 빼고, 위쪽에 있는 번호는 **발신번호 칸에 따로** 넣어 줍니다. 밑줄 친 링크를 잘못 읽는 경우(`httpll...`, `xyz` 앞 점 빠짐)는 자동으로 고칩니다.
- 한글 몇 글자를 틀리게 읽을 수 있어서 앱에서 사용자가 고칠 수 있게 해 뒀어요. 더 정확하게 하려면 Google Cloud Vision: `$env:OCR_ENGINE="google"`, `$env:GOOGLE_VISION_API_KEY="키"` 를 넣고 서버를 켭니다 (월 1,000건 무료).
- 캡처 사진은 메모리에서만 읽고 **저장하지 않습니다.**

### 3-2. 서비스 개선용 데이터 수집 (동의한 사용자만)
- 앱 **앱 정보 → 서비스 개선 참여**를 켠 사용자만 보냅니다. 기본은 꺼져 있습니다.
- 보내는 것: 이름·전화번호·계좌번호·카드번호·주민번호·이메일·주소·인증번호를 가린 문자, 링크는 **도메인만** (경로는 `[경로]`), 판정 결과, "맞았나요?" 답, 발신번호 **종류**.
- 보내지 않는 것: 캡처 사진, 발신번호 자체, 기기 정보. 날짜도 '일'까지만 저장합니다. 앱에서 한 번, 서버에서 한 번 더 가립니다.
- 한계: "김민수 앞으로"처럼 '님·씨' 없이 쓴 이름은 못 가립니다. 내려받은 뒤 한 번 훑어보세요.
- 저장 위치: `server/data/collected.db` (GitHub에 안 올라감)
- 모델 담당자가 내려받는 법:
  ```powershell
  $env:SAFEMATE_ADMIN_TOKEN="아무-긴-비밀값"      # 서버 켜기 전에
  uvicorn main:app --reload --host 0.0.0.0 --port 8000
  ```
  브라우저에서 `http://127.0.0.1:8000/admin/stats?token=아무-긴-비밀값` (건수·사용자가 말한 정확도),
  `http://127.0.0.1:8000/admin/export.csv?token=아무-긴-비밀값` (엑셀로 열리는 CSV, `&only_labeled=true` 면 정답 있는 것만).
  `user_label` 열이 사용자가 알려 준 정답이라 재학습·평가 데이터로 쓸 수 있습니다. 같은 문자는 `text_hash` 로 중복을 걸러 주세요.

### 3-3. 테스트와 대응 안내 평가
```powershell
pip install -r requirements-dev.txt
python -m pytest -q                       # 15개 테스트 (피해 상황 답 729가지 전부 포함)
python eval/eval_respond.py -v            # 대응 안내 평가 (작업성공률·오절차비율·누락률)
python eval/eval_respond.py --url http://127.0.0.1:8000   # 켜 둔 서버의 /respond 평가 (Response Agent 붙인 뒤)
```
- 정답표 `eval/respond_cases.json` 은 6개 질문의 예/아니요 64가지 + '모르겠어요' 6가지 = 70케이스입니다. 규칙은 `eval/build_cases.py` 에 출처와 함께 있고, `/respond` 구현과 따로 만들어서 구현을 바꿔도 같은 기준으로 잴 수 있어요.
- 지금 규칙 기반은 작업성공률 100% / 상황 정확도 100% / 오절차비율 0% — LLM Response Agent를 붙였을 때 비교할 기준선입니다.


### 3-4. 피해 상황 질문과 상황 번호
질문 6개에 예 / 아니요 / 모르겠어요로 답합니다. '모르겠어요'는 '예'로 봅니다.

| 번호 | 질문 | 해당 상황 |
| --- | --- | --- |
| Q1 `clicked_url` | 문자 속 링크를 눌렀나요? | 2 |
| Q2 `installed_app` | 앱이나 프로필을 설치했나요? | 3 |
| Q3 `entered_personal_info` | 이름·주민번호·아이디·비밀번호 같은 개인정보를 입력했나요? | 4 |
| Q4 `entered_financial_info` | 계좌번호·카드번호·인증번호 같은 금융정보를 입력했나요? | 5 |
| Q5 `lost_money` | 계좌이체 등으로 돈을 보냈나요? | 6 |
| Q6 `micropayment_damage` | 모르는 휴대폰 소액결제나 카드 결제가 생겼나요? | 7 |

- 상황 0(공통)은 항상, 모두 '아니요'면 1(문자만 받음). 2(링크만 클릭)는 Q1이 '예'이고 Q2~Q4가 모두 '아니요'일 때만.
- 상황은 여러 개가 겹칠 수 있고, 안내는 **6 송금 → 5 금융정보 → 3 앱 설치 → 7 결제 피해 → 4 개인정보 → 2 → 1 → 0** 순서로 합칩니다. 그 안에서 '지금 할 일'이 '오늘 안에 할 일'보다 먼저 나옵니다.
- 상황별 절차와 순서는 `server/data/procedures.json` 의 `situations`, `priority` 에 있습니다. (수빈님 검수 필요)
- 같은 6개 답을 `/explain` 의 `user_status` 로도 보냅니다. 대응 안내 화면이 절차를 먼저 보여 주고, 아래 '내 상황에서 조심할 점'에 `/explain` 재호출 결과를 이어서 띄웁니다. 늦거나 실패해도 절차는 그대로 보입니다.
- 위험 낮음(`safe`)이면 앱이 `/explain` 을 부르지 않습니다.
- 카드 정지·재발급, 부정결제 신고 절차 2개는 언론 보도(2025.9)를 근거로 넣어서 `verified: false` 입니다. 발표 전에 카드사·통신사 공식 안내로 확인이 필요해요.


### 3-5. OCR 결과 CSV (채린 평가용)
캡처를 한 폴더에 모아 한 번에 읽고 CSV로 저장합니다. 이미지는 복사·저장하지 않습니다.
```powershell
python eval/ocr_batch.py 캡처폴더 --out ocr_results.csv
python eval/ocr_batch.py 캡처폴더 --answers 정답.csv --out ocr_results.csv   # 정답(file,text)이 있으면 글자 오류율까지
```
- 열: `file, status, engine, ocr_confidence, sender, ocr_text, answer_text, cer, url_ok`
- `status`: success / partial(신뢰도 0.6 미만) / empty / failed / unsupported. `ocr_confidence` 는 OCR 신뢰도라 탐지 모델 `score` 와 다른 값입니다.
- `url_ok`: 정답 속 링크 도메인이 인식 결과에도 그대로 있는지 (판별에 가장 중요한 부분)

---

## 4. 팀원과 같이 쓰기
- GitHub 저장소에 `safemate` 폴더 통째로 올리면 됩니다. (`node_modules`, `.venv`, `.env` 는 올라가지 않게 설정돼 있어요)
- 팀원도 1~2번 순서대로 하면 각자 아이폰·안드로이드의 Expo Go로 실행할 수 있습니다. (안드로이드는 Expo Go 앱 안의 QR 스캔 사용)
- Expo Go 없이 아이폰에 진짜 앱으로 설치하려면 Apple 개발자 계정(연 $99)과 EAS 빌드가 필요합니다. 수업 데모에는 Expo Go로 충분합니다.

---

## 참고
- 판정·설명은 아직 **데모용 예시**입니다 (모델·RAG 연결 전). '근거 자세히 보기'의 원문 문단도 지금은 데모 문구예요.
- 대응 절차는 금융위원회·경찰청·금융감독원 공식 안내로 확인했습니다 (`server/data/procedures.json` 의 `references`, 2026-11-05 확인). `verified: false` 인 절차 7개(비행기 모드, 열린 페이지 닫기, 비밀번호 바꾸기, 엠세이퍼, 문자 지우고 신고, 카드 정지·재발급, 부정결제 신고)는 공식 원문을 아직 못 찾은 것이라 발표 전에 확인이 필요합니다.
- 대응 절차를 바꿀 때는 `server/data/procedures.json` 과 `mobile/src/lib/mock.ts` 의 STEPS 를 같이 고치세요.
- 기록은 이 휴대폰(AsyncStorage)에만 최근 50건까지 저장됩니다.
- 글꼴은 아이폰 기본 글꼴(Apple SD Gothic Neo)을 씁니다. 피그마는 Noto Sans KR로 되어 있어 글자 모양만 조금 달라요.
