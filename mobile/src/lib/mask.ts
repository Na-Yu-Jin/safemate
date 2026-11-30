// 문자에서 개인정보를 가리는 규칙. server/privacy.py 와 같은 규칙이다.
// 서비스 개선용으로 보내기 전에 앱에서 한 번, 서버에서 한 번 더 가린다.
// URL은 판별에 중요해서 도메인은 남기고 경로(토큰이 들어 있을 수 있음)만 가린다.
import type { SenderType } from "./types";

// 이름으로 착각하기 쉬운 호칭은 가리지 않는다 (이 말로 끝나면 이름이 아니라고 본다)
const NOT_NAMES = [
  "고객", "회원", "사장", "선생", "부모", "아버", "어머", "아버지", "어머니", "할머니", "할아버지",
  "담당자", "관리자", "택배", "기사", "주민", "이용자", "가입자", "주문자", "수령인", "본인", "보호자", "학부모",
  "부장", "과장", "차장", "팀장", "대리", "실장", "원장", "교수", "대표", "형", "누나", "언니", "오빠", "아드", "따",
];
const isTitle = (w: string) => NOT_NAMES.some((t) => w.endsWith(t));

type Rule = [string, RegExp, string | ((m: string, ...g: string[]) => string)];

const RULES: Rule[] = [
  // 1) 링크: 도메인만 남김
  ["url", /(?<![a-z0-9.-])((?:https?:\/\/)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|kr|net|org|xyz|top|ly|me|io|cc|info|site|shop|link|app|co|biz|online|click|vip|icu|cn|ru)(?![a-z0-9-]))([/?#][^\s]*)?/gi,
    (_m, domain: string, path?: string) => (path && path.length > 1 ? `${domain}/[경로]` : domain)],
  ["email", /[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}/gi, "[이메일]"],
  ["rrn", /(?<!\d)\d{6}\s?-\s?[1-8]\d{6}(?!\d)/g, "[주민번호]"],
  ["card", /(?<!\d)\d{4}[- ]\d{4}[- ]\d{4}[- ]\d{4}(?!\d)/g, "[카드번호]"],
  // 대표번호(1588-0000 등)는 업체 번호라 판별에 쓰려고 남긴다
  ["phone", /(?<!\d)(?:\+82[- ]?)?0(?:10|11|16|17|18|19|2|[3-6][1-5]|70)[- .]?\d{3,4}[- .]?\d{4}(?!\d)/g, "[전화번호]"],
  ["code", /((?:인증|승인|확인|보안|비밀)\s?번호|OTP|인증코드)([^\d\n]{0,8})(\d{4,8})/g,
    (_m, k: string, mid: string) => `${k}${mid}[인증번호]`],
  ["account", /(?<![\d-])\d{2,6}-\d{2,6}-\d{2,8}(?:-\d{1,4})?(?![\d-])|(?<!\d)\d{10,14}(?!\d)/g, "[계좌번호]"],
  ["address", /[가-힣0-9]{1,12}(?:로|길)\s?\d{1,4}(?:-\d{1,4})?(?:번길\s?\d{1,4})?/g, "[주소]"],
  ["name", /([가-힣]{2,4})(\s?)(님|씨)/g,
    (m, name: string, sp: string, suf: string) => (isTitle(name) ? m : `[이름]${sp}${suf}`)],
];

export function maskText(text: string): { text: string; counts: Record<string, number> } {
  const counts: Record<string, number> = {};
  let out = text;
  for (const [key, re, rep] of RULES) {
    out = out.replace(re, (...args) => {
      const m = args[0] as string;
      const groups = args.slice(1, -2) as string[];
      const next = typeof rep === "string" ? rep : rep(m, ...groups);
      if (next !== m) counts[key] = (counts[key] ?? 0) + 1;
      return next;
    });
  }
  return { text: out, counts };
}

/** 발신번호는 보내지 않고 종류만 보낸다 */
export function senderType(sender: string, text = ""): SenderType {
  // 아이폰은 국내 번호도 '+82 10-…' 로 보여 주므로 +82 는 0 으로 바꿔 국내 번호로 본다
  const s = sender.replace(/[\s>›]/g, "").replace(/^\+82-?/, "0");
  if (/국제발신|국외발신/.test(sender + text) || s.startsWith("+") || s.startsWith("00")) return "international";
  if (!s) return "none";
  if (/^01[016789]/.test(s)) return "mobile";
  if (/^(15|16|18)\d{2}-?\d{4}$/.test(s) || /^1\d{2}$/.test(s)) return "business"; // 1588-0000, 114
  if (/^0\d/.test(s)) return "landline";
  return "other";
}
