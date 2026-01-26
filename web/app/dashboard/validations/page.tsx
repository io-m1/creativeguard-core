'use client';

import { Card, CardBody } from '@/components/Card';
import { Badge } from '@/components/Badge';

const validations = [
  {
    id: 1,
    claim: 'Nebula Dreams',
    detectedAt: '2026-01-25 14:32:00',
    location: 'artstation.com/user/fake-artist',
    confidence: 95,
    action: 'verified',
  },
  {
    id: 2,
    claim: 'Midnight Echoes',
    detectedAt: '2026-01-24 09:15:00',
    location: 'soundcloud.com/copy-artist',
    confidence: 87,
    action: 'reported',
  },
  {
    id: 3,
    claim: 'Urban Landscape',
    detectedAt: '2026-01-22 16:45:00',
    location: 'instagram.com/photo-stealer',
    confidence: 92,
    action: 'pending',
  },
];

export default function ValidationsPage() {
  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-neutral-900">Validations</h1>
        <p className="text-neutral-600 mt-1">
          View detected instances of your content across the web
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card>
          <CardBody>
            <p className="text-sm text-neutral-600">Total Detections</p>
            <p className="text-3xl font-bold text-neutral-900 mt-2">47</p>
          </CardBody>
        </Card>
        <Card>
          <CardBody>
            <p className="text-sm text-neutral-600">Verified Plagiarism</p>
            <p className="text-3xl font-bold text-green-600 mt-2">22</p>
          </CardBody>
        </Card>
        <Card>
          <CardBody>
            <p className="text-sm text-neutral-600">Under Review</p>
            <p className="text-3xl font-bold text-yellow-600 mt-2">25</p>
          </CardBody>
        </Card>
      </div>

      {/* Validations List */}
      <div className="space-y-4">
        {validations.map((validation) => (
          <Card key={validation.id} variant="hover">
            <CardBody>
              <div className="flex flex-col gap-4">
                <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-2">
                      <h3 className="font-semibold text-neutral-900">
                        {validation.claim}
                      </h3>
                      <div className="w-full sm:w-40 bg-neutral-200 rounded-full h-2">
                        <div
                          className="bg-gradient-to-r from-brand-500 to-accent-500 h-full rounded-full"
                          style={{ width: `${validation.confidence}%` }}
                        />
                      </div>
                      <span className="text-sm font-medium text-neutral-900 w-12 text-right">
                        {validation.confidence}%
                      </span>
                    </div>
                    <p className="text-sm text-neutral-500 mt-2">
                      🌐 {validation.location}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <Badge
                      variant={
                        validation.action === 'verified'
                          ? 'success'
                          : validation.action === 'reported'
                          ? 'info'
                          : 'warning'
                      }
                    >
                      {validation.action === 'verified' && '✓ Verified'}
                      {validation.action === 'reported' && '📢 Reported'}
                      {validation.action === 'pending' && '⏱ Pending'}
                    </Badge>
                  </div>
                </div>

                <p className="text-xs text-neutral-500">
                  Detected: {validation.detectedAt}
                </p>
              </div>
            </CardBody>
          </Card>
        ))}
      </div>

      {/* Empty State */}
      {validations.length === 0 && (
        <Card>
          <CardBody className="text-center py-12">
            <p className="text-neutral-600">
              No validations yet. When plagiarism is detected, it will appear here.
            </p>
          </CardBody>
        </Card>
      )}
    </div>
  );
}
