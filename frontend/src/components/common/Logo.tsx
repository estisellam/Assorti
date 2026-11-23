import { useTheme } from "../../contexts/ThemeContext";

interface LogoProps {
  className?: string;
}

export function Logo({ className }: LogoProps) {
  const { effectiveTheme } = useTheme();
  const src =
    effectiveTheme === "dark"
      ? "/brand/assortie-wordmark-evening.svg"
      : "/brand/assortie-wordmark.svg";

  return <img alt="Assortie" className={className} src={src} />;
}
