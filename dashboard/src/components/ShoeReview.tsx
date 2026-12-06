import { useEffect, useRef, useState } from 'react';
import { Ban, Check, ChevronLeft, ChevronRight, RotateCcw, X } from 'lucide-react';
import type { Answers, ScanFull, Shoe } from '../types';
import { VIEWS, gradeName, percent, shoeName, shoeUrl } from '../api';
import { Badge, InputClass, PrimaryButtonClass, SecondaryButtonClass } from './ui';
import ShoeModel from './ShoeModel';

interface Props {
  scanId: string; shoe: Shoe; brands: string[]; grades: string[]; position: string;
  onSave: (a: Answers, next: boolean) => Promise<void>; onModel: (s: ScanFull) => void; onMove: (step: number) => void; onClose: () => void;
}

/** One shoe, large: its photos, what the software suggested, and a person's answer. */
export default function ShoeReview({ scanId, shoe, brands, grades, position, onSave, onModel, onMove, onClose }: Props) {
  const [brand, setBrand] = useState(shoe.final_brand ?? '');
  const [grade, setGrade] = useState(shoe.final_condition ?? '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = box.current; d?.showModal(); return () => d?.close(); }, []);

  async function save(a: Answers, next: boolean) {
    setBusy(true); setError('');
    try { await onSave(a, next); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const same = brand.trim() === shoe.brand && grade === shoe.condition;
  return (
    <dialog ref={box} aria-label={shoeName(shoe.shoe_id)} onCancel={e => { e.preventDefault(); onClose(); }}
      onKeyDown={e => { if ((e.target as HTMLElement).tagName === 'INPUT') return; if (e.key === 'ArrowRight') onMove(1); if (e.key === 'ArrowLeft') onMove(-1); }}
      className="m-auto max-h-[94vh] w-[min(1120px,96vw)] overflow-auto rounded-[20px] bg-white p-0 text-slate-800 backdrop:bg-[#15202e]/55">
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 border-b border-[#edf1f7] bg-white px-6 py-4">
        <h2 className="flex flex-wrap items-center gap-2.5 text-[18px] font-bold text-[#293952]">{shoeName(shoe.shoe_id)}
          <span className="text-[12px] font-medium text-[#66768c]">{position}</span>
          {shoe.not_a_shoe ? <Badge kind="plain">Not a shoe</Badge> : shoe.checked ? <Badge kind="good">Checked</Badge>
            : shoe.to_check.length ? <Badge kind="warn">Unsure of {shoe.to_check.join(' and ')}</Badge> : <Badge kind="info">Not checked</Badge>}</h2>
        <div className="flex gap-2">
          <button onClick={() => onMove(-1)} aria-label="Previous shoe" className={`${SecondaryButtonClass} px-2.5`}><ChevronLeft size={17} /></button>
          <button onClick={() => onMove(1)} aria-label="Next shoe" className={`${SecondaryButtonClass} px-2.5`}><ChevronRight size={17} /></button>
          <button onClick={onClose} aria-label="Close" className={`${SecondaryButtonClass} px-2.5`}><X size={17} /></button>
        </div>
      </div>
      <div className="grid gap-6 p-6 lg:grid-cols-5">
        <div className="space-y-3 lg:col-span-3">
          <ShoeModel scanId={scanId} shoe={shoe} onChange={onModel} />
          <div className="grid grid-cols-2 gap-3">
            {VIEWS.map(v => <figure key={v.key} className="overflow-hidden rounded-[14px] border border-[#e8edf5] bg-[#f3f6fa]">
              {shoe.images[v.key] ? <img src={shoeUrl(scanId, shoe.images[v.key]!)} alt={`${v.label} view`} className="h-[210px] w-full object-contain" />
                : <div className="grid h-[210px] place-items-center text-[12px] text-[#66768c]">Not seen from this side</div>}
              <figcaption className="bg-white px-3 py-2 text-[12px] font-semibold text-[#5b6b82]">{v.label}</figcaption></figure>)}
          </div>
        </div>
        <div className="space-y-5 lg:col-span-2">
          <section className="rounded-[14px] border border-[#e8edf5] bg-[#f8faff] p-4 text-[13px] text-[#40526c]">
            <h3 className="mb-2 text-[12px] font-bold text-[#5b6b82]">The software suggests</h3>
            <p><b>{shoe.brand ?? 'No brand'}</b>, {percent(shoe.brand_confidence)} sure{shoe.brand_alternatives.length > 0 && <>. Next: {shoe.brand_alternatives.map(b => b.label).join(', ')}</>}</p>
            <p className="mt-1"><b>{gradeName(shoe.condition)}</b>, {percent(shoe.condition_confidence)} sure</p>
            {shoe.reason && <p className="mt-1 text-[12px] text-[#5b6b82]">Why: {shoe.reason}</p>}
          </section>
          {shoe.not_a_shoe ? <div className="space-y-3"><p className="text-[13px] text-[#40526c]">A person marked this as a wrong detection. It is left out of the counts.</p>
            <button disabled={busy} onClick={() => save({ not_a_shoe: false }, false)} className={SecondaryButtonClass}><RotateCcw size={14} />It is a shoe</button></div>
          : <form className="space-y-4" onSubmit={e => { e.preventDefault(); save({ brand, condition: grade }, true); }}>
            <div><label htmlFor="brand" className="mb-1.5 block text-[12px] font-bold text-[#40526c]">Brand</label>
              <input id="brand" list="brands" value={brand} onChange={e => setBrand(e.target.value)} className={InputClass} autoComplete="off" />
              <datalist id="brands">{brands.map(b => <option key={b} value={b} />)}</datalist></div>
            <fieldset><legend className="mb-1.5 text-[12px] font-bold text-[#40526c]">Condition</legend>
              <div className="grid grid-cols-2 gap-2">{grades.map(g => <label key={g} className={`relative cursor-pointer rounded-xl border px-3 py-2.5 text-center text-[13px] font-semibold has-[:focus-visible]:ring-[3px] has-[:focus-visible]:ring-[#bfd7fa] ${grade === g ? 'border-[#2c70d4] bg-[#ecf3ff] text-[#235fb8]' : 'border-[#d9e2ee] text-[#4d5f7a] hover:bg-[#f6f9ff]'}`}>
                <input type="radio" name="grade" className="sr-only" checked={grade === g} onChange={() => setGrade(g)} />{gradeName(g)}</label>)}</div></fieldset>
            <div className="flex flex-wrap gap-2">
              <button type="submit" disabled={busy || !brand.trim() || !grade} className={PrimaryButtonClass}><Check size={15} />{same ? 'Confirm' : 'Save correction'}</button>
              <button type="button" disabled={busy} onClick={() => save({ not_a_shoe: true }, true)} className={SecondaryButtonClass}><Ban size={14} />Not a shoe</button>
              {shoe.checked && <button type="button" disabled={busy} onClick={() => save({ brand: null, condition: null }, false)} className={SecondaryButtonClass}><RotateCcw size={14} />Undo check</button>}
            </div>
          </form>}
          {error && <p role="alert" className="text-[12px] font-semibold text-[#a8434c]">{error}</p>}
        </div>
      </div>
    </dialog>
  );
}
