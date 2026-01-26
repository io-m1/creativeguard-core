'use client';

import { useState } from 'react';
import { Card } from '@/components/Card';
import { Button } from '@/components/Button';
import { Badge } from '@/components/Badge';

interface ImageViewerProps {
  src: string;
  title?: string;
  description?: string;
  status?: 'verified' | 'reported' | 'pending';
  confidence?: number;
  watermark?: boolean;
  disableDownload?: boolean;
  disableRightClick?: boolean;
}

export function ImageViewer({
  src,
  title,
  description,
  status = 'verified',
  confidence,
  watermark = true,
  disableDownload = true,
  disableRightClick = true,
}: ImageViewerProps) {
  const [zoom, setZoom] = useState(1);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const handleContextMenu = (e: React.MouseEvent) => {
    if (disableRightClick) {
      e.preventDefault();
    }
  };

  const handleDownload = () => {
    if (disableDownload) {
      alert('Downloading this image is disabled');
      return;
    }

    const link = document.createElement('a');
    link.href = src;
    link.download = title || 'image.png';
    link.click();
  };

  const containerClass = isFullscreen ? 'fixed inset-0 z-50 bg-black p-4' : '';

  return (
    <div className={containerClass}>
      <Card className={`h-full ${isFullscreen ? 'bg-black' : ''}`}>
        {/* Header */}
        <div className={`p-4 border-b border-neutral-200 ${isFullscreen ? 'border-neutral-700' : ''}`}>
          <div className="flex items-center justify-between">
            <div className="flex-1">
              {title && (
                <h2 className={`font-semibold ${isFullscreen ? 'text-white' : 'text-neutral-900'}`}>
                  {title}
                </h2>
              )}
              {status && (
                <Badge
                  variant={status === 'verified' ? 'success' : status === 'reported' ? 'error' : 'info'}
                  className="mt-2"
                >
                  {status}
                </Badge>
              )}
            </div>

            <div className="flex gap-2">
              {confidence !== undefined && (
                <div className={`text-sm font-medium ${isFullscreen ? 'text-white' : 'text-neutral-900'}`}>
                  {(confidence * 100).toFixed(0)}% verified
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Image Container */}
        <div
          className={`relative w-full ${isFullscreen ? 'h-[calc(100%-120px)]' : 'h-96'} bg-neutral-100 flex items-center justify-center overflow-hidden ${isFullscreen ? 'bg-black' : ''}`}
          onContextMenu={handleContextMenu}
        >
          {/* Watermark Protection */}
          {watermark && (
            <div className="absolute inset-0 pointer-events-none opacity-10 flex items-center justify-center">
              <div className="text-6xl font-bold text-neutral-800 transform -rotate-45">
                CREATIVEGUARD
              </div>
            </div>
          )}

          {/* Image */}
          <img
            src={src}
            alt={title || 'Image'}
            className="w-full h-full object-contain"
            style={{
              transform: `scale(${zoom})`,
              cursor: disableDownload ? 'not-allowed' : 'grab',
              userSelect: 'none',
            }}
            draggable={false}
          />
        </div>

        {/* Controls */}
        <div className={`p-4 border-t border-neutral-200 flex items-center justify-between ${isFullscreen ? 'border-neutral-700 bg-black' : ''}`}>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setZoom(Math.max(1, zoom - 0.1))}
            >
              −
            </Button>

            <div className={`px-3 py-2 min-w-16 text-center text-sm font-medium ${isFullscreen ? 'bg-neutral-900 text-white' : 'bg-neutral-100 text-neutral-900'} rounded`}>
              {(zoom * 100).toFixed(0)}%
            </div>

            <Button
              size="sm"
              variant="secondary"
              onClick={() => setZoom(Math.min(3, zoom + 0.1))}
            >
              +
            </Button>
          </div>

          <div className="flex gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setIsFullscreen(!isFullscreen)}
            >
              {isFullscreen ? 'Exit Fullscreen' : 'Fullscreen'}
            </Button>

            {!disableDownload && (
              <Button
                size="sm"
                variant="secondary"
                onClick={handleDownload}
              >
                Download
              </Button>
            )}
          </div>
        </div>

        {/* Footer */}
        {description && (
          <div className={`p-4 border-t border-neutral-200 ${isFullscreen ? 'border-neutral-700' : ''}`}>
            <p className={`text-sm ${isFullscreen ? 'text-neutral-300' : 'text-neutral-600'}`}>
              {description}
            </p>
          </div>
        )}
      </Card>

      {/* DRM Notice */}
      {disableDownload || disableRightClick ? (
        <div className={`mt-4 p-3 rounded text-sm ${isFullscreen ? 'bg-black text-white' : 'bg-blue-50 text-blue-700'}`}>
          <strong>🔒 Protected Content:</strong> This image is protected by CreativeGuard DRM.
          {disableDownload && ' Downloads are disabled.'}
          {disableRightClick && ' Right-click is disabled.'}
        </div>
      ) : null}
    </div>
  );
}
