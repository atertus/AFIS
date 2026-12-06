import { Suspense, lazy, useState } from 'react';
import { Box, Trash2, Upload } from 'lucide-react';
import type { ScanFull, Shoe } from '../types';
import { VIEWS, modelUrl, removeModel, sendModel, shoeName } from '../api';
import { SecondaryButtonClass } from './ui';

const Model3D = lazy(() => import('./Model3D'));

/** A shoe's 3D model, or why it has none and a way to add one. */
export default function ShoeModel({ scanId, shoe, onChange, height }: { scanId: string; shoe: Shoe; onChange: (s: ScanFull) => void; height?: number }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const m = shoe.model_3d;
  const unseen = VIEWS.filter(v => !shoe.views.includes(v.key)).map(v => v.label.toLowerCase());
  async function run(job: Promise<ScanFull>) {
    setBusy(true); setError('');
    try { onChange(await job); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const pick = <label className={`${SecondaryButtonClass} cursor-pointer px-3 py-2 text-[12px] has-[:focus-visible]:ring-[3px] has-[:focus-visible]:ring-[#bfd7fa] ${busy ? 'opacity-40' : ''}`}>
    <Upload size={14} />{busy ? 'Saving…' : m ? 'Replace file' : 'Add a .glb file'}
    <input type="file" accept=".glb" className="sr-only" disabled={busy}
      onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) run(sendModel(scanId, shoe.shoe_id, f)); }} /></label>;
  return <section aria-label="3D model" className="space-y-2.5">
    {m ? <>
      <Suspense fallback={<p className="text-[12px] text-[#66768c]">Loading 3D model…</p>}>
        <Model3D key={modelUrl(scanId, m)} src={modelUrl(scanId, m)} name={shoeName(shoe.shoe_id)} height={height} /></Suspense>
      {m.added && <div className="flex flex-wrap items-center gap-2"><span className="mr-auto text-[12px] text-[#5b6b82]">This model was added as a file.</span>{pick}
        <button type="button" disabled={busy} onClick={() => { if (window.confirm('Remove this 3D model from the shoe?')) run(removeModel(scanId, shoe.shoe_id)); }}
          className={`${SecondaryButtonClass} px-3 py-2 text-[12px]`}><Trash2 size={14} />Remove</button></div>}
    </> : !shoe.not_a_shoe && <div className="flex flex-wrap items-center gap-3 rounded-[14px] border border-[#e8edf5] bg-[#f8faff] px-4 py-3">
      <Box size={18} className="shrink-0 text-[#5b6b82]" />
      <p className="min-w-0 flex-1 text-[12px] text-[#40526c]">{unseen.length
        ? <>No 3D model: the cameras did not see the {unseen.join(' or ')} view. A model needs all 4.</>
        : shoe.model_3d_flags.length ? <>The 3D model did not pass its checks ({shoe.model_3d_flags.join(', ').replace(/_/g, ' ')}).</>
        : <>Seen from all 4 sides, so a 3D model can be made. There is none yet.</>}</p>
      {!unseen.length && pick}</div>}
    {error && <p role="alert" className="text-[12px] font-semibold text-[#a8434c]">{error}</p>}
  </section>;
}
