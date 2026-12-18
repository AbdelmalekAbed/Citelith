import type { ComponentPropsWithRef } from 'react';
import { Spinner } from './Spinner';
import styles from './primitives.module.css';

export type ButtonProps = ComponentPropsWithRef<'button'> & {
  variant?: 'primary' | 'secondary' | 'ghost';
  loading?: boolean;
  loadingLabel?: string;
};

export function Button({
  variant = 'primary', loading, loadingLabel = 'Loading',
  type = 'button', disabled, className = '', children, ...props
}: ButtonProps) {
  return <>
    <button {...props} type={type} disabled={disabled || loading}
      aria-busy={loading || props['aria-busy']}
      className={[styles.base, styles.control, styles.button, styles[variant], className].join(' ')}>
      {loading && <Spinner aria-hidden="true" />}
      {children}
    </button>
    {!props.hidden && loading !== undefined && <span className={styles.hidden} role="status">{loading && loadingLabel}</span>}
  </>;
}
