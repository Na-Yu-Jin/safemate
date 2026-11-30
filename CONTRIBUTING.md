# SafeMate · 팀 협업 가이드

의심 문자를 넣으면 스미싱인지 판정하고, 근거와 피해 상황별 대응 방법을 알려 주는 앱입니다.

- 앱: React Native + Expo → `mobile/`
- 서버: FastAPI → `server/`
- 설치·실행 방법: [docs/SETUP.md](https://github.com/Na-Yu-Jin/safemate/blob/main/docs/SETUP.md)
- 디자인: [피그마 「SafeMate 앱 데모 화면」](https://www.figma.com/design/EiUrRaSCDDFdLzMsltMiqw)

이 문서는 **GitHub로 같이 작업하는 방법과 팀 규칙**입니다. Git을 처음 써도 1번부터 순서대로 따라 하면 됩니다.

---

## 팀원과 브랜치

| **이름** | **브랜치**    | **맡은 부분**                                                                                                           |
| ------ | ---------- | ------------------------------------------------------------------------------------------------------------------- |
| 유진     | `yujin`    | 앱(`mobile/`), 서버 뼈대·연결·OCR·모델 불러오기 (`server/main.py`, `server/ocr/`, `server/common/`, `server/detect/detector.py`) |
| 예원     | `yewon`    | 공식 자료 데이터, RAG + LLM 설명 (`/explain`, `server/rag/`)                                                                 |
| 태경     | `taekyung` | 스미싱 판별 (`/detect`): 학습 모델 (`model/`), 모델 전처리 (`server/detect/preprocess.py`)                                        |
| 수빈     | `soobin`   | 스미싱 판별 (`/detect`), 대응 절차 DB·선택 (`server/respond/`)                                                                 |
| 채린     | `chaerin`  | 스미싱 판별 (`/detect`), OCR 평가 (`server/ocr/eval/ocr_batch.py`)                                                         |

> 역할이 바뀌면 이 표를 고쳐 주세요.

```
main         ← 데모용. 항상 "켜면 돌아가는" 상태로 유지
 ├─ yujin
 ├─ yewon
 ├─ taekyung     ← 각자 자기 브랜치에서만 작업
 ├─ soobin
 └─ chaerin

```

**흐름:** 내 브랜치에서 작업 → GitHub에 올림(push) → 기능이 돌아가면 Pull Request(PR)로 main에 합침 → 데모는 main으로.

---

## 1. 처음 한 번만

### 1-1. GitHub 계정, 초대 수락

1. [https://github.com](https://github.com/) 에서 가입합니다 (학교 메일 아니어도 됨).
2. 유진에게 **GitHub 아이디**를 알려 줍니다.
3. 초대 메일이 오면 **Accept invitation**. 메일이 안 보이면 github.com 오른쪽 위 알림(🔔)에서도 수락할 수 있어요. 초대는 7일이 지나면 만료되니 그 전에 눌러 주세요.

### 1-2. Git 설치 (윈도우)

1. [https://git-scm.com/download/win](https://git-scm.com/download/win) 에서 받아 설치합니다. 대부분 기본값으로 '다음'을 누르면 되고, 두 화면만 바꿔 주세요.
   - **Choosing the default editor used by Git** → `Use Visual Studio Code as Git's default editor`
   - **Adjusting the name of the initial branch** → `Override the default branch name` 선택, `main`
2. VS Code를 껐다 켜고, 터미널(PowerShell)에서 확인합니다.
   ```
   git --version      # git version 2.xx 가 나오면 OK
   ```

> 맥이면 터미널에서 `git --version` 을 치면 설치 창이 뜹니다.

### 1-3. Git에 내 정보 알려 주기

누가 고쳤는지 기록에 남기 위한 설정입니다. 한 번만 하면 됩니다.

```
git config --global user.name "나유진"                    # 본인 이름
git config --global user.email "github가입이메일@example.com"   # GitHub 가입 이메일
git config --global pull.rebase false                    # pull 할 때 '합치기' 방식 사용 (아래 명령이 그대로 동작하게)
git config --global core.quotepath false                 # 한글 파일 이름이 깨져 보이지 않게
```

### 1-4. 저장소 내려받기 (clone)

`C:\dev` 처럼 **짧고 OneDrive 밖인 경로**에 받습니다. (OneDrive 안이면 `node_modules` 동기화 때문에 느려지거나 오류가 나요)

```
cd C:\dev                     # 폴더가 없으면 파일 탐색기에서 C 드라이브에 dev 폴더를 먼저 만들기
git clone https://github.com/Na-Yu-Jin/safemate.git
cd safemate
```

- 처음에 GitHub 로그인 창이 뜨면 **Sign in with your browser** → 브라우저에서 승인.
- 그다음 VS Code에서 `파일 → 폴더 열기 → C:\dev\safemate`.

### 1-5. 내 브랜치로 옮기기

브랜치 5개는 이미 만들어져 있습니다. 내 이름 브랜치로 옮기기만 하면 됩니다.

```
git switch yewon      # ← 본인 브랜치 이름
git branch            # 별표(*)가 내 브랜치 옆에 있으면 OK
```

`invalid reference` 오류가 나면 `git fetch` 후 다시 해 보세요.

### 1-6. 실행 환경 준비

[docs/SETUP.md](https://github.com/Na-Yu-Jin/safemate/blob/main/docs/SETUP.md) 의 1\~3번(`npm install`, 파이썬 가상환경)을 따라 합니다.

---

## 2. 매일 작업하는 순서

```
# ① 시작 전: 내 브랜치인지 확인 + 다른 사람이 main에 합친 최신 내용 받아오기
git switch yewon
git pull --no-edit origin main

# ② VS Code에서 평소처럼 코드 작업

# ③ 뭐가 바뀌었는지 확인
git status

# ④ 기록 남기기 (커밋)
git add .
git commit -m "feat: /explain 에 RAG 검색 연결"

# ⑤ GitHub에 올리기
git push
```

- **커밋은 작게, 자주.** 기능 하나·버그 하나 고칠 때마다 한 번.
- **push는 하루 작업 끝나기 전 꼭 한 번.** 노트북이 고장 나도 GitHub에 남아 있어요.
- ③ 목록에 `.env`, `node_modules`, `.venv`, `.db`, 모델 파일이 보이면 **add 하지 말고** 팀 채팅에 물어보세요. (5-3 참고)
- ①에서 받아온 내용 중 `mobile/package.json` 이 바뀌었으면 `npm install`, `server/requirements/` 가 바뀌었으면 server 폴더에서 `pip install -r requirements/all.txt` 를 다시 해 주세요.
- 명령어 대신 VS Code 왼쪽 **소스 제어** 아이콘(가지 모양)에서 메시지 쓰고 ✓커밋 → **변경 내용 동기화** 버튼을 눌러도 ③\~⑤와 같습니다.
- `LF will be replaced by CRLF` 경고는 줄바꿈 방식 안내라 무시해도 됩니다.

---

## 3. main에 합치기 (Pull Request)

**언제?** 기능 하나가 "켜서 돌아가는" 상태가 됐을 때. 반쯤 된 코드는 내 브랜치에만 두세요.

1. 내 브랜치에 main 최신 내용을 반영하고, 잘 돌아가는지 확인한 뒤 올립니다.
   ```
   git pull --no-edit origin main
   # 앱 켜 보기 / python -m pytest -q
   git push
   ```
2. GitHub 저장소 페이지 → **Pull requests** 탭 → **New pull request**
3. 위쪽을 **base: `main`** ← **compare: `내 브랜치`** 로 맞춥니다.
4. **Create pull request** → 제목과 내용을 씁니다.
   - 제목: `[예원] /explain RAG 연결`
   - 내용 (복사해서 채우기):
     ```
     ## 한 일
     -

     ## 확인한 것
     - [ ] main 최신 내용 반영함
     - [ ] 앱이 켜지고 데모 흐름이 끝까지 됨
     - [ ] python -m pytest -q 통과 (서버를 고쳤을 때)

     ## 같이 봐야 할 것 (형식 변경, 새 패키지, 다른 사람 파일 수정 등)
     -

     ```
5. 팀 채팅에 PR 링크를 올립니다.
6. **다른 팀원 1명**이 PR의 **Files changed** 탭에서 훑어보고 **Review changes → Approve**.
7. 확인받으면 **Merge pull request → Confirm merge**.
8. ⚠️ 그다음 뜨는 **Delete branch 버튼은 누르지 마세요.** 개인 브랜치는 끝까지 씁니다. (실수로 눌렀으면 같은 자리의 **Restore branch**)
9. 팀 채팅에 "main 합쳤어요" → 다른 팀원은 각자 `git pull --no-edit origin main`.

---

## 4. 충돌(conflict)이 났을 때

두 사람이 **같은 파일의 같은 줄**을 고치면 Git이 어느 쪽을 쓸지 몰라 멈춥니다. 고장 난 게 아니에요.

```
CONFLICT (content): Merge conflict in server/main.py

```

1. VS Code에서 그 파일을 열면 이렇게 보입니다.
   ```
   <<<<<<< HEAD
   내가 쓴 코드
   =======
   main에 있던 코드
   >>>>>>> ...

   ```
2. 그 위에 뜨는 버튼으로 고릅니다.
   - **Accept Current Change**: 내 것만
   - **Accept Incoming Change**: main 것만
   - **Accept Both Changes**: 둘 다 (그다음 직접 다듬기)

   어느 쪽이 맞는지 모르겠으면 그 부분을 고친 팀원에게 물어보세요.
3. `<<<<<<<`, `=======`, `>>>>>>>` 줄이 다 없어졌는지 확인하고 저장.
4. 마무리:
   ```
   git add .
   git commit -m "merge: main 반영 (충돌 해결)"
   git push
   ```

- 무서우면 합치기 전 상태로 되돌리기: `git merge --abort`
- PR 화면에 **This branch has conflicts** 가 뜨면 → 내 컴퓨터에서 `git pull --no-edit origin main` 하고 위 순서대로 해결해서 push. PR은 자동으로 갱신됩니다.

---

## 5. 팀 규칙

### 5-1. 브랜치

- **main에 직접 push 금지.** main은 PR로만 바뀝니다. (저장소가 비공개면 GitHub 무료 요금제에서는 이 규칙을 설정으로 막을 수 없어서 약속으로 지킵니다. 공개 저장소이거나 [GitHub 학생 혜택](https://education.github.com/pack)의 Pro 계정이면 `Settings → Branches` 에서 main 보호를 켤 수 있어요.)
- **남의 브랜치에 push 금지.** 고쳐 주고 싶으면 말로 알려 주거나 내 브랜치에서 고쳐 PR.
- 실험을 따로 하고 싶으면 내 이름을 앞에 붙여 새 브랜치: `git switch -c yewon-rag-test`

### 5-2. 커밋 메시지

`종류: 무엇을 했는지` — 한국어로 써도 됩니다.

| **종류**     | **언제**          | **예**                        |
| ---------- | --------------- | ---------------------------- |
| `feat`     | 새 기능            | `feat: 결과 화면에 근거 보기 버튼 추가`   |
| `fix`      | 버그 수정           | `fix: OCR이 링크 앞 점을 빠뜨리는 문제`  |
| `data`     | 데이터, 절차 DB, 정답표 | `data: 카드 정지 절차 공식 출처 확인`    |
| `test`     | 테스트, 평가 스크립트    | `test: /detect 정상 문자 케이스 추가` |
| `docs`     | 문서, README      | `docs: 모델 가중치 받는 방법 추가`      |
| `refactor` | 동작은 같고 코드 정리    | `refactor: 판별 함수 파일 분리`      |
| `chore`    | 설정, 패키지         | `chore: transformers 패키지 추가` |

`수정`, `ㅇㅇ`, `asdf` 처럼 뭘 바꿨는지 모르는 메시지는 쓰지 않기.

### 5-3. GitHub에 올리면 안 되는 것

| **파일**                                           | **이유 / 대신**                                                                |
| ------------------------------------------------ | -------------------------------------------------------------------------- |
| `.env`, API 키 (Google Vision, LLM API 등)         | 남이 보면 도용·요금 청구. 키는 팀원에게 개인 메시지로 전달                                         |
| `node_modules/`, `.venv/`                        | 용량만 크고 각자 install로 만들 수 있음                                                 |
| `server/data/collected.db`                       | 사용자 문자가 들어 있음                                                              |
| 모델 가중치 (`.pt`, `.bin`, `.safetensors`, 큰 `.pkl`) | GitHub는 100MB 넘는 파일을 거부함. 구글 드라이브나 Hugging Face에 올리고 **받는 방법을 README에** 적기 |
| 이름·번호가 그대로 보이는 실제 문자·캡처                          | 가린 뒤에만 올리기                                                                 |
| 큰 원본 데이터셋                                        | 출처와 받는 방법만 적기                                                              |

- 대부분 `.gitignore` 에 등록돼 있어서 `git add .` 해도 안 올라갑니다. 새로운 종류의 파일이 생기면 `.gitignore` 에 한 줄 추가해 주세요.
- **실수로 올렸으면 바로 팀 채팅에 알리기.** API 키라면 지워도 기록에 남기 때문에 **키를 폐기하고 새로 발급**해야 합니다. 파일은 `git rm --cached 파일경로` → 커밋 → push.

### 5-4. 같이 고쳐야 하는 짝 파일

한쪽만 고치면 앱과 서버가 서로 다른 말을 하게 됩니다.

| **서버**                                         | **앱**                                     | **내용**                                                                                                          |
| ---------------------------------------------- | ----------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `server/schemas.py`                            | `mobile/src/lib/types.ts`                 | 앱↔서버 데이터 형식                                                                                                     |
| `server/respond/data/response_procedures.json` | `mobile/src/lib/response_procedures.json` | 대응 절차 DB (같은 파일을 두 곳에 복사 — 앱 데모 모드용)                                                                            |
| `server/common/privacy.py`                     | `mobile/src/lib/mask.ts`                  | 개인정보 가리기 규칙                                                                                                     |
| `server/detect/preprocess.py`                  | 학습 데이터를 만든 전처리 코드 (`notebooks/`)          | 모델 입력 형태 (`[URL]`, `[PHONE]`). 학습 전처리를 바꾸면 서버도 같이 바꾸고 `python detect/eval/check_preprocess.py 데이터.csv` 로 일치율 확인 |

데이터 형식(`schemas.py`)을 바꾸는 PR은 제목에 `[형식 변경]` 을 붙이고 유진이 확인한 뒤 합칩니다.

### 5-5. 충돌 줄이는 법

- **내 코드는 내 파일에.** `server/main.py` 의 TODO 자리에는 함수 호출 한 줄만 넣고, 실제 코드는 새 파일에 씁니다. **기능 하나 = 폴더 하나**: OCR `server/ocr/`, 판정 `server/detect/`, RAG `server/rag/`, 대응 절차 `server/respond/`, 공용 `server/common/`. 판별은 `server/detect/detector.py`(모델 불러오기)가 저장소의 `model/best_model_seed42` 를 읽으니 모델 파일만 바꾸면 됩니다 ([SETUP 3-3](https://github.com/Na-Yu-Jin/safemate/blob/main/docs/SETUP.md)).
- **판별 담당 3명은 같은 파일을 고치기 쉬우니** `server/detect/preprocess.py` 는 한 명(태경)이 맡고, 나머지는 각자 노트북 파일(`notebooks/이름_모델.ipynb`)에서 작업하기.
- **Colab 노트북을 올릴 때:** `런타임 → 모든 출력 지우기` 후 `.ipynb` 로 내려받아 `notebooks/` 에 넣습니다. 출력에 데이터 문장(FP/FN 목록)과 큰 그림이 들어가서 용량이 커지고 데이터가 그대로 올라가요.
- 여러 명이 같이 쓰는 파일(`server/main.py`, `server/requirements/`, `mobile/package.json`, `README.md`)은 **고치기 전에 팀 채팅에 한 줄** 남기기.
- 패키지를 추가했으면 `server/requirements/` 의 내 기능 파일(ocr·model·rag 등)에 넣고 PR 내용에 적어 주세요.
- 작업 시작 전 `git pull --no-edit origin main` 을 습관처럼. 오래 안 받을수록 충돌이 커집니다.

---

## 6. 데모 일정

| **날짜**      | **할 일**                      |
| ----------- | ---------------------------- |
| \_\_월 \_\_일 | 각자 첫 PR (최소한으로 돌아가는 버전)      |
| \_\_월 \_\_일 | **기능 마감** — 이후 main에는 버그 수정만 |
| \_\_월 \_\_일 | 리허설: main으로 처음부터 끝까지 데모      |
| \_\_월 \_\_일 | 발표                           |

**main으로 데모 실행하기** (터미널 두 개)

```
# 터미널 1: 서버 (모델·RAG 패키지는 SETUP 3-3, 3-4)
git switch main
git pull
git lfs pull          # 탐지 모델 파일(442MB) 받기
cd server
.venv\Scripts\activate
pip install -r requirements/all.txt   # 처음 한 번 (모델·OCR·RAG 포함, 오래 걸림)
uvicorn main:app --host 0.0.0.0 --port 8000

# 터미널 2: 앱
cd mobile
npm install
npx expo start -c
```

(브랜치를 바꾸기 전에 내 작업은 커밋해 두세요.)

**리허설에 성공한 시점 표시해 두기** — 발표 직전에 뭔가 깨져도 이 시점으로 돌아갈 수 있어요.

```
git switch main
git pull
git tag demo-final
git push origin demo-final
```

돌아갈 때: `git checkout demo-final` → 실행 → 끝나면 `git switch main`

---

## 7. 자주 쓰는 명령어

| **하고 싶은 것**                   | **명령어**                       |
| ----------------------------- | ----------------------------- |
| 지금 어느 브랜치인지                   | `git branch`                  |
| 뭐가 바뀌었는지                      | `git status`                  |
| 최근 커밋 10개                     | `git log --oneline -10`       |
| 파일 하나 고친 것 버리기 (마지막 커밋 상태로)   | `git restore 파일경로`            |
| `git add` 취소                  | `git restore --staged 파일경로`   |
| 방금 커밋 취소 (push 전, 코드는 그대로 남음) | `git reset --soft HEAD~1`     |
| 작업 중인 걸 잠깐 치워 두기 / 다시 꺼내기     | `git stash` / `git stash pop` |

## 8. 안 될 때

| **증상**                                              | **해결**                                                                                                |
| --------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `fatal: not a git repository`                       | safemate 폴더 안에서 실행하기 (`cd C:\dev\safemate`)                                                           |
| push 할 때 `rejected ... fetch first`                 | GitHub에 내 컴퓨터에 없는 커밋이 있음 → `git pull` 후 다시 `git push`                                                 |
| 브랜치 바꿀 때 `Please commit your changes or stash them` | 커밋하거나 `git stash` 후 다시                                                                                |
| `Permission denied` / `403`                         | 초대 수락을 안 했거나 다른 계정으로 로그인됨 → 윈도우 **자격 증명 관리자 → Windows 자격 증명**에서 `git:https://github.com` 삭제 후 다시 push |
| 커밋할 때 VS Code에 `COMMIT_EDITMSG` 탭이 열림               | 메시지를 첫 줄에 쓰고 저장한 뒤 탭 닫기 (`-m` 을 빼먹었을 때 생김)                                                            |
| 검은 화면에 `~` 가 잔뜩 (vim)                               | `Esc` → `:wq` → `Enter`                                                                               |
| PR에 **This branch has conflicts**                   | 4번 참고                                                                                                 |