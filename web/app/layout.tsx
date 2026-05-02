import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Financial Protection Score™ — Know Your Coverage",
  description:
    "Like a credit score — but for life insurance. Get your free Protection Score in 60 seconds.",
  openGraph: {
    title: "What's Your Financial Protection Score?",
    description: "Free 60-second quiz. See exactly where you're covered — and where you're not.",
    images: ["/og-image.png"],
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="bg-gray-950 text-white font-sans antialiased">{children}</body>
    </html>
  );
}
