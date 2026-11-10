// 01 문자 입력 / 02 캡처 업로드 · 인식 확인
import * as ImagePicker from "expo-image-picker";
import { useRouter } from "expo-router";
import { ClipboardPaste, Image as ImageIcon, ImagePlus, RefreshCw } from "lucide-react-native";
import { useState } from "react";
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { Button, Hint, InlineError, LogoBar, Screen, t } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { SAMPLE_SAFE, SAMPLE_SMISHING } from "@/lib/mock";
import { useFlow } from "@/lib/store";
import { C } from "@/lib/theme";

type Tab = "paste" | "capture";

// 이보다 OCR 신뢰도가 낮으면 "일부만 읽혔을 수 있어요" 안내 (빈 결과는 api.ocr 이 오류로 돌려준다)
const LOW_OCR_CONFIDENCE = 0.6;

export default function InputScreen() {
  const router = useRouter();
  const { flow, update } = useFlow();
  const [tab, setTab] = useState<Tab>("paste");
  const [sender, setSender] = useState(flow.sender);
  const [text, setText] = useState(flow.text);
  const [imageUri, setImageUri] = useState<string | null>(null);
  const [ocrText, setOcrText] = useState("");
  const [ocrSender, setOcrSender] = useState("");
  const [ocrConf, setOcrConf] = useState<number | null>(null); // OCR 신뢰도 (탐지 모델 score 와 다른 값)
  const [reading, setReading] = useState(false);
  const [ocrError, setOcrError] = useState<{ title: string; message: string } | null>(null);

  async function pickImage() {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.8 });
    if (r.canceled) return;
    const asset = r.assets[0];
    setImageUri(asset.uri);
    setOcrText("");
    setOcrSender("");
    setOcrConf(null);
    setOcrError(null);
    setReading(true);
    try {
      const res = await api.ocr(asset.uri, asset.mimeType ?? "image/jpeg");
      setOcrText(res.text);
      setOcrSender(res.sender ?? "");
      setOcrConf(res.confidence);
    } catch (e) {
      setOcrError(errorText(e));
    } finally {
      setReading(false);
    }
  }

  const value = tab === "paste" ? text : ocrText;
  const canSubmit = value.trim().length > 0 && !reading;

  function submit() {
    update({
      text: value.trim(), sender: tab === "paste" ? sender.trim() : ocrSender.trim(), method: tab === "paste" ? "paste" : "ocr",
      detect: undefined, explain: undefined, respond: undefined,
      recordId: undefined, feedback: undefined, fromHistory: false,
    });
    router.push("/analyzing");
  }

  return (
    <Screen
      top={<LogoBar />}
      tabs
      bottom={<Button label={tab === "paste" ? "분석하기" : "이 내용으로 분석하기"} disabled={!canSubmit} onPress={submit} />}
    >
      <Text style={t.h1}>{"받은 문자가\n의심스러우신가요?"}</Text>
      <Text style={t.sub}>붙여넣거나 캡처를 올려주시면 확인해 드려요.</Text>

      <View style={s.tabs}>
        {([["paste", "문자 붙여넣기", ClipboardPaste], ["capture", "캡처 올리기", ImageIcon]] as const).map(([key, label, Icon]) => {
          const on = tab === key;
          return (
            <Pressable key={key} style={s.tab} onPress={() => setTab(key)}>
              <View style={s.tabLabel}>
                <Icon size={18} color={on ? C.text : C.text3} />
                <Text style={[s.tabText, on && s.tabTextOn]}>{label}</Text>
              </View>
              <View style={[s.tabBar, on && { backgroundColor: C.primary }]} />
            </Pressable>
          );
        })}
      </View>

      {tab === "paste" ? (
        <>
          <View style={[s.field, { marginTop: 24 }]}>
            <Text style={t.label}>발신번호 <Text style={s.opt}>(선택)</Text></Text>
            <TextInput style={s.input} placeholder="010-0000-0000 또는 [국제발신]" placeholderTextColor={C.text3} value={sender} onChangeText={setSender} />
          </View>
          <View style={s.field}>
            <View style={s.labelRow}>
              <Text style={t.label}>문자 내용</Text>
              {/* 데모용: 누를 때마다 스미싱 예시 ↔ 정상 예시 */}
              <Pressable hitSlop={8} onPress={() => setText((v) => (v === SAMPLE_SMISHING ? SAMPLE_SAFE : SAMPLE_SMISHING))}>
                <Text style={s.link}>예시 넣기</Text>
              </Pressable>
            </View>
            <View style={s.area}>
              <TextInput style={s.areaInput} multiline maxLength={1000} placeholder="받은 문자를 그대로 붙여넣어 주세요." placeholderTextColor={C.text3} value={text} onChangeText={setText} />
              <Text style={s.count}>{text.length} / 1000</Text>
            </View>
          </View>
          <Hint>링크는 누르지 말고, 문자를 길게 눌러 복사하세요.</Hint>
        </>
      ) : (
        <>
          {imageUri ? (
            <View style={s.preview}>
              <Image source={{ uri: imageUri }} style={StyleSheet.absoluteFill} resizeMode="contain" />
              <Pressable style={s.redo} onPress={pickImage}>
                <RefreshCw size={14} color={C.text2} />
                <Text style={s.redoText}>다시 올리기</Text>
              </Pressable>
            </View>
          ) : (
            <Pressable style={s.upload} onPress={pickImage}>
              <ImagePlus size={28} strokeWidth={1.8} color={C.text2} />
              <Text style={s.uploadText}>캡처 이미지 선택</Text>
              <Text style={s.uploadSub}>문자 화면을 캡처해서 올려주세요</Text>
            </Pressable>
          )}
          {!imageUri && <Hint>캡처 사진은 글자를 읽은 뒤 저장하지 않고 바로 버려요.</Hint>}
          {ocrError && (
            <>
              <InlineError title={ocrError.title} message={ocrError.message} />
              <Button variant="ghost" label="문자를 직접 붙여넣을게요" style={{ marginTop: 8 }} onPress={() => setTab("paste")} />
            </>
          )}
          {reading && (
            <View style={s.reading}>
              <ActivityIndicator color={C.primary} />
              <Text style={{ color: C.text2, fontSize: 14 }}>문자를 읽고 있어요</Text>
            </View>
          )}
          {!!ocrText && (
            <>
              <View style={s.field}>
                <Text style={t.label}>읽어온 문자 <Text style={s.opt}>· 자동 인식</Text></Text>
                <View style={s.area}>
                  <TextInput style={[s.areaInput, { minHeight: 100 }]} multiline maxLength={1000} value={ocrText} onChangeText={setOcrText} />
                </View>
              </View>
              {!!ocrSender && (
                <View style={s.field}>
                  <Text style={t.label}>발신번호 <Text style={s.opt}>· 자동 인식</Text></Text>
                  <TextInput style={s.input} value={ocrSender} onChangeText={setOcrSender} />
                </View>
              )}
              {ocrConf !== null && ocrConf < LOW_OCR_CONFIDENCE ? (
                <Hint>일부 글자를 제대로 읽지 못했을 수 있어요. 캡처와 비교해 고치거나, 다시 캡처해서 올려 주세요.</Hint>
              ) : (
                <Hint>잘못 읽힌 글자, 특히 링크 주소를 확인해 주세요.</Hint>
              )}
            </>
          )}
        </>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  tabs: { flexDirection: "row", marginTop: 26 },
  tab: { flex: 1, alignItems: "center", gap: 12, paddingTop: 8 },
  tabLabel: { flexDirection: "row", alignItems: "center", gap: 6 },
  tabText: { fontSize: 15, fontWeight: "500", color: C.text3 },
  tabTextOn: { fontWeight: "700", color: C.text },
  tabBar: { height: 2, alignSelf: "stretch", backgroundColor: C.line },
  field: { marginTop: 20, gap: 8 },
  labelRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  opt: { fontWeight: "400", color: C.text3 },
  link: { fontSize: 13, fontWeight: "500", color: C.primary },
  input: { height: 52, borderWidth: 1, borderColor: C.line, borderRadius: 12, paddingHorizontal: 16, fontSize: 16, color: C.text },
  area: { borderWidth: 1.5, borderColor: C.primary, borderRadius: 12, padding: 16 },
  areaInput: { minHeight: 130, fontSize: 16, lineHeight: 25, color: C.text, textAlignVertical: "top", padding: 0 },
  count: { alignSelf: "flex-end", fontSize: 12, color: C.text3, marginTop: 6 },
  upload: { marginTop: 24, height: 164, borderWidth: 1.5, borderStyle: "dashed", borderColor: C.line, borderRadius: 14, alignItems: "center", justifyContent: "center", gap: 8 },
  uploadText: { fontSize: 15, fontWeight: "500", color: C.text2 },
  uploadSub: { fontSize: 13, color: C.text3 },
  preview: { marginTop: 24, height: 164, borderRadius: 14, backgroundColor: "#F1F3F2", overflow: "hidden" },
  redo: { position: "absolute", right: 12, bottom: 12, flexDirection: "row", alignItems: "center", gap: 4, paddingVertical: 6, paddingHorizontal: 10, borderRadius: 999, backgroundColor: C.bg, borderWidth: 1, borderColor: C.line },
  redoText: { fontSize: 12, fontWeight: "500", color: C.text2 },
  reading: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 20 },
});
