# Frontend Repo Integration Specification

**Document:** CreativeGuard Frontend Architecture  
**Date:** Jan 27, 2026  
**Version:** 1.0  

---

## Overview

The frontend repository (`creativeguard-web`) is a **standalone Next.js application** that:
- Communicates with the backend API via REST/GraphQL
- Provides the UI for solo creators to seal, query, and manage creatives
- Runs independently (deployable to Vercel, Netlify, self-hosted)
- Integrates with optional browser extension for one-click sealing

**Repo Structure:**
```
creativeguard-web/
├── app/
│   ├── layout.tsx
│   ├── page.tsx (landing)
│   ├── (auth)/
│   │   ├── login/
│   │   ├── register/
│   │   └── verify-email/
│   ├── dashboard/
│   │   ├── page.tsx (main hub)
│   │   ├── seal/
│   │   │   ├── page.tsx (upload form)
│   │   │   └── preview/
│   │   ├── query/
│   │   │   ├── page.tsx (query UI)
│   │   │   └── results/
│   │   └── creatives/
│   │       └── page.tsx (list view)
│   ├── settings/
│   │   ├── account/
│   │   ├── subscription/
│   │   └── api-keys/
│   └── api/ (optional - for server-side helpers)
├── components/
│   ├── SealForm.tsx
│   ├── QueryForm.tsx
│   ├── CreativeCard.tsx
│   ├── StrengthSlider.tsx
│   └── ...
├── lib/
│   ├── api-client.ts (backend communication)
│   ├── auth.ts (JWT management)
│   ├── hooks.ts (custom React hooks)
│   └── types.ts (TypeScript interfaces)
├── styles/
│   └── globals.css (Tailwind)
├── public/
│   └── assets/
├── .env.local (API endpoint, keys)
├── tsconfig.json
├── tailwind.config.js
└── package.json
```

---

## API Integration Layer

### Backend Endpoints (from `app/api/v1/solo_endpoints.py`)

```typescript
// lib/api-client.ts

import axios, { AxiosInstance } from 'axios';
import { CreatorSubscription, SealResponse, QueryResult } from './types';

class CreativeGuardAPI {
  private client: AxiosInstance;
  
  constructor(baseURL: string = process.env.NEXT_PUBLIC_API_URL) {
    this.client = axios.create({
      baseURL,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Auto-include JWT in all requests
    this.client.interceptors.request.use((config) => {
      const token = localStorage.getItem('jwt_token');
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });
  }

  // ========== Authentication ==========
  
  async register(email: string, password: string, creator_id: string): Promise<{ token: string; creator: CreatorSubscription }> {
    const res = await this.client.post('/solo/register', {
      email,
      password,
      creator_id,
    });
    return res.data;
  }

  async login(email: string, password: string): Promise<{ token: string; creator: CreatorSubscription }> {
    const res = await this.client.post('/solo/login', { email, password });
    localStorage.setItem('jwt_token', res.data.token);
    return res.data;
  }

  async logout(): Promise<void> {
    localStorage.removeItem('jwt_token');
  }

  // ========== Sealing ==========

  async seal(
    file: File,
    strength: number = 5,
    title?: string,
    tags?: string[]
  ): Promise<SealResponse> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('strength', strength.toString());
    if (title) formData.append('title', title);
    if (tags) formData.append('tags', JSON.stringify(tags));

    const res = await this.client.post('/solo/seal', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  }

  async getSealedCreatives(limit: number = 20, offset: number = 0): Promise<{ creatives: any[]; total: number }> {
    const res = await this.client.get('/solo/my-creatives', {
      params: { limit, offset },
    });
    return res.data;
  }

  // ========== Querying ==========

  async query(file: File): Promise<QueryResult> {
    const formData = new FormData();
    formData.append('file', file);

    const res = await this.client.post('/solo/query', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  }

  // ========== Certificates ==========

  async getCertificate(registration_id: string): Promise<any> {
    const res = await this.client.get(`/solo/${registration_id}/certificate`);
    return res.data;
  }

  // ========== Usage Stats ==========

  async getUsageStats(): Promise<{ seals_used: number; seals_limit: number; ... }> {
    const res = await this.client.get('/solo/usage');
    return res.data;
  }
}

export const api = new CreativeGuardAPI();
```

