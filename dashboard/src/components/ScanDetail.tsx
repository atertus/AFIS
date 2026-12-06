import { useEffect, useState } from 'react';
import { Box, Download, X } from 'lucide-react';
import type { Answers, ScanFull, Shoe, State } from '../types';
import { CAMERAS, answer, getScan, gradeName, photoUrl, scanName, shoeName, shoeUrl, when } from '../api';
import { Badge, Card, SecondaryButtonClass, Title } from './ui';
import ScanStatus from './ScanStatus';
import ShoeReview from './ShoeReview';

const FILTERS: { key: string; label: string; test: (s: Shoe) => boolean }[] = [
  { key: 'all', label: 'All shoes', test: s => !s.not_a_shoe },
  { key: 'check', label: 'To check', test: s => s.to_check.length > 0 },
  { key: 'damaged', label: 'Damaged', test: s => !s.not_a_shoe && s.final_condition === '4_damaged' },
  { key: 'checked', label: 'Checked', test: s => s.checked && !s.not_a_shoe },
  { key: '3d', label: '3D model', test: s => !s.not_a_shoe && !!s.model_3d },
  { key: 'not', label: 'Not a shoe', test: s => s.not_a_shoe },
];

function downloadJson(scan: ScanFull) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(scan, null, 2)], { type: 'application/json' }));
  a.download = `${scan.id}.json`; a.click(); URL.revokeObjectURL(a.href);
}

