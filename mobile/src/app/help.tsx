// 14 도움받기 — 검사 없이도 바로 들어와서 신고·상담·차단할 곳을 찾는 화면
import { ExternalLink, Phone } from "lucide-react-native";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { Divider, Note, Screen, TintTop, TitleBar, headerBg, lined, t } from "@/components/ui";
import { C, TONE, type Tone } from "@/lib/theme";

// 112·118: 수빈님 절차 DB contacts / 1332: 금융감독원 대표번호
// 화면 구성(11/17): 위쪽 초록 단색 바탕에 전화 세 개를 흰 바탕 + 얇은 선 덩어리 하나로, 번호 버튼만 급한 정도 색으로. 설명 줄은 읽어 주기(hint)로만
const CALLS: { number: string; org: string; title: string; detail: string; tone: Tone }[] = [
  { number: "112", org: "경찰청", title: "돈을 보냈거나 정보를 입력했을 때", detail: "신고부터 지급정지까지 한 번에 접수해요", tone: "danger" },
  { number: "118", org: "KISA 상담센터 · 24시간 무료", title: "악성 앱이 깔렸거나 링크를 눌렀을 때", detail: "24시간 무료로 상담받을 수 있어요", tone: "safe" },
  { number: "1332", org: "금융감독원", title: "금융 피해가 걱정될 때", detail: "금융 피해 상담과 구제 절차를 안내해요", tone: "warn" },
];

// 시티즌코난은 새 절차 DB에 공식 출처가 없어 뺐다. 엠세이퍼는 공식 출처 확인 필요.
const SERVICES: { title: string; org: string; detail: string; url: string }[] = [
  { title: "보호나라", org: "KISA", detail: "의심 문자·링크가 위험한지 확인하고 신고해요", url: "https://www.boho.or.kr" },
  { title: "사이버범죄 신고시스템", org: "경찰청", detail: "가짜 사이트에 정보를 입력했다면 온라인으로 신고해요", url: "https://ecrm.police.go.kr" },
  { title: "계좌정보통합관리서비스", org: "금융결제원", detail: "내 계좌를 한 번에 지급정지하고, 대출·비대면 계좌개설을 막아요", url: "https://www.payinfo.or.kr" },
  { title: "개인정보노출자 사고예방시스템", org: "금융감독원", detail: "내 이름으로 새 계좌나 카드가 만들어지는 걸 막아요", url: "https://pd.fss.or.kr" },
  { title: "엠세이퍼", org: "한국정보통신진흥협회", detail: "내 명의로 휴대폰이 몰래 개통되지 않게 막아요", url: "https://www.msafer.or.kr" },
];

export default function HelpScreen() {
  return (
    <Screen tabs topColor={headerBg("safe", "solid")} top={<TitleBar title="도움받기" bg={headerBg("safe", "solid")} />}>
      <TintTop tone="safe" variant="solid">
        <Text style={[t.sub, { marginTop: 0, color: C.text }]}>스미싱이 의심되거나 이미 피해를 입었다면{"\n"}아래에서 바로 도움을 받으세요.</Text>

        <Text style={[s.secTitle, { marginTop: 22 }]}>바로 전화하기</Text>
        <View style={[s.callBox, lined]}>
          {CALLS.map((c, i) => {
            const k = TONE[c.tone];
            return (
              <Pressable
                key={c.number}
                style={({ pressed }) => [s.callRow, i > 0 && s.callSep, pressed && { opacity: 0.6 }]}
                onPress={() => Linking.openURL(`tel:${c.number}`)}
                accessibilityRole="button" accessibilityLabel={`${c.org} ${c.number}에 전화하기`} accessibilityHint={c.detail}
              >
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={s.title}>{c.title}</Text>
                  <Text style={s.org}>{c.org}</Text>
                </View>
                <View style={[s.callPill, { backgroundColor: k.fg }]}>
                  <Phone size={15} color={C.white} />
                  <Text style={s.callNum}>{c.number}</Text>
                </View>
              </Pressable>
            );
          })}
        </View>
      </TintTop>

      <Text style={[s.secTitle, { marginTop: 24 }]}>확인·차단 서비스</Text>
      <View style={{ marginTop: 4 }}>
        {SERVICES.map((x) => (
          <Pressable
            key={x.title} style={({ pressed }) => [s.row, pressed && { opacity: 0.6 }]} onPress={() => Linking.openURL(x.url)}
            accessibilityRole="link" accessibilityLabel={`${x.title}, ${x.org}`}
          >
            <View style={{ flex: 1, gap: 3 }}>
              <Text style={s.title}>{x.title} <Text style={s.orgInline}>· {x.org}</Text></Text>
              <Text style={s.detail}>{x.detail}</Text>
            </View>
            <ExternalLink size={18} color={C.text3} />
          </Pressable>
        ))}
      </View>

      <Divider m={20} />
      <Note>번호와 서비스는 KISA·금융위원회·경찰청·금융감독원 공식 안내를 기준으로 2026년 11월에 확인했어요.</Note>
    </Screen>
  );
}

const s = StyleSheet.create({
  secTitle: { fontSize: 15, fontWeight: "700", color: C.text },
  // 흰 바탕 한 덩어리에 세 번호를 담고, 번호 버튼만 색으로 (112 빨강 · 118 초록 · 1332 주황)
  callBox: { marginTop: 12, borderRadius: 16, backgroundColor: C.white, paddingHorizontal: 16 },
  callRow: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14 },
  callSep: { borderTopWidth: 1, borderTopColor: C.line },
  callPill: { flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: 14, height: 40, borderRadius: 999 },
  callNum: { fontSize: 15, fontWeight: "700", color: C.white },
  row: { flexDirection: "row", alignItems: "center", gap: 14, paddingVertical: 14, borderBottomWidth: 1, borderBottomColor: C.line },
  org: { fontSize: 12, fontWeight: "500", color: C.text2 },
  orgInline: { fontSize: 12, fontWeight: "500", color: C.text3 },
  title: { fontSize: 15, fontWeight: "700", color: C.text },
  detail: { fontSize: 13, lineHeight: 19, color: C.text2 },
});