---

## Key UI Components

### 1. **Seal Form** (`components/SealForm.tsx`)

```typescript
import { useState, useRef } from 'react';
import { api } from '@/lib/api-client';

export function SealForm() {
  const [file, setFile] = useState<File | null>(null);
  const [strength, setStrength] = useState(5);
  const [title, setTitle] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<SealResponse | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleSeal = async () => {
    if (!file) return;
    setLoading(true);
    try {
      const res = await api.seal(file, strength, title);
      setResult(res);
    } catch (err) {
      console.error('Seal failed:', err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto p-6">
      <h1 className="text-3xl font-bold mb-4">Sign & Seal Your Creative</h1>
      
      {/* Drag-drop upload */}
      <div
        className="border-2 border-dashed border-blue-300 rounded-lg p-8 text-center cursor-pointer"
        onClick={() => fileInputRef.current?.click()}
      >
        {file ? (
          <div>
            <p className="text-lg font-semibold">{file.name}</p>
            <p className="text-gray-500">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
          </div>
        ) : (
          <div>
            <p className="text-gray-600">Drag & drop your image here</p>
            <p className="text-sm text-gray-400">or click to browse</p>
          </div>
        )}
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
          hidden
        />
      </div>

      {/* Strength slider */}
      <div className="mt-6">
        <label className="block text-sm font-semibold mb-2">
          Protection Strength: <span className="text-blue-600">{strength}/10</span>
        </label>
        <input
          type="range"
          min="1"
          max="10"
          value={strength}
          onChange={(e) => setStrength(parseInt(e.target.value))}
          className="w-full"
        />
        <p className="text-xs text-gray-500 mt-1">
          {strength <= 3 && "Light: Fast, subtle protection"}
          {strength > 3 && strength <= 7 && "Balanced: Recommended for most creators"}
          {strength > 7 && "Strong: Maximum AI-resistance, slightly visible artifacts"}
        </p>
      </div>

      {/* Title & tags */}
      <div className="mt-4">
        <input
          type="text"
          placeholder="Optional: Title (e.g., 'Podcast Thumbnail #42')"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="w-full px-4 py-2 border rounded-lg"
        />
      </div>

      {/* Seal button */}
      <button
        onClick={handleSeal}
        disabled={!file || loading}
        className="mt-6 w-full bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 text-white font-bold py-3 rounded-lg"
      >
        {loading ? 'Sealing...' : '🔒 Sign & Seal'}
      </button>

      {/* Result display */}
      {result && (
        <div className="mt-8 p-4 bg-green-50 border border-green-200 rounded-lg">
          <h3 className="font-bold text-green-900">✓ Creative Sealed!</h3>
          <p className="text-sm text-green-700 mt-2">Sealed Image URL: {result.sealed_image_url}</p>
          <button
            onClick={() => window.open(result.sealed_image_url)}
            className="mt-3 px-4 py-2 bg-green-600 text-white rounded"
          >
            Download Sealed Image
          </button>
          <button
            onClick={() => downloadCertificate(result.certificate)}
            className="mt-3 ml-2 px-4 py-2 bg-blue-600 text-white rounded"
          >
            Download Certificate
          </button>
        </div>
      )}
    </div>
  );
}

function downloadCertificate(cert: any) {
  const data = JSON.stringify(cert, null, 2);
  const blob = new Blob([data], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `certificate-${cert.registration_id}.json`;
  a.click();
}
```

### 2. **Query Form** (`components/QueryForm.tsx`)

