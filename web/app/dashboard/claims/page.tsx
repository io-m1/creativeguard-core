'use client';

import { Card, CardBody } from '@/components/Card';
import { Button } from '@/components/Button';
import { Badge } from '@/components/Badge';
import { Input } from '@/components/Input';
import { useState } from 'react';

const claims = [
  {
    id: 1,
    title: 'Digital Artwork - "Nebula Dreams"',
    fingerprint: '4f3a2b1c5e6d7f9a',
    date: '2026-01-25',
    status: 'verified',
    size: '2.4 MB',
  },
  {
    id: 2,
    title: 'Music Track - "Midnight Echoes"',
    fingerprint: '8d9e7c6b5a4f3e2d',
    date: '2026-01-24',
    status: 'verified',
    size: '5.1 MB',
  },
  {
    id: 3,
    title: 'Document - "Business Plan Q1"',
    fingerprint: '1a2b3c4d5e6f7g8h',
    date: '2026-01-23',
    status: 'pending',
    size: '0.8 MB',
  },
  {
    id: 4,
    title: 'Photography - "Urban Landscape"',
    fingerprint: '9h8g7f6e5d4c3b2a',
    date: '2026-01-22',
    status: 'verified',
    size: '3.2 MB',
  },
];

export default function ClaimsPage() {
  const [searchTerm, setSearchTerm] = useState('');
  const [filterStatus, setFilterStatus] = useState<'all' | 'verified' | 'pending'>('all');

  const filteredClaims = claims.filter((claim) => {
    const matchesSearch = claim.title.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesStatus = filterStatus === 'all' || claim.status === filterStatus;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-neutral-900">My Claims</h1>
          <p className="text-neutral-600 mt-1">Manage and track your content claims</p>
        </div>
        <Button variant="primary" size="lg">
          📤 New Claim
        </Button>
      </div>

      {/* Filters */}
      <Card>
        <CardBody>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Input
              placeholder="Search claims..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value as any)}
              className="select"
            >
              <option value="all">All Status</option>
              <option value="verified">Verified</option>
              <option value="pending">Pending</option>
            </select>
            <Button variant="outline" className="w-full">
              🔄 Refresh
            </Button>
          </div>
        </CardBody>
      </Card>

      {/* Claims List */}
      <div className="space-y-4">
        {filteredClaims.length === 0 ? (
          <Card>
            <CardBody className="text-center py-12">
              <p className="text-neutral-600">No claims found</p>
            </CardBody>
          </Card>
        ) : (
          filteredClaims.map((claim) => (
            <Card key={claim.id} variant="hover">
              <CardBody>
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-3">
                      <div className="text-2xl">📄</div>
                      <div>
                        <h3 className="font-semibold text-neutral-900">{claim.title}</h3>
                        <p className="text-sm text-neutral-500">
                          Fingerprint: <code className="bg-neutral-100 px-2 py-1 rounded text-xs">{claim.fingerprint}</code>
                        </p>
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-col gap-2">
                    <div className="flex items-center gap-3">
                      <div className="text-right">
                        <p className="text-sm text-neutral-600">{claim.date}</p>
                        <p className="text-xs text-neutral-500">{claim.size}</p>
                      </div>
                      <Badge variant={claim.status === 'verified' ? 'success' : 'warning'}>
                        {claim.status === 'verified' ? '✓ Verified' : '⏱ Pending'}
                      </Badge>
                    </div>
                    <div className="flex gap-2">
                      <Button variant="ghost" size="sm">
                        👁 View
                      </Button>
                      <Button variant="outline" size="sm">
                        ⋮
                      </Button>
                    </div>
                  </div>
                </div>
              </CardBody>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
