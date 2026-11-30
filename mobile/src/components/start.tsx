// 00 시작 화면: 앱을 켜면 로고가 나오고, 시작하기를 누르면 사라지면서 아래의 화면(01 문자 입력)이 드러난다
// 라우트가 아니라 _layout 에서 스택 위에 덮는 화면이라, "/" 로 돌아가는 기존 이동은 그대로 둔다. 앱을 새로 켤 때마다 한 번 보인다
import { useEffect, useRef, useState } from "react";
import { AccessibilityInfo, Animated, Easing, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Logo } from "@/components/logo";
import { C } from "@/lib/theme";

const NATIVE = Platform.OS !== "web"; // 웹에서는 네이티브 드라이버를 못 쓴다

export function StartScreen({ onStart }: { onStart: () => void }) {
  const insets = useSafeAreaInsets();
  const intro = useRef(new Animated.Value(0)).current; // 0 → 1: 로고 → 이름·문구 → 버튼 순서로 나타남
  const fade = useRef(new Animated.Value(1)).current; // 시작하기를 누르면 1 → 0
  const [leaving, setLeaving] = useState(false);
  const [gone, setGone] = useState(false);

  useEffect(() => {
    let alive = true;
    AccessibilityInfo.isReduceMotionEnabled()
      .catch(() => false)
      .then((reduce) => {
        if (!alive) return;
        if (reduce) intro.setValue(1); // 동작 줄이기를 켠 기기에서는 바로 보여 준다
        else Animated.timing(intro, { toValue: 1, duration: 900, easing: Easing.out(Easing.cubic), useNativeDriver: NATIVE }).start();
      });
    return () => { alive = false; };
  }, [intro]);

  if (gone) return null;

  function start() {
    if (leaving) return;
    setLeaving(true);
    onStart();
    Animated.timing(fade, { toValue: 0, duration: 280, easing: Easing.out(Easing.quad), useNativeDriver: NATIVE }).start(() => setGone(true));
  }

  // intro 의 구간별로 나타나게 한다
  const appear = (from: number, to: number, rise = 0) => ({
    opacity: intro.interpolate({ inputRange: [from, to], outputRange: [0, 1], extrapolate: "clamp" }),
    transform: [{ translateY: intro.interpolate({ inputRange: [from, to], outputRange: [rise, 0], extrapolate: "clamp" }) }],
  });

  return (
    <Animated.View
      style={[s.cover, { opacity: fade, paddingTop: insets.top, paddingBottom: Math.max(insets.bottom, 8) + 12, pointerEvents: leaving ? "none" : "auto" }]}
      accessibilityViewIsModal
    >
      <View style={s.center}>
        <Animated.View style={appear(0, 0.5, 8)}>
          <Logo size={120} color={C.white} check={C.primary} />
        </Animated.View>
        <Animated.View style={[s.words, appear(0.3, 0.75, 8)]}>
          <Text style={s.name} accessibilityRole="header">SafeMate</Text>
          <Text style={s.tagline}>의심되는 문자, 누르기 전에 확인하세요</Text>
        </Animated.View>
      </View>

      <Animated.View style={[s.bottom, appear(0.6, 1, 12)]}>
        <Pressable
          style={({ pressed }) => [s.btn, pressed && { backgroundColor: C.primarySoft }]}
          onPress={start} accessibilityRole="button"
        >
          <Text style={s.btnText}>시작하기</Text>
        </Pressable>
        <Text style={s.helper}>로그인 없이 바로 쓸 수 있어요</Text>
      </Animated.View>
    </Animated.View>
  );
}

const s = StyleSheet.create({
  cover: { position: "absolute", top: 0, right: 0, bottom: 0, left: 0, zIndex: 10, backgroundColor: C.primary }, // 앱 아이콘과 같은 초록
  center: { flex: 1, alignItems: "center", justifyContent: "center", paddingHorizontal: 20, paddingBottom: 56 },
  words: { alignItems: "center", marginTop: 20 },
  name: { fontSize: 32, fontWeight: "700", color: C.white, letterSpacing: -0.4 },
  tagline: { fontSize: 16, fontWeight: "500", color: C.primarySoft, marginTop: 10, textAlign: "center" },
  bottom: { paddingHorizontal: 20 },
  btn: { height: 56, borderRadius: 14, alignItems: "center", justifyContent: "center", backgroundColor: C.white },
  btnText: { fontSize: 16, fontWeight: "700", color: C.primary },
  helper: { textAlign: "center", fontSize: 12, fontWeight: "500", color: C.primarySoft, marginTop: 10 },
});
