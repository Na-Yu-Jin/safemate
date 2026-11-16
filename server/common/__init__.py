"""여러 기능이 같이 쓰는 코드 (유진)

- privacy.py    개인정보 가리기 (/collect 저장 전. 앱 mobile/src/lib/mask.ts 와 같은 규칙)
- db.py         서비스 개선용 수집 DB (SQLite 파일 하나, server/data/collected.db — GitHub 에 안 올라감)
- mock_logic.py 모델·RAG 를 못 쓸 때 대신 쓰는 예시 판정·설명 (앱 mobile/src/lib/mock.ts 와 같은 규칙)
"""
