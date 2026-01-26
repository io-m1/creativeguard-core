import React from 'react';

interface BadgeProps {
  variant?: 'brand' | 'success' | 'warning' | 'error' | 'info';
  children: React.ReactNode;
  className?: string;
}

export function Badge({
  variant = 'brand',
  children,
  className = '',
}: BadgeProps) {
  const variantClass = `badge badge-${variant}`;

  return (
    <span className={`${variantClass} ${className}`}>
      {children}
    </span>
  );
}
