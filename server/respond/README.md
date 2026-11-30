# SafeMate /respond 연결 안내

## 업로드할 파일

- `server/respond/responder.py`
- `server/respond/data/response_procedures.json` (v0.3.0)
- 이 문서 `server/respond/README.md`

> 11/16 폴더 정리: 대응 절차 관련 파일을 `server/respond/` 한곳에 모았습니다. 코드 내용은 그대로이고, 위치만 옮겼습니다.
> `main.py` 연결은 끝났습니다 (`from respond import responder`). 평가 도구는 `respond/eval/` (정답표·채점).

DB에는 대응 절차 16개와 출처 11개가 들어 있습니다. 기존 v0.2에서 카드정보 피싱에 따른 부정결제 대응 2개를 추가했습니다.

현재 저장소의 `schemas.py`에 있는 DamageState, Step, CallButton, RespondResponse를 사용합니다. 새 패키지는 필요하지 않습니다.

## main.py에 연결

상단에 추가합니다.

```python
from respond import responder
```

기존 /respond의 반환 줄을 바꿉니다.

```python
@app.post("/respond", response_model=RespondResponse)
def respond(state: DamageState):
    return responder.respond(state)
```

상단 설명의 DB 경로도 `respond/data/response_procedures.json`으로 바꿉니다. JSON 수정 뒤에는 서버를 다시 시작합니다.

## 여섯 답변 처리

여섯 필수 필드와 yes/no/unknown 검증은 기존 DamageState가 수행합니다.
unknown은 yes와 같은 조치를 선택하고 상황 이름에는 ?를 붙입니다.
공통 안내와 각 답변에 해당하는 절차를 합친 뒤, 중복을 제거하고 now, today 순으로 정렬합니다.
결과는 situation, steps, calls 형식으로 반환합니다.
각 step에는 대표 출처 한 개를 반환하며 추가 근거는 JSON에 보존됩니다.

## Q6 소액·카드결제

질문 개수와 필드명은 유지합니다.
Q6은 결제 종류를 따로 받지 않으므로 다음 두 안내를 조건부로 함께 제공합니다.

- 휴대전화 요금에 합산된 결제 피해라면 통신사 내역 확인·신고·증빙 확보·정정 요청
- 카드정보 피싱에 따른 카드 부정결제라면 카드사 내역 확인·정지·재발급 등 요청, 경찰 신고, 카드사 배상·보상 신청

각 안내의 제목과 상세 문구에 적용 조건을 적었습니다. 부정결제가 확인됐다고 단정하거나 환급 결과·기한을 보장하지 않습니다.
Q6 yes/unknown에서도 카드 피해 신고 안내와 연결된 112 버튼이 먼저 표시되고 118이 이어집니다.
경찰 신고·확인원 요청 안내는 Q5와 Q6에서 재사용하며 한 번만 표시합니다.

카드 대응 근거는 BC카드 공식 사이트에 게시된 금융감독원 소비자경보입니다.
https://www.bccard.com/app/card/app/FinanceCautionView.do?listgo=1&newsno=310

## 확정 PDF 기준

기준 문서는 「SafeMate 전체 아키텍처·역할 분담·API 명세 초안 1110」의 4-2, 4-3, 5-5, 7-4절입니다.
Q2는 문서대로 앱 설치를 의미합니다.
받은 schemas.py의 Q2 설명에 있는 '앱이나 프로필'은 통합 시 '앱'으로 맞춥니다. installed_app 필드명과 선택 코드는 그대로 사용합니다.

Q6의 '(카드결제)' 표기를 반영해 휴대전화 소액결제와 카드정보 피싱 부정결제 안내를 조건부로 함께 제공합니다.
Q6 하나로 결제 종류를 구분하지 않으므로 이 두 안내를 함께 선택하는 방식은 구현 시 정한 규칙입니다.
PDF에서 Q6의 세부 분기 방식까지 지정한 것은 아닙니다.

## 검증

제공된 schemas.py를 사용해 새 선택 코드의 답변 조합 729개와 Pydantic 입력 검증 19개를 확인했습니다.
Q6 yes/unknown에서 카드 대응 2개 포함, 휴대전화 소액결제 대응 포함, 112 우선, 공통 신고 안내 중복 제거를 확인했습니다.
카드사별 보상 가능 여부와 추가 서류는 해당 카드사에서 확인하도록 안내합니다.
통합 후 확인한 것: `main.py` 연결과 앱 연동, 답변 조합 729개의 서버 응답과 잘못된 입력의 HTTP 422 응답(`server/tests/test_api.py`), 정답표 71개 사례(`respond/eval/`, 정답표 작성은 유진).
아직 확인하지 않은 것: 동시 요청 성능, 공식 안내의 독립 검수.