interface Props { id: string; state: State; refresh: () => void; onClose: () => void; }
export default function ScanDetail({ id, state, refresh, onClose }: Props) {
  const [scan, setScan] = useState<ScanFull | null>(null); const [error, setError] = useState('');
  const [filter, setFilter] = useState('all'); const [openShoe, setOpenShoe] = useState<string | null>(null);
  const listed = state.scans.find(s => s.id === id);
  const stamp = `${listed?.status} ${listed?.model_3d_status}`;                     // read again when the pipeline moves on
  useEffect(() => { let on = true; getScan(id).then(s => on && setScan(s), e => on && setError(e.message)); return () => { on = false; }; }, [id, stamp]);

  if (error) return <Card className="p-6"><p role="alert" className="text-[13px] font-semibold text-[#a8434c]">{error}</p></Card>;
  if (!scan) return <Card className="p-6"><p className="text-[13px] text-[#66768c]">Loading scan…</p></Card>;
  const test = FILTERS.find(f => f.key === filter)!.test;
  const shown = scan.shoes.filter(test);
  const current = scan.shoes.find(s => s.shoe_id === openShoe);
  const at = scan.shoes.findIndex(s => s.shoe_id === openShoe);
  // arrows stay within the list being looked at
  const list = shown.some(s => s.shoe_id === openShoe) ? shown : scan.shoes;
  const pos = list.findIndex(s => s.shoe_id === openShoe);
  const move = (step: number) => setOpenShoe(list[(pos + step + list.length) % list.length].shoe_id);
  async function save(a: Answers, next: boolean) {
    const s = await answer(id, openShoe!, a); setScan(s); refresh();
    if (!next) return;
    const order = [...s.shoes.slice(at + 1), ...s.shoes.slice(0, at)];             // on to the next one still open
    setOpenShoe(order.find(x => x.to_check.length > 0)?.shoe_id ?? null);
  }
  const c = scan.counts; const wrong = c.found - c.shoes;
  return (
    <Card>
      <Title right={<div className="flex gap-2">
        <button onClick={() => downloadJson(scan)} className={`${SecondaryButtonClass} px-3 py-2 text-[12px]`}><Download size={14} />Download data</button>
        <button onClick={onClose} aria-label="Close scan" className={`${SecondaryButtonClass} px-2.5 py-2`}><X size={16} /></button></div>}>
        <span className="flex flex-wrap items-center gap-2">{scanName(scan)} <span className="font-medium text-[#66768c]">{when(scan.captured_at)}</span> <ScanStatus scan={scan} /></span></Title>
      <div className="space-y-6 p-5 sm:p-6">
        {scan.error && <p role="alert" className="rounded-[14px] bg-[#fff0f0] px-4 py-3 text-[13px] text-[#a8434c]">{scan.error}</p>}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
          {CAMERAS.map(cam => <figure key={cam.key} className="overflow-hidden rounded-[14px] border border-[#e8edf5] bg-[#fafcff]">
            {scan.photos[cam.key] ? <a href={photoUrl(scan.id, scan.photos[cam.key], 1600)} target="_blank" rel="noreferrer">
              <img src={photoUrl(scan.id, scan.photos[cam.key], 480)} alt={`${cam.label} camera photo, larger`} className="aspect-[3/2] w-full object-cover" /></a>
              : <div className="grid aspect-[3/2] place-items-center text-[12px] text-[#66768c]">No photo</div>}
            <figcaption className="px-3 py-2 text-[12px] font-semibold text-[#5b6b82]">{cam.label}</figcaption></figure>)}
        </div>
        {scan.status === 'done' && <>
          <p className="text-[13px] text-[#40526c]"><b>{c.shoes}</b> shoes{wrong > 0 && <> ({wrong} wrong detection{wrong > 1 && 's'} left out)</>}, <b>{c.four_views}</b> seen from all 4 sides, <b>{c.checked}</b> checked by a person, <b>{c.models_3d}</b> with a 3D model.</p>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Filter shoes">{FILTERS.map(f => <button key={f.key} onClick={() => setFilter(f.key)} aria-pressed={filter === f.key}
            className={`rounded-full px-3.5 py-1.5 text-[12px] font-semibold ${filter === f.key ? 'bg-[#2c70d4] text-white' : 'bg-[#f3f6fa] text-[#4d5f7a] hover:bg-[#e8eef7]'}`}>{f.label} {scan.shoes.filter(f.test).length}</button>)}</div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
            {shown.map(s => { const img = s.images.top ?? Object.values(s.images)[0]; return (
              <button key={s.shoe_id} onClick={() => setOpenShoe(s.shoe_id)} className="overflow-hidden rounded-[14px] border border-[#e8edf5] bg-white text-left transition-shadow hover:shadow-md">
                {img ? <img src={shoeUrl(scan.id, img)} alt="" loading="lazy" className="h-[130px] w-full bg-[#f3f6fa] object-contain" /> : <div className="h-[130px] bg-[#f3f6fa]" />}
                <div className="space-y-1.5 p-3"><div className="flex items-center justify-between text-[11px] font-semibold text-[#66768c]">{shoeName(s.shoe_id)}{s.model_3d && <span className="inline-flex items-center gap-1 text-[#2f659e]"><Box size={12} />3D</span>}</div>
                  {s.not_a_shoe ? <Badge kind="plain">Not a shoe</Badge> : <><div className="truncate text-[13px] font-bold text-[#2f425e]">{s.final_brand ?? 'No brand'}</div>
                    <div className={`text-[12px] font-semibold ${s.final_condition === '4_damaged' ? 'text-[#a8434c]' : 'text-[#5b6b82]'}`}>{gradeName(s.final_condition)}</div>
                    {s.checked ? <Badge kind="good">Checked</Badge> : s.to_check.length ? <Badge kind="warn">To check</Badge> : <Badge kind="info">Sure</Badge>}</>}</div>
              </button>); })}
            {shown.length === 0 && <p className="col-span-full py-8 text-center text-[13px] text-[#66768c]">No shoes in this list.</p>}
          </div></>}
      </div>
      {current && <ShoeReview key={`${current.shoe_id} ${JSON.stringify(current.corrections)}`} scanId={scan.id} shoe={current} brands={state.brands} grades={state.grades}
        position={`${pos + 1} of ${list.length}`} onSave={save} onModel={s => { setScan(s); refresh(); }} onMove={move} onClose={() => setOpenShoe(null)} />}
    </Card>
  );
}
