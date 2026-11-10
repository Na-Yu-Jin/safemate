// 피그마 컴포넌트(TopBar, Button 등)와 1:1로 맞춘 공용 UI
import { usePathname, useRouter } from "expo-router";
import {
  AlertTriangle, ArrowLeft, ChevronRight, Clock, FileText, Info, LifeBuoy, Phone, RefreshCw, Settings, Shield,
  ShieldAlert, ShieldCheck,
} from "lucide-react-native";
import {
  KeyboardAvoidingView, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, View,
  type PressableProps, type StyleProp, type ViewStyle,
} from "react-native";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";
import { C, TONE, type Tone } from "@/lib/theme";
import type { Level, Source } from "@/lib/types";

/** 화면 틀: 상단 바 + 스크롤 본문 + 하단 고정 바 */
export function Screen({ top, bottom, children, bottomBorder = true, center = false, tabs = false }: {
  top?: React.ReactNode; bottom?: React.ReactNode; children: React.ReactNode; bottomBorder?: boolean; center?: boolean;
  tabs?: boolean; // 하단 탭(검사·기록·도움받기)을 보여 줄 화면
}) {
  const insets = useSafeAreaInsets();
  const bottomPad = tabs ? 12 : Math.max(insets.bottom, 8) + 12;
  return (
    <SafeAreaView style={s.screen} edges={["top"]}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        {top}
        {center ? (
          <View style={s.center}>{children}</View>
        ) : (
          <ScrollView contentContainerStyle={s.body} keyboardShouldPersistTaps="handled">{children}</ScrollView>
        )}
        {bottom && (
          <View style={[s.bottom, !bottomBorder && { borderTopWidth: 0 }, { paddingBottom: bottomPad }]}>
            {bottom}
          </View>
        )}
        {tabs && <TabBar />}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

export function LogoBar() {
  const router = useRouter();
  return (
    <View style={[s.topbar, { paddingLeft: 20, paddingRight: 6, gap: 7 }]}>
      <Shield size={22} strokeWidth={2.2} color={C.primary} />
      <Text style={[s.logo, { flex: 1 }]}>SafeMate</Text>
      <Pressable style={s.iconBtn} hitSlop={8} onPress={() => router.push("/settings")} accessibilityLabel="앱 정보와 설정">
        <Settings size={22} color={C.text2} />
      </Pressable>
    </View>
  );
}

/** 탭 화면(기록·도움받기)의 상단 제목 */
export function TitleBar({ title, right }: { title: string; right?: React.ReactNode }) {
  return (
    <View style={[s.topbar, { paddingLeft: 20, paddingRight: 12 }]}>
      <Text style={[s.logo, { flex: 1 }]}>{title}</Text>
      {right}
    </View>
  );
}

const TABS = [
  { path: "/", label: "검사", Icon: ShieldCheck },
  { path: "/history", label: "기록", Icon: Clock },
  { path: "/help", label: "도움받기", Icon: LifeBuoy },
] as const;

/** 하단 탭. 화면 전환은 스택을 쌓지 않고 바꿔 끼운다 */
export function TabBar() {
  const router = useRouter();
  const path = usePathname();
  const insets = useSafeAreaInsets();
  return (
    <View style={[s.tabbar, { paddingBottom: Math.max(insets.bottom, 6) }]}>
      {TABS.map(({ path: p, label, Icon }) => {
        const on = path === p;
        return (
          <Pressable
            key={p} style={s.tabItem} accessibilityRole="tab" accessibilityState={{ selected: on }}
            onPress={() => { if (!on) router.replace(p); }}
          >
            <Icon size={23} strokeWidth={on ? 2.3 : 1.9} color={on ? C.primary : C.text3} />
            <Text style={[s.tabLabel, on && { color: C.primary, fontWeight: "700" }]}>{label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

/** 오류 화면 (가운데 정렬 화면 안에서 쓴다) */
export function ErrorView({ title, message, onRetry }: { title: string; message: string; onRetry?: () => void }) {
  return (
    <View style={{ alignItems: "center", gap: 8 }}>
      <View style={[s.errIcon]}><AlertTriangle size={30} color={C.warn} /></View>
      <Text style={s.errTitle}>{title}</Text>
      <Text style={s.errMsg}>{message}</Text>
      {onRetry && (
        <Pressable style={s.retry} onPress={onRetry}>
          <RefreshCw size={16} color={C.primary} />
          <Text style={s.retryText}>다시 시도</Text>
        </Pressable>
      )}
    </View>
  );
}

/** 화면 안에 끼워 넣는 작은 오류 안내 (입력 화면 등) */
export function InlineError({ title, message }: { title: string; message: string }) {
  return (
    <View style={s.inlineErr}>
      <AlertTriangle size={18} color={C.danger} style={{ marginTop: 1 }} />
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={s.inlineErrTitle}>{title}</Text>
        <Text style={s.inlineErrMsg}>{message}</Text>
      </View>
    </View>
  );
}

/** 공식 근거 목록. 누르면 '근거 자세히 보기'로 간다 */
export function SourceList({ sources, onOpen }: { sources: Source[]; onOpen: (i: number) => void }) {
  return (
    <View style={{ marginTop: 6 }}>
      {sources.map((src, i) => (
        <Pressable key={src.id ?? src.title} style={s.source} onPress={() => onOpen(i)}>
          <FileText size={20} color={C.text3} />
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={s.srcOrg}>{src.org}</Text>
            <Text style={s.srcTitle}>{src.title}</Text>
          </View>
          <ChevronRight size={18} color={C.text3} />
        </Pressable>
      ))}
    </View>
  );
}

/** /explain 이 근거를 찾지 못했을 때 (reasons 가 빈 배열): 지어내지 않고 상담 창구를 안내한다 */
export function NoEvidence({ children }: { children: string }) {
  return (
    <View style={{ marginTop: 16, gap: 12 }}>
      <Note>{children}</Note>
      <View style={{ flexDirection: "row", gap: 10 }}>
        <Button
          variant="outline" label="118 상담 (KISA)" style={{ flex: 1, height: 46 }}
          icon={<Phone size={16} color={C.text} />} onPress={() => Linking.openURL("tel:118")}
        />
        <Button
          variant="outline" label="112 신고 (경찰)" style={{ flex: 1, height: 46 }}
          icon={<Phone size={16} color={C.text} />} onPress={() => Linking.openURL("tel:112")}
        />
      </View>
    </View>
  );
}

export function BackBar({ title, onBack }: { title: string; onBack?: () => void }) {
  const router = useRouter();
  return (
    <View style={[s.topbar, { paddingLeft: 6, gap: 2 }]}>
      <Pressable style={s.iconBtn} hitSlop={8} onPress={onBack ?? (() => router.back())} accessibilityLabel="뒤로">
        <ArrowLeft size={24} color={C.text} />
      </Pressable>
      <Text style={s.topTitle}>{title}</Text>
    </View>
  );
}

type BtnProps = PressableProps & { label: string; variant?: "primary" | "outline" | "ghost"; icon?: React.ReactNode; style?: StyleProp<ViewStyle> };
export function Button({ label, variant = "primary", icon, disabled, style, ...rest }: BtnProps) {
  return (
    <Pressable
      disabled={disabled}
      style={({ pressed }) => [
        s.btn,
        variant === "primary" && { backgroundColor: pressed ? C.primaryPress : C.primary },
        variant === "outline" && { backgroundColor: pressed ? C.canvas : C.bg, borderWidth: 1, borderColor: C.line },
        variant === "ghost" && { height: 44, opacity: pressed ? 0.6 : 1 },
        disabled && { opacity: 0.35 },
        style,
      ]}
      {...rest}
    >
      {icon}
      <Text style={[s.btnText, variant === "primary" && { color: C.white }, variant === "ghost" && s.ghostText]}>{label}</Text>
    </Pressable>
  );
}

export function Hint({ children }: { children: string }) {
  return (
    <View style={s.hint}>
      <Info size={16} color={C.text3} />
      <Text style={s.hintText}>{children}</Text>
    </View>
  );
}

export function Note({ children, style }: { children: string; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[s.note, style]}>
      <Info size={18} color={C.text3} style={{ marginTop: 1 }} />
      <Text style={s.noteText}>{children}</Text>
    </View>
  );
}

export function NumDot({ n, filled = false }: { n: number; filled?: boolean }) {
  return (
    <View style={[s.num, filled && { backgroundColor: C.primary, borderColor: C.primary }]}>
      <Text style={[s.numText, filled && { color: C.white }]}>{n}</Text>
    </View>
  );
}

export function Chip({ tone, label }: { tone: Tone; label: string }) {
  return (
    <View style={[s.chip, { backgroundColor: TONE[tone].bg }]}>
      <Text style={[s.chipText, { color: TONE[tone].fg }]}>{label}</Text>
    </View>
  );
}

export function VerdictHead({ tone, chip, title }: { tone: Tone; chip: string; title: string }) {
  const Icon = tone === "safe" ? ShieldCheck : ShieldAlert;
  return (
    <View style={{ gap: 16, paddingTop: 8 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
        <View style={[s.badge, { backgroundColor: TONE[tone].bg }]}><Icon size={22} color={TONE[tone].fg} /></View>
        <Chip tone={tone} label={chip} />
      </View>
      <Text style={t.h1}>{title}</Text>
    </View>
  );
}

const LEVEL_TEXT: Record<Level, string> = { low: "낮음", medium: "보통", high: "높음" };
const LEVEL_N: Record<Level, number> = { low: 1, medium: 2, high: 3 };
export function RiskMeter({ level, tone }: { level: Level; tone: Tone }) {
  return (
    <View style={{ marginTop: 24, gap: 10 }}>
      <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
        <Text style={s.meterLabel}>위험도</Text>
        <Text style={[s.meterValue, { color: TONE[tone].fg }]}>{LEVEL_TEXT[level]}</Text>
      </View>
      <View style={{ flexDirection: "row", gap: 4 }}>
        {[0, 1, 2].map((i) => (
          <View key={i} style={[s.bar, i < LEVEL_N[level] && { backgroundColor: TONE[tone].fg }]} />
        ))}
      </View>
    </View>
  );
}

export function Quote({ label, text }: { label: string; text: string }) {
  return (
    <View style={s.quote}>
      <Text style={s.quoteLabel}>{label}</Text>
      <Text style={s.quoteText}>{text}</Text>
    </View>
  );
}

export const Divider = ({ m = 28 }: { m?: number }) => <View style={{ height: 1, backgroundColor: C.line, marginVertical: m }} />;

/** 번호 + 제목 + 설명 한 줄 (판정 이유, 대응 단계에 공통) */
export function NumberedItem({ n, title, detail, source, filled, url }: {
  n: number; title: string; detail: string; source?: string; filled?: boolean; url?: string;
}) {
  return (
    <View style={{ flexDirection: "row", gap: filled ? 14 : 12 }}>
      <NumDot n={n} filled={filled} />
      <View style={{ flex: 1, gap: 4 }}>
        <Text style={t.itemTitle}>{title}</Text>
        <Text style={t.itemDetail}>{detail}</Text>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
          {source && <Text style={t.src}>출처 · {source}</Text>}
          {url && (
            <Pressable hitSlop={8} onPress={() => Linking.openURL(url)} accessibilityRole="link">
              <Text style={s.go}>바로가기 ›</Text>
            </Pressable>
          )}
        </View>
      </View>
    </View>
  );
}

// 글자 스타일 (화면들에서 같이 쓴다)
export const t = StyleSheet.create({
  h1: { fontSize: 26, lineHeight: 36, fontWeight: "700", color: C.text, letterSpacing: -0.5 },
  sub: { fontSize: 15, lineHeight: 23, color: C.text2, marginTop: 8 },
  secTitle: { fontSize: 18, fontWeight: "700", color: C.text },
  secSub: { fontSize: 13, color: C.text3, marginTop: 4 },
  label: { fontSize: 14, fontWeight: "700", color: C.text },
  itemTitle: { fontSize: 16, lineHeight: 24, fontWeight: "700", color: C.text },
  itemDetail: { fontSize: 14, lineHeight: 22, color: C.text2 },
  src: { fontSize: 12, fontWeight: "500", color: C.text3 },
});

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: C.bg },
  body: { paddingTop: 8, paddingHorizontal: 20, paddingBottom: 28 },
  center: { flex: 1, alignItems: "center", justifyContent: "center", paddingHorizontal: 20, paddingBottom: 40 },
  bottom: { borderTopWidth: 1, borderTopColor: C.line, paddingTop: 12, paddingHorizontal: 20, gap: 4, backgroundColor: C.bg },
  topbar: { height: 52, flexDirection: "row", alignItems: "center", backgroundColor: C.bg },
  logo: { fontSize: 19, fontWeight: "700", color: C.text, letterSpacing: -0.4 },
  topTitle: { fontSize: 17, fontWeight: "700", color: C.text },
  iconBtn: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  btn: { height: 56, borderRadius: 14, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8 },
  btnText: { fontSize: 17, fontWeight: "700", color: C.text },
  ghostText: { fontSize: 15, fontWeight: "500", color: C.text2 },
  hint: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: 12 },
  hintText: { flex: 1, fontSize: 13, color: C.text3 },
  note: { flexDirection: "row", gap: 8 },
  noteText: { flex: 1, fontSize: 13, lineHeight: 20, color: C.text3 },
  num: { width: 24, height: 24, borderRadius: 12, borderWidth: 1, borderColor: C.line, alignItems: "center", justifyContent: "center" },
  numText: { fontSize: 13, fontWeight: "700", color: C.text2 },
  chip: { paddingVertical: 4, paddingHorizontal: 8, borderRadius: 6 },
  chipText: { fontSize: 13, fontWeight: "700" },
  badge: { width: 40, height: 40, borderRadius: 20, alignItems: "center", justifyContent: "center" },
  meterLabel: { fontSize: 14, fontWeight: "500", color: C.text2 },
  meterValue: { fontSize: 14, fontWeight: "700" },
  bar: { flex: 1, height: 6, borderRadius: 3, backgroundColor: C.line },
  quote: { marginTop: 24, borderLeftWidth: 3, borderLeftColor: C.line, paddingLeft: 14, gap: 6 },
  quoteLabel: { fontSize: 13, fontWeight: "500", color: C.text3 },
  quoteText: { fontSize: 14, lineHeight: 22, color: C.text2 },
  go: { fontSize: 12, fontWeight: "700", color: C.primary },
  source: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14, borderBottomWidth: 1, borderBottomColor: C.line },
  srcOrg: { fontSize: 12, fontWeight: "500", color: C.primary },
  srcTitle: { fontSize: 15, fontWeight: "500", color: C.text },
  tabbar: { flexDirection: "row", borderTopWidth: 1, borderTopColor: C.line, backgroundColor: C.bg, paddingTop: 6 },
  tabItem: { flex: 1, alignItems: "center", gap: 3, paddingVertical: 4 },
  tabLabel: { fontSize: 11, fontWeight: "500", color: C.text3 },
  errIcon: { width: 64, height: 64, borderRadius: 32, backgroundColor: C.warnSoft, alignItems: "center", justifyContent: "center", marginBottom: 12 },
  errTitle: { fontSize: 20, fontWeight: "700", color: C.text, letterSpacing: -0.4 },
  errMsg: { fontSize: 15, lineHeight: 23, color: C.text2, textAlign: "center" },
  retry: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: 16, paddingVertical: 10, paddingHorizontal: 16, borderRadius: 999, borderWidth: 1, borderColor: C.line },
  retryText: { fontSize: 15, fontWeight: "700", color: C.primary },
  inlineErr: { flexDirection: "row", gap: 8, marginTop: 16, padding: 14, borderRadius: 12, backgroundColor: C.dangerSoft },
  inlineErrTitle: { fontSize: 14, fontWeight: "700", color: C.danger },
  inlineErrMsg: { fontSize: 13, lineHeight: 20, color: C.text2 },
});
