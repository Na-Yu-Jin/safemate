// 15 앱 정보 · 서비스 개선 참여(데이터 동의) · 기록 관리 / 16 참여 동의 확인(시스템 알림창)
import { useFocusEffect } from "expo-router";
import { Check, X } from "lucide-react-native";
import { useCallback, useEffect, useState } from "react";
import { Alert, Pressable, StyleSheet, Switch, Text, View } from "react-native";
import { BackBar, Divider, Note, Screen, t } from "@/components/ui";
import { APP_VERSION, USE_SERVER, api } from "@/lib/api";
import DB from "@/lib/response_procedures.json";
import { maskText } from "@/lib/mask";
import { clearHistory, loadHistory } from "@/lib/storage";
import { useFlow } from "@/lib/store";
import { C } from "@/lib/theme";

const SENT = ["이름·전화번호·계좌번호를 가린 문자 내용", "판정 결과와 “맞았나요?” 답변", "발신번호 종류 (휴대폰·대표번호·국제발신)"];
const NOT_SENT = ["캡처 사진 원본", "발신번호 자체", "기기 정보·위치·연락처"];
const EXAMPLE = "[한빛택배] 홍길동님 주소 확인 http://hanbit-dlvr.xyz/k2Rx 문의 010-1234-5678";

export default function SettingsScreen() {
  const { consent, setConsent } = useFlow();
  const [count, setCount] = useState(0);
  const [model, setModel] = useState<string | null>(null);
  useFocusEffect(useCallback(() => { loadHistory().then((l) => setCount(l.length)); }, []));
  // 서버 모드면 /health 에서 실제 판정 모델 이름을 받아 온다
  useEffect(() => { api.health().then((h) => setModel(h?.detector ?? null)).catch(() => setModel(null)); }, []);
  const modelText = !USE_SERVER ? "데모 모드 (예시 규칙)" : model ? modelLabel(model) : "서버 연결 확인 중";

  function toggle(on: boolean) {
    if (!on) { setConsent(false); return; }
    Alert.alert(
      "서비스 개선에 참여할까요?",
      "앞으로 확인하는 문자를 개인정보를 가린 뒤 개발팀 서버에 저장해 판정 모델을 개선하는 데 써요. 언제든 끌 수 있어요.",
      [{ text: "취소", style: "cancel" }, { text: "참여하기", onPress: () => setConsent(true) }],
    );
  }

  function clearAll() {
    Alert.alert("기록을 모두 지울까요?", "이 휴대폰에 저장된 확인 기록이 모두 지워져요.", [
      { text: "취소", style: "cancel" },
      { text: "모두 지우기", style: "destructive", onPress: async () => { await clearHistory(); setCount(0); } },
    ]);
  }

  return (
    <Screen top={<BackBar title="앱 정보" />}>
      <View style={s.switchRow}>
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={t.secTitle}>서비스 개선 참여</Text>
          <Text style={s.desc}>확인한 문자를 판정 정확도를 높이는 데 쓰도록 보내요. 기본은 꺼져 있어요.</Text>
        </View>
        <Switch
          value={consent} onValueChange={toggle}
          trackColor={{ true: C.primary, false: C.line }} thumbColor={C.white} ios_backgroundColor={C.line}
          accessibilityLabel="서비스 개선 참여"
        />
      </View>

      <View style={{ marginTop: 22, gap: 8 }}>
        <Text style={s.colTitle}>보내는 것</Text>
        {SENT.map((x) => <Line key={x} ok text={x} />)}
      </View>
      <View style={{ marginTop: 20, gap: 8 }}>
        <Text style={s.colTitle}>보내지 않는 것</Text>
        {NOT_SENT.map((x) => <Line key={x} text={x} />)}
      </View>

      <Text style={[t.label, { marginTop: 24 }]}>이렇게 가린 뒤 보내요</Text>
      <View style={s.example}>
        <Text style={s.exLabel}>받은 문자</Text>
        <Text style={s.exText}>{EXAMPLE}</Text>
        <Text style={[s.exLabel, { marginTop: 12, color: C.primary }]}>보내는 내용</Text>
        <Text style={[s.exText, { color: C.primary, fontWeight: "500" }]}>{maskText(EXAMPLE).text}</Text>
      </View>
      {!USE_SERVER && <Note style={{ marginTop: 14 }}>지금은 데모 모드라 켜도 아무것도 보내지 않아요.</Note>}

      <Divider />
      <Text style={t.secTitle}>기록</Text>
      <View style={s.kv}>
        <Text style={s.k}>이 휴대폰에 저장된 기록</Text>
        <Text style={s.v}>{count}건</Text>
      </View>
      <Pressable hitSlop={8} disabled={count === 0} onPress={clearAll} style={{ marginTop: 14, opacity: count === 0 ? 0.35 : 1 }}>
        <Text style={s.danger}>기록 모두 지우기</Text>
      </Pressable>

      <Divider />
      <Text style={t.secTitle}>앱 정보</Text>
      <View style={s.kv}><Text style={s.k}>버전</Text><Text style={s.v}>{APP_VERSION}</Text></View>
      <View style={s.kv}><Text style={s.k}>판정 모델</Text><Text style={s.v}>{modelText}</Text></View>
      <View style={s.kv}><Text style={s.k}>근거 자료</Text><Text style={s.v}>{"KISA·금융위원회·경찰청 등\n공식 문서 14개"}</Text></View>
      <View style={s.kv}><Text style={s.k}>대응 절차</Text><Text style={s.v}>공식 절차 {Object.keys(DB.procedures).length}개</Text></View>
      <Note style={{ marginTop: 24 }}>판정은 참고용이에요. 의심되면 해당 기관의 공식 앱이나 대표번호로 직접 확인하세요.</Note>
    </Screen>
  );
}

