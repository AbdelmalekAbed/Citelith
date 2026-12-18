import type { ComponentPropsWithRef } from 'react';
import type { Tone } from './Badge';
import styles from './primitives.module.css';

export function Alert({ tone = 'neutral', className = '', ...props }:
  ComponentPropsWithRef<'div'> & { tone?: Tone }) {
  return <div role={tone === 'error' ? 'alert' : 'status'} {...props}
    className={[styles.base, styles.alert, styles[tone], className].join(' ')} />;
}
