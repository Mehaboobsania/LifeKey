import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import { A11yProvider } from "@/lib/a11y";

export const metadata: Metadata = {
  title: "LIFEKEY — patient-owned medical memory (not an ABDM/ABHA portal)",
  description: "Patient-owned AI-powered medical memory built from the records you already have. Not an ABDM/ABHA portal, not medical advice.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a href="#main" className="sr-only focus:not-sr-only">Skip to content</a>
        <AuthProvider><I18nProvider><A11yProvider><div id="main">{children}</div></A11yProvider></I18nProvider></AuthProvider>
      </body>
    </html>
  );
}


