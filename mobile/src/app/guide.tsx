// 07 맞춤형 대응 안내
// 절차는 /respond(절차 DB)에서, "내 상황에서 조심할 점"은 /explain 을 user_status 와 함께 다시 불러 받는다.
// 근거를 늦게 받거나 못 받아도 절차는 먼저 보여 준다.
import { Redirect, useRouter } from "expo-router";
import { Phone } from "lucide-react-native";
import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, StyleSheet, Text, View } from "react-native";
import {
  BackBar, Button, Chip, Divider, InlineError, NoEvidence, Note, NumberedItem, Screen, SourceList, t,
} from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { useFlow } from "@/lib/store";
import { C } from "@/lib/theme";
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
  const noDamage = now.length === 0;

  return (
    <Screen
      top={<BackBar title="대응 안내" />}
      bottom={calls.length > 0 ? (
        <View style={{ flexDirection: "row", gap: 10 }}>
          {calls.map((c, i) => (
            <Button
              key={c.number}
              style={{ flex: 1 }}
              variant={i === 0 ? "primary" : "outline"}
              label={c.label}
              icon={<Phone size={18} color={i === 0 ? C.white : C.text} />}
              onPress={() => Linking.openURL(`tel:${c.number}`)}
            />
          ))}
        </View>
      ) : undefined}
    >
      <View style={s.situation}>
        <Text style={s.situationLabel}>내 상황</Text>
        {situation.map((x) => <View key={x} style={s.pill}><Text style={s.pillText}>{x}</Text></View>)}
      </View>
      <Text style={[t.h1, { marginTop: 16 }]}>{noDamage ? "피해는 없어요.\n이것만 해 두세요" : "지금 바로\n이렇게 하세요"}</Text>
      <Text style={t.sub}>위에서부터 순서대로 따라 하세요.</Text>

      {now.length > 0 && <Group title="지금 할 일" tag="즉시" tone="danger" steps={now} start={1} />}
      {now.length > 0 && today.length > 0 && <Divider m={0} />}
      {today.length > 0 && <Group title={noDamage ? "해 두면 좋은 일" : "오늘 안에 할 일"} tag="오늘" tone="warn" steps={today} start={now.length + 1} />}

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
                <InlineError title={error.title} message={error.message} />
                <Button variant="ghost" label="근거 다시 불러오기" style={{ marginTop: 8 }} onPress={loadEvidence} />
              </>
            )}
            {status === "done" && flow.explainStatus && (flow.explainStatus.reasons.length > 0 ? (
              <>
                <View style={{ gap: 18, marginTop: 18 }}>
                  {flow.explainStatus.reasons.map((r, i) => <NumberedItem key={r.title} n={i + 1} title={r.title} detail={r.detail} />)}
                </View>
                {flow.explainStatus.sources.length > 0 && (
                  <SourceList
                    sources={flow.explainStatus.sources}
                    onOpen={(i) => router.push({ pathname: "/source", params: { i: String(i), set: "status" } })}
                  />
                )}
              </>
            ) : (
              <NoEvidence>공식 자료에서 이 상황에 맞는 근거를 찾지 못했어요. 위 절차를 따르고, 궁금한 점은 118(KISA)이나 112(경찰)에 물어보세요.</NoEvidence>
            ))}
          </View>
        </>
      )}

      <Note style={{ marginTop: 24 }}>금융위원회·경찰청·금융감독원 공식 안내를 바탕으로 정리했어요. 급할 때는 112나 118로 먼저 전화하세요.</Note>
      <Button variant="ghost" label="다른 문자 확인하기" style={{ marginTop: 16 }} onPress={() => { reset(); router.dismissTo("/"); }} />
    </Screen>
  );
}

function Group({ title, tag, tone, steps, start }: { title: string; tag: string; tone: "danger" | "warn"; steps: Step[]; start: number }) {
  return (
    <View style={{ paddingTop: 28, paddingBottom: 12, gap: 20 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
        <Text style={t.secTitle}>{title}</Text>
        <Chip tone={tone} label={tag} />
      </View>
      {steps.map((x, i) => <NumberedItem key={x.id} n={start + i} title={x.title} detail={x.detail} source={x.source} url={x.url} filled />)}
    </View>
  );
}

const s = StyleSheet.create({
  situation: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 6 },
  situationLabel: { fontSize: 13, fontWeight: "500", color: C.text3 },
  pill: { paddingVertical: 5, paddingHorizontal: 10, borderRadius: 999, borderWidth: 1, borderColor: C.line },
  pillText: { fontSize: 13, fontWeight: "500", color: C.text },
  loading: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 18 },
  loadingText: { fontSize: 14, color: C.text2 },
});
