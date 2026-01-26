import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'CreativeGuard - Cryptographic Proof of Originality',
  description:
    'Protect your creative work with cryptographic fingerprinting and blockchain verification. Prove originality and prevent plagiarism.',
  keywords:
    'copyright protection, content authentication, blockchain, NFT, proof of originality',
  openGraph: {
    title: 'CreativeGuard - Cryptographic Proof of Originality',
    description: 'Protect your creative work with blockchain verification',
    type: 'website',
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-white text-neutral-900">
        {children}
      </body>
    </html>
  );
}
