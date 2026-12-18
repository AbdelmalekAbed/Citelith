import { Button, type ButtonProps } from './Button';
import styles from './primitives.module.css';

type IconButtonProps = ButtonProps & { 'aria-label': string };

export function IconButton({ children, className = '', loading, ...props }: IconButtonProps) {
  return <Button variant="ghost" {...props} loading={loading} className={styles.icon + ' ' + className}>
    {!loading && children}
  </Button>;
}
