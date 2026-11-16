from pathlib import Path
import sys
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

MODEL_DIR = Path(__file__).parent / "best_model_seed42"  # model/ 폴더 안으로 옮김 (11/16)
MAX_LEN = 256      # 학습 때와 동일
THRESHOLD = 0.5    # 학습 때와 동일


class SmishingDetector:
    def __init__(self, model_dir=MODEL_DIR, device=None):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir)
        self.model = (
            AutoModelForSequenceClassification.from_pretrained(model_dir)
            .to(self.device)
            .eval()
        )

    @torch.no_grad()
    def predict(self, texts):
        """str 하나 또는 str 리스트를 받아 dict 또는 dict 리스트를 반환.
        label 1 = 스미싱, prob = 스미싱 확률. 입력 문자는 전처리 없이 그대로 넣을 것."""
        single = isinstance(texts, str)
        if single:
            texts = [texts]
        enc = self.tokenizer(
            texts,
            truncation=True,
            max_length=MAX_LEN,
            padding=True,
            return_tensors="pt",
            return_token_type_ids=False,
        ).to(self.device)
        prob = torch.softmax(self.model(**enc).logits, dim=-1)[:, 1].cpu().tolist()
        out = [{"prob": round(p, 4), "label": int(p >= THRESHOLD)} for p in prob]
        return out[0] if single else out


if __name__ == "__main__":
    # 사용법: python model/predict.py            → 샘플 2건 테스트 (저장소 맨 위에서)
    #        python model/predict.py "문자 내용"  → 입력한 문자 판정
    det = SmishingDetector()
    texts = sys.argv[1:] or [
        "[국외발신] 택배 배송 실패. 주소 확인 필요: [URL]",
        "내일 3시에 회의 가능하세요?",
    ]
    for t, r in zip(texts, det.predict(texts)):
        print(r, "|", t)