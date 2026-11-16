// 서버가 아직 없을 때 앱 화면을 돌려 보기 위한 가짜 로직.
// server/mock_logic.py · server/respond_db.py 와 같은 규칙이다. 실제 모델·RAG가 붙으면 서버 쪽이 대신한다.
// 대응 절차는 수빈님 공식 절차 DB(response_procedures.json, server/data/ 와 같은 파일)에서만 고른다.
import DB from "./response_procedures.json";
import type {
  Answer,
  DamageState,
  UserStatus,
  DetectResponse,
  ExplainResponse,
  Level,
  Reason,
  RespondResponse,
  Source,
  Step,
  Verdict,
} from "./types";

const URL_RE =
  /(https?:\/\/|www\.)\S+|\b[a-z0-9-]+\.(com|kr|net|org|xyz|top|ly|me|io|co|cc|info|site|shop|link|app)(\/\S*)?/i;
const LURES = ["택배", "배송", "주소", "반송", "미납", "환급", "결제", "승인", "부고", "청첩장", "본인확인", "인증", "계정", "정지", "과태료", "검찰", "건강검진", "보험", "당첨", "쿠폰"];
const ACTIONS = ["클릭", "수정", "확인", "설치", "접속", "조회"];
const URGENT = ["급하게", "급한", "빨리", "지금 바로"];
const MESSENGER = ["폰 고장", "액정", "톡 줘", "톡으로", "텔레그램", "카톡 추가", "고수익", "리딩방"];
const LOAN = ["대출", "한도"];

const has = (text: string, words: string[]) => words.filter((w) => text.includes(w));

export function mockDetect(text: string, sender = ""): DetectResponse {
  let score = 0.1;
  if (URL_RE.test(text)) score += 0.45;
  score += Math.min(has(text, LURES).length * 0.15, 0.4);
  if (has(text, ACTIONS).length) score += 0.1;
  if (/국제발신|국외발신/.test(text + sender)) score += 0.15;
  if (has(text, MESSENGER).length) score += 0.4;
  score = Math.min(Math.round(score * 100) / 100, 0.99);

  const verdict: Verdict = score >= 0.7 ? "smishing" : score >= 0.45 ? "suspicious" : "safe";
  const level: Level = verdict === "smishing" ? "high" : verdict === "suspicious" ? "medium" : "low";
  return { verdict, score, level, model: "mock-rule" };
}

const DEMO_EXCERPT =
  "데모 예시 문단이에요. RAG를 연결하면 공식 문서에서 찾아온 문단이 이 자리에 원문 그대로 들어가요.";

// 근거 문서: 예원님 RAG DB(문서 14개)의 실제 문서. 문단(excerpt)만 데모 문구다.
const SRC = {
  kisa: {
    id: "kisa-2023-09#2", org: "KISA", title: "스미싱 피해 예방을 위한 보안인식 제고 및 대응방안",
    url: "https://www.boho.or.kr/kr/bbs/view.do?bbsId=B0000133&menuNo=205020&nttId=71199", excerpt: DEMO_EXCERPT, score: 0.82, published: "2023-09-13",
  },
  fsc: {
    id: "fsc-2026-10#3", org: "금융위원회", title: "최근 금융권 개인정보 유출사고에 따른 보이스피싱·스미싱 등 피해에 주의하세요",
    url: "https://www.fsc.go.kr/no010101/87882", excerpt: DEMO_EXCERPT, score: 0.74, published: "2026-10-06",
  },
  kisa25: {
    id: "kisa-2025-03#1", org: "KISA", title: "청첩장 등 지인 사칭 스미싱 주의 권고",
    url: "https://www.boho.or.kr/kr/bbs/view.do?bbsId=B0000133&menuNo=205020&nttId=71675", excerpt: DEMO_EXCERPT, score: 0.71, published: "2025-03-11",
  },
} satisfies Record<string, Source>;

