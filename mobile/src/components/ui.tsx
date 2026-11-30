// 피그마 'SafeMate 앱 최종 화면 (v4)' 컴포넌트와 1:1로 맞춘 공용 UI
import { usePathname, useRouter } from "expo-router";
import {
  AlertTriangle, ArrowLeft, ChevronDown, ChevronRight, ChevronUp, CircleAlert, Clock, FileText, ImageOff, Info,
  LifeBuoy, Phone, RefreshCw, ScanText, SearchX, Settings, ShieldAlert, ShieldCheck, ShieldQuestion, WifiOff,
  type LucideIcon,
} from "lucide-react-native";
import { useState } from "react";
import {
  KeyboardAvoidingView, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, View,
  type PressableProps, type StyleProp, type ViewStyle,
} from "react-native";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";
import { Logo } from "@/components/logo";
import { BAR_SHADOW, C, TONE, type Tone } from "@/lib/theme";
import type { Level, Source } from "@/lib/types";

/** 화면 틀: 상단 바 + 스크롤 본문 + 하단 고정 바 (하단 바·탭은 선 대신 그림자로 구분) */
export function Screen({ top, bottom, children, center = false, tabs = false, topColor }: {
  top?: React.ReactNode; bottom?: React.ReactNode; children: React.ReactNode; center?: boolean;
  tabs?: boolean; // 하단 탭(검사·기록·도움받기)을 보여 줄 화면
  topColor?: string; // 상태 표시줄·상단 바 뒤 배경색 (판정 화면)
}) {
  const insets = useSafeAreaInsets();
  const bottomPad = tabs ? 12 : Math.max(insets.bottom, 8) + 12;
  return (
    <SafeAreaView style={[s.screen, topColor ? { backgroundColor: topColor } : null]} edges={["top"]}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        {top}
        {center ? (
          <View style={s.center}>{children}</View>
        ) : (
          <ScrollView style={{ backgroundColor: C.bg }} contentContainerStyle={s.body} keyboardShouldPersistTaps="handled">{children}</ScrollView>
        )}
        {bottom && <View style={[s.bottom, { paddingBottom: bottomPad }]}>{bottom}</View>}
        {tabs && <TabBar />}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

export function LogoBar({ bg }: { bg?: string } = {}) {
  const router = useRouter();
  return (
    <View style={[s.topbar, { paddingLeft: 20, paddingRight: 6, gap: 7 }, bg ? { backgroundColor: bg } : null]}>
      <Logo size={24} check={bg ?? C.bg} />
      <Text style={[s.logo, { flex: 1, color: C.primary }]}>SafeMate</Text>
      <Pressable style={s.iconBtn} hitSlop={8} onPress={() => router.push("/settings")} accessibilityLabel="앱 정보와 설정">
        <Settings size={22} color={C.text2} />
      </Pressable>
    </View>
  );
}

/** 탭 화면(기록·도움받기)의 상단 제목 */
export function TitleBar({ title, right, bg }: { title: string; right?: React.ReactNode; bg?: string }) {
  return (
    <View style={[s.topbar, { paddingLeft: 20, paddingRight: 12 }, bg ? { backgroundColor: bg } : null]}>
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

/** 오류 종류별 아이콘 (api.ts 의 errorText 가 kind 를 정한다) */
export type ErrorKind = "network" | "timeout" | "empty" | "image" | "server" | "invalid";
const ERROR_ICON: Record<ErrorKind, LucideIcon> = {
  network: WifiOff, timeout: Clock, empty: ScanText, image: ImageOff, server: AlertTriangle, invalid: CircleAlert,
};

/** 11 오류 · 다시 시도 (가운데 정렬 화면 안에서 쓴다) */
export function ErrorView({ title, message, kind = "network", onRetry }: { title: string; message: string; kind?: ErrorKind; onRetry?: () => void }) {
  const Icon = ERROR_ICON[kind];
  return (
    <View style={{ alignItems: "center", gap: 8, alignSelf: "stretch" }}>
      <View style={s.errIcon}><Icon size={32} color={C.text2} /></View>
      <Text style={s.errTitle}>{title}</Text>
      <Text style={s.errMsg}>{message}</Text>
      {onRetry && (
        <Button label="다시 시도" icon={<RefreshCw size={18} color={C.white} />} style={{ alignSelf: "stretch", marginTop: 20 }} onPress={onRetry} />
      )}
    </View>
  );
}

/** 화면 안에 끼워 넣는 안내 띠 (주의: OCR 일부 인식 / 위험: 처리 실패) */
export function Banner({ tone = "danger", title, message }: { tone?: "danger" | "warn"; title: string; message?: string }) {
  const k = TONE[tone];
  const Icon = tone === "danger" ? CircleAlert : AlertTriangle;
  return (
    <View style={[s.banner, { backgroundColor: k.bg }]}>
      <Icon size={20} color={k.fg} style={{ marginTop: 1 }} />
      <View style={{ flex: 1, gap: 3 }}>
        <Text style={[s.bannerTitle, { color: k.fg }]}>{title}</Text>
        {!!message && <Text style={s.bannerMsg}>{message}</Text>}
      </View>
    </View>
  );
}
export const InlineError = ({ title, message }: { title: string; message: string }) => <Banner title={title} message={message} />;

const date = (d?: string) => (d ? d.replace(/-/g, ".") : "");

/** 공식 근거 목록. 누르면 '근거 자세히 보기'로 간다 */
export function SourceList({ sources, onOpen }: { sources: Source[]; onOpen: (i: number) => void }) {
  return (
    <View style={{ marginTop: 6 }}>
      {sources.map((src, i) => (
        <Pressable key={src.id ?? src.title} style={({ pressed }) => [s.source, pressed && { opacity: 0.6 }]} onPress={() => onOpen(i)}>
          <FileText size={20} color={C.text2} />
          <View style={{ flex: 1, gap: 3 }}>
            <Text style={s.srcOrg}>{[src.org, date(src.published)].filter(Boolean).join(" · ")}</Text>
            <Text style={s.srcTitle}>{src.title}</Text>
          </View>
          <ChevronRight size={18} color={C.text3} />
        </Pressable>
      ))}
    </View>
  );
}

/** 바로 전화 카드 (118·112) */
export function CallCard({ label, sub, number }: { label: string; sub: string; number: string }) {
  return (
    <Pressable
      style={({ pressed }) => [s.callCard, pressed && { backgroundColor: C.canvas }]}
      onPress={() => Linking.openURL(`tel:${number}`)} accessibilityLabel={`${label} ${number}에 전화하기`}
    >
      <View style={s.callIcon}><Phone size={18} color={C.primary} /></View>
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={s.callLabel}>{label}</Text>
        <Text style={s.callSub}>{sub}</Text>
      </View>
      <Text style={s.callNum}>{number}</Text>
    </Pressable>
  );
}

/** /explain 이 근거를 찾지 못했을 때 (reasons 가 빈 배열): 지어내지 않고 상담 창구를 안내한다 (04-1) */
export function NoEvidence({ title = "공식 자료에서 맞는 근거를 찾지 못했어요", message }: { title?: string; message: string }) {
  return (
    <View style={{ marginTop: 18, gap: 12 }}>
      <View style={{ flexDirection: "row", gap: 14 }}>
        <View style={s.noEvIcon}><SearchX size={22} color={C.text2} /></View>
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={t.itemTitle}>{title}</Text>
          <Text style={t.itemDetail}>{message}</Text>
        </View>
      </View>
      <CallCard label="118 상담" sub="KISA · 24시간 무료" number="118" />
      <CallCard label="112 긴급 신고" sub="돈을 보냈거나 정보를 입력했을 때" number="112" />
    </View>
  );
}

export function BackBar({ title, onBack, bg }: { title: string; onBack?: () => void; bg?: string }) {
  const router = useRouter();
  return (
    <View style={[s.topbar, { paddingLeft: 6, gap: 2 }, bg ? { backgroundColor: bg } : null]}>
      <Pressable style={s.iconBtn} hitSlop={8} onPress={onBack ?? (() => router.back())} accessibilityLabel="뒤로">
        <ArrowLeft size={24} color={C.text} />
      </Pressable>
      <Text style={s.topTitle}>{title}</Text>
    </View>
  );
}

type Variant = "primary" | "danger" | "outline" | "soft" | "ghost";
type BtnProps = PressableProps & { label: string; variant?: Variant; icon?: React.ReactNode; style?: StyleProp<ViewStyle> };
export function Button({ label, variant = "primary", icon, disabled, style, ...rest }: BtnProps) {
  const filled = variant === "primary" || variant === "danger";
  return (
    <Pressable
      disabled={disabled}
      style={({ pressed }) => [
        s.btn,
        variant === "primary" && { backgroundColor: pressed ? C.primaryPress : C.primary },
        variant === "danger" && { backgroundColor: pressed ? C.dangerPress : C.danger },
        variant === "soft" && { backgroundColor: C.primarySoft, opacity: pressed ? 0.7 : 1 },
        variant === "outline" && { backgroundColor: pressed ? C.canvas : C.bg, borderWidth: 1, borderColor: C.line },
        variant === "ghost" && { height: 44, opacity: pressed ? 0.6 : 1 },
        disabled && (filled ? { backgroundColor: C.line } : { opacity: 0.35 }),
        style,
      ]}
      {...rest}
    >
      {icon}
      <Text
        style={[
          s.btnText,
          filled && { color: C.white },
          variant === "soft" && { color: C.primary },
          variant === "ghost" && s.ghostText,
          disabled && filled && { color: C.text3 },
        ]}
      >
        {label}
      </Text>
    </Pressable>
  );
}

export function Hint({ children, tone }: { children: string; tone?: "warn" }) {
  const col = tone === "warn" ? C.warn : C.text3;
  return (
    <View style={s.hint}>
      <Info size={16} color={col} />
      <Text style={[s.hintText, { color: col }, tone === "warn" && { fontWeight: "500" }]}>{children}</Text>
    </View>
  );
}

export function Note({ children, style, tone }: { children: string; style?: StyleProp<ViewStyle>; tone?: Tone }) {
  const col = tone ? TONE[tone].fg : C.text3;
  return (
    <View style={[s.note, style]}>
      <Info size={18} color={col} style={{ marginTop: 1 }} />
      <Text style={[s.noteText, tone && { color: C.text, fontSize: 14, lineHeight: 22, fontWeight: "500" }]}>{children}</Text>
    </View>
  );
}

/** 번호 동그라미. 색은 판정·절차 색의 연한 바탕 + 진한 숫자 */
export function NumDot({ n, tone = "safe" }: { n: number; tone?: Tone }) {
  return (
    <View style={[s.num, { backgroundColor: TONE[tone].bg }]}>
      <Text style={[s.numText, { color: TONE[tone].fg }]}>{n}</Text>
    </View>
  );
}

export function Chip({ tone, label, small, onTint }: { tone: Tone; label: string; small?: boolean; onTint?: boolean }) {
  // onTint: 같은 색의 연한 바탕(TintTop) 위에 올릴 때는 흰 바탕으로 (안 그러면 칩이 바탕에 묻힘)
  return (
    <View style={[s.chip, { backgroundColor: onTint ? C.white : TONE[tone].bg }, small && { paddingVertical: 2, paddingHorizontal: 8 }]}>
      <Text style={[s.chipText, { color: TONE[tone].fg }, small && { fontSize: 12 }]}>{label}</Text>
    </View>
  );
}

const LEVEL_TEXT: Record<Level, string> = { low: "낮음", medium: "보통", high: "높음" };
const LEVEL_N: Record<Level, number> = { low: 1, medium: 2, high: 3 };
const HERO_ICON: Record<Tone, LucideIcon> = { danger: ShieldAlert, warn: ShieldQuestion, safe: ShieldCheck };

/** 판정 화면 위쪽: 판정·위험도·받은 문자를 판정 색의 연한 바탕에 담고, 아래로 갈수록 흰색으로 이어진다 */
export function VerdictHero({ tone, chip, title, level, quote }: { tone: Tone; chip: string; title: string; level: Level; quote: string }) {
  const k = TONE[tone];
  const Icon = HERO_ICON[tone];
  return (
    <View style={s.hero}>
      <View style={[s.heroSolid, { backgroundColor: k.bg }]} />
      <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
        <View style={[s.badge, { backgroundColor: k.fg }]}><Icon size={22} color={C.white} /></View>
        <View style={[s.chip, { backgroundColor: C.white }]}><Text style={[s.chipText, { color: k.fg }]}>{chip}</Text></View>
      </View>
      <Text style={[t.h1, { marginTop: 16 }]}>{title}</Text>
      <View style={{ marginTop: 24, gap: 10 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
          <Text style={s.meterLabel}>위험도</Text>
          <Text style={[s.meterValue, { color: k.fg }]}>{LEVEL_TEXT[level]}</Text>
        </View>
        <View style={{ flexDirection: "row", gap: 4 }}>
          {[0, 1, 2].map((i) => <View key={i} style={[s.bar, i < LEVEL_N[level] && { backgroundColor: k.bar }]} />)}
        </View>
      </View>
      <View style={[s.quote, { borderLeftColor: k.bar, marginTop: 24 }]}>
        <Text style={s.quoteLabel}>받은 문자</Text>
        <Text style={[s.quoteText, { color: C.text }]}>{quote}</Text>
      </View>
      {/* 선으로 끊기지 않게 연한 판정 색 → 흰색 그라데이션 */}
      <View style={[s.heroFade, { backgroundImage: `linear-gradient(to bottom, ${k.bg} 0%, ${C.bg} 100%)` }]} />
    </View>
  );
}

/** 화면 위쪽을 판정 색의 연한 바탕으로 칠하고 아래로 갈수록 흰색으로 잇는다 (대응 안내). VerdictHero 와 같은 방식 */
// 화면 위쪽 처리 방식 (11/17 유진 선택)
//   fade  그라데이션: 대응 안내 (판정 화면 VerdictHero 와 같은 느낌)
//   sheet 단색 바탕 + 아래 흰 영역이 둥근 시트처럼 올라옴: 문자 입력
//   solid 초록 단색 바탕(경계는 곧은 선), 안의 덩어리는 흰 바탕 + 얇은 선: 도움받기
//   plain 흰 바탕, 덩어리는 얇은 선으로만 구분: 앱 정보
export type HeaderStyle = "fade" | "sheet" | "solid" | "plain";
/** 상태 표시줄·상단 바 뒤 색 */
export const headerBg = (tone: Tone, variant: HeaderStyle = "fade") => (variant === "plain" ? C.bg : TONE[tone].bg);
/** 흰 바탕(plain) 화면에서 덩어리를 감싸는 얇은 선 */
export const lined: ViewStyle = { borderWidth: 1, borderColor: C.line };

export function TintTop({ tone, variant = "fade", children }: { tone: Tone; variant?: HeaderStyle; children: React.ReactNode }) {
  const k = TONE[tone];
  if (variant === "plain") return <View style={{ paddingBottom: 24 }}>{children}</View>;
  if (variant === "solid") return <View style={[s.hero, { paddingBottom: 28, backgroundColor: k.bg }]}>{children}</View>;
  if (variant === "sheet") {
    return (
      <View style={[s.hero, { paddingBottom: 48, backgroundColor: k.bg }]}>
        {children}
        <View style={s.sheetCap} />
      </View>
    );
  }
  return (
    <View style={[s.hero, { paddingBottom: 56 }]}>
      <View style={[s.heroSolid, { backgroundColor: k.bg, bottom: 40 }]} />
      {children}
      <View style={[s.heroFade, { height: 40, backgroundImage: `linear-gradient(to bottom, ${k.bg} 0%, ${C.bg} 100%)` }]} />
    </View>
  );
}

type StepLike = { id: string; title: string; detail: string; source?: string; url?: string };

/** 대응 절차: 번호를 세로 선으로 이어 순서를 보여 주고, 처음엔 제목만 보인다. 누르면 설명·출처·원문이 펼쳐진다 */
export function StepTimeline({ steps, start, tone, openFirst = false }: { steps: StepLike[]; start: number; tone: Tone; openFirst?: boolean }) {
  return (
    <View>
      {steps.map((x, i) => (
        <StepRow key={x.id} step={x} n={start + i} tone={tone} last={i === steps.length - 1} defaultOpen={openFirst && i === 0} />
      ))}
    </View>
  );
}

function StepRow({ step, n, tone, last, defaultOpen }: { step: StepLike; n: number; tone: Tone; last: boolean; defaultOpen: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  const k = TONE[tone];
  const Chevron = open ? ChevronUp : ChevronDown;
  return (
    <View style={{ flexDirection: "row", gap: 12 }}>
      <View style={s.rail}>
        <View style={[s.stepDot, { backgroundColor: k.fg }]}><Text style={s.stepDotText}>{n}</Text></View>
        {!last && <View style={[s.railLine, { backgroundColor: k.bar, opacity: 0.3 }]} />}
      </View>
      <View style={{ flex: 1, paddingBottom: last ? 0 : 20 }}>
        <Pressable
          onPress={() => setOpen((v) => !v)} hitSlop={6} style={s.stepHead}
          accessibilityRole="button" accessibilityState={{ expanded: open }} accessibilityHint="설명과 출처를 펼치거나 접어요"
        >
          <Text style={[t.itemTitle, { flex: 1 }]}>{step.title}</Text>
          <Chevron size={18} color={C.text3} style={{ marginTop: 3 }} />
        </Pressable>
        {open && (
          <View style={{ marginTop: 6, gap: 10 }}>
            <Text style={t.itemDetail}>{step.detail}</Text>
            {(step.source || step.url) && (
              <View style={s.itemMeta}>
                {step.source && <Text style={t.src}>출처 · {step.source}</Text>}
                <View style={{ flex: 1 }} />
                {step.url && (
                  <Pressable hitSlop={8} onPress={() => Linking.openURL(step.url!)} accessibilityRole="link">
                    <Text style={s.go}>원문 보기 ›</Text>
                  </Pressable>
                )}
              </View>
            )}
          </View>
        )}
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

/** 긴 안내문의 첫 문장 (대응 절차는 첫 문장만 보여 주고 '자세히'로 펼친다) */
export function firstSentence(text: string) {
  const m = text.match(/^(.+?[.!?])\s/);
  return m ? m[1] : text;
}

/** 번호 + 제목 + 설명 (판정 이유, 대응 단계에 공통). collapsible 이면 첫 문장만 보이고 '자세히'로 펼친다 */
export function NumberedItem({ n, title, detail, source, url, tone = "safe", collapsible = false }: {
  n: number; title: string; detail: string; source?: string; url?: string; tone?: Tone; collapsible?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const short = firstSentence(detail);
  const canFold = collapsible && short !== detail;
  return (
    <View style={{ flexDirection: "row", gap: 12 }}>
      <NumDot n={n} tone={tone} />
      <View style={{ flex: 1, gap: 4 }}>
        <Text style={t.itemTitle}>{title}</Text>
        <Text style={t.itemDetail}>{canFold && !open ? short : detail}</Text>
        {(source || url || canFold) && (
          <View style={s.itemMeta}>
            {source && <Text style={t.src}>출처 · {source}</Text>}
            {canFold && (
              <Pressable hitSlop={8} onPress={() => setOpen((v) => !v)} style={s.fold} accessibilityRole="button">
                <Text style={s.foldText}>{open ? "접기" : "자세히"}</Text>
                {open ? <ChevronUp size={13} color={C.text2} /> : <ChevronDown size={13} color={C.text2} />}
              </Pressable>
            )}
            <View style={{ flex: 1 }} />
            {url && (
              <Pressable hitSlop={8} onPress={() => Linking.openURL(url)} accessibilityRole="link">
                <Text style={s.go}>원문 보기 ›</Text>
              </Pressable>
            )}
          </View>
        )}
      </View>
    </View>
  );
}

// 글자 스타일 (화면들에서 같이 쓴다)
export const t = StyleSheet.create({
  h1: { fontSize: 26, lineHeight: 36, fontWeight: "700", color: C.text, letterSpacing: -0.5 },
  sub: { fontSize: 14, lineHeight: 22, color: C.text2, marginTop: 8 },
  secTitle: { fontSize: 18, fontWeight: "700", color: C.text },
  secSub: { fontSize: 13, lineHeight: 19, color: C.text2, marginTop: 4 },
  label: { fontSize: 14, fontWeight: "700", color: C.text },
  itemTitle: { fontSize: 15, lineHeight: 23, fontWeight: "700", color: C.text },
  itemDetail: { fontSize: 14, lineHeight: 22, color: C.text2 },
  src: { fontSize: 12, fontWeight: "500", color: C.text3 },
});

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: C.bg },
  body: { paddingTop: 8, paddingHorizontal: 20, paddingBottom: 28 },
  center: { flex: 1, alignItems: "center", justifyContent: "center", paddingHorizontal: 20, paddingBottom: 40 },
  bottom: { boxShadow: BAR_SHADOW, paddingTop: 12, paddingHorizontal: 20, gap: 4, backgroundColor: C.bg },
  hero: { marginHorizontal: -20, marginTop: -8, paddingHorizontal: 20, paddingTop: 16, paddingBottom: 96 }, // 단색 16 + 그라데이션 80
  heroFade: { position: "absolute", left: 0, right: 0, bottom: 0, height: 80 },
  heroSolid: { position: "absolute", left: 0, right: 0, top: 0, bottom: 80 },
  topbar: { height: 52, flexDirection: "row", alignItems: "center", backgroundColor: C.bg },
  logo: { fontSize: 19, fontWeight: "700", color: C.text, letterSpacing: -0.4 },
  topTitle: { fontSize: 17, fontWeight: "700", color: C.text },
  iconBtn: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  btn: { height: 56, borderRadius: 14, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8 },
  btnText: { fontSize: 16, fontWeight: "700", color: C.text },
  ghostText: { fontSize: 14, fontWeight: "500", color: C.text2 },
  hint: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: 12 },
  hintText: { flex: 1, fontSize: 13, color: C.text3 },
  note: { flexDirection: "row", gap: 8 },
  noteText: { flex: 1, fontSize: 13, lineHeight: 20, color: C.text2 },
  num: { width: 24, height: 24, borderRadius: 12, alignItems: "center", justifyContent: "center", marginTop: 0 },
  numText: { fontSize: 12, fontWeight: "700" },
  chip: { paddingVertical: 4, paddingHorizontal: 10, borderRadius: 999, alignSelf: "flex-start" },
  chipText: { fontSize: 13, fontWeight: "700" },
  badge: { width: 40, height: 40, borderRadius: 20, alignItems: "center", justifyContent: "center" },
  meterLabel: { fontSize: 13, fontWeight: "500", color: C.text2 },
  meterValue: { fontSize: 13, fontWeight: "700" },
  bar: { flex: 1, height: 6, borderRadius: 3, backgroundColor: C.line },
  quote: { marginTop: 24, borderLeftWidth: 3, borderLeftColor: C.line, paddingLeft: 14, gap: 6 },
  quoteLabel: { fontSize: 12, fontWeight: "700", color: C.text2 },
  quoteText: { fontSize: 14, lineHeight: 22, color: C.text2 },
  itemMeta: { flexDirection: "row", alignItems: "center", gap: 12, marginTop: 4 },
  rail: { width: 26, alignItems: "center" },
  sheetCap: { position: "absolute", left: 0, right: 0, bottom: 0, height: 24, backgroundColor: C.bg, borderTopLeftRadius: 24, borderTopRightRadius: 24 },
  railLine: { width: 2, flex: 1, borderRadius: 1, marginTop: 4 },
  stepDot: { width: 26, height: 26, borderRadius: 13, alignItems: "center", justifyContent: "center" },
  stepDotText: { fontSize: 13, fontWeight: "700", color: C.white },
  stepHead: { flexDirection: "row", alignItems: "flex-start", gap: 8, minHeight: 26, paddingTop: 1 },
  fold: { flexDirection: "row", alignItems: "center", gap: 2 },
  foldText: { fontSize: 12, fontWeight: "500", color: C.text2 },
  go: { fontSize: 12, fontWeight: "700", color: C.primary },
  source: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14, borderBottomWidth: 1, borderBottomColor: C.line },
  srcOrg: { fontSize: 12, fontWeight: "500", color: C.text2 },
  srcTitle: { fontSize: 15, lineHeight: 22, fontWeight: "500", color: C.text },
  tabbar: { flexDirection: "row", boxShadow: BAR_SHADOW, backgroundColor: C.bg, paddingTop: 6 },
  tabItem: { flex: 1, alignItems: "center", gap: 3, paddingVertical: 4 },
  tabLabel: { fontSize: 11, fontWeight: "500", color: C.text3 },
  errIcon: { width: 72, height: 72, borderRadius: 36, backgroundColor: C.canvas, alignItems: "center", justifyContent: "center", marginBottom: 12 },
  errTitle: { fontSize: 22, fontWeight: "700", color: C.text, letterSpacing: -0.4 },
  errMsg: { fontSize: 14, lineHeight: 22, color: C.text2, textAlign: "center" },
  banner: { flexDirection: "row", gap: 10, marginTop: 16, paddingVertical: 12, paddingHorizontal: 14, borderRadius: 14 },
  bannerTitle: { fontSize: 14, lineHeight: 21, fontWeight: "700" },
  bannerMsg: { fontSize: 13, lineHeight: 20, color: C.text },
  noEvIcon: { width: 44, height: 44, borderRadius: 22, backgroundColor: C.canvas, alignItems: "center", justifyContent: "center" },
  callCard: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 12, paddingHorizontal: 14, borderRadius: 14, borderWidth: 1, borderColor: C.line, backgroundColor: C.bg },
  callIcon: { width: 36, height: 36, borderRadius: 18, backgroundColor: C.primarySoft, alignItems: "center", justifyContent: "center" },
  callLabel: { fontSize: 15, fontWeight: "700", color: C.text },
  callSub: { fontSize: 12, color: C.text2 },
  callNum: { fontSize: 16, fontWeight: "700", color: C.primary },
});
