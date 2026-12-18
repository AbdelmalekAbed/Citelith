import type { ComponentPropsWithRef } from 'react';
import styles from './primitives.module.css';

type EmptyStateProps = ComponentPropsWithRef<'div'> & { heading: string; description: string };

export function EmptyState({ heading, description, children, className = '', ...props }: EmptyStateProps) {
  return <div {...props} className={[styles.base, styles.empty, className].join(' ')}>
    <strong>{heading}</strong>
    <span>{description}</span>
    {children}
  </div>;
}
