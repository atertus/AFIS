import { useCallback, useEffect, useState } from 'react';
import type { Answers, Model, ScanFull, State, View } from './types';

/** The rig's cameras: scan-station name (used when adding photos), ED2 name, label. */
export const CAMERAS = [
  { station: 'TOP', key: 'gige2', label: 'Top' },
  { station: 'LEFT', key: 'gige1', label: 'Left' },
  { station: 'RIGHT', key: 'gige3', label: 'Right' },
  { station: 'BOTTOM_A', key: 'cam0', label: 'Under glass A' },
  { station: 'BOTTOM_B', key: 'cam1', label: 'Under glass B' },
];
export const VIEWS: { key: View; label: string }[] = [
  { key: 'top', label: 'Top' }, { key: 'angled_a', label: 'Left' }, { key: 'angled_b', label: 'Right' }, { key: 'bottom', label: 'Sole' }];
const GRADE: Record<string, string> = { '1_like_new': 'Like new', '2_good': 'Good', '3_worn': 'Worn', '4_damaged': 'Damaged' };
export const gradeName = (g: string | null | undefined) => (g ? GRADE[g] ?? g : 'No grade');
export const shoeName = (id: string) => `Shoe ${id.replace('shoe_', '')}`;
export const scanName = (s: { id: string; barcode: string | null }) => s.barcode || s.id;
export const when = (t: string | null) => (t ? new Date(t).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : 'Time unknown');
export const percent = (c: number | null) => (c == null ? '' : `${Math.round(c * 100)}%`);

const file = (scan: string, path: string) => `/files/${encodeURIComponent(scan)}/${path}`;
export const photoUrl = (scan: string, path: string, width: 480 | 1600) => `${file(scan, path)}?w=${width}`;
export const shoeUrl = (scan: string, path: string) => file(scan, `shoes/${path}`);
export const modelUrl = (scan: string, m: Model) => `${shoeUrl(scan, m.glb)}?v=${encodeURIComponent(m.added ?? '')}`;

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try { r = await fetch(`/api/${path}`, init); } catch { throw new Error('The dashboard server is not answering. Is shoe_dashboard.py still running?'); }
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.error ?? `Error ${r.status}`);
  return body as T;
}
const post = <T,>(path: string, body: unknown) =>
  call<T>(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

export const getScan = (id: string) => call<ScanFull>(`scans/${encodeURIComponent(id)}`);
export const answer = (scan: string, shoe: string, a: Answers) => post<ScanFull>(`scans/${encodeURIComponent(scan)}/shoes/${shoe}`, a);
const modelPath = (scan: string, shoe: string) => `scans/${encodeURIComponent(scan)}/shoes/${shoe}/model`;
export const sendModel = (scan: string, shoe: string, f: File) => call<ScanFull>(modelPath(scan, shoe), { method: 'PUT', body: f });
export const removeModel = (scan: string, shoe: string) => call<ScanFull>(modelPath(scan, shoe), { method: 'DELETE' });
export async function sendPhotos(photos: Record<string, File>, barcode: string, step: (done: number) => void) {
  const { id } = await post<{ id: string }>('new-scan', {});
  let n = 0;
  for (const [camera, f] of Object.entries(photos)) { await call(`new-scan/${id}/${camera}`, { method: 'PUT', body: f }); step(++n); }
  await post(`new-scan/${id}/finish`, { barcode });
}

/** Everything the pages list, refreshed every 5 seconds. */
export function useStation() {
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState('');
  const refresh = useCallback(() => { call<State>('state').then(s => { setState(s); setError(''); }, e => setError(e.message)); }, []);
  useEffect(() => { refresh(); const t = setInterval(refresh, 5000); return () => clearInterval(t); }, [refresh]);
  return { state, error, refresh };
}
