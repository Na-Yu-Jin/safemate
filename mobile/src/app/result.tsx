// 04 판정 · 스미싱 의심 / 05 판정 · 주의 필요(모델 판단 보류) / 06 판정 · 위험 낮음 / 04-1 근거를 찾지 못했을 때
// 기록 화면에서 열면 같은 화면을 다시 보여 준다 (fromHistory).
import { Redirect, useRouter } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { Check } from "lucide-react-native";
import { useState } from "react";
import { Alert, StyleSheet, Text, View } from "react-native";
import { BackBar, Banner, Button, Divider, NoEvidence, Note, NumberedItem, Screen, SourceList, VerdictHero, t } from "@/components/ui";
import { APP_VERSION, api } from "@/lib/api";
import { maskText, senderType } from "@/lib/mask";
import { deleteRecord, loadHistory, patchRecord } from "@/lib/storage";
import { useFlow } from "@/lib/store";
import { C, TONE, type Tone } from "@/lib/theme";
import type { FeedbackLabel, UserLabel, UserStatus, Verdict } from "@/lib/types";

// suspicious = 점수가 애매해 모델이 판단을 보류한 문자 (팀 결정 A안). 스미싱으로 단정하지 않는다.
export const VERDICT_VIEW: Record<Verdict, { tone: Tone; chip: string; title: string; why: string; whySub?: string }> = {
  smishing: { tone: "danger", chip: "스미싱 의심", title: "이 문자는 스미싱일\n가능성이 높아요", why: "왜 의심되나요?" },
  suspicious: {
    tone: "warn", chip: "주의 필요", title: "스미싱인지\n확실하지 않아요", why: "주의할 특징",
    whySub: "스미싱으로 확정되진 않았지만, 아래 특징이 있어요",
  },
  safe: { tone: "safe", chip: "위험 낮음", title: "스미싱 위험이\n낮아 보여요", why: "이렇게 판단했어요" },
};

