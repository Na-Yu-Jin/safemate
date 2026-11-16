# ocr — 문자 캡처 → 글자

서버 `/ocr` 이 쓰는 코드와, OCR 정확도를 재는 도구를 한곳에 모았습니다. (담당: 유진)

```
server/ocr/
├─ __init__.py        밖에서 쓰는 것: read_text(), OcrResult, ENGINE
├─ engine.py          엔진 고르기(EasyOCR / Google Vision / mock), 이미지 손질, 흐린 부분 다시 읽기
├─ cleanup.py         읽은 글자 정리: 상태 표시줄 지우기, 발신번호 빼기, 링크 고치기, 잘린 링크 잇기
└─ eval/
   ├─ ocr_batch.py           캡처 폴더 → OCR 결과 CSV (CER, 링크 도메인 일치, 상태), 개선 전후 비교
   └─ make_synthetic_caps.py 데이터셋 문자를 캡처처럼 그린 평가용 이미지 + 정답 CSV 만들기
```

설치는 `server/requirements/ocr.txt` 를 씁니다 (server 폴더에서 `pip install -r requirements/ocr.txt`).

## 서버에서 쓰는 법
```python
import ocr
r = ocr.read_text(image_bytes)   # OcrResult(text, confidence, engine, sender)
```
- 엔진: 환경변수 `OCR_ENGINE` = `easyocr`(기본) / `google`(`GOOGLE_VISION_API_KEY` 필요) / `mock`
- easyocr 가 없으면 자동으로 mock(예시 문자)으로 돌고 서버 시작 로그에 알려 줍니다.
- 이미지는 메모리에서만 읽고 저장하지 않습니다.

## 앱이 보내는 이미지
앱은 사진 보관함에서 고른 캡처를 **자르지 않고 화면 전체 그대로** 보냅니다 (JPEG 품질 0.8).
그래서 상태 표시줄·날짜 구분선·발신자 줄·입력창 글자를 `cleanup.py` 가 지운 뒤의 글자가 `/detect` 로 가고,
OCR 정확도도 **"화면 전체를 넣고 정리까지 한 결과 vs 말풍선 정답"** 으로 보고합니다 (`ocr_batch.py` 의 `cer`).
정리 규칙이 못 지운 UI 글자는 그대로 오류로 잡히므로, 이 값이 곧 앱이 실제로 받는 품질입니다.

사용자가 말풍선만 잘라 올려도 같은 코드로 읽습니다. 다른 점은 하나:
- **발신번호는 화면 전체 캡처로 보일 때만 찾습니다** (세로/가로 1.8 이상, 또는 상태 표시줄 바로 밑 줄).
  잘라 낸 캡처의 첫 줄이 번호뿐인 본문(`1588-0000`)이어도 발신번호로 빼지 않고 본문에 남깁니다.
- 평가는 두 세트로 따로 냅니다: **전체 화면(대표, 앱 기본)** / **잘라 낸 화면(최선의 경우)**. 발신번호 추출률은 전체 화면 세트로만 봅니다.

## 정확도 개선 스위치 (`engine.py` 의 `DEFAULT_OPTS`)
| 이름 | 하는 일 | 노리는 문제 |
| --- | --- | --- |
| `keep_resolution` | 원본 해상도로 읽고, 가로 900px 보다 좁으면 2배로 키움 (예전: 1600px 로 축소) | 작은 글자, 메신저로 받아 줄어든 캡처 |
| `dark_invert` | 화면이 어두우면 밝은 바탕으로 뒤집어 읽음 | 다크 모드 |
| `retry_low` | 확신이 낮은 덩어리만 잘라 3배 확대·대비 올려 다시 읽고, 더 확신하는 쪽을 씀 | 흐린 글자 |
| `join_url_lines` | 줄 끝에서 잘린 링크를 다음 줄과 이어 붙임 | 문자 앱이 긴 링크를 줄 끝에서 끊음 |

스위치를 켠다고 정확도가 저절로 오르지는 않습니다. **같은 캡처로 재서 도움이 되는 것만 켜 둡니다.**

