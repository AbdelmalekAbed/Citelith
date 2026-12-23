import type { ComponentPropsWithRef } from 'react';

export function BrandMark(props: ComponentPropsWithRef<'svg'>) {
  return <svg role="img" aria-label="Citelith" viewBox="0 0 32 32" width="32" height="32" {...props}>
    <rect width="32" height="32" rx="9" fill="var(--ev-primary)" />
    <path fill="var(--ev-surface)" d="M25 6H15a10 10 0 0 0 0 20h10l-4-4h-6a6 6 0 0 1 0-12h6z" />
  </svg>;
}