```typescript
import { useState } from 'react';
import { api } from '@/lib/api-client';
import QueryResults from './QueryResults';

export function QueryForm() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<QueryResult | null>(null);

  const handleQuery = async () => {
    if (!file) return;
    setLoading(true);
    try {
      const res = await api.query(file);
      setResult(res);
    } catch (err) {
      console.error('Query failed:', err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto p-6">
      <h1 className="text-3xl font-bold mb-4">Check for Reuse</h1>

      {/* Upload */}
      <div className="border-2 border-dashed border-purple-300 rounded-lg p-8 text-center">
        <input
          type="file"
          accept="image/*"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
          className="hidden"
          id="query-input"
        />
        <label htmlFor="query-input" className="cursor-pointer">
          {file ? `Loaded: ${file.name}` : "Click to upload image to check"}
        </label>
      </div>

      <button
        onClick={handleQuery}
        disabled={!file || loading}
        className="mt-6 w-full bg-purple-600 hover:bg-purple-700 disabled:bg-gray-400 text-white font-bold py-3 rounded-lg"
      >
        {loading ? 'Checking...' : '🔍 Query Network'}
      </button>

      {result && <QueryResults result={result} />}
    </div>
  );
}

function QueryResults({ result }: { result: QueryResult }) {
  return (
    <div className="mt-8">
      <div className="p-4 bg-blue-50 border border-blue-200 rounded-lg">
        <p className="font-semibold">Total Matches: <span className="text-lg text-blue-600">{result.total_matches}</span></p>
        <p className="text-sm text-gray-600 mt-2">Consensus: {result.consensus_score}% confident</p>
      </div>

      {result.matches.length > 0 && (
        <div className="mt-6">
          <h3 className="font-bold text-lg mb-3">Detected Instances:</h3>
          {result.matches.map((match, i) => (
            <div key={i} className="p-4 bg-red-50 border border-red-200 rounded-lg mb-3">
              <p className="font-semibold">{match.creator} - {match.platform}</p>
              <p className="text-sm text-gray-600">Similarity: {(match.similarity_scores.mean * 100).toFixed(1)}%</p>
              <p className="text-sm text-red-600 font-semibold">Severity: {match.severity}</p>
              <button
                onClick={() => alert(`Report to platform: ${match.platform}`)}
                className="mt-2 px-3 py-1 bg-red-600 text-white text-sm rounded"
              >
                Report Reuse
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

### 3. **Dashboard Home** (`app/dashboard/page.tsx`)

```typescript
'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api-client';

export default function Dashboard() {
  const [stats, setStats] = useState<any>(null);

  useEffect(() => {
    api.getUsageStats().then(setStats).catch(console.error);
  }, []);

  if (!stats) return <div>Loading...</div>;

  return (
    <div className="max-w-6xl mx-auto p-6">
      <h1 className="text-4xl font-bold mb-8">Creator Dashboard</h1>

      {/* Tier & Usage */}
      <div className="grid grid-cols-2 gap-6 mb-8">
        <div className="p-6 bg-blue-50 rounded-lg">
          <p className="text-gray-600">Current Tier</p>
          <p className="text-2xl font-bold text-blue-600">{stats.tier.toUpperCase()}</p>
        </div>
        <div className="p-6 bg-purple-50 rounded-lg">
          <p className="text-gray-600">Seals This Month</p>
          <p className="text-2xl font-bold text-purple-600">
            {stats.seals_used} / {stats.seals_limit}
          </p>
          <div className="w-full bg-gray-200 rounded-full h-2 mt-2">
            <div
              className="bg-purple-600 h-2 rounded-full"
              style={{ width: `${(stats.seals_used / stats.seals_limit) * 100}%` }}
            />
          </div>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-3 gap-6">
        <Link href="/dashboard/seal">
          <div className="p-8 bg-gradient-to-br from-blue-500 to-blue-600 text-white rounded-lg cursor-pointer hover:shadow-lg transition">
            <p className="text-3xl mb-2">🔒</p>
            <p className="font-bold">Sign & Seal</p>
            <p className="text-sm opacity-90">Protect new creative</p>
          </div>
        </Link>

        <Link href="/dashboard/query">
          <div className="p-8 bg-gradient-to-br from-purple-500 to-purple-600 text-white rounded-lg cursor-pointer hover:shadow-lg transition">
            <p className="text-3xl mb-2">🔍</p>
            <p className="font-bold">Check Reuse</p>
            <p className="text-sm opacity-90">Query network</p>
          </div>
        </Link>

        <Link href="/dashboard/creatives">
          <div className="p-8 bg-gradient-to-br from-green-500 to-green-600 text-white rounded-lg cursor-pointer hover:shadow-lg transition">
            <p className="text-3xl mb-2">📂</p>
            <p className="font-bold">My Creatives</p>
            <p className="text-sm opacity-90">View all sealed</p>
          </div>
        </Link>
      </div>

      {/* Features Summary */}
      <div className="mt-12 p-6 bg-gray-50 rounded-lg">
        <h3 className="font-bold text-lg mb-4">Your Features</h3>
        <ul className="space-y-2">
          <li className={stats.ai_hardening ? "✓ AI-Hardening" : "✗ AI-Hardening (upgrade to Pro)"} />
          <li className={stats.ensemble ? "✓ Ensemble Fingerprinting" : "✗ Ensemble Fingerprinting"} />
          <li className={stats.priority_support ? "✓ Priority Support" : "✗ Priority Support"} />
        </ul>
      </div>
    </div>
  );
}
```

---

## Environment Variables

```bash
# .env.local
NEXT_PUBLIC_API_URL=http://localhost:8000  # Backend API endpoint
NEXT_PUBLIC_SENTRY_DSN=https://...  # Error tracking (optional)
STRIPE_PUBLIC_KEY=pk_test_...  # For upgrade UI
NEXT_PUBLIC_GA_ID=G_...  # Analytics (optional)
```

---

## Deployment

### **Vercel (Recommended)**
```bash
vercel deploy
# Auto-deploys from GitHub on every push
```

### **Self-Hosted**
```bash
npm run build
npm run start
# Runs on port 3000
```

### **Docker**
```dockerfile
FROM node:18
WORKDIR /app
COPY . .
RUN npm install && npm run build
EXPOSE 3000
CMD ["npm", "start"]
```

---

## Authentication Flow

```typescript
// lib/auth.ts