/** 질문 전(user_status 없음, 단계 s0): 문자 자체가 왜 위험한지 */
function explainMessage(text: string, verdict: Verdict): ExplainResponse {
  if (verdict === "safe") {
    return {
      reasons: [
        { title: "링크나 전화 연결을 요구하지 않아요", detail: "문자 안에 눌러야 할 주소나 연락할 번호가 없어요." },
        { title: "개인정보·송금을 요구하지 않아요", detail: "인증번호, 계좌, 카드 정보를 묻지 않아요." },
        { title: "흔한 안내 문자 형식이에요", detail: "공식 알림 문자와 형식이 비슷해요." },
      ],
      sources: [SRC.kisa],
    };
  }
  const reasons: Reason[] = [];
  const k = [SRC.kisa.id], f = [SRC.fsc.id], g = [SRC.kisa25.id];
  if (verdict === "suspicious") {
    // 판단 보류: 스미싱으로 단정하지 않고 주의할 특징만 말한다
    if (URL_RE.test(text)) reasons.push({ title: "공식 주소인지 확인하기 어려운 링크가 있어요", detail: "회사 이름과 다른 주소는 가짜 사이트로 이어질 수 있어요.", source_ids: k });
    if (has(text, LOAN).length) reasons.push({ title: "대출 한도를 앞세워 링크를 누르게 해요", detail: "광고처럼 보여도 개인정보를 받아 가는 경우가 있어요.", source_ids: f });
    if (has(text, MESSENGER).length) reasons.push({ title: "가족·지인을 사칭하는 말투가 있어요", detail: "다른 메신저로 옮기자고 하면 송금이나 개인정보를 요구할 수 있어요.", source_ids: g });
    if (has(text, URGENT).length) reasons.push({ title: "서두르게 하는 말이 있어요", detail: "급하다고 할수록 공식 창구로 한 번 더 확인하세요.", source_ids: f });
    if (!reasons.length) reasons.push({ title: "평소와 다른 요청이 있을 수 있어요", detail: "개인정보나 송금을 요구하면 공식 창구로 직접 확인하세요.", source_ids: f });
    const picked = reasons.slice(0, 3);
    const used = new Set(picked.flatMap((r) => r.source_ids ?? []));
    return { reasons: picked, sources: Object.values(SRC).filter((x) => used.has(x.id)) };
  }
  if (has(text, ["택배", "배송", "반송"]).length)
    reasons.push({ title: "택배사를 사칭하고 있어요", detail: "배송 문제를 핑계로 주소 수정을 요구하는 건 흔한 스미싱 수법이에요.", source_ids: k });
  if (has(text, ["결제", "승인", "미납", "환급"]).length)
    reasons.push({ title: "결제·환급을 핑계로 서두르게 해요", detail: "확인하지 않으면 손해를 본다고 느끼게 만들어 링크를 누르게 해요.", source_ids: f });
  if (has(text, ["부고", "청첩장"]).length)
    reasons.push({ title: "지인의 경조사를 사칭해요", detail: "부고·청첩장 링크는 악성 앱 설치로 이어지는 경우가 많아요.", source_ids: g });
  if (has(text, MESSENGER).length)
    reasons.push({ title: "가족·지인을 사칭해 대화를 옮기게 해요", detail: "다른 메신저로 옮겨 송금이나 개인정보를 요구하는 수법이에요.", source_ids: g });
  if (has(text, URGENT).length)
    reasons.push({ title: "급하다며 서두르게 해요", detail: "생각할 틈을 주지 않고 송금이나 개인정보를 요구하는 전형적인 수법이에요.", source_ids: f });
  if (URL_RE.test(text))
    reasons.push({ title: "공식 주소가 아닌 링크예요", detail: "문자 속 링크가 해당 기관의 공식 도메인과 달라요.", source_ids: k });
  if (/국제발신|국외발신/.test(text))
    reasons.push({ title: "해외에서 보낸 문자예요", detail: "국내 기관이나 택배사는 보통 국제 발신으로 안내하지 않아요.", source_ids: f });
  if (URL_RE.test(text))
    reasons.push({ title: "앱 설치로 이어질 수 있어요", detail: "이런 링크는 악성 앱 설치 파일을 내려받게 하는 경우가 많아요.", source_ids: g });
  if (!reasons.length)
    reasons.push({ title: "평소와 다른 요청이 있어요", detail: "개인정보나 금전을 요구하면 공식 창구로 직접 확인하세요.", source_ids: f });

  const picked = reasons.slice(0, 3);
  const used = new Set(picked.flatMap((r) => r.source_ids ?? []));
  return { reasons: picked, sources: Object.values(SRC).filter((s) => used.has(s.id)) };
}

