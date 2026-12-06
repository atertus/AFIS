import { useEffect, useState } from 'react';
import { Box } from 'lucide-react';
import type { ScanFull, State } from '../types';
import { VIEWS, getScan, gradeName, scanName, shoeName, shoeUrl } from '../api';
import { Card, PageHead, SecondaryButtonClass, Title } from '../components/ui';
import ShoeModel from '../components/ShoeModel';

/** Every shoe with a 3D model, next to the photos the cameras took of it. */
export default function Models({ state, refresh, onOpen }: { state: State; refresh: () => void; onOpen: (id: string) => void }) {
  const [scans, setScans] = useState<ScanFull[] | null>(null);
  const [picked, setPicked] = useState('');
  const [error, setError] = useState('');
  const stamp = JSON.stringify(state.scans.map(s => [s.id, s.counts.models_3d]));          // read again when a model comes or goes
  useEffect(() => {
    let on = true;
    Promise.all(state.scans.filter(s => s.counts.models_3d > 0).map(s => getScan(s.id)))
      .then(s => { if (on) { setScans(s); setError(''); } }, e => on && setError(e.message));
    return () => { on = false; };
  }, [stamp]);
  const list = (scans ?? []).flatMap(scan => scan.shoes.filter(s => s.model_3d && !s.not_a_shoe).map(shoe => ({ scan, shoe, key: `${scan.id} ${shoe.shoe_id}` })));
  const now = list.find(x => x.key === picked) ?? list[0];
  const ready = state.scans.reduce((n, s) => n + s.counts.four_views, 0);
  return <>
    <PageHead over="3D view" title="3D models">Turn a shoe around on screen and compare it with its camera photos.</PageHead>
    {error && <p role="alert" className="text-[13px] font-semibold text-[#a8434c]">{error}</p>}
    {!scans ? !error && <p className="text-[13px] text-[#66768c]">Loading 3D models…</p>
    : !now ? <Card className="p-10 text-center"><Box size={30} className="mx-auto text-[#5b6b82]" />
        <p className="mt-3 text-[14px] font-bold text-[#293952]">No 3D models yet</p>
        <p className="mx-auto mt-1 max-w-md text-[13px] text-[#5b6b82]">{ready} shoes were seen from all 4 sides and can have one. Open a shoe in its scan to add a .glb file.</p></Card>
    : <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_300px]">
        <Card><Title right={<button onClick={() => onOpen(now.scan.id)} className={`${SecondaryButtonClass} px-3 py-2 text-[12px]`}>Open scan</button>}>
            {shoeName(now.shoe.shoe_id)}: {now.shoe.final_brand ?? 'No brand'}, {gradeName(now.shoe.final_condition).toLowerCase()}</Title>
          <div className="space-y-4 p-5 sm:p-6">
            <ShoeModel key={now.key} scanId={now.scan.id} shoe={now.shoe} height={430}
              onChange={s => { setScans(scans.map(x => (x.id === s.id ? s : x))); refresh(); }} />
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{VIEWS.map(v => now.shoe.images[v.key] && <figure key={v.key} className="overflow-hidden rounded-[14px] border border-[#e8edf5] bg-[#f3f6fa]">
              <img src={shoeUrl(now.scan.id, now.shoe.images[v.key]!)} alt={`${v.label} camera photo`} className="h-[130px] w-full object-contain" />
              <figcaption className="bg-white px-3 py-2 text-[12px] font-semibold text-[#5b6b82]">{v.label} photo</figcaption></figure>)}</div>
          </div></Card>
        <Card><Title>Shoes with a model ({list.length})</Title>
          <div className="space-y-2 p-3">{list.map(({ scan, shoe, key }) => <button key={key} onClick={() => setPicked(key)} aria-pressed={key === now.key}
            className={`flex w-full items-center gap-3 rounded-[14px] p-2.5 text-left ${key === now.key ? 'bg-[#ecf3ff]' : 'hover:bg-[#f4f6fa]'}`}>
            <img src={shoeUrl(scan.id, shoe.images.top!)} alt="" className="h-14 w-14 shrink-0 rounded-[10px] bg-[#f3f6fa] object-contain" />
            <span className="min-w-0"><span className="block truncate text-[13px] font-bold text-[#2f425e]">{shoe.final_brand ?? 'No brand'}</span>
              <span className="block truncate text-[12px] text-[#5b6b82]">{shoeName(shoe.shoe_id)}, scan {scanName(scan)}</span></span></button>)}</div>
          <p className="border-t border-[#f0f3f8] px-5 py-4 text-[12px] text-[#5b6b82]">{ready} shoes were seen from all 4 sides. Only those can have a model.</p></Card>
      </div>}
  </>;
}
