export interface CaliboLogoProps {
  /** Width and height of the square mark, in CSS pixels. */
  size?: number;
  variant?: "standard" | "inverse" | "print";
  showText?: boolean;
  showSubtitle?: boolean;
}

export function CaliboLogo({
  size = 44,
  variant = "standard",
  showText = true,
  showSubtitle = true,
}: CaliboLogoProps) {
  return (
    <div className={`calibo-logo calibo-logo--${variant}`}>
      <img
        src="/branding/calibo-logo.svg"
        width={size}
        height={size}
        alt={showText ? "" : "Calibo AI Academy"}
      />
      {showText && (
        <div className="calibo-name">
          Calibo AI Academy
          {showSubtitle && <div className="calibo-subtitle">Attendance &amp; Leave Management</div>}
        </div>
      )}
    </div>
  );
}