export default function ResultScreen() {
  const router = useRouter();
  const { flow, update, reset, consent } = useFlow();
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState<"none" | "local" | "server">(flow.feedback ? "local" : "none");
  if (!flow.detect || !flow.explain) return <Redirect href="/" />;

  const { verdict, level } = flow.detect;
  const v = VERDICT_VIEW[verdict];
  const safe = verdict === "safe";
  const detect = flow.detect;

  // "누르지 않았어요" → 피해 없음으로 대응 안내
  async function notClicked() {
    setBusy(true);
    try {
      const userStatus: UserStatus = {
        clicked_url: "no", installed_app: "no", entered_personal_info: "no",
        entered_financial_info: "no", lost_money: "no", micropayment_damage: "no",
      };
      const respond = await api.respond(userStatus);
      update({ respond, userStatus, explainStatus: undefined });
      router.push("/guide");
    } catch {
      Alert.alert("대응 방법을 불러오지 못했어요", "다시 시도해 주세요.");
    } finally {
      setBusy(false);
    }
  }

  // 이 판정이 맞았나요? — '틀렸어요'면 실제 정답은 반대쪽이다 (주의 필요는 위험 쪽으로 본다)
  async function sendFeedback(label: FeedbackLabel) {
    const flagged = verdict !== "safe";
    const user_label: UserLabel = (label === "correct") === flagged ? "smishing" : "normal";
    const feedback = { label, user_label };
    update({ feedback });
    setSent("local");
    if (flow.recordId) patchRecord(flow.recordId, { feedback }).catch(() => {});
    if (!consent) return;
    try {
      const rec = flow.recordId ? (await loadHistory()).find((r) => r.id === flow.recordId) : undefined;
      let id = rec?.submissionId;
      if (!id) {
        // 분석할 때 보내지 못했으면 지금 함께 보낸다
        const r = await api.collect({
          text: maskText(flow.text).text, sender_type: senderType(flow.sender, flow.text), input_method: flow.method,
          verdict, score: detect.score, model: detect.model, app_version: APP_VERSION,
        });
        id = r?.id;
        if (id && flow.recordId) patchRecord(flow.recordId, { submissionId: id }).catch(() => {});
      }
      if (id) { await api.feedback(id, feedback); setSent("server"); }
    } catch { /* 기기 기록에는 남아 있다 */ }
  }

  function removeRecord() {
    Alert.alert("이 기록을 지울까요?", "지운 기록은 되돌릴 수 없어요.", [
      { text: "취소", style: "cancel" },
      {
        text: "지우기", style: "destructive",
        onPress: async () => {
          if (flow.recordId) await deleteRecord(flow.recordId).catch(() => {});
          reset();
          router.back();
        },
      },
    ]);
  }

  const goBack = () => (flow.fromHistory ? router.back() : router.replace("/"));
  const tint = TONE[v.tone].bg;
  const reasons = flow.explain.reasons;

  return (
    <Screen
      topColor={tint}
      top={<BackBar title={flow.fromHistory ? "지난 기록" : "분석 결과"} onBack={goBack} bg={tint} />}
      bottom={safe || flow.fromHistory ? (
        <Button label="다른 문자 확인하기" onPress={() => { reset(); router.replace("/"); }} />
      ) : (
        <>
          <Text style={s.ask}>이미 링크를 눌렀거나 앱을 설치했나요?</Text>
          <Button label="피해 상황 확인하기" onPress={() => router.push("/check")} />
          <Button variant="ghost" label="누르지 않았어요" disabled={busy} onPress={notClicked} />
        </>
      )}
    >
      <StatusBar style="dark" />
      {/* 판정~받은 문자까지 연한 판정 색 → 흰색 그라데이션, 그 아래는 흰 배경 */}
      <VerdictHero tone={v.tone} chip={v.chip} title={v.title} level={level} quote={flow.text} />

      <Text style={[t.secTitle, { marginTop: 8 }]}>{v.why}</Text>
      {safe ? (
        // 위험이 낮으면 /explain 을 부르지 않는다 (팀 문서 2장)
        <>
          <Text style={[t.sub, { color: C.text }]}>탐지 모델이 이 문자의 스미싱 가능성을 낮게 봤어요.</Text>
          <Note style={{ marginTop: 18 }}>판정은 참고용이에요. 의심되면 해당 기관의 공식 앱이나 대표번호로 직접 확인하세요.</Note>
        </>
      ) : reasons.length > 0 ? (
        <>
          {!!v.whySub && <Text style={t.secSub}>{v.whySub}</Text>}
          <View style={{ gap: 22, marginTop: 18 }}>
            {reasons.map((r, i) => <NumberedItem key={r.title} n={i + 1} title={r.title} detail={r.detail} tone={v.tone} />)}
          </View>
          {verdict === "suspicious" && (
            <Note tone="warn" style={{ marginTop: 22 }}>링크는 누르지 말고, 해당 회사의 공식 앱이나 대표번호로 직접 확인하세요.</Note>
          )}
        </>
      ) : flow.explainFailed ? (
        <>
          <Banner tone="warn" title="이유를 불러오지 못했어요" message="판정과 대응 안내는 그대로 볼 수 있어요." />
          <NoEvidence message="판정은 탐지 모델 결과예요. 링크는 누르지 말고, 걱정되면 바로 상담하세요." />
        </>
      ) : (
        <NoEvidence message="판정은 탐지 모델 결과예요. 근거가 없어도 링크는 누르지 말고, 걱정되면 바로 상담하세요." />
      )}

      {!safe && flow.explain.sources.length > 0 && (
        <>
          <Divider />
          <Text style={t.secTitle}>공식 근거</Text>
          <Text style={t.secSub}>눌러서 근거 문단을 확인할 수 있어요</Text>
          <SourceList sources={flow.explain.sources} onOpen={(i) => router.push({ pathname: "/source", params: { i: String(i) } })} />
        </>
      )}

      <Divider />
      <Text style={t.secTitle}>이 판정이 맞았나요?</Text>
      {sent === "none" ? (
        <>
          <Text style={t.secSub}>알려 주시면 판정을 더 정확하게 만드는 데 써요</Text>
          <View style={s.fbRow}>
            <Button variant="outline" label="맞아요" style={s.fbBtn} onPress={() => sendFeedback("correct")} />
            <Button variant="outline" label="틀렸어요" style={s.fbBtn} onPress={() => sendFeedback("wrong")} />
          </View>
        </>
      ) : (
        <View style={s.thanks}>
          <View style={s.thanksIcon}><Check size={15} strokeWidth={2.8} color={C.primary} /></View>
          <View style={{ flex: 1, gap: 4 }}>
            <Text style={s.thanksTitle}>
              {flow.feedback?.label === "wrong" ? "틀렸다고 알려 주셔서 고마워요" : "알려 주셔서 고마워요"}
            </Text>
            {sent === "server" ? (
              <Text style={s.thanksSub}>이름·번호 같은 개인정보를 가린 문자와 함께 개발팀에 전달했어요.</Text>
            ) : consent ? (
              <Text style={s.thanksSub}>이름·번호 같은 개인정보를 가린 뒤 개발팀에 전달해요.</Text>
            ) : (
              <Text style={s.thanksSub}>
                이 휴대폰 기록에만 남겼어요.{" "}
                <Text style={s.link} onPress={() => router.push("/settings")}>서비스 개선 참여</Text>
                를 켜면 개발팀에도 전달돼요.
              </Text>
            )}
          </View>
        </View>
      )}

      {flow.fromHistory && <Button variant="ghost" label="이 기록 지우기" style={{ marginTop: 20 }} onPress={removeRecord} />}
    </Screen>
  );
}

const s = StyleSheet.create({
  ask: { textAlign: "center", fontSize: 13, fontWeight: "500", color: C.text2, marginBottom: 6 },
  fbRow: { flexDirection: "row", gap: 10, marginTop: 16 },
  fbBtn: { flex: 1, height: 48 },
  thanks: { flexDirection: "row", gap: 10, marginTop: 14 },
  thanksIcon: { width: 24, height: 24, borderRadius: 12, backgroundColor: C.primarySoft, alignItems: "center", justifyContent: "center" },
  thanksTitle: { fontSize: 15, fontWeight: "700", color: C.text },
  thanksSub: { fontSize: 14, lineHeight: 21, color: C.text2 },
  link: { color: C.primary, fontWeight: "700" },
});
