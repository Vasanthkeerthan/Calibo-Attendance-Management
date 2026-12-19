import { IconMoon, IconSun } from "@tabler/icons-react";
import type { ReactNode } from "react";
import { useAuth } from "../context/AuthContext";
import { CaliboLogo } from "./CaliboLogo";
export function Access({ children }: { children: ReactNode }) {
  const { theme, toggleTheme } = useAuth();
  return (
    <div className="access">
      <section>
        <CaliboLogo size={58} variant="inverse" />
        <div className="access-title">
          <div className="eyebrow">Academy workspace</div>
          <h1>
            Attendance
            <br />
            &amp; leave
          </h1>
          <p>One place for your batches, attendance records and leave requests.</p>
        </div>
        <svg viewBox="0 0 600 500" aria-hidden="true">
          <defs>
            <linearGradient id="sheet" x2="1" y2="1">
              <stop stopColor="#87ecff" stopOpacity=".8" />
              <stop offset="1" stopColor="#6561ff" stopOpacity=".12" />
            </linearGradient>
          </defs>
          {[160, 80, 0].map((y) => (
            <g key={y} transform={"translate(0 " + y + ")"}>
              <path d="M50 170L300 40L550 170L300 300Z" fill="url(#sheet)" stroke="#bccaff" strokeWidth="2" />
              <path d="M50 170V186L300 316L550 186V170L300 300Z" fill="#8583ff" opacity=".5" />
            </g>
          ))}
          <path
            d="M215 164L280 202L398 136"
            stroke="white"
            strokeWidth="18"
            strokeLinecap="round"
            fill="none"
          />
        </svg>
      </section>
      <div className="entry">
        <button className="btn btn-icon" aria-label="Toggle theme" onClick={toggleTheme}>
          {theme === "dark" ? <IconSun /> : <IconMoon />}
        </button>
        {children}
      </div>
    </div>
  );
}
