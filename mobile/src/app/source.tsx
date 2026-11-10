// 08 근거 자세히 보기 — RAG가 찾아온 공식 문서 문단을 원문 그대로 보여 준다
import { Redirect, useLocalSearchParams } from "expo-router";
import { ExternalLink } from "lucide-react-native";
import { Linking, StyleSheet, Text, View } from "react-native";
import { BackBar, Button, Divider, Note, Screen, t } from "@/components/ui";
import { useFlow } from "@/lib/store";
import { C } from "@/lib/theme";

export default function SourceScreen() {
  // set=status 면 피해 상황 질문 뒤 다시 부른 /explain 의 근거
  const { i, set } = useLocalSearchParams<{ i: string; set?: string }>();
  const { flow } = useFlow();
  const ex = set === "status" ? flow.explainStatus : flow.explain;
  const src = ex?.sources[Number(i)];
  if (!ex || !src) return <Redirect href="/" />;

  // 이 근거를 쓴 설명 (source_ids 가 없으면 모든 이유에 공통으로 쓰인 것으로 본다)
  const usedBy = ex.reasons.filter((r) => !r.source_ids || (src.id && r.source_ids.includes(src.id)));
  const meta = [src.published && `${src.published.replace(/-/g, ".")} 발행`, src.score != null && `검색 유사도 ${src.score.toFixed(2)}`]
    .filter(Boolean).join("  ·  ");

  return (
    <Screen
      top={<BackBar title="근거 자세히 보기" />}
      bottom={src.url ? (
        <Button
          variant="outline" label="원문 페이지 열기"
          icon={<ExternalLink size={18} color={C.text} />}
          onPress={() => Linking.openURL(src.url!)}
        />
      ) : undefined}
    >
      <Text style={s.org}>{src.org}</Text>
      <Text style={s.title}>{src.title}</Text>
      {!!meta && <Text style={s.meta}>{meta}</Text>}

      <Divider m={24} />
      <Text style={t.label}>원문 문단</Text>
      {src.excerpt ? (
        <View style={s.excerpt}>
          <Text style={s.excerptText}>{src.excerpt}</Text>
        </View>
      ) : (
        <Note style={{ marginTop: 12 }}>이 근거의 원문 문단은 아직 없어요. 원문 페이지에서 확인해 주세요.</Note>
      )}

      {usedBy.length > 0 && (
        <>
          <Divider m={24} />
          <Text style={t.label}>이 근거로 설명한 내용</Text>
          <View style={{ marginTop: 12, gap: 10 }}>
            {usedBy.map((r) => (
              <View key={r.title} style={s.used}>
                <View style={s.bullet} />
                <Text style={s.usedText}>{r.title}</Text>
              </View>
            ))}
          </View>
        </>
      )}

      <Note style={{ marginTop: 28 }}>SafeMate는 공식 기관 문서에서 찾은 문단만 근거로 써요. 설명이 문단과 다르면 원문을 따르세요.</Note>
    </Screen>
  );
}

const s = StyleSheet.create({
  org: { fontSize: 13, fontWeight: "700", color: C.primary, marginTop: 8 },
  title: { fontSize: 22, lineHeight: 31, fontWeight: "700", color: C.text, marginTop: 6, letterSpacing: -0.4 },
  meta: { fontSize: 13, color: C.text3, marginTop: 10 },
  excerpt: { marginTop: 12, borderLeftWidth: 3, borderLeftColor: C.primary, paddingLeft: 14, paddingVertical: 2 },
  excerptText: { fontSize: 15, lineHeight: 25, color: C.text },
  used: { flexDirection: "row", alignItems: "center", gap: 10 },
  bullet: { width: 5, height: 5, borderRadius: 3, backgroundColor: C.text3 },
  usedText: { flex: 1, fontSize: 15, color: C.text2 },
});
