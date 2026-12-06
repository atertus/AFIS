import { StrictMode, Suspense, lazy, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Layers3 } from 'lucide-react';
import { gradeName, shoeName } from '../src/api';
import { Card, PageHead, Title } from '../src/components/ui';
import '../src/index.css';
import shoes from './shoes.json';

const Model3D = lazy(() => import('../src/components/Model3D'));

/** View-only page for a static host: the finished 3D models, with no server, photos or scan data. */
function Demo() {
  const [picked, setPicked] = useState(shoes.find(s => s.id === 'shoe_13') ?? shoes[0]);
  return <div className="min-h-screen bg-[#f6f8fc] text-slate-800">
    <header className="border-b border-[#e8ecf3] bg-white px-5 py-4 sm:px-8">
      <div className="mx-auto flex max-w-[1240px] items-center gap-3.5">
        <div className="grid h-11 w-11 shrink-0 place-items-center rounded-[15px] bg-gradient-to-br from-[#eaf2ff] to-[#dbe8ff] text-[#3370cf] ring-1 ring-[#cfddf4]/80"><Layers3 size={23} strokeWidth={1.8} /></div>
        <div><div className="text-[15px] font-bold tracking-[-.02em] text-[#1f304b]">Automated Footwear Inspection System</div>
          <div className="mt-0.5 text-[12px] font-medium text-[#5f7088]">AFIS · Group 9 · Atlas AI</div></div>
      </div>
    </header>
    <main className="mx-auto max-w-[1240px] space-y-6 px-5 py-7 sm:px-8 lg:py-10">
      <PageHead over="Demo" title="3D shoe models">Used shoes scanned on our camera table. Pick one and turn it around.</PageHead>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
        <Card><Title>{shoeName(picked.id)}: {picked.brand}, {gradeName(picked.condition).toLowerCase()}</Title>
          <div className="space-y-4 p-4 sm:p-6">
            <Suspense fallback={<p className="text-[13px] text-[#66768c]">Loading 3D model…</p>}>
              <Model3D key={picked.id} src={`/models/${picked.id}.glb`} name={`${picked.brand} shoe`} height={430} /></Suspense>
            <p className="text-[13px] leading-relaxed text-[#5b6b82]">AI made these models from camera photos. It filled in the parts no camera saw clearly, so some logos and details on the far side are wrong.</p>
          </div></Card>
        <Card><Title>Shoes ({shoes.length})</Title>
          <div className="grid grid-cols-1 gap-2 p-3 sm:grid-cols-2 lg:grid-cols-1">{shoes.map(s => <button key={s.id} type="button" onClick={() => setPicked(s)} aria-pressed={s === picked}
            className={`flex w-full items-center gap-3 rounded-[14px] p-2 text-left ${s === picked ? 'bg-[#ecf3ff]' : 'hover:bg-[#f4f6fa]'}`}>
            <img src={`/thumbs/${s.id}.png`} alt="" className="h-14 w-14 shrink-0 rounded-[10px] object-cover" />
            <span className="min-w-0"><span className="block truncate text-[13px] font-bold text-[#2f425e]">{s.brand}</span>
              <span className="block truncate text-[12px] text-[#5b6b82]">{shoeName(s.id)}, {gradeName(s.condition).toLowerCase()}</span></span></button>)}</div></Card>
      </div>
    </main>
  </div>;
}
createRoot(document.getElementById('root')!).render(<StrictMode><Demo /></StrictMode>);