import jwtDecode from 'jwt-decode';

interface DecodedToken {
  creator_id: string;
  email: string;
  exp: number;
}

export function saveToken(token: string) {
  localStorage.setItem('jwt_token', token);
}

export function getToken(): string | null {
  return localStorage.getItem('jwt_token');
}

export function isTokenValid(): boolean {
  const token = getToken();
  if (!token) return false;
  
  try {
    const decoded: DecodedToken = jwtDecode(token);
    return decoded.exp * 1000 > Date.now();
  } catch {
    return false;
  }
}

export function logout() {
  localStorage.removeItem('jwt_token');
}
```

---

## Integration Checklist

- [ ] API client implemented (`lib/api-client.ts`)
- [ ] Authentication flow (login/register/logout)
- [ ] Seal form with file upload + strength slider
- [ ] Query form with results display
- [ ] Dashboard with usage stats
- [ ] Creative list/management page
- [ ] Settings page (account, subscription, API keys)
- [ ] Error handling + loading states
- [ ] Responsive design (mobile, tablet, desktop)
- [ ] Accessibility (WCAG 2.1 AA)
- [ ] Testing (Jest + React Testing Library)
- [ ] CI/CD setup (GitHub Actions)
- [ ] Deployed to staging environment
- [ ] User testing with 50 creators

---

## Performance Targets

| Metric | Target |
|--------|--------|
| First Contentful Paint (FCP) | <1.5s |
| Largest Contentful Paint (LCP) | <2.5s |
| Cumulative Layout Shift (CLS) | <0.1 |
| Time to Interactive (TTI) | <3.5s |
| API latency (p95) | <500ms |

---

## Next Steps

1. **Initialize repo:** `npx create-next-app creativeguard-web --typescript --tailwind`
2. **Setup API client** with auth interceptor
3. **Build Seal + Query forms** with feedback
4. **Launch internal beta** with 20 creators
5. **Collect feedback** → iterate UI
6. **Public launch** on Product Hunt + Twitter

---

**Document Owner:** Frontend Lead  
**Last Updated:** Jan 27, 2026  
**Next Review:** After internal beta (Week 2 of Phase 2)
