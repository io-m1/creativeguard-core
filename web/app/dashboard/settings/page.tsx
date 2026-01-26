'use client';

import { useState } from 'react';
import { Card, CardBody, CardHeader, CardFooter } from '@/components/Card';
import { Button } from '@/components/Button';
import { Input } from '@/components/Input';
import { Avatar } from '@/components/Avatar';
import { Badge } from '@/components/Badge';

export default function SettingsPage() {
  const [activeTab, setActiveTab] = useState<'profile' | 'security' | 'billing' | 'api'>('profile');

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-neutral-900">Settings</h1>
        <p className="text-neutral-600 mt-1">Manage your account and preferences</p>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 border-b border-neutral-200">
        {[
          { id: 'profile', label: '👤 Profile' },
          { id: 'security', label: '🔐 Security' },
          { id: 'billing', label: '💳 Billing' },
          { id: 'api', label: '🔑 API Keys' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={`px-4 py-2 font-medium border-b-2 transition-colors ${
              activeTab === tab.id
                ? 'border-brand-600 text-brand-600'
                : 'border-transparent text-neutral-600 hover:text-neutral-900'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Profile Tab */}
      {activeTab === 'profile' && (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <h2 className="text-lg font-semibold">Profile Information</h2>
            </CardHeader>
            <CardBody className="space-y-6">
              <div className="flex items-center gap-6">
                <Avatar initials="JD" size="xl" />
                <Button variant="outline">Change Avatar</Button>
              </div>

              <Input label="Full Name" placeholder="John Doe" />
              <Input label="Email" type="email" placeholder="john@example.com" />
              <Input label="Bio" placeholder="Tell us about yourself" />
            </CardBody>
            <CardFooter>
              <Button variant="primary">Save Changes</Button>
            </CardFooter>
          </Card>
        </div>
      )}

      {/* Security Tab */}
      {activeTab === 'security' && (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <h2 className="text-lg font-semibold">Password</h2>
            </CardHeader>
            <CardBody className="space-y-4">
              <Input label="Current Password" type="password" />
              <Input label="New Password" type="password" />
              <Input label="Confirm Password" type="password" />
            </CardBody>
            <CardFooter>
              <Button variant="primary">Update Password</Button>
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-lg font-semibold">Two-Factor Authentication</h2>
            </CardHeader>
            <CardBody>
              <p className="text-neutral-600 mb-4">
                Add an extra layer of security to your account
              </p>
              <Button variant="outline">Enable 2FA</Button>
            </CardBody>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-lg font-semibold">Active Sessions</h2>
            </CardHeader>
            <CardBody>
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">Chrome on macOS</p>
                    <p className="text-sm text-neutral-500">Last active: 2 hours ago</p>
                  </div>
                  <Button variant="ghost" size="sm">✕</Button>
                </div>
              </div>
            </CardBody>
          </Card>
        </div>
      )}

      {/* Billing Tab */}
      {activeTab === 'billing' && (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <h2 className="text-lg font-semibold">Current Plan</h2>
            </CardHeader>
            <CardBody>
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-lg font-semibold">Professional</p>
                  <p className="text-neutral-600">$49/month</p>
                </div>
                <Badge variant="brand">Active</Badge>
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-lg font-semibold">Billing History</h2>
            </CardHeader>
            <CardBody>
              <div className="space-y-3">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="flex items-center justify-between text-sm">
                    <span>Invoice #2026-{1000 + i}</span>
                    <Button variant="ghost" size="sm">Download</Button>
                  </div>
                ))}
              </div>
            </CardBody>
          </Card>
        </div>
      )}

      {/* API Keys Tab */}
      {activeTab === 'api' && (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <h2 className="text-lg font-semibold">API Keys</h2>
            </CardHeader>
            <CardBody>
              <div className="space-y-4">
                {[1, 2].map((i) => (
                  <div key={i} className="flex items-center justify-between p-3 bg-neutral-50 rounded-lg">
                    <div>
                      <p className="font-medium">API Key {i}</p>
                      <code className="text-xs text-neutral-500">sk_live_{'•'.repeat(20)}</code>
                    </div>
                    <Button variant="ghost" size="sm">Revoke</Button>
                  </div>
                ))}
              </div>
            </CardBody>
            <CardFooter>
              <Button variant="outline">Generate New Key</Button>
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-lg font-semibold">Webhook URL</h2>
            </CardHeader>
            <CardBody>
              <Input placeholder="https://your-domain.com/webhook" />
            </CardBody>
            <CardFooter>
              <Button variant="primary">Save Webhook</Button>
            </CardFooter>
          </Card>
        </div>
      )}
    </div>
  );
}
