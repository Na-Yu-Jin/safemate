// 서버가 아직 없을 때 앱 화면을 돌려 보기 위한 가짜 로직.
// server/mock_logic.py 와 같은 규칙이다. 실제 모델·RAG·절차 DB가 붙으면 서버 쪽이 대신한다.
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
  /(https?:\/\/|www\.)\S+|\b[a-z0-9-]+\.(com|kr|net|org|xyz|top|ly|me|io|cc|info|site|shop|link|app)(\/\S*)?/i;
const LURES = ["택배", "배송", "주소", "반송", "미납", "환급", "결제", "승인", "부고", "청첩장", "본인확인", "인증", "계정", "정지", "과태료", "검찰", "건강검진", "보험", "당첨", "쿠폰"];
const ACTIONS = ["클릭", "수정", "확인", "설치", "접속", "조회"];
const MESSENGER = ["폰 고장", "액정", "톡 줘", "톡으로", "텔레그램", "카톡 추가", "고수익", "리딩방"];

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

const SRC = {
  kisa: { id: "kisa-delivery#1", org: "KISA 보호나라", title: "택배·배송 사칭 스미싱 주의 안내", url: "https://www.boho.or.kr", excerpt: DEMO_EXCERPT, score: 0.82 },
  fss: { id: "fss-smishing#3", org: "금융감독원", title: "스미싱 피해 예방 및 대응 요령", url: "https://www.fss.or.kr", excerpt: DEMO_EXCERPT, score: 0.74 },
  fsc: {
    id: "fsc-2024-09#2", org: "금융위원회", title: "보이스피싱·스미싱 예방법과 피해 유형별 대처요령",
    url: "https://www.fsc.go.kr/no040101?cnId=2426", excerpt: DEMO_EXCERPT, score: 0.71, published: "2024-09-10",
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
      sources: [{ id: "kisa-tips#1", org: "KISA 보호나라", title: "스미싱 예방 수칙", url: "https://www.boho.or.kr", excerpt: DEMO_EXCERPT, score: 0.64 }],
    };
  }
  const reasons: Reason[] = [];
  const k = [SRC.kisa.id], f = [SRC.fss.id], g = [SRC.fsc.id];
  if (has(text, ["택배", "배송", "반송"]).length)
    reasons.push({ title: "택배사를 사칭하고 있어요", detail: "배송 문제를 핑계로 주소 수정을 요구하는 건 흔한 스미싱 수법이에요.", source_ids: k });
  if (has(text, ["결제", "승인", "미납", "환급"]).length)
    reasons.push({ title: "결제·환급을 핑계로 서두르게 해요", detail: "확인하지 않으면 손해를 본다고 느끼게 만들어 링크를 누르게 해요.", source_ids: f });
  if (has(text, ["부고", "청첩장"]).length)
    reasons.push({ title: "지인의 경조사를 사칭해요", detail: "부고·청첩장 링크는 악성 앱 설치로 이어지는 경우가 많아요.", source_ids: g });
  if (has(text, MESSENGER).length)
    reasons.push({ title: "가족·지인을 사칭해 대화를 옮기게 해요", detail: "다른 메신저로 옮겨 송금이나 개인정보를 요구하는 수법이에요.", source_ids: g });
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

