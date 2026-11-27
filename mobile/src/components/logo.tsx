// SafeMate 로고 (시안 B): 채운 방패 + 체크. 피그마 로고와 같은 모양 (48 × 48 기준)
import Svg, { Path } from "react-native-svg";
import { C } from "@/lib/theme";

export function Logo({ size = 24, color = C.primary, check = C.white }: {
  size?: number;
  color?: string; // 방패 색
  check?: string; // 체크 색. 방패 뒤 바탕색과 같게 주면 체크가 뚫린 것처럼 보인다
}) {
  return (
    <Svg width={size} height={size} viewBox="0 0 48 48">
      <Path
        d="M24 4.5L40.5 10V23C40.5 32 33 39.5 24 43.5C15 39.5 7.5 32 7.5 23V10Z"
        fill={color} stroke={color} strokeWidth={3} strokeLinejoin="round"
      />
      <Path
        d="M15.5 23.5L21.5 29.5L33 17"
        fill="none" stroke={check} strokeWidth={4.2} strokeLinecap="round" strokeLinejoin="round"
      />
    </Svg>
  );
}
