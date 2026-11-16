// 화면에서 서버를 부르는 함수 모음.
// .env 에 EXPO_PUBLIC_USE_SERVER=1 이 있으면 노트북의 FastAPI(포트 8000)를 부르고,
// 없으면 앱 안의 가짜(mock) 로직이 응답한다. (.env 를 바꾼 뒤에는 npx expo start -c 로 다시 켜기)
import Constants from "expo-constants";
import { SAMPLE_SMISHING, mockDetect, mockExplain, mockRespond } from "./mock";
import type {
  CollectRequest, CollectResponse, DamageState, DetectResponse, ExplainResponse, FeedbackRequest,
  OcrResponse, RespondResponse, UserStatus, Verdict,
} from "./types";

export const USE_SERVER = process.env.EXPO_PUBLIC_USE_SERVER === "1";
export const APP_VERSION = Constants.expoConfig?.version ?? "dev";

// Expo가 이미 알고 있는 노트북 IP(QR 주소)를 그대로 써서 서버 주소를 만든다.
function serverUrl() {
  if (process.env.EXPO_PUBLIC_API_URL) return process.env.EXPO_PUBLIC_API_URL.replace(/\/$/, "");
  const host = Constants.expoConfig?.hostUri?.split(":")[0];
  return `http://${host ?? "localhost"}:8000`;
}
export const API_URL = serverUrl();

/** 화면에서 오류 종류에 맞는 문구를 보여 주기 위한 에러 */
export class ApiError extends Error {
  constructor(public kind: "timeout" | "network" | "server" | "empty", message: string, public status?: number) {
    super(message);
  }
}

/** 오류 → 화면 문구와 아이콘 종류 (11 오류 · 다시 시도) */
export function errorText(e: unknown): { title: string; message: string; kind: "network" | "timeout" | "empty" | "image" | "server" | "invalid" } {
  const err = e instanceof ApiError ? e : null;
  if (err?.kind === "timeout") return { kind: "timeout", title: "응답이 너무 늦어요", message: "잠시 후 다시 시도해 주세요." };
  if (err?.kind === "empty") return { kind: "empty", title: "글자를 찾지 못했어요", message: "문자 내용이 잘 보이게 캡처해서 다시 올리거나, 직접 붙여넣어 주세요." };
  if (err?.kind === "server") {
    if (err.status === 400) return { kind: "image", title: "이미지 파일만 올릴 수 있어요", message: "사진 앨범의 캡처 이미지를 골라 주세요." };
    if (err.status === 413) return { kind: "image", title: "10MB 이하 사진만 올릴 수 있어요", message: "문자 부분만 잘라서 다시 올려 주세요." };
    if (err.status === 422) return { kind: "invalid", title: "요청을 처리하지 못했어요", message: "다시 시도해 주세요." };
    return { kind: "server", title: "서버에서 문제가 생겼어요", message: err.message || "잠시 후 다시 시도해 주세요." };
  }
  return {
    kind: "network",
    title: "서버에 연결하지 못했어요",
    message: USE_SERVER ? `노트북 서버(${API_URL})가 켜져 있고\n같은 와이파이인지 확인해 주세요.` : "인터넷 연결을 확인해 주세요.",
  };
}

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function request<T>(path: string, init: RequestInit, timeoutMs: number): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, signal: ctrl.signal });
  } catch (e) {
    const aborted = (e as Error)?.name === "AbortError";
    throw new ApiError(aborted ? "timeout" : "network", aborted ? "시간 초과" : "연결 실패");
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    let detail = "";
    try { detail = (await res.json())?.detail ?? ""; } catch { /* 본문 없음 */ }
    throw new ApiError("server", typeof detail === "string" ? detail : "", res.status);
  }
  return res.json() as Promise<T>;
}

const post = <T,>(path: string, body: unknown, timeoutMs = 20000) =>
  request<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }, timeoutMs);

export const api = {
  /** 앱 정보 화면의 판정 모델 이름 (서버 모드일 때만) */
  async health(): Promise<{ ok: boolean; detector?: string; ocr_engine?: string } | null> {
    if (!USE_SERVER) return null;
    return request("/health", { method: "GET" }, 5000);
  },
  async detect(text: string, sender?: string): Promise<DetectResponse> {
    if (USE_SERVER) return post("/detect", { text, sender }, 15000);
    await wait(700);
    return mockDetect(text, sender);
  },
  /** userStatus 가 null 이면 질문 전(단계 s0), 있으면 피해 상황 질문 뒤 재호출 */
  async explain(text: string, verdict: Verdict, userStatus: UserStatus | null = null): Promise<ExplainResponse> {
    if (USE_SERVER) return post("/explain", { text, verdict, user_status: userStatus }, 30000); // LLM이 붙으면 오래 걸릴 수 있다
    await wait(900);
    return mockExplain(text, verdict, userStatus);
  },
  async respond(state: DamageState): Promise<RespondResponse> {
    if (USE_SERVER) return post("/respond", state, 15000);
    await wait(400);
    return mockRespond(state);
  },
  async ocr(uri: string, mimeType = "image/jpeg"): Promise<OcrResponse> {
    let res: OcrResponse;
    if (!USE_SERVER) {
      await wait(900);
      res = { text: SAMPLE_SMISHING, confidence: 0.92, engine: "mock", sender: "+82 10-4821-7730" };
    } else {
      const form = new FormData();
      // React Native에서 파일을 보낼 때는 { uri, name, type } 형태로 넣는다
      form.append("image", { uri, name: "capture.jpg", type: mimeType } as unknown as Blob);
      res = await request<OcrResponse>("/ocr", { method: "POST", body: form }, 60000); // CPU OCR은 수십 초 걸릴 수 있다
    }
    if (!res.text.trim()) throw new ApiError("empty", "글자 없음");
    return res;
  },
  /** 서비스 개선 참여에 동의한 경우에만 부른다. 서버를 안 쓰는 데모 모드에서는 아무것도 보내지 않는다. */
  async collect(body: CollectRequest): Promise<CollectResponse | null> {
    if (!USE_SERVER) return null;
    return post("/collect", body, 10000);
  },
  async feedback(id: string, body: FeedbackRequest): Promise<void> {
    if (!USE_SERVER) return;
    await post(`/collect/${encodeURIComponent(id)}/feedback`, body, 10000);
  },
};
