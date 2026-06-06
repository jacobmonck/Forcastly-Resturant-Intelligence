import type { Metadata } from "next";

import { AppProviders } from "./providers";

import "./globals.css";

export const metadata: Metadata = {
  title: "Restaurant Intelligence",
  description:
    "Forecast restaurant demand, evaluate accuracy, and generate supplier orders.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
