// 확인 창과 알림 창. 아이폰·안드로이드는 Alert 를, 웹은 브라우저 기본 창을 쓴다.
// (웹에서는 Alert.alert 가 아무 일도 하지 않아서, 확인을 거치는 버튼이 눌러도 반응이 없었다.)
import { Alert, Platform } from "react-native";

/** "취소 / 확인" 을 묻고, 확인을 누르면 onOk 를 실행한다. destructive 는 지우기처럼 되돌릴 수 없는 동작. */
export function confirmDialog(
  title: string,
  message: string,
  okLabel: string,
  onOk: () => void | Promise<void>,
  destructive = false,
) {
  if (Platform.OS === "web") {
    if (window.confirm(`${title}\n\n${message}`)) void onOk();
    return;
  }
  Alert.alert(title, message, [
    { text: "취소", style: "cancel" },
    { text: okLabel, style: destructive ? "destructive" : "default", onPress: () => { void onOk(); } },
  ]);
}

/** 확인 버튼 하나만 있는 알림. */
export function notify(title: string, message: string) {
  if (Platform.OS === "web") {
    window.alert(`${title}\n\n${message}`);
    return;
  }
  Alert.alert(title, message);
}
