"""SafeMate RAG — /explain (공식 자료 근거 위험 설명). 담당: 예원

사용 (server/main.py):
    from rag import explain as rag_explain, RagUnavailable

무거운 패키지(langchain, google-genai)는 explain()을 처음 부를 때 불러옵니다.
그래서 이 패키지를 import만 해도 서버 시작이나 pytest가 느려지지 않습니다.
"""


class RagUnavailable(RuntimeError):
    """검색 DB·Gemini를 쓸 수 없을 때 (서버에서 503으로 돌려주기)"""


def explain(text, verdict, user_status=None):
    from . import explainer
    return explainer.explain(text, verdict, user_status)


def warmup():
    """서버 시작 때 호출하면 첫 요청이 느려지지 않습니다 (bge-m3 로딩 약 수십 초)"""
    from . import explainer
    explainer.warmup()


__all__ = ["explain", "warmup", "RagUnavailable"]
