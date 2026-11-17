// 08 맞춤형 대응 안내 / 08-1 돈을 보냈을 때(112 먼저) / 08-2 피해 없음
// 절차는 /respond(수빈님 공식 절차 DB)에서, "내 상황에서 조심할 점"은 /explain 을 user_status 와 함께 다시 불러 받는다.
// 근거를 늦게 받거나 못 받아도 절차는 먼저 보여 준다.
// 화면 구성(11/17): 위쪽은 상황 색의 연한 바탕(판정 화면과 같은 방식), 절차는 번호를 세로 선으로 이은 목록으로
// 처음엔 제목만 보이고 눌러야 설명·출처가 펼쳐진다 (글이 한꺼번에 쏟아지지 않게). 가장 먼저 할 일 하나만 펼쳐 둔다.
import { Redirect, useRouter } from "expo-router";
import { Phone } from "lucide-react-native";
import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, StyleSheet, Text, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import {
  BackBar, Banner, Button, Chip, Divider, NoEvidence, Note, NumberedItem, Screen, SourceList, StepTimeline, TintTop, headerBg, t,
} from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { useFlow } from "@/lib/store";
import { C, type Tone } from "@/lib/theme";
import type { Step } from "@/lib/types";

export default function GuideScreen() {
  const router = useRouter();
  const { flow, update, reset } = useFlow();
  const [status, setStatus] = useState<"idle" | "loading" | "done" | "error">(flow.explainStatus ? "done" : "idle");
  const [error, setError] = useState<{ title: string; message: string } | null>(null);

  const loadEvidence = useCallback(async () => {
    if (!flow.userStatus || !flow.detect || flow.detect.verdict === "safe") return;
    setStatus("loading");
    setError(null);
    try {
      const explainStatus = await api.explain(flow.text, flow.detect.verdict, flow.userStatus);
      update({ explainStatus });
      setStatus("done");
    } catch (e) {
      setError(errorText(e));
      setStatus("error");
    }
  }, [flow.text, flow.detect, flow.userStatus, update]);

  useEffect(() => {
    if (!flow.explainStatus) loadEvidence();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (!flow.respond) return <Redirect href="/" />;

  const { situation, steps, calls } = flow.respond;
  const now = steps.filter((x) => x.when === "now");
  const today = steps.filter((x) => x.when === "today");
  const noDamage = situation.length === 1 && situation[0] === "피해 없음";
  const money = calls[0]?.number === "112";
  const sub = noDamage ? "앞으로 이것만 지켜 주세요." : money ? "돈이 빠져나갔다면 112에 먼저 전화하세요." : "위에서부터 순서대로 따라 하세요.";
  const done = () => { reset(); router.dismissTo("/"); };
  const tone: Tone = noDamage ? "safe" : "danger";
  const tint = headerBg(tone);

  return (
    <Screen
      topColor={tint}
      top={<BackBar title="대응 안내" bg={tint} />}
      bottom={
        <>
          {calls.length > 0 && (
            <View style={{ flexDirection: "row", gap: 8 }}>
              {calls.map((c) => {
                const is112 = c.number === "112";
                const solo = calls.length === 1;
                const variant = is112 ? "danger" : solo ? "primary" : "outline";
                const ink = variant === "outline" ? C.text : C.white;
                return (
                  <Button
                    key={c.number} style={{ flex: 1 }} variant={variant} label={c.label}
                    icon={<Phone size={18} color={ink} />} onPress={() => Linking.openURL(`tel:${c.number}`)}
                  />
                );
              })}
            </View>
          )}
          <Button variant="ghost" label="다른 문자 확인하기" onPress={done} />
        </>
      }
    >
      <StatusBar style="dark" />
      <TintTop tone={tone}>
        <Text style={s.situationLabel}>내 상황</Text>
        <View style={s.situation}>
          {situation.map((x) => <Chip key={x} tone={tone} label={x} onTint />)}
        </View>
        <Text style={[t.h1, { marginTop: 18 }]}>{noDamage ? "다행히 아직\n피해는 없어요" : "지금 바로\n이렇게 하세요"}</Text>
        <Text style={t.sub}>{sub}</Text>
      </TintTop>

      {now.length > 0 && <Group title="지금 할 일" tag="즉시" tone="danger" steps={now} start={1} openFirst />}
      {today.length > 0 && <Group title="오늘 안에 할 일" tag="오늘" tone="warn" steps={today} start={now.length + 1} />}

      {status !== "idle" && (
        <>
          <Divider m={0} />
          <View style={{ paddingTop: 28 }}>
            <Text style={t.secTitle}>내 상황에서 조심할 점</Text>
            <Text style={t.secSub}>답한 상황에 맞춰 공식 자료에서 찾은 근거예요</Text>
            {status === "loading" && (
              <View style={s.loading}>
                <ActivityIndicator color={C.primary} />
                <Text style={s.loadingText}>공식 자료에서 근거 찾는 중</Text>
              </View>
            )}
            {status === "error" && error && (
              <>
                <Banner title={error.title} message={`${error.message} 위 절차는 그대로 따라 하면 돼요.`} />
                <Button variant="ghost" label="근거 다시 불러오기" style={{ marginTop: 8 }} onPress={loadEvidence} />
              </>
            )}
            {status === "done" && flow.explainStatus && (flow.explainStatus.reasons.length > 0 ? (
              <>
                <View style={{ gap: 20, marginTop: 18 }}>
                  {flow.explainStatus.reasons.map((r, i) => <NumberedItem key={r.title} n={i + 1} title={r.title} detail={r.detail} tone="danger" />)}
                </View>
                {flow.explainStatus.sources.length > 0 && (
                  <SourceList
                    sources={flow.explainStatus.sources}
                    onOpen={(i) => router.push({ pathname: "/source", params: { i: String(i), set: "status" } })}
                  />
                )}
              </>
            ) : (
              <NoEvidence title="이 상황에 맞는 근거를 찾지 못했어요" message="위 절차를 따르고, 궁금한 점은 118이나 112에 물어보세요." />
            ))}
          </View>
        </>
      )}

      <Divider m={24} />
      <Note>KISA·금융위원회·경찰청 공식 자료에서 고른 절차예요. 급할 때는 112나 118로 먼저 전화하세요.</Note>
    </Screen>
  );
}

function Group({ title, tag, tone, steps, start, openFirst = false }: {
  title: string; tag: string; tone: Tone; steps: Step[]; start: number; openFirst?: boolean;
}) {
  return (
    <View style={{ paddingBottom: 28, gap: 16 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
        <Text style={t.secTitle}>{title}</Text>
        <Chip tone={tone} label={tag} small />
        <View style={{ flex: 1 }} />
        <Text style={s.count}>{steps.length}가지</Text>
      </View>
      <StepTimeline steps={steps} start={start} tone={tone} openFirst={openFirst} />
    </View>
  );
}

const s = StyleSheet.create({
  situationLabel: { fontSize: 12, fontWeight: "700", color: C.text2 },
  count: { fontSize: 13, fontWeight: "500", color: C.text3 },
  situation: { flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: 8 },
  loading: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 18 },
  loadingText: { fontSize: 14, color: C.text2 },
});
