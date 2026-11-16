// 피그마 'SafeMate 앱 최종 화면 (v4)'의 색과 같은 값
export const C = {
  primary: "#0F7B5F",
  primaryPress: "#0B5E49",
  primarySoft: "#E8F4EF",
  text: "#121714",
  text2: "#56605B",
  text3: "#8A938E",
  line: "#E3E6E4",
  bg: "#FFFFFF",
  canvas: "#F7F8F7",
  danger: "#D4412F",
  dangerPress: "#B53424",
  dangerSoft: "#FCEDEA",
  warn: "#B7791F", // Caution text
  warnSoft: "#FDF6E6", // Caution soft
  caution: "#F2B01E", // 주의 필요 위험도 막대
  white: "#FFFFFF",
};

// 하단 바(버튼 영역·탭)를 선 대신 그림자로 구분 (피그마 Drop shadow: y -4, blur 16, 8%)
export const BAR_SHADOW = "0px -4px 16px 0px rgba(18, 23, 20, 0.08)";

export type Tone = "danger" | "warn" | "safe";
export const TONE: Record<Tone, { fg: string; bg: string; bar: string }> = {
  danger: { fg: C.danger, bg: C.dangerSoft, bar: C.danger },
  warn: { fg: C.warn, bg: C.warnSoft, bar: C.caution },
  safe: { fg: C.primary, bg: C.primarySoft, bar: C.primary },
};
