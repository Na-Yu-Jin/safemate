# detect — 스미싱 판정 (`/detect`)

태경님이 학습한 모델(M4b KLUE-RoBERTa seed 42)을 서버에 연결하는 곳입니다.

```
server/detect/
├─ detector.py        모델 불러오기 · 점수 → 판정(스미싱 의심 / 주의 필요 / 위험 낮음)   (연결: 유진)
├─ preprocess.py      모델 입력 전처리: 링크 → [URL], 전화번호 → [PHONE]               (규칙: 태경)
├─ hold_band.json     보류 구간 lo·hi (모델팀이 아래 도구로 만들면 생김, GitHub 에 올림)
└─ eval/
   ├─ choose_hold_band.py   valid 예측에서 보류 3% 구간 lo·hi 정하기
   └─ check_preprocess.py   서버 전처리 = 학습 데이터 전처리인지 확인
```

## 흐름
```
문자 → preprocess.py ([URL], [PHONE]) → 모델 → 스미싱 확률 p (0~1)
     → p > hi: smishing(스미싱 의심) / lo ≤ p ≤ hi: suspicious(주의 필요) / p < lo: safe(위험 낮음)
```
- 모델 파일: 저장소 맨 위 `model/best_model_seed42/` (Git LFS). 다른 모델은 `SAFEMATE_MODEL_DIR` 로 시험.
- 학습과 같은 설정: 최대 256토큰, `return_token_type_ids=False`, softmax 1번(스미싱) 확률.
- **보류 3%(팀 결정)**: `hold_band.json` 이 없으면 0.5 기준 두 가지 판정만 합니다.
- **온도 보정**: 채린님 모델 검증(7절)은 확률을 온도 T 로 보정한 뒤 보류 구간을 골랐습니다. 그 값을 쓸 때는 T 도 같이 적어야
  서버가 같은 확률로 판정합니다 (`temperature` 가 없으면 1 = 보정 안 함). 서버는 시드 42 모델만 쓰므로 **시드 42의 값**을 넣습니다.
  ```json
  {"rate": 0.03, "lo": 0.005, "hi": 0.99, "temperature": 1.71, "source": "채린 모델 검증 7절, valid 시드 42, 보류 3%"}
  ```
  (위 lo·hi 는 3시드 평균 예시입니다. 시드 42 값을 받아 바꿔 넣습니다.)
- 모델 파일이 LFS 안내 파일뿐이거나(→ `git lfs pull`) torch·transformers 가 없으면, 서버는 꺼지지 않고 `common/mock_logic.py` 의 예시 판정으로 돌며 시작 로그에 이유를 남깁니다.

## 명령 (server 폴더에서)
```powershell
pip install -r requirements/model.txt                              # torch 2.14.1, transformers 5.23.0
python detect/eval/choose_hold_band.py predictions_seed42.csv      # → detect/hold_band.json
python detect/eval/check_preprocess.py kor_smishing_model_ready.csv
```

## 확인할 것 (태경)
- `predict.py` 는 "전처리 없이 그대로" 넣으라고 되어 있는데 학습 데이터는 `[URL]` 형태입니다.
  서버 점수가 노트북 예측(`predictions_seed42.csv`)과 같은지로 확인합니다.
