// 03 분석 중 — detect → explain 순서로 부르고, 기기 기록에 저장한 뒤 결과 화면으로 넘어간다.
// 서비스 개선 참여에 동의했으면 개인정보를 가린 문자를 서버에 한 번 보낸다 (실패해도 결과 화면은 그대로).
import { useRouter } from "expo-router";
import { Check, Shield } from "lucide-react-native";
import { useCallback, useEffect, useRef, useState } from "react";
import { Animated, Easing, StyleSheet, Text, View } from "react-native";
import { Button, ErrorView, Screen } from "@/components/ui";
import { APP_VERSION, api, errorText } from "@/lib/api";
import { maskText, senderType } from "@/lib/mask";
import { addRecord, newId, patchRecord } from "@/lib/storage";
import { useFlow } from "@/lib/store";
import { C } from "@/lib/theme";

// 근거 설명(RAG + LLM 2회 호출)이 10~14초 걸려서 진행 단계를 보여 준다
const STEPS = ["문자 내용 분석", "공식 자료에서 근거 찾기", "결과 정리"];

export default function AnalyzingScreen() {
  const router = useRouter();
  const { flow, update, consent } = useFlow();
  const [stage, setStage] = useState(0);
  const [error, setError] = useState<ReturnType<typeof errorText> | null>(null);
  const cancelled = useRef(false);
  const spin = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    const loop = Animated.loop(Animated.timing(spin, { toValue: 1, duration: 1000, easing: Easing.linear, useNativeDriver: true }));
    loop.start();
    return () => loop.stop();
  }, [spin]);

  const run = useCallback(async () => {
    setError(null);
    setStage(0);
    try {
      const detect = await api.detect(flow.text, flow.sender);
      if (cancelled.current) return;
      setStage(1);
      // 위험이 낮으면 설명(/explain)을 부르지 않는다 (팀 문서 2장). 질문 전이라 user_status 는 null
      // 설명이 실패하거나 늦어도(RAG·Gemini 문제) 판정 결과와 '피해 상황 확인하기'는 보여 준다
      let explainFailed = false;
      const explain = detect.verdict === "safe"
        ? { reasons: [], sources: [] }
        : await api.explain(flow.text, detect.verdict, null).catch(() => {
          explainFailed = true;
          return { reasons: [], sources: [] };
        });
      if (cancelled.current) return;
      setStage(2);

      // 기기 안에만 저장 (서버로 가지 않음)
      const recordId = newId();
      await addRecord({
        id: recordId, createdAt: new Date().toISOString(), text: flow.text, sender: flow.sender,
        method: flow.method, detect, explain,
      }).catch(() => {});
      update({ detect, explain, explainFailed, recordId });

      if (consent) {
        api.collect({
          text: maskText(flow.text).text,
          sender_type: senderType(flow.sender, flow.text),
          input_method: flow.method,
          verdict: detect.verdict, score: detect.score, model: detect.model, app_version: APP_VERSION,
        }).then((r) => {
          // 결과 화면에서 피드백을 보낼 때 이 번호를 기록에서 찾아 쓴다
          if (r) patchRecord(recordId, { submissionId: r.id }).catch(() => {});
        }).catch(() => {}); // 개선용 전송 실패는 사용자에게 알리지 않는다
      }

      await new Promise((r) => setTimeout(r, 400));
      if (!cancelled.current) router.replace("/result");
    } catch (e) {
      if (!cancelled.current) setError(errorText(e));
    }
  }, [flow.text, flow.sender, flow.method, consent, update, router]);

  useEffect(() => {
    if (!flow.text) { router.replace("/"); return; }
    cancelled.current = false;
    run();
    return () => { cancelled.current = true; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const rotate = spin.interpolate({ inputRange: [0, 1], outputRange: ["0deg", "360deg"] });

  if (error) {
    return (
      <Screen
        center
        bottom={<Button variant="outline" label="처음으로" onPress={() => { cancelled.current = true; router.replace("/"); }} />}
      >
        <ErrorView title={error.title} message={error.message} kind={error.kind} onRetry={run} />
      </Screen>
    );
  }

  return (
    <Screen
      center
      bottom={<Button variant="outline" label="취소" onPress={() => { cancelled.current = true; router.replace("/"); }} />}
    >
      <View style={s.ring}>
        <Animated.View style={[s.arc, { transform: [{ rotate }] }]} />
        <Shield size={30} color={C.primary} />
      </View>
      <Text style={s.title}>문자를 살펴보고 있어요</Text>
      <Text style={s.sub}>10초 정도 걸릴 수 있어요</Text>
      <View style={s.list}>
        {STEPS.map((label, i) => {
          const st = i < stage ? "done" : i === stage ? "doing" : "todo";
          return (
            <View key={label} style={s.row}>
              <View style={[s.mark, st === "done" && s.markDone, st === "doing" && { borderColor: C.primary }]}>
                {st === "done" && <Check size={14} strokeWidth={3} color={C.white} />}
                {st === "doing" && <View style={s.dot} />}
              </View>
              <Text style={[s.stepText, st === "todo" && { color: C.text3 }, st === "doing" && { color: C.primary, fontWeight: "700" }]}>
                {st === "doing" && i === 1 ? "공식 자료에서 근거 찾는 중" : label}
              </Text>
            </View>
          );
        })}
      </View>
    </Screen>
  );
}

const s = StyleSheet.create({
  ring: { width: 84, height: 84, borderRadius: 42, backgroundColor: C.primarySoft, alignItems: "center", justifyContent: "center" },
  arc: { position: "absolute", width: 84, height: 84, borderRadius: 42, borderWidth: 3, borderColor: "transparent", borderTopColor: C.primary, borderRightColor: C.primary },
  title: { fontSize: 22, fontWeight: "700", color: C.text, marginTop: 28, letterSpacing: -0.4 },
  sub: { fontSize: 15, color: C.text2, marginTop: 8, textAlign: "center" },
  list: { marginTop: 40, gap: 18 },
  row: { flexDirection: "row", alignItems: "center", gap: 12 },
  mark: { width: 22, height: 22, borderRadius: 11, borderWidth: 2, borderColor: C.line, alignItems: "center", justifyContent: "center" },
  markDone: { backgroundColor: C.primary, borderColor: C.primary },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: C.primary },
  stepText: { fontSize: 15, fontWeight: "500", color: C.text },
});
