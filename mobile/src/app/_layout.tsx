import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useState } from "react";
import { StartScreen } from "@/components/start";
import { FlowProvider } from "@/lib/store";
import { C } from "@/lib/theme";

export default function RootLayout() {
  // 앱을 켜면 시작 화면(초록 바탕)이 스택을 덮고 있다가, 시작하기를 누르면 사라진다
  const [started, setStarted] = useState(false);
  return (
    <FlowProvider>
      <StatusBar style={started ? "dark" : "light"} />
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: C.bg } }}>
        {/* 하단 탭 3개: 서로 바꿔 끼우므로 전환 애니메이션 없음 */}
        <Stack.Screen name="index" options={{ animation: "none" }} />
        <Stack.Screen name="history" options={{ animation: "none" }} />
        <Stack.Screen name="help" options={{ animation: "none" }} />
        {/* 검사 흐름 */}
        <Stack.Screen name="analyzing" options={{ gestureEnabled: false, animation: "fade" }} />
        <Stack.Screen name="result" />
        <Stack.Screen name="source" />
        <Stack.Screen name="check" />
        <Stack.Screen name="guide" />
        {/* 앱 정보·데이터 동의 */}
        <Stack.Screen name="settings" />
      </Stack>
      <StartScreen onStart={() => setStarted(true)} />
    </FlowProvider>
  );
}
