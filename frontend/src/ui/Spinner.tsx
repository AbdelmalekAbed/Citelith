import type { ComponentPropsWithRef } from 'react';
import styles from './primitives.module.css';

export function Spinner({ className = '', ...props }: ComponentPropsWithRef<'span'>) {
  const decorative = props['aria-hidden'] === true || props['aria-hidden'] === 'true';
  return <span role={decorative ? undefined : 'status'} aria-label={decorative ? undefined : 'Loading'}
    {...props} className={styles.spinner + ' ' + className} />;
}
