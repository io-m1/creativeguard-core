'use client';

import { Card, CardBody, CardHeader, CardFooter } from '@/components/Card';
import { Button } from '@/components/Button';
import { Badge } from '@/components/Badge';
import Link from 'next/link';

const stats = [
  { label: 'Total Claims', value: '24', change: '+2 this month' },
  { label: 'Verified', value: '22', change: '91.7% success rate' },
  { label: 'Pending', value: '2', change: 'In review' },
  { label: 'Storage', value: '2.4 GB', change: 'of 5 GB used' },
];

const recentClaims = [
  {
    id: 1,
    title: 'Digital Artwork - "Nebula Dreams"',
    date: '2026-01-25',
    status: 'verified',
    type: 'image',
  },
  {
    id: 2,
    title: 'Music Track - "Midnight Echoes"',
    date: '2026-01-24',
    status: 'verified',
    type: 'audio',
  },
  {
    id: 3,
    title: 'Document - "Business Plan Q1"',
    date: '2026-01-23',
    status: 'pending',
    type: 'document',
  },
];

export default function DashboardPage() {
  return (
    <div className="space-y-8">
      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((stat) => (
          <Card key={stat.label}>
            <CardBody>
              <p className="text-sm text-neutral-600">{stat.label}</p>
              <p className="text-3xl font-bold text-neutral-900 mt-2">{stat.value}</p>
              <p className="text-xs text-neutral-500 mt-1">{stat.change}</p>
            </CardBody>
          </Card>
        ))}
      </div>

      {/* Recent Claims */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">Recent Claims</h2>
            <Link href="/dashboard/claims">
              <Button variant="ghost" size="sm">
                View all →
              </Button>
            </Link>
          </div>
        </CardHeader>
        <CardBody>
          <div className="space-y-4">
            {recentClaims.map((claim) => (
              <div key={claim.id} className="flex items-center justify-between pb-4 border-b border-neutral-200 last:border-b-0">
                <div className="flex-1">
                  <h3 className="font-medium text-neutral-900">{claim.title}</h3>
                  <p className="text-sm text-neutral-500">{claim.date}</p>
                </div>
                <Badge variant={claim.status === 'verified' ? 'success' : 'warning'}>
                  {claim.status === 'verified' ? '✓ Verified' : '⏱ Pending'}
                </Badge>
              </div>
            ))}
          </div>
        </CardBody>
        <CardFooter>
          <Button variant="outline" size="sm">
            View all claims
          </Button>
        </CardFooter>
      </Card>

      {/* Quick Actions */}
      <Card>
        <CardHeader>
          <h2 className="text-lg font-semibold">Quick Actions</h2>
        </CardHeader>
        <CardBody>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Button variant="primary" size="lg" className="w-full">
              📤 Upload New Claim
            </Button>
            <Button variant="secondary" size="lg" className="w-full">
              🔍 Detect Plagiarism
            </Button>
            <Button variant="outline" size="lg" className="w-full">
              📜 Generate Certificate
            </Button>
            <Button variant="outline" size="lg" className="w-full">
              ⚙️ View Settings
            </Button>
          </div>
        </CardBody>
      </Card>
    </div>
  );
}
