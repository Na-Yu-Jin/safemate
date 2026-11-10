// 10 도움받기 — 검사 없이도 바로 들어와서 신고·상담·차단할 곳을 찾는 화면
import { ChevronRight, Phone } from "lucide-react-native";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { Divider, Note, Screen, TitleBar, t } from "@/components/ui";
import { C } from "@/lib/theme";

// 출처: server/data/procedures.json 의 references (2026-11-05 확인)
const CALLS = [
  { number: "112", org: "경찰청", title: "돈을 보냈거나 정보를 입력했을 때", detail: "신고부터 지급정지까지 한 번에 접수해요" },
  { number: "118", org: "KISA 상담센터", title: "악성 앱이 깔렸거나 링크를 눌렀을 때", detail: "24시간 무료로 상담받을 수 있어요" },
  { number: "1332", org: "금융감독원", title: "금융 피해가 걱정될 때", detail: "금융 피해 상담과 구제 절차를 안내해요" },
];

const SERVICES: { title: string; org: string; detail: string; url?: string }[] = [
  { title: "보호나라", org: "KISA", detail: "의심 문자·링크가 위험한지 확인하고 신고해요", url: "https://www.boho.or.kr" },
  { title: "사이버범죄 신고시스템", org: "경찰청", detail: "가짜 사이트에 정보를 입력했다면 온라인으로 신고해요", url: "https://ecrm.police.go.kr" },
  { title: "계좌정보통합관리서비스", org: "금융결제원", detail: "내 계좌를 한 번에 지급정지하고, 대출·비대면 계좌개설을 막아요", url: "https://www.payinfo.or.kr" },
  { title: "개인정보노출자 사고예방시스템", org: "금융감독원", detail: "내 이름으로 새 계좌나 카드가 만들어지는 걸 막아요", url: "https://pd.fss.or.kr" },
  { title: "엠세이퍼", org: "한국정보통신진흥협회", detail: "내 명의로 휴대폰이 몰래 개통되지 않게 막아요", url: "https://www.msafer.or.kr" },
  { title: "시티즌코난", org: "경찰청", detail: "안드로이드 휴대폰의 악성 앱을 찾아 지워요 · Play 스토어에서 검색" },
];

export default function HelpScreen() {
  return (
    <Screen tabs top={<TitleBar title="도움받기" />}>
      <Text style={t.sub}>스미싱이 의심되거나 이미 피해를 입었다면{"\n"}아래에서 바로 도움을 받으세요.</Text>

      <Text style={[t.secTitle, { marginTop: 28 }]}>바로 전화하기</Text>
      <View style={{ marginTop: 4 }}>
        {CALLS.map((c) => (
          <Pressable
            key={c.number} style={({ pressed }) => [s.row, pressed && { opacity: 0.6 }]}
            onPress={() => Linking.openURL(`tel:${c.number}`)} accessibilityLabel={`${c.org} ${c.number}에 전화하기`}
          >
            <Text style={s.number}>{c.number}</Text>
            <View style={{ flex: 1, gap: 3 }}>
              <Text style={s.org}>{c.org}</Text>
              <Text style={s.title}>{c.title}</Text>
              <Text style={s.detail}>{c.detail}</Text>
            </View>
            <View style={s.callBtn}><Phone size={18} color={C.white} /></View>
          </Pressable>
        ))}
      </View>

      <Divider />
      <Text style={t.secTitle}>확인·차단 서비스</Text>
      <View style={{ marginTop: 4 }}>
        {SERVICES.map((x) => (
          <Pressable
            key={x.title} disabled={!x.url}
            style={({ pressed }) => [s.row, pressed && x.url && { opacity: 0.6 }]}
            onPress={() => x.url && Linking.openURL(x.url)}
          >
            <View style={{ flex: 1, gap: 3 }}>
              <Text style={s.org}>{x.org}</Text>
              <Text style={s.title}>{x.title}</Text>
              <Text style={s.detail}>{x.detail}</Text>
            </View>
            {x.url && <ChevronRight size={18} color={C.text3} />}
          </Pressable>
        ))}
      </View>

      <Note style={{ marginTop: 24 }}>번호와 서비스는 금융위원회·경찰청·금융감독원 공식 안내를 기준으로 2026년 11월에 확인했어요.</Note>
    </Screen>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: 14, paddingVertical: 16, borderBottomWidth: 1, borderBottomColor: C.line },
  number: { width: 52, fontSize: 20, fontWeight: "700", color: C.primary, letterSpacing: -0.3 },
  org: { fontSize: 12, fontWeight: "500", color: C.text3 },
  title: { fontSize: 16, fontWeight: "700", color: C.text },
  detail: { fontSize: 14, lineHeight: 20, color: C.text2 },
  callBtn: { width: 40, height: 40, borderRadius: 20, backgroundColor: C.primary, alignItems: "center", justifyContent: "center" },
});
