// 06 피해 상황 확인 — 고정된 6개 질문 → respond
import { useRouter } from "expo-router";
import { useState } from "react";
import { Alert, Pressable, StyleSheet, Text, View } from "react-native";
import { BackBar, Button, Screen, t } from "@/components/ui";
import { api } from "@/lib/api";
import { useFlow } from "@/lib/store";
import { C } from "@/lib/theme";
import type { Answer, UserStatus } from "@/lib/types";

const QUESTIONS: { key: keyof UserStatus; q: string; hint?: string }[] = [
  { key: "clicked_url", q: "문자 속 링크를 눌렀나요?" },
  { key: "installed_app", q: "앱이나 프로필을 설치했나요?" },
  { key: "entered_personal_info", q: "개인정보를 입력했나요?", hint: "이름, 주민번호, 아이디, 비밀번호" },
  { key: "entered_financial_info", q: "금융정보를 입력했나요?", hint: "계좌번호, 카드번호, 인증번호" },
  { key: "lost_money", q: "계좌이체 등으로 돈을 보냈나요?" },
  { key: "micropayment_damage", q: "모르는 결제가 생겼나요?", hint: "휴대폰 소액결제, 카드 결제" },
];
const OPTIONS: { v: Answer; label: string }[] = [
  { v: "yes", label: "예" },
  { v: "no", label: "아니요" },
  { v: "unknown", label: "모르겠어요" },
];

export default function CheckScreen() {
  const router = useRouter();
  const { update } = useFlow();
  const [answers, setAnswers] = useState<Partial<UserStatus>>({});
  const [busy, setBusy] = useState(false);
  const done = QUESTIONS.every(({ key }) => answers[key]);

  async function submit() {
    setBusy(true);
    try {
      const userStatus = answers as UserStatus;
      const respond = await api.respond(userStatus);
      // 단계별 근거(/explain 재호출)는 대응 안내 화면이 이어서 불러온다
      update({ respond, userStatus, explainStatus: undefined });
      router.push("/guide");
    } catch {
      Alert.alert("대응 방법을 불러오지 못했어요", "다시 시도해 주세요.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen
      top={<BackBar title="피해 상황 확인" />}
      bottom={<Button label={busy ? "불러오는 중…" : "대응 방법 보기"} disabled={!done || busy} onPress={submit} />}
    >
      <Text style={t.h1}>{"지금 상황을\n알려주세요"}</Text>
      <Text style={t.sub}>답에 맞춰 해야 할 일을 급한 순서대로 알려드려요. 잘 모르겠으면 '모르겠어요'를 골라 주세요.</Text>
      <View style={{ marginTop: 12 }}>
        {QUESTIONS.map(({ key, q, hint }, i) => (
          <View key={key} style={[s.question, i === QUESTIONS.length - 1 && { borderBottomWidth: 0 }]}>
            <View style={{ gap: 4 }}>
              <Text style={s.qNo}>Q{i + 1}</Text>
              <Text style={s.qText}>{q}</Text>
              {!!hint && <Text style={s.qHint}>{hint}</Text>}
            </View>
            <View style={s.options}>
              {OPTIONS.map((o) => {
                const on = answers[key] === o.v;
                return (
                  <Pressable key={o.v} style={[s.option, on && s.optionOn]} onPress={() => setAnswers((a) => ({ ...a, [key]: o.v }))}>
                    <Text style={[s.optionText, on && s.optionTextOn]}>{o.label}</Text>
                  </Pressable>
                );
              })}
            </View>
          </View>
        ))}
      </View>
    </Screen>
  );
}

const s = StyleSheet.create({
  question: { paddingVertical: 20, gap: 14, borderBottomWidth: 1, borderBottomColor: C.line },
  qNo: { fontSize: 13, fontWeight: "700", color: C.primary },
  qText: { fontSize: 17, fontWeight: "700", color: C.text },
  qHint: { fontSize: 14, color: C.text3 },
  options: { flexDirection: "row", gap: 8 },
  option: { flex: 1, height: 46, borderRadius: 12, borderWidth: 1, borderColor: C.line, alignItems: "center", justifyContent: "center" },
  optionOn: { borderWidth: 1.5, borderColor: C.primary, backgroundColor: C.primarySoft },
  optionText: { fontSize: 15, fontWeight: "500", color: C.text2 },
  optionTextOn: { fontWeight: "700", color: C.primary },
});
