import React from 'react';

interface LogoProps {
  className?: string;
  size?: 'sm' | 'md' | 'lg';
  variant?: 'default' | 'white' | 'icon';
}

export function Logo({ className = '', size = 'md', variant = 'default' }: LogoProps) {
  const sizeMap = {
    sm: 'w-6 h-6',
    md: 'w-8 h-8',
    lg: 'w-12 h-12',
  };

  const iconSize = sizeMap[size];

  if (variant === 'icon') {
    return (
      <svg
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={`${iconSize} ${className}`}
      >
        {/* Stylized Shield with Fingerprint */}
        <defs>
          <linearGradient id="shieldGradient" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#8b3dff" />
            <stop offset="100%" stopColor="#00d9ff" />
          </linearGradient>
        </defs>

        {/* Shield outline */}
        <path
          d="M16 2L6 6V14C6 22 16 28 16 28C16 28 26 22 26 14V6L16 2Z"
          fill="url(#shieldGradient)"
          opacity="0.1"
          stroke="url(#shieldGradient)"
          strokeWidth="1.5"
        />

        {/* Fingerprint curves inside */}
        <g stroke="url(#shieldGradient)" strokeWidth="1.5" fill="none" strokeLinecap="round">
          {/* Outer curve */}
          <path d="M12 10C12 10 12 14 16 16C20 14 20 10 20 10" />
          {/* Middle curve */}
          <path d="M13 13C13 13 13 15 16 16.5C19 15 19 13 19 13" />
          {/* Inner curve */}
          <path d="M14 15C14 15 14 15.5 16 16C18 15.5 18 15 18 15" />
        </g>

        {/* Checkmark accent */}
        <path
          d="M19 22L21 24L25 20"
          stroke="url(#shieldGradient)"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          fill="none"
        />
      </svg>
    );
  }

  return (
    <div className={`flex items-center gap-2 ${className}`}>
      {/* Logo Mark */}
      <svg
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={iconSize}
      >
        <defs>
          <linearGradient id="mainGradient" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#8b3dff" />
            <stop offset="100%" stopColor="#00d9ff" />
          </linearGradient>
        </defs>

        {/* Shield */}
        <path
          d="M16 2L6 6V14C6 22 16 28 16 28C16 28 26 22 26 14V6L16 2Z"
          fill="url(#mainGradient)"
          opacity="0.1"
          stroke="url(#mainGradient)"
          strokeWidth="1.5"
        />

        {/* Fingerprint */}
        <g stroke="url(#mainGradient)" strokeWidth="1.5" fill="none" strokeLinecap="round">
          <path d="M12 10C12 10 12 14 16 16C20 14 20 10 20 10" />
          <path d="M13 13C13 13 13 15 16 16.5C19 15 19 13 19 13" />
          <path d="M14 15C14 15 14 15.5 16 16C18 15.5 18 15 18 15" />
        </g>

        {/* Checkmark */}
        <path
          d="M19 22L21 24L25 20"
          stroke="url(#mainGradient)"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          fill="none"
        />
      </svg>

      {/* Text Logo (only for default or white variants) */}
      {(variant === 'default' || variant === 'white') && (
        <div className="flex flex-col leading-none">
          <span className={`text-xs font-extrabold ${
            variant === 'white'
              ? 'text-white'
              : 'bg-gradient-to-r from-brand-500 to-blue-500 bg-clip-text text-transparent'
          }`}>
            CREATIVE
          </span>
          <span className={`text-xs font-extrabold ${
            variant === 'white'
              ? 'text-white'
              : 'bg-gradient-to-r from-blue-500 to-cyan-500 bg-clip-text text-transparent'
          }`}>
            GUARD
          </span>
        </div>
      )}
    </div>
  );
}

// Export standalone icon
export function LogoIcon({ className = '' }: { className?: string }) {
  return <Logo variant="icon" className={className} />;
}

// Export text only
export function LogoText() {
  return (
    <div className="font-display font-bold">
      <span className="bg-gradient-to-r from-brand-500 to-blue-500 bg-clip-text text-transparent">
        CreativeGuard
      </span>
    </div>
  );
}