// ---- 대응 절차: 수빈님 공식 절차 DB (server/respond_db.py 와 같은 규칙) ----
// selection.operation_order 순서: unknown→yes 로 고르고 → common + per_field.add + additional_rules.add
// → per_field.suppress → 중복 제거 → priority(now→today), order, id 순 정렬
type Sel = { add?: string[]; suppress?: string[] };
type Proc = { priority: "now" | "today"; order: number; title: string; instruction: string; source_ids: string[]; contact_ids: string[] };
const SEL = DB.selection as unknown as {
  common: string[]; per_field: Record<keyof UserStatus, Record<"yes" | "no", Sel>>;
  additional_rules: { when: Partial<Record<keyof UserStatus, "yes" | "no">>; add: string[] }[];
  answer_for_selection: Record<Answer, "yes" | "no">; priority_order: string[];
};
const PROCS = DB.procedures as unknown as Record<string, Proc>;
const SOURCES = DB.sources as unknown as Record<string, { organization: string; original_url?: string }>;
const CONTACTS = DB.contacts as unknown as Record<string, { label: string; number: string }>;
const FIELDS = DB.input.required_fields as (keyof UserStatus)[];
const FIELD_LABEL = DB.input.fields as unknown as Record<keyof UserStatus, { situation_label: string }>;

// '모르겠어요'는 안전하게 '예'로 본다.
const yes = (a: Answer) => a === "yes" || a === "unknown";

export function selectStepIds(s: DamageState): string[] {
  const sel = Object.fromEntries(FIELDS.map((f) => [f, SEL.answer_for_selection[s[f]]])) as Record<keyof UserStatus, "yes" | "no">;
  let ids: string[] = [...SEL.common];
  for (const f of FIELDS) ids.push(...(SEL.per_field[f][sel[f]].add ?? []));
  for (const r of SEL.additional_rules) {
    if ((Object.entries(r.when) as [keyof UserStatus, string][]).every(([k, v]) => sel[k] === v)) ids.push(...r.add);
  }
  for (const f of FIELDS) {
    const drop = new Set(SEL.per_field[f][sel[f]].suppress ?? []);
    ids = ids.filter((i) => !drop.has(i));
  }
  const rank = (p: string) => SEL.priority_order.indexOf(p);
  return [...new Set(ids)].sort((a, b) =>
    rank(PROCS[a].priority) - rank(PROCS[b].priority) || PROCS[a].order - PROCS[b].order || (a < b ? -1 : a > b ? 1 : 0));
}

export function mockRespond(s: DamageState): RespondResponse {
  const ids = selectStepIds(s);
  const steps: Step[] = ids.map((id) => {
    const p = PROCS[id];
    const src = SOURCES[p.source_ids[0]];
    // 원문 주소에 한글이 그대로 든 경우가 있어 열리게 인코딩한다
    return { id, when: p.priority, title: p.title, detail: p.instruction, source: src.organization, url: src.original_url ? encodeURI(decodeURI(src.original_url)) : undefined };
  });
  const situation = FIELDS.filter((f) => s[f] !== "no").map((f) => FIELD_LABEL[f].situation_label + (s[f] === "unknown" ? "?" : ""));
  const used = new Set(ids.flatMap((id) => PROCS[id].contact_ids));
  const calls = ["police_112", "kisa_118"].filter((c) => used.has(c)).map((c) => ({ label: CONTACTS[c].label, number: CONTACTS[c].number }));
  return { situation: situation.length ? situation : ["피해 없음"], steps, calls };
}

