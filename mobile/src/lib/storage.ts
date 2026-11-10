// 이 휴대폰 안에만 저장하는 것들: 확인 기록, 서비스 개선 참여 여부.
// 서버로는 아무것도 보내지 않는다 (서버 전송은 api.collect 에서, 동의한 경우에만).
import AsyncStorage from "@react-native-async-storage/async-storage";
import type { DetectResponse, ExplainResponse, FeedbackLabel, InputMethod, UserLabel } from "./types";

const HISTORY_KEY = "safemate.history.v1";
const CONSENT_KEY = "safemate.consent.v1";
const MAX_RECORDS = 50; // 오래된 기록부터 자동으로 지운다

export interface HistoryRecord {
  id: string;
  createdAt: string; // ISO
  text: string;
  sender: string;
  method: InputMethod;
  detect: DetectResponse;
  explain: ExplainResponse;
  feedback?: { label: FeedbackLabel; user_label: UserLabel };
  submissionId?: string; // 서비스 개선용으로 보낸 경우 서버가 준 번호
}

export const newId = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);

export async function loadHistory(): Promise<HistoryRecord[]> {
  try {
    const raw = await AsyncStorage.getItem(HISTORY_KEY);
    const list = raw ? (JSON.parse(raw) as HistoryRecord[]) : [];
    return Array.isArray(list) ? list : [];
  } catch {
    return []; // 저장소가 깨졌으면 빈 기록으로 시작
  }
}

async function saveHistory(list: HistoryRecord[]) {
  await AsyncStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(0, MAX_RECORDS)));
}

export async function addRecord(r: HistoryRecord) {
  const list = await loadHistory();
  await saveHistory([r, ...list.filter((x) => x.id !== r.id)]);
}

export async function patchRecord(id: string, patch: Partial<HistoryRecord>) {
  const list = await loadHistory();
  await saveHistory(list.map((x) => (x.id === id ? { ...x, ...patch } : x)));
}

export async function deleteRecord(id: string) {
  const list = await loadHistory();
  await saveHistory(list.filter((x) => x.id !== id));
}

export async function clearHistory() {
  await AsyncStorage.removeItem(HISTORY_KEY);
}

export async function loadConsent(): Promise<boolean> {
  try {
    return (await AsyncStorage.getItem(CONSENT_KEY)) === "1";
  } catch {
    return false; // 알 수 없으면 참여하지 않는 것으로 본다
  }
}

export async function saveConsent(on: boolean) {
  await AsyncStorage.setItem(CONSENT_KEY, on ? "1" : "0");
}