// ---- 대응 절차 DB ----
// server/data/procedures.json 과 같은 내용 (출처·확인 여부는 그 파일에 있음). 바꿀 때는 둘 다 바꾼다.
const STEPS: Record<string, Step> = {
  stop_payment: {"id": "stop_payment", "when": "now", "title": "112에 신고하고 지급정지 요청하기", "detail": "돈을 보냈다면 바로 112에 전화해 보낸 계좌의 지급정지를 요청해요. 송금한 은행 고객센터에서도 신청할 수 있어요.", "source": "금융위원회"},
  airplane: {"id": "airplane", "when": "now", "title": "비행기 모드로 바꾸기", "detail": "악성 앱이 정보를 더 보내지 못하도록 통신부터 끊어요.", "source": "경찰청"},
  remove_app: {"id": "remove_app", "when": "now", "title": "악성 앱 찾아서 지우기", "detail": "백신 앱이나 시티즌코난(안드로이드)으로 악성 앱을 찾아 지워요.", "source": "경찰청"},
  lock_accounts: {"id": "lock_accounts", "when": "now", "title": "내 계좌 일괄 지급정지하기", "detail": "정보가 빠져나갔을 수 있으니 계좌정보통합관리서비스나 거래 금융회사 고객센터에서 본인 계좌 일괄 지급정지를 신청해요.", "source": "금융위원회", "url": "https://www.payinfo.or.kr"},
  call_118: {"id": "call_118", "when": "now", "title": "118에 상담하기", "detail": "KISA 118 상담센터는 24시간 무료예요. 가능하면 감염된 휴대폰 말고 다른 전화로 거세요.", "source": "KISA"},
  close_page: {"id": "close_page", "when": "now", "title": "열린 페이지 닫기", "detail": "열린 페이지에는 아무것도 입력하지 말고 바로 닫아요.", "source": "KISA"},
  report_ecrm: {"id": "report_ecrm", "when": "now", "title": "경찰에 신고하기", "detail": "금융정보를 입력했거나 모르는 결제가 생겼다면 112에 전화하거나 사이버범죄 신고시스템(ECRM)에 신고해요.", "source": "금융위원회", "url": "https://ecrm.police.go.kr"},
  change_pw: {"id": "change_pw", "when": "now", "title": "입력한 계정 비밀번호 바꾸기", "detail": "입력한 아이디·비밀번호를 쓰는 모든 서비스의 비밀번호를 바꿔요.", "source": "KISA"},
  card_stop: {"id": "card_stop", "when": "now", "title": "카드 정지하고 재발급 받기", "detail": "카드번호·유효기간·CVC·비밀번호를 입력했다면 카드사 고객센터에 바로 연락해 카드를 정지하고 재발급을 신청해요. 해외 결제도 막아 두세요.", "source": "카드사"},
  report_payment: {"id": "report_payment", "when": "now", "title": "결제한 곳에 부정결제 신고하기", "detail": "휴대폰 소액결제는 통신사 고객센터에, 카드 결제는 카드사 고객센터에 부정결제를 신고하고 결제 취소를 요청해요.", "source": "통신사·카드사"},
  scan_app: {"id": "scan_app", "when": "today", "title": "악성 앱 깔렸는지 검사하기", "detail": "링크만 눌렀어도 백신 앱이나 시티즌코난으로 몰래 설치된 앱이 없는지 확인해요.", "source": "경찰청"},
  micropay: {"id": "micropay", "when": "today", "title": "소액결제 차단하기", "detail": "통신사 고객센터나 앱에서 소액결제를 차단하거나 한도를 0원으로 바꾸고, 결제 내역을 확인해요.", "source": "경찰청"},
  pd_fss: {"id": "pd_fss", "when": "today", "title": "개인정보 노출 등록하기", "detail": "개인정보노출자 사고예방시스템에 등록하면 내 이름으로 새 계좌나 카드가 만들어지는 걸 막아요.", "source": "금융감독원", "url": "https://pd.fss.or.kr"},
  loan_block: {"id": "loan_block", "when": "today", "title": "대출·비대면 계좌개설 안심차단 신청하기", "detail": "내 이름으로 대출이나 비대면 계좌가 새로 만들어지지 않게 은행 앱이나 영업점에서 차단을 신청해요.", "source": "금융위원회", "url": "https://www.payinfo.or.kr"},
  msafer: {"id": "msafer", "when": "today", "title": "명의도용 방지 서비스 가입하기", "detail": "엠세이퍼에서 내 명의로 휴대폰이 새로 개통되지 않게 막아요.", "source": "KAIT", "url": "https://www.msafer.or.kr"},
  delete_report: {"id": "delete_report", "when": "today", "title": "문자 지우고 신고하기", "detail": "같은 문자를 다시 누르지 않게 지우고, 휴대폰의 스팸 신고 기능이나 118로 신고해요.", "source": "KISA"},
  block_number: {"id": "block_number", "when": "today", "title": "발신번호 차단하기", "detail": "같은 번호로 다시 오지 않도록 차단해요.", "source": "KISA"},
};

// 상황 번호(0~7)별 안내 절차와, 여러 상황이 겹칠 때 안내 순서 (급한 것부터)
const SITUATION_STEPS: Record<number, string[]> = {
  0: ["delete_report"],
  1: ["block_number"],
  2: ["close_page", "scan_app", "micropay"],
  3: ["airplane", "remove_app", "lock_accounts", "call_118", "micropay", "pd_fss", "loan_block"],
  4: ["change_pw", "pd_fss", "loan_block", "msafer"],
  5: ["lock_accounts", "card_stop", "report_ecrm", "pd_fss", "loan_block"],
  6: ["stop_payment"],
  7: ["report_payment", "report_ecrm", "micropay"]
};
const PRIORITY = [6, 5, 3, 7, 4, 2, 1, 0];

// '모르겠어요'는 안전하게 '예'로 본다.
const yes = (a: Answer) => a === "yes" || a === "unknown";
const label = (a: Answer, name: string) => (a === "unknown" ? `${name}?` : name);

