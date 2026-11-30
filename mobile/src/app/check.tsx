// 07 피해 상황 확인 — 질문 6개(수빈님 절차 DB의 질문 정의) → /respond 한 번
// 07-1 6개를 다 답해야 버튼이 눌린다 / 07-2 /respond 가 422 면 고른 답을 그대로 두고 다시 시도
import { useRouter } from "expo-router";
import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { BackBar, Banner, Button, Screen, t } from "@/components/ui";
import { ApiError, api, errorText } from "@/lib/api";
import { useFlow } from "@/lib/store";
import { C } from "@/lib/theme";
import type { Answer, UserStatus } from "@/lib/types";

// 문구는 server/data/response_procedures.json 의 input.fields(label·note)와 맞춘다
const QUESTIONS: { key: keyof UserStatus; q: string; hint?: string }[] = [
  { key: "clicked_url", q: "의심 문자 링크를 눌렀나요?" },
  { key: "installed_app", q: "문자나 안내를 따라 앱을 설치했나요?", hint: "설치 파일만 받고 설치하지 않았다면 '아니요'" },
  { key: "entered_personal_info", q: "개인정보를 입력했나요?", hint: "이름, 주민등록번호, 주소, 사이트 아이디·비밀번호" },
  { key: "entered_financial_info", q: "금융정보를 입력했나요?", hint: "계좌·카드 정보, 금융 비밀번호, OTP·인증번호" },
  { key: "lost_money", q: "이체·출금으로 돈이 빠져나갔나요?", hint: "휴대폰 소액결제·카드 결제는 다음 질문에서 답해 주세요" },
  { key: "micropayment_damage", q: "모르는 휴대폰 소액결제나\n카드 결제가 생겼나요?", hint: "휴대폰 요금이나 카드 이용내역에 내가 하지 않은 결제" },
];
const OPTIONS: { v: Answer; label: string }[] = [
  { v: "yes", label: "예" },
  { v: "no", label: "아니요" },
  { v: "unknown", label: "모르겠어요" },
];

export default function CheckScreen() {
  const router = useRouter();
  const { flow, update } = useFlow();
  // 대응 안내에서 돌아오면 지난번 답을 그대로 보여 준다
  const [answers, setAnswers] = useState<Partial<UserStatus>>(flow.userStatus ?? {});
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<{ title: string; message: string } | null>(null);
  const count = QUESTIONS.filter(({ key }) => answers[key]).length;
  const done = count === QUESTIONS.length;

  async function submit() {
    setBusy(true);
    try {
      const userStatus = answers as UserStatus;
      const respond = await api.respond(userStatus);
      setFailed(null);
      // 단계별 근거(/explain 재호출)는 대응 안내 화면이 이어서 불러온다
      update({ respond, userStatus, explainStatus: undefined });
      router.push("/guide");
    } catch (e) {
      // 고른 답은 지우지 않는다. 422(형식 오류)와 연결·시간 초과를 다른 문구로 보여 준다
      setFailed(e instanceof ApiError && e.status === 422
        ? { title: "답변을 처리하지 못했어요. 다시 시도해 주세요.", message: "고른 답은 그대로 남겨 뒀어요." }
        : { ...errorText(e), message: `${errorText(e).message} 고른 답은 그대로 남겨 뒀어요.` });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen
      top={<BackBar title="피해 상황 확인" />}
      bottom={
        <>
          <Button
            label={busy ? "불러오는 중…" : failed ? "다시 시도" : "대응 방법 보기"}
            disabled={!done || busy} onPress={submit}
          />
          {!done && <Text style={s.left}>6개 중 {count}개 답했어요 · 모두 답하면 눌러져요</Text>}
        </>
      }
    >
      <Text style={t.h1}>{"지금 상황을\n알려주세요"}</Text>
      <Text style={t.sub}>답에 맞춰 해야 할 일을 급한 순서대로 알려드려요. 잘 모르겠으면 '모르겠어요'를 골라 주세요.</Text>
      {failed && <Banner title={failed.title} message={failed.message} />}
      <View style={{ marginTop: 8 }}>
        {QUESTIONS.map(({ key, q, hint }, i) => (
          <View key={key} style={s.question}>
            <View style={{ gap: 3 }}>
              <Text style={s.qNo}>Q{i + 1}</Text>
              <Text style={s.qText}>{q}</Text>
              {!!hint && <Text style={s.qHint}>{hint}</Text>}
            </View>
            <View style={s.options}>
              {OPTIONS.map((o) => {
                const on = answers[key] === o.v;
                return (
                  <Pressable
                    key={o.v} style={[s.option, on && s.optionOn]} accessibilityRole="radio" accessibilityState={{ selected: on }}
                    onPress={() => setAnswers((a) => ({ ...a, [key]: o.v }))}
                  >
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
  question: { paddingTop: 24, gap: 12 },
  qNo: { fontSize: 12, fontWeight: "700", color: C.primary },
  qText: { fontSize: 16, lineHeight: 24, fontWeight: "700", color: C.text },
  qHint: { fontSize: 13, lineHeight: 19, color: C.text2 },
  options: { flexDirection: "row", gap: 4 },
  option: { flex: 1, height: 44, borderRadius: 12, borderWidth: 1, borderColor: C.line, alignItems: "center", justifyContent: "center", backgroundColor: C.bg },
  optionOn: { borderColor: C.primary, backgroundColor: C.primary },
  optionText: { fontSize: 15, fontWeight: "500", color: C.text },
  optionTextOn: { fontWeight: "700", color: C.white },
  left: { textAlign: "center", fontSize: 12, fontWeight: "500", color: C.text2, marginTop: 6 },
});
