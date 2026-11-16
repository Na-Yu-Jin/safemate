// 화면 사이에 넘기는 상태 (입력 문자, 판정, 설명, 대응) + 서비스 개선 참여 여부
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { loadConsent, saveConsent } from "./storage";
import type { DetectResponse, ExplainResponse, FeedbackLabel, InputMethod, RespondResponse, UserLabel, UserStatus } from "./types";

export interface Flow {
  text: string;
  sender: string;
  method: InputMethod;
  detect?: DetectResponse;
  explain?: ExplainResponse;
  explainFailed?: boolean; // 첫 /explain 이 실패·시간 초과 → 판정과 대응 안내는 그대로 보여 준다
  respond?: RespondResponse;
  userStatus?: UserStatus; // 피해 상황 질문 6개의 답
  explainStatus?: ExplainResponse; // 질문 뒤 user_status 를 담아 다시 부른 /explain (단계별 근거)
  recordId?: string; // 기기 기록에 저장된 번호
  feedback?: { label: FeedbackLabel; user_label: UserLabel };
  fromHistory?: boolean; // 기록 화면에서 연 결과인지
}

const EMPTY: Flow = { text: "", sender: "", method: "paste" };

const Ctx = createContext<{
  flow: Flow;
  update: (patch: Partial<Flow>) => void;
  reset: () => void;
  consent: boolean;
  setConsent: (on: boolean) => void;
} | null>(null);

export function FlowProvider({ children }: { children: React.ReactNode }) {
  const [flow, setFlow] = useState<Flow>(EMPTY);
  const [consent, setConsentState] = useState(false);

  useEffect(() => { loadConsent().then(setConsentState); }, []);

  const update = useCallback((patch: Partial<Flow>) => setFlow((f) => ({ ...f, ...patch })), []);
  const reset = useCallback(() => setFlow(EMPTY), []);
  const setConsent = useCallback((on: boolean) => {
    setConsentState(on);
    saveConsent(on).catch(() => {});
  }, []);

  return <Ctx.Provider value={{ flow, update, reset, consent, setConsent }}>{children}</Ctx.Provider>;
}

export function useFlow() {
  const v = useContext(Ctx);
  if (!v) throw new Error("FlowProvider 안에서만 쓸 수 있어요");
  return v;
}