// ---- /explain 재호출 (user_status 포함) — 예원 RAG의 데모 대역. server/mock_logic.py 와 같은 내용 ----
/** 팀 문서 4-4 규칙: 6개 답 → 검색 단계 s0~s7 (/respond 의 절차 선택 규칙과는 별개) */
export function ragStages(us: UserStatus | null | undefined): number[] {
  if (!us) return [0];
  const stages = new Set([0]);
  const map: [Answer, number][] = [
    [us.clicked_url, 2], [us.installed_app, 3], [us.entered_personal_info, 4],
    [us.entered_financial_info, 5], [us.lost_money, 6], [us.micropayment_damage, 7],
  ];
  for (const [a, st] of map) if (yes(a)) stages.add(st);
  if (stages.size === 1) stages.add(1);
  return [...stages].sort((a, b) => a - b);
}

const STAGE_SRC = {
  kisa: { ...SRC.kisa, id: "kisa-2023-09#4", score: 0.79 },
  police: { id: "police-ecrm#3", org: "경찰청", title: "사이버범죄 신고시스템 (ECRM)", url: "https://ecrm.police.go.kr/minwon/crs/quick/vichelp", excerpt: DEMO_EXCERPT, score: 0.77 },
  fsc: { ...SRC.fsc, id: "fsc-2026-10#2", score: 0.74 },
  uplus: {
    id: "uplus-smishing#2", org: "유플러스", title: "이용자 피해예방 안내 (스미싱)",
    url: "https://www.uplusumobile.com/support/protection/damage/smishing", excerpt: DEMO_EXCERPT, score: 0.7, published: "2024-09-01",
  },
} satisfies Record<string, Source>;

// (단계, 제목, 설명, 근거) — 급한 것부터
const STAGE_REASONS: [number, string, string, keyof typeof STAGE_SRC][] = [
  [6, "빨리 신고할수록 돌려받을 가능성이 커요", "보낸 돈은 지급정지를 서둘러야 피해를 줄일 수 있어요.", "fsc"],
  [5, "입력한 금융정보로 돈이 빠져나갈 수 있어요", "계좌·카드번호와 인증번호는 바로 결제나 이체에 쓰일 수 있어요.", "fsc"],
  [3, "설치한 앱이 문자와 금융정보를 빼낼 수 있어요", "악성 앱은 인증 문자 같은 정보를 몰래 보내 추가 피해로 이어질 수 있어요.", "police"],
  [7, "모르는 결제는 신고해 취소를 요청할 수 있어요", "휴대폰 소액결제가 생겼다면 통신사에 알리고 결제 정정을 요청할 수 있어요.", "uplus"],
  [4, "입력한 개인정보로 명의도용이 생길 수 있어요", "내 이름으로 계좌나 휴대폰이 새로 만들어질 수 있어 차단 서비스가 필요해요.", "fsc"],
  [2, "링크만 눌러도 악성 앱이 깔릴 수 있어요", "문자 속 링크는 악성 앱 설치 파일로 이어지는 경우가 많아 몰래 설치된 앱이 없는지 확인해야 해요.", "police"],
  [1, "아직 피해가 생긴 건 아니에요", "링크를 누르지 않았다면 문자를 지우고 번호를 차단하면 돼요.", "kisa"],
];

export function mockExplain(text: string, verdict: Verdict, userStatus: UserStatus | null = null): ExplainResponse {
  if (!userStatus) return explainMessage(text, verdict);
  const stages = ragStages(userStatus);
  const reasons: Reason[] = STAGE_REASONS.filter(([st]) => stages.includes(st)).slice(0, 4)
    .map(([, title, detail, k]) => ({ title, detail, source_ids: [STAGE_SRC[k].id] }));
  const used = new Set(reasons.flatMap((r) => r.source_ids ?? []));
  return { reasons, sources: Object.values(STAGE_SRC).filter((x) => used.has(x.id)) };
}

export const SAMPLE_SMISHING =
  "[Web발신]\n[한빛택배] 고객님의 택배가 주소지 불일치로 보관 중입니다. 아래 링크에서 주소를 수정해 주세요.\nhttp://hanbit-dlvr.xyz/k2Rx";
export const SAMPLE_SUSPICIOUS =
  "[Web발신]\n(광고)[한빛캐피탈] 고객님 신용대출 한도가 조회되었습니다. 확인하기 han-bit.co/loan\n무료거부 080-123-4567";
export const SAMPLE_SAFE = "[Web발신]\n[한빛카드] 10/28 14:02 승인 12,500원 일시불 ○○카페";
