# detect — 스미싱 판정 (`/detect`)

태경님이 학습한 모델(M4b KLUE-RoBERTa seed 42)을 서버에 연결하는 곳입니다.

```
server/detect/
├─ detector.py        모델 불러오기 · 점수 → 판정(스미싱 의심 / 주의 필요 / 위험 낮음)   (연결: 유진)
├─ preprocess.py      모델 입력 전처리: 링크 → [URL], 전화번호 → [PHONE]               (규칙: 태경)
├─ hold_band.json     보류 구간 lo·hi 와 온도 T (지금 값은 아래 "확정 값", GitHub 에 올림)
└─ eval/
   ├─ choose_hold_band.py   valid 예측에서 보류 비율로 lo·hi 를 고르는 도구 (초기 방식, 지금 값은 이 도구로 정하지 않음)
   └─ check_preprocess.py   서버 전처리 = 학습 데이터 전처리인지 확인
```

## 흐름
```
문자 → preprocess.py ([URL], [PHONE]) → 모델 → 스미싱 확률 p (0~1)
     → (온도 T 로 보정) → p ≥ hi: smishing(스미싱 의심) / lo ≤ p < hi: suspicious(주의 필요) / p < lo: safe(위험 낮음)
```
- 모델 파일: 저장소 맨 위 `model/best_model_seed42/` (Git LFS). 다른 모델은 `SAFEMATE_MODEL_DIR` 로 시험.
- 학습과 같은 설정: 최대 256토큰, `return_token_type_ids=False`, softmax 1번(스미싱) 확률.
- `hold_band.json` 이 없으면 0.5 기준 두 가지 판정만 합니다. 초기에는 보류 비율 3% 로 구간을 정하기로 했다가, 아래 확정 값으로 바꿨습니다.
- **확정 값 (태경 3구간 판정, 최종 모델 기준, 11/23 수정)**: 시드 42 모델을 온도 **T = 1.71** 로 보정한 뒤 **lo 0.05 / hi 0.8**.
  보정 전 확률로는 **0.0064 / 0.915** 입니다. 비용 가정(스미싱 놓침 20 : 정상 오경고 5 : 확인 수고 1)에서 정했습니다.
  (11/17~11/22 에는 최종 모델이 아닌 실험에서 구한 T = 2.09 가 들어가 있었습니다. 보정 전 0.0021 / 0.947.)
  이 구간에서 주의로 분류된 문자는 test 605건(시드 42) 중 10건(1.7%)입니다(최종보고서 3.3.4).
  서버 시작 로그의 "valid 3%"는 `detector.py` 에 남아 있는 초기 설정값(`HOLD_RATE`)이 찍히는 것으로, 지금 구간의 비율이 아닙니다.
- 채린님 모델 검증 7절도 같은 모델·같은 T(1.71)로 구간을 골랐습니다(0.03 / 0.935, 보정 전 0.0026 / 0.990).
- lo·hi 와 T 는 **한 묶음**입니다. 다른 사람이 구한 T 와 섞으면 안 됩니다 (T 는 서버가 쓰는 모델 파일에서 구한 값이어야 합니다. 다른 모델에서 구한 T 를 쓰면 같은 경계라도 판정이 달라집니다).
  모델이나 시드를 바꾸면 T 와 경계를 다시 구해 `hold_band.json` 만 바꾸면 됩니다 (`temperature` 가 없으면 1 = 보정 안 함).
- 모델 파일이 LFS 안내 파일뿐이거나(→ `git lfs pull`) torch·transformers 가 없으면, 서버는 꺼지지 않고 `common/mock_logic.py` 의 예시 판정으로 돌며 시작 로그에 이유를 남깁니다.

## 명령 (server 폴더에서)
```powershell
pip install -r requirements/model.txt                              # torch 2.14.1, transformers 5.23.0
python detect/eval/choose_hold_band.py predictions_seed42.csv      # 초기 방식(보류 비율). 실행하면 detect/hold_band.json 을 덮어씀
python detect/eval/check_preprocess.py kor_smishing_model_ready.csv
```

## 확인할 것 (태경)
- `predict.py` 는 "전처리 없이 그대로" 넣으라고 되어 있는데 학습 데이터는 `[URL]` 형태입니다.
  서버 점수가 노트북 예측(`predictions_seed42.csv`)과 같은지로 확인합니다.
