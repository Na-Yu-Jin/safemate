# model — 스미싱 판정 모델 (태경)

```
model/
├─ best_model_seed42/   M4b KLUE-RoBERTa seed 42 (model.safetensors 442MB, Git LFS)
├─ predict.py           모델만 따로 시험 (서버 없이)
└─ requirements.txt     학습·시험 환경 (torch 2.14.1, transformers 5.23.0)
```

- 서버는 `server/detect/detector.py` 가 이 폴더의 모델을 자동으로 불러옵니다.
- 모델 파일 받기: `git lfs pull` (받기 전에는 `model.safetensors` 가 135바이트짜리 안내 파일).
  LFS 무료 한도가 작아서(다운로드 월 1GB) 서버를 돌릴 사람만 받습니다. 필요 없으면 `git lfs install --skip-smudge`.
- 시험: 저장소 맨 위에서 `python model/predict.py "문자 내용"`
