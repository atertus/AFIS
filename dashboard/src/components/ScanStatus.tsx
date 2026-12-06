import type { Scan } from '../types';
import { Badge } from './ui';

export default function ScanStatus({ scan }: { scan: Scan }) {
  if (scan.status === 'failed') return <Badge kind="bad">Failed</Badge>;
  if (scan.status !== 'done') return <Badge kind="info">Processing</Badge>;
  return scan.counts.to_check ? <Badge kind="warn">{scan.counts.to_check} to check</Badge> : <Badge kind="good">All checked</Badge>;
}