## 정확도 재는 법 (server 폴더에서)
```powershell
pip install -r requirements/ocr.txt
# 1) 평가용 캡처가 없으면 데이터셋 test 문자로 90장 만들기 (스미싱 15 + 정상 15, 각각 밝은 화면·다크 모드·저화질)
python ocr/eval/make_synthetic_caps.py 데이터셋경로\ready.csv caps --font C:/Windows/Fonts/malgun.ttf
# 2) 예전 처리(baseline) vs 지금 처리(full)
python ocr/eval/ocr_batch.py caps --answers answers.csv --compare
# 3) 스위치를 하나씩 끈 결과까지 (어느 항목이 도움이 되는지). CPU 에서 6번 돌려 수십 분 걸림
python ocr/eval/ocr_batch.py caps --answers answers.csv --ablate
```
- `no_X` 결과가 `full` 보다 좋으면 그 항목 X 는 `DEFAULT_OPTS` 에서 `False` 로 바꿉니다.
- 그림으로 만든 캡처는 실제보다 깨끗합니다 → **전후 비교용**. 발표할 정확도는 실제 캡처(개인정보 가린 것) 30장으로 같은 명령을 돌려서 냅니다.
- 정답 CSV 형식: `file,text` (이미지 파일 이름, 사람이 옮겨 적은 원래 문자)

| 지표 | 뜻 |
| --- | --- |
| `cer` | 글자 오류율 = 편집 거리 / 정답 글자 수 (공백 무시). 낮을수록 좋음 |
| `url_ok` | 정답 속 링크 도메인이 인식 결과에도 그대로 있는지. 스미싱 판별에 가장 중요 |
| `url_loose` | 점·슬래시·공백을 빼고 보면 도메인 글자가 다 있는지 (사람이 알아볼 만큼은 읽혔나) |
| `sender` (요약) | 발신번호를 뽑은 장수 |
| `status` | success / partial(신뢰도 0.6 미만) / empty / failed / unsupported |

## 실제 캡처 검증 (채린, 11/16, 아이폰 다크 모드 20장, 예전 코드 기준)
| 지표 | 값 |
| --- | --- |
| 화면 전체 CER | 0.457 (UI 글자가 남아 부풀려짐) |
| 본문만 CER (UI 줄 근사 제거) | 0.094 |
| 링크 도메인 정확 | 2 / 9 |
| 발신번호 추출 | 15 / 20 |

반영한 것 (11/16):
- 링크 끝 `.run .it .la .to` 등 추가. 영어 단어와 같은 것은 바로 뒤에 `/`(또는 `/`로 잘못 읽은 l·I·1)가 붙었을 때만 고침 → `sw runlu` → `sw.run/u`, `linkr itl` → `linkr.it/`, `go to school` 은 그대로.
- 발신자 줄: 끝의 `>`, 세 자리 대표번호(`114`), iMessage 이메일도 발신자로. 앱은 `+82 10-…` 를 국내 휴대폰으로 분류.
- 지우는 UI 줄 추가: 연도가 붙은 날짜 구분선, `문자 메시지 · SMS`, 사진 타임스탬프, 상태 표시줄 숫자.
- `ocr_batch.py` 에 `url_loose`(점·슬래시를 빼고 도메인 글자가 다 있는지)와 발신번호 추출 수 추가.

남은 한계: 링크 앞에 붙는 잡글자(`lllinkr.it`)처럼 글자 자체를 잘못 읽은 경우는 규칙으로 못 고칩니다.
→ 앱의 인식 결과 확인 화면에서 사용자가 링크를 고치게 하고, 판정은 링크 문자열보다 본문 내용에 기대도록 합니다.

## 지금까지 잰 것 (11/12)
- 링크 잇기·링크 고치기(글자는 완벽히 읽혔다고 가정한 후처리만): 그린 캡처 속 링크 21개 중 도메인이 온전한 것 **14 → 21**.
- 이때 예전 `fix_urls` 버그를 찾아 고침: 제대로 읽힌 링크의 첫 글자를 지웠음 (`https://lifelong…` → `https://ifelong…`, `http://1004.kr` → `http://004.kr`).
- 해상도·다크 모드·다시 읽기는 EasyOCR 로 아직 못 쟀음 → 위 2)·3) 으로 측정 필요.
