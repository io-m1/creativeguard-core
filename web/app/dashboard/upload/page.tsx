'use client';

import { useState } from 'react';
import { useSession } from 'next-auth/react';
import { Button } from '@/components/Button';
import { Card } from '@/components/Card';
import { FileUpload } from '@/components/FileUpload';
import { Input } from '@/components/Input';
import { Badge } from '@/components/Badge';

interface DetectionResult {
  id: string;
  status: 'verified' | 'reported' | 'pending';
  confidence: number;
  source?: string;
  location?: string;
}

interface UploadedClaim {
  id: string;
  fileName: string;
  fileSize: number;
  uploadedAt: string;
  thumbnail?: string;
  status: 'uploading' | 'processing' | 'completed' | 'error';
  detection?: DetectionResult;
  error?: string;
}

export default function UploadPage() {
  useSession(); // Middleware ensures user is authenticated
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [filePreview, setFilePreview] = useState<string>('');
  const [claims, setClaims] = useState<UploadedClaim[]>([]);
  const [uploadedClaim, setUploadedClaim] = useState<UploadedClaim | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState('');
  const [licenseType, setLicenseType] = useState<'single-use' | 'series' | 'brand'>('single-use');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');

  const handleFileSelected = (file: File) => {
    setSelectedFile(file);
    setError('');
    setUploadedClaim(null);

    // Create preview
    const reader = new FileReader();
    reader.onload = (e) => {
      setFilePreview(e.target?.result as string);
    };
    reader.readAsDataURL(file);
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    setIsUploading(true);
    setError('');

    try {
      // Create FormData for file upload
      const formData = new FormData();
      formData.append('file', selectedFile);
      formData.append('license_type', licenseType);
      if (title) formData.append('title', title);
      if (description) formData.append('description', description);

      // Simulate upload - in real app, call backend
      const claim: UploadedClaim = {
        id: `claim-${Date.now()}`,
        fileName: selectedFile.name,
        fileSize: selectedFile.size,
        uploadedAt: new Date().toISOString(),
        thumbnail: filePreview,
        status: 'processing',
        detection: undefined,
      };

      setClaims((prev) => [claim, ...prev]);
      setUploadedClaim(claim);

      // Simulate processing
      setTimeout(() => {
        setUploadedClaim((prev) =>
          prev
            ? {
              ...prev,
              status: 'completed',
              detection: {
                id: 'det-1',
                status: 'verified',
                confidence: 0.98,
              },
            }
            : null
        );
      }, 2000);

      // Reset form
      setSelectedFile(null);
      setFilePreview('');
      setTitle('');
      setDescription('');
    } catch (err: any) {
      setError(err.message || 'Upload failed. Please try again.');
      setIsUploading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-neutral-900">Upload Claim</h1>
        <p className="mt-2 text-neutral-600">
          Register your creative work to protect it from unauthorized use
        </p>
      </div>

      {/* Upload Section */}
      <Card className="p-8">
        <div className="space-y-6">
          {/* File Upload */}
          <div>
            <label className="block text-sm font-medium text-neutral-900 mb-3">
              Thumbnail Image
            </label>
            <FileUpload
              onFileSelected={handleFileSelected}
              accept="image/*"
              label="drag your thumbnail image here"
              maxSize={50 * 1024 * 1024}
            />
          </div>

          {/* Preview */}
          {filePreview && (
            <div>
              <label className="block text-sm font-medium text-neutral-900 mb-3">
                Preview
              </label>
              <div className="relative w-full aspect-video bg-neutral-100 rounded-lg overflow-hidden">
                <img
                  src={filePreview}
                  alt="Preview"
                  className="w-full h-full object-cover"
                />
              </div>
            </div>
          )}

          {/* Metadata */}
          <div className="space-y-4">
            <Input
              label="Title (Optional)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="My Video Title"
            />

            <div>
              <label className="block text-sm font-medium text-neutral-900 mb-2">
                Description (Optional)
              </label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Add any additional details about this claim..."
                className="w-full px-3 py-2 border border-neutral-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                rows={3}
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-neutral-900 mb-2">
                License Type
              </label>
              <select
                value={licenseType}
                onChange={(e) => setLicenseType(e.target.value as any)}
                className="w-full px-3 py-2 border border-neutral-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="single-use">Single Use (one video)</option>
                <option value="series">Series (multiple videos)</option>
                <option value="brand">Brand (unlimited)</option>
              </select>
            </div>
          </div>

          {/* Error */}
          {error && (
            <div className="rounded-md bg-red-50 p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          {/* Actions */}
          <div className="flex gap-3 justify-end">
            <Button
              variant="secondary"
              onClick={() => {
                setSelectedFile(null);
                setFilePreview('');
                setTitle('');
                setDescription('');
                setError('');
              }}
            >
              Clear
            </Button>
            <Button
              variant="primary"
              onClick={handleUpload}
              isLoading={isUploading}
              disabled={!selectedFile}
            >
              Register Claim
            </Button>
          </div>
        </div>
      </Card>

      {/* Uploaded Claims */}
      {(uploadedClaim || claims.length > 0) && (
        <div className="space-y-4">
          <h2 className="text-lg font-semibold text-neutral-900">Recent Claims</h2>

          {uploadedClaim && (
            <Card className="p-6 border-2 border-brand-200">
              <div className="flex gap-4">
                {uploadedClaim.thumbnail && (
                  <div className="flex-shrink-0">
                    <img
                      src={uploadedClaim.thumbnail}
                      alt="Thumbnail"
                      className="w-24 h-24 object-cover rounded"
                    />
                  </div>
                )}

                <div className="flex-1 space-y-2">
                  <div className="flex items-center gap-3">
                    <h3 className="font-medium text-neutral-900">
                      {uploadedClaim.fileName}
                    </h3>
                    <Badge
                      variant={
                        uploadedClaim.status === 'completed'
                          ? 'success'
                          : uploadedClaim.status === 'error'
                            ? 'error'
                            : 'info'
                      }
                    >
                      {uploadedClaim.status}
                    </Badge>
                  </div>

                  <p className="text-sm text-neutral-600">
                    {(uploadedClaim.fileSize / 1024).toFixed(2)} KB •{' '}
                    {new Date(uploadedClaim.uploadedAt).toLocaleDateString()}
                  </p>

                  {uploadedClaim.detection && (
                    <div className="mt-4 p-3 bg-neutral-50 rounded">
                      <p className="text-sm font-medium text-neutral-900">
                        Detection Results
                      </p>
                      <div className="mt-2 space-y-2 text-sm">
                        <div className="flex justify-between">
                          <span className="text-neutral-600">Status:</span>
                          <Badge variant="success">
                            {uploadedClaim.detection.status}
                          </Badge>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-neutral-600">Confidence:</span>
                          <span className="font-medium">
                            {(uploadedClaim.detection.confidence * 100).toFixed(0)}%
                          </span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </Card>
          )}

          {claims.map((claim) => (
            <Card key={claim.id} className="p-4">
              <div className="flex items-center justify-between">
                <div className="flex-1">
                  <p className="font-medium text-neutral-900">{claim.fileName}</p>
                  <p className="text-sm text-neutral-600">
                    {(claim.fileSize / 1024).toFixed(2)} KB
                  </p>
                </div>
                <Badge
                  variant={
                    claim.status === 'completed'
                      ? 'success'
                      : claim.status === 'error'
                        ? 'error'
                        : 'info'
                  }
                >
                  {claim.status}
                </Badge>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
