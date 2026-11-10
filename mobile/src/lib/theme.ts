// 피그마 'SafeMate 앱 데모 화면'의 색과 같은 값
export const C = {
  primary: "#0F7B5F",
  primaryPress: "#0B5E49",
  primarySoft: "#E8F4EF",
  text: "#121714",
  text2: "#56605B",
  text3: "#98A09C",
  line: "#E3E6E4",
  bg: "#FFFFFF",
  canvas: "#F3F4F3",
  danger: "#D4412F",
  dangerSoft: "#FCEDEA",
  warn: "#B7791F",
  warnSoft: "#FBF3E4",
  white: "#FFFFFF",
};

export type Tone = "danger" | "warn" | "safe";
export const TONE: Record<Tone, { fg: string; bg: string }> = {
  danger: { fg: C.danger, bg: C.dangerSoft },
  warn: { fg: C.warn, bg: C.warnSoft },
  safe: { fg: C.primary, bg: C.primarySoft },
};
