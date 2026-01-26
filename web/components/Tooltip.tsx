import React, { useState } from 'react';

interface TooltipProps {
  content: string;
  position?: 'top' | 'bottom' | 'left' | 'right';
  children: React.ReactNode;
}

export function Tooltip({
  content,
  position = 'top',
  children,
}: TooltipProps) {
  const [visible, setVisible] = useState(false);

  const positionClass = {
    top: 'bottom-full mb-2',
    bottom: 'top-full mt-2',
    left: 'right-full mr-2',
    right: 'left-full ml-2',
  }[position];

  return (
    <div className="relative inline-block">
      <div
        onMouseEnter={() => setVisible(true)}
        onMouseLeave={() => setVisible(false)}
      >
        {children}
      </div>

      {visible && (
        <div
          className={`absolute ${positionClass} left-1/2 transform -translate-x-1/2 bg-neutral-900 text-white text-sm rounded-md px-2 py-1 whitespace-nowrap z-50 pointer-events-none`}
        >
          {content}
          <div className="absolute w-2 h-2 bg-neutral-900 transform rotate-45" />
        </div>
      )}
    </div>
  );
}
