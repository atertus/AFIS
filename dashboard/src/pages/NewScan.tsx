import { useEffect, useMemo, useState } from 'react';
import { Camera as CamIcon, ScanBarcode, Send, Upload } from 'lucide-react';
import type { State } from '../types';
import { CAMERAS, scanName, sendPhotos, when } from '../api';
import { Badge, Card, InputClass, PageHead, PrimaryButtonClass, SecondaryButtonClass, Title } from '../components/ui';

interface Props { state: State; refresh: () => void; onOpen: (id: string) => void; }
/** Adds a table's five photos by hand. Scans made with the rig's SCAN button arrive by themselves. */
export default function NewScan({ state, refresh, onOpen }: Props) {
  const [barcode, setBarcode] = useState(''); const [photos, setPhotos] = useState<Record<string, File>>({});
  const [sending, setSending] = useState<number | null>(null); const [msg, setMsg] = useState(''); const [error, setError] = useState('');
  const previews = useMemo(() => Object.fromEntries(Object.entries(photos).map(([k, f]) => [k, URL.createObjectURL(f)])), [photos]);
  useEffect(() => () => Object.values(previews).forEach(u => URL.revokeObjectURL(u)), [previews]);
  const n = Object.keys(photos).length;
  const processing = state.scans.filter(s => s.status === 'processing' || s.status === 'received');

  async function send() {
    setSending(0); setError(''); setMsg('');
    try { await sendPhotos(photos, barcode, setSending); setMsg('Photos saved. The pipeline reads them next.'); setPhotos({}); setBarcode(''); refresh(); }
    catch (e) { setError((e as Error).message); } finally { setSending(null); }
  }

  return (
    <div className="space-y-7">
      <PageHead over="Capture" title="New scan">Scans from the rig's SCAN button arrive by themselves. Here you can add a table's photos by hand.</PageHead>
      {!state.pipeline.running && <p className="rounded-[14px] border border-[#f4e7d0] bg-[#fff7e8] px-5 py-3.5 text-[13px] text-[#755017]">The shoe pipeline is not running, so new photos will wait. Start it with <code className="font-bold">python shoe_pipeline.py watch</code></p>}
      <Card className="p-6">
        <label htmlFor="barcode" className="mb-1.5 block text-[12px] font-bold text-[#40526c]">Barcode (optional)</label>
        <div className="flex flex-wrap gap-3">
          <div className="relative min-w-[220px] flex-1"><ScanBarcode size={17} className="absolute left-3.5 top-3.5 text-[#7d8da3]" />
            <input id="barcode" value={barcode} maxLength={64} disabled={sending !== null} onChange={e => setBarcode(e.target.value)} className={`${InputClass} pl-11`} /></div>
          <button onClick={send} disabled={!n || sending !== null} className={PrimaryButtonClass}><Send size={14} />{sending !== null ? `Sending ${sending} of ${n}…` : `Send ${n} of 5 photos`}</button>
          <button onClick={() => { setPhotos({}); setBarcode(''); setError(''); setMsg(''); }} disabled={sending !== null} className={SecondaryButtonClass}>Clear</button>
        </div>
        {n > 0 && n < 5 && <p className="mt-3 text-[12px] text-[#755017]">Without all five photos, some shoes are not seen from every side.</p>}
        <p aria-live="polite" className="mt-3 text-[13px] font-semibold text-[#1c7456] empty:hidden">{msg}</p>
        {error && <p role="alert" className="mt-3 text-[13px] font-semibold text-[#a8434c]">{error}</p>}
      </Card>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {CAMERAS.map(c => <Card key={c.station}>
          <div className="flex items-center justify-between gap-3 px-5 py-4"><span className="flex items-center gap-2 text-[13px] font-bold text-[#3d5371]"><CamIcon size={16} className="text-[#7b9ecc]" />{c.label}</span>
            {photos[c.station] && <Badge kind="good">Added</Badge>}</div>
          <div className="mx-3 grid aspect-[16/10] place-items-center overflow-hidden rounded-[12px] border border-[#edf1f7] bg-[#f3f6fa] text-[12px] text-[#66768c]">
            {previews[c.station] ? <img src={previews[c.station]} alt={`${c.label} photo`} className="h-full w-full object-cover" /> : 'No photo yet'}</div>
          <div className="px-5 py-4"><label className="relative inline-flex cursor-pointer items-center gap-1.5 text-[13px] font-semibold text-[#2c70d4] has-[:focus-visible]:underline"><Upload size={14} />Choose photo
            <input type="file" accept="image/jpeg,image/png" aria-label={`Choose ${c.label} photo`} className="sr-only" disabled={sending !== null} onChange={e => { const f = e.target.files?.[0]; if (f) setPhotos(p => ({ ...p, [c.station]: f })); e.target.value = ''; }} /></label></div>
        </Card>)}
      </div>
      {(state.waiting.length > 0 || processing.length > 0) && <Card><Title>In progress</Title><div className="divide-y divide-[#f0f3f8] text-[13px]">
        {processing.map(s => <button key={s.id} onClick={() => onOpen(s.id)} className="flex w-full justify-between px-6 py-3.5 text-left hover:bg-[#f8fbff]"><b>{scanName(s)}</b><Badge kind="info">Processing</Badge></button>)}
        {state.waiting.map((w, i) => <div key={i} className="flex justify-between px-6 py-3.5"><span><b>{w.barcode || 'No barcode'}</b> <span className="text-[#66768c]">{when(w.added_at)}</span></span><Badge kind="warn">Waiting for the pipeline</Badge></div>)}</div></Card>}
    </div>
  );
}
