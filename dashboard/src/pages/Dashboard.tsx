import { ArrowUpRight, ClipboardCheck, Footprints, ScanLine, TriangleAlert } from 'lucide-react';
import type { State } from '../types';
import { scanName, when } from '../api';
import { Card, PageHead, Title } from '../components/ui';
import ScanStatus from '../components/ScanStatus';

const metricColors = ['bg-[#edf4ff] text-[#4687dd]', 'bg-[#eff5ff] text-[#6999d9]', 'bg-[#fff7e8] text-[#b98432]', 'bg-[#fff2f1] text-[#d0706d]'];

export default function Dashboard({ state, onOpen }: { state: State; onOpen: (id: string) => void }) {
  const { scans } = state;
  const sum = (k: 'shoes' | 'to_check' | 'damaged') => scans.reduce((n, s) => n + s.counts[k], 0);
  const stats = [
    { label: 'Shoes found', v: sum('shoes'), note: 'Wrong detections drop out once marked', Icon: Footprints },
    { label: 'Tables scanned', v: scans.length, note: 'One scan photographs a whole table', Icon: ScanLine },
    { label: 'Waiting for a person', v: sum('to_check'), note: 'The software was unsure of these', Icon: ClipboardCheck },
    { label: 'Damaged shoes', v: sum('damaged'), note: "A person's answer, else the software's", Icon: TriangleAlert },
  ];
  const recent = scans.slice(0, 7);
  const max = Math.max(1, ...recent.map(s => s.counts.shoes));
  return (
    <div className="space-y-7">
      <PageHead over="Shoe scanner" title="Station overview">Every table scanned, and what still needs a person.</PageHead>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map(({ label, v, note, Icon }, i) => <Card key={label} className="p-5">
          <div className="flex items-start justify-between"><span className="text-[13px] font-semibold text-[#5b6b82]">{label}</span>
            <div className={`grid h-10 w-10 shrink-0 place-items-center rounded-[13px] ${metricColors[i]}`}><Icon size={19} strokeWidth={1.8} /></div></div>
          <div className="mt-2 text-[36px] font-bold leading-tight tracking-[-.055em] text-[#273a54]">{v}</div>
          <div className="mt-2 text-[12px] text-[#66768c]">{note}</div>
        </Card>)}
      </div>
      {scans.length === 0 ? <Card className="p-8 text-[13px] text-[#40526c]"><p className="font-bold">No scans yet.</p>
        <p className="mt-1.5">Scans appear here when shoe_pipeline.py has processed them. To add a finished one: <code>python shoe_dashboard.py load-scan scan_real_0002/ --photos capture_0002/</code></p></Card>
      : <div className="grid gap-5 xl:grid-cols-5">
        <Card className="xl:col-span-2"><Title>Shoes per scan</Title>
          <div className="space-y-3 p-6">{recent.map(s => <div key={s.id} className="text-[12px]">
            <div className="mb-1 flex justify-between gap-3"><span className="truncate text-[#5b6b82]">{scanName(s)}</span><b className="text-[#2f425e]">{s.counts.shoes}</b></div>
            <div className="h-2.5 rounded-full bg-[#edf2f9]"><div className="h-full rounded-full bg-[#4a8ee9]" style={{ width: `${(s.counts.shoes / max) * 100}%` }} /></div></div>)}</div></Card>
        <Card className="xl:col-span-3"><Title>Recent scans</Title>
          <div className="divide-y divide-[#f0f3f8]">{recent.map(s => <button key={s.id} onClick={() => onOpen(s.id)} className="flex w-full items-center justify-between gap-3 px-5 py-[13px] text-left transition-colors hover:bg-[#f8fbff] sm:px-6">
            <span className="flex min-w-0 items-center gap-3"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-[12px] bg-[#f1f5fb] text-[#7194c3]"><Footprints size={17} strokeWidth={1.7} /></span>
              <span className="min-w-0"><span className="block truncate text-[13px] font-bold text-[#394f6b]">{scanName(s)}</span><span className="block text-[12px] text-[#66768c]">{when(s.captured_at)}, {s.counts.shoes} shoes</span></span></span>
            <span className="flex shrink-0 items-center gap-2.5"><ScanStatus scan={s} /><ArrowUpRight size={15} className="text-[#8fa3bd]" /></span></button>)}</div></Card>
      </div>}
    </div>
  );
}
