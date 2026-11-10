import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { FlowProvider } from "@/lib/store";
import { C } from "@/lib/theme";

export default function RootLayout() {
  return (
    <FlowProvider>
      <StatusBar style="dark" />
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
    </FlowProvider>
  );
}