/** 질문 6개의 답 → 상황 번호. 0 공통은 항상, 모두 '아니요'면 1, 2는 Q1 예이고 Q2~Q4 모두 아니요일 때만 */
export function situationTags(s: DamageState): number[] {
  const tags = new Set([0]);
  if (yes(s.clicked_url) && !(yes(s.installed_app) || yes(s.entered_personal_info) || yes(s.entered_financial_info))) tags.add(2);
  const map: [Answer, number][] = [
    [s.installed_app, 3], [s.entered_personal_info, 4], [s.entered_financial_info, 5], [s.lost_money, 6], [s.micropayment_damage, 7],
  ];
  for (const [a, t] of map) if (yes(a)) tags.add(t);
  if (tags.size === 1 && !yes(s.clicked_url)) tags.add(1);
  return [...tags].sort((a, b) => a - b);
}

const LABELS: [keyof DamageState, string][] = [
  ["clicked_url", "링크 클릭"], ["installed_app", "앱 설치"], ["entered_personal_info", "개인정보 입력"],
  ["entered_financial_info", "금융정보 입력"], ["lost_money", "송금"], ["micropayment_damage", "소액·카드결제"],
];

export function mockRespond(s: DamageState): RespondResponse {
  const tags = situationTags(s);
  const ids: string[] = [];
  for (const t of PRIORITY) if (tags.includes(t)) ids.push(...SITUATION_STEPS[t]);
  // 링크를 눌렀는데 앱 설치는 안 했다면, 정보 입력 등으로 2가 빠졌어도 몰래 설치된 앱만은 검사한다
  if (yes(s.clicked_url) && !yes(s.installed_app)) ids.push("scan_app");

  const situation = LABELS.filter(([k]) => yes(s[k])).map(([k, name]) => label(s[k], name));
  if (!situation.length) situation.push("피해 없음");

  const uniq = [...new Set(ids)].map((id) => STEPS[id]);
  const steps = [...uniq.filter((x) => x.when === "now"), ...uniq.filter((x) => x.when === "today")];

  const calls: { label: string; number: string }[] = [];
  const need112 = yes(s.lost_money) || yes(s.entered_financial_info) || yes(s.micropayment_damage);
  const need118 = yes(s.clicked_url) || yes(s.installed_app) || yes(s.entered_personal_info) || yes(s.entered_financial_info);
  if (yes(s.lost_money)) calls.push({ label: "112 신고", number: "112" });
  if (need118) calls.push({ label: "118 상담", number: "118" });
  if (need112 && !yes(s.lost_money)) calls.push({ label: "112 신고", number: "112" });

  return { situation, steps, calls };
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
  kisa: { id: "kisa-2023-09#1", org: "KISA", title: "스미싱 피해 대응 안내 (데모)", url: "https://www.boho.or.kr", excerpt: DEMO_EXCERPT, score: 0.79 },
  police: { id: "police-ecrm#3", org: "경찰청", title: "사이버범죄 피해 대응 안내 (데모)", url: "https://ecrm.police.go.kr", excerpt: DEMO_EXCERPT, score: 0.77 },
  fsc: { id: "fsc-2026-10#2", org: "금융위원회", title: "피싱 피해 대응 안내 (데모)", url: "https://www.fsc.go.kr", excerpt: DEMO_EXCERPT, score: 0.74 },
  uplus: { id: "uplus-smishing#2", org: "LG유플러스", title: "스미싱 피해 대응 (데모)", excerpt: DEMO_EXCERPT, score: 0.7 },
} satisfies Record<string, Source>;

// (단계, 제목, 설명, 근거) — 급한 것부터
const STAGE_REASONS: [number, string, string, keyof typeof STAGE_SRC][] = [
  [6, "빨리 신고할수록 돌려받을 가능성이 커요", "보낸 돈은 지급정지를 서둘러야 피해를 줄일 수 있어요.", "fsc"],
  [5, "입력한 금융정보로 돈이 빠져나갈 수 있어요", "계좌·카드번호와 인증번호는 바로 결제나 이체에 쓰일 수 있어요.", "fsc"],
  [3, "설치한 앱이 문자와 금융정보를 빼낼 수 있어요", "악성 앱은 인증 문자 같은 정보를 몰래 보내 추가 피해로 이어질 수 있어요.", "police"],
  [7, "모르는 결제는 신고해 취소를 요청할 수 있어요", "휴대폰 소액결제나 카드 결제가 생겼다면 결제한 곳에 부정결제를 신고해요.", "uplus"],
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
export const SAMPLE_SAFE = "[Web발신]\n[한빛카드] 10/28 14:02 승인 12,500원 일시불 ○○카페";