// detector.name() 값 → 사람이 읽는 이름 (예: m4b-klue-roberta-s42 → KLUE-RoBERTa (M4b))
function modelLabel(name: string) {
  if (name === "mock-rule") return "예시 규칙 (모델 연결 전)";
  const n = name.toLowerCase();
  const tag = n.match(/^(m\d+b?)/)?.[1]?.toUpperCase();
  const base = n.includes("roberta") ? "KLUE-RoBERTa" : n.includes("kcbert") ? "KcBERT" : n.includes("electra") ? "KoELECTRA"
    : n.includes("tfidf") ? "TF-IDF + LR" : name;
  return tag && base !== name ? `${base} (${tag})` : base;
}

function Line({ ok = false, text }: { ok?: boolean; text: string }) {
  const Icon = ok ? Check : X;
  return (
    <View style={{ flexDirection: "row", gap: 8 }}>
      <Icon size={16} strokeWidth={2.6} color={ok ? C.primary : C.danger} style={{ marginTop: 2 }} />
      <Text style={s.lineText}>{text}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  switchRow: { flexDirection: "row", alignItems: "center", gap: 16, paddingTop: 8 },
  desc: { fontSize: 14, lineHeight: 21, color: C.text2 },
  colTitle: { fontSize: 14, fontWeight: "700", color: C.text },
  lineText: { flex: 1, fontSize: 14, lineHeight: 20, color: C.text },
  example: { marginTop: 10 },
  exLabel: { fontSize: 12, fontWeight: "700", color: C.text2 },
  exText: { fontSize: 14, lineHeight: 22, color: C.text, marginTop: 4 },
  kv: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", marginTop: 14 },
  k: { fontSize: 14, color: C.text2 },
  v: { fontSize: 14, fontWeight: "700", color: C.text, flexShrink: 1, textAlign: "right", marginLeft: 16 },
  danger: { fontSize: 15, fontWeight: "700", color: C.danger },
});
