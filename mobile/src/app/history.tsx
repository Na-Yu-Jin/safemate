// 09 기록 — 이 휴대폰에만 저장된 확인 기록. 누르면 그때의 결과를 다시 본다.
import { useFocusEffect, useRouter } from "expo-router";
import { ChevronRight, Clock, Lock } from "lucide-react-native";
import { useCallback, useState } from "react";
import { Alert, Pressable, StyleSheet, Text, View } from "react-native";
import { Button, Chip, Screen, TitleBar } from "@/components/ui";
import { clearHistory, loadHistory, type HistoryRecord } from "@/lib/storage";
import { useFlow } from "@/lib/store";
import { C, type Tone } from "@/lib/theme";
import type { Verdict } from "@/lib/types";

const CHIP: Record<Verdict, { tone: Tone; label: string }> = {
  smishing: { tone: "danger", label: "스미싱 의심" },
  suspicious: { tone: "warn", label: "주의 필요" },
  safe: { tone: "safe", label: "위험 낮음" },
};

function when(iso: string) {
  const d = new Date(iso);
  const now = new Date();
  const hm = `${d.getHours() < 12 ? "오전" : "오후"} ${((d.getHours() + 11) % 12) + 1}:${String(d.getMinutes()).padStart(2, "0")}`;
  const sameDay = d.toDateString() === now.toDateString();
  const yesterday = new Date(now.getTime() - 86400000).toDateString() === d.toDateString();
  if (sameDay) return `오늘 ${hm}`;
  if (yesterday) return `어제 ${hm}`;
  return `${d.getMonth() + 1}월 ${d.getDate()}일 ${hm}`;
}

export default function HistoryScreen() {
  const router = useRouter();
  const { update } = useFlow();
  const [list, setList] = useState<HistoryRecord[] | null>(null);

  useFocusEffect(useCallback(() => { loadHistory().then(setList); }, []));

  function open(r: HistoryRecord) {
    update({
      text: r.text, sender: r.sender, method: r.method, detect: r.detect, explain: r.explain, explainFailed: false,
      respond: undefined, recordId: r.id, feedback: r.feedback, fromHistory: true,
    });
    router.push("/result");
  }

  function clearAll() {
    Alert.alert("기록을 모두 지울까요?", "이 휴대폰에 저장된 확인 기록이 모두 지워져요.", [
      { text: "취소", style: "cancel" },
      { text: "모두 지우기", style: "destructive", onPress: async () => { await clearHistory(); setList([]); } },
    ]);
  }

  const empty = list !== null && list.length === 0;

  return (
    <Screen
      tabs
      center={empty}
      top={
        <TitleBar
          title="기록"
          right={list && list.length > 0 ? (
            <Pressable hitSlop={8} onPress={clearAll}><Text style={s.clear}>전체 삭제</Text></Pressable>
          ) : undefined}
        />
      }
    >
      {empty ? (
        <View style={{ alignItems: "center", gap: 8 }}>
          <View style={s.emptyIcon}><Clock size={28} color={C.primary} /></View>
          <Text style={s.emptyTitle}>아직 확인한 문자가 없어요</Text>
          <Text style={s.emptySub}>확인한 문자는 이 휴대폰에만 저장돼요</Text>
          <Button variant="soft" label="문자 확인하러 가기" style={{ marginTop: 20, paddingHorizontal: 28 }} onPress={() => router.replace("/")} />
        </View>
      ) : (
        <>
          <View style={s.privacy}>
            <Lock size={14} color={C.text3} />
            <Text style={s.privacyText}>기록은 이 휴대폰에만 저장되고, 최근 50건까지 남아요</Text>
          </View>
          {(list ?? []).map((r) => {
            const c = CHIP[r.detect.verdict];
            return (
              <Pressable key={r.id} style={({ pressed }) => [s.row, pressed && { opacity: 0.6 }]} onPress={() => open(r)}>
                <View style={{ flex: 1, gap: 8 }}>
                  <View style={s.rowHead}>
                    <Chip tone={c.tone} label={c.label} small />
                    <Text style={s.date}>{when(r.createdAt)}</Text>
                    {r.method === "ocr" && <Text style={s.date}>· 캡처</Text>}
                  </View>
                  <Text style={s.preview} numberOfLines={2}>{r.text.replace(/\s*\n\s*/g, " ")}</Text>
                </View>
                <ChevronRight size={18} color={C.text3} />
              </Pressable>
            );
          })}
        </>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  clear: { fontSize: 14, fontWeight: "500", color: C.text2 },
  privacy: { flexDirection: "row", alignItems: "center", gap: 6, paddingBottom: 6 },
  privacyText: { fontSize: 13, color: C.text3 },
  row: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 18, borderBottomWidth: 1, borderBottomColor: C.line },
  rowHead: { flexDirection: "row", alignItems: "center", gap: 8 },
  date: { fontSize: 13, color: C.text3 },
  preview: { fontSize: 15, lineHeight: 22, color: C.text },
  emptyIcon: { width: 64, height: 64, borderRadius: 32, backgroundColor: C.primarySoft, alignItems: "center", justifyContent: "center", marginBottom: 12 },
  emptyTitle: { fontSize: 17, fontWeight: "700", color: C.text, letterSpacing: -0.4 },
  emptySub: { fontSize: 13, color: C.text2 },
});
