import { useState } from 'react';
import { Eye, Search } from 'lucide-react';
import type { State } from '../types';
import { scanName, when } from '../api';
import { Card, InputClass, PageHead } from '../components/ui';
import ScanDetail from '../components/ScanDetail';
import ScanStatus from '../components/ScanStatus';

interface Props { state: State; refresh: () => void; selected: string | null; setSelected: (id: string | null) => void; }
export default function History({ state, refresh, selected, setSelected }: Props) {
  const [q, setQ] = useState(''); const [f, setF] = useState('all');
  const rows = state.scans.filter(s => `${s.id} ${s.barcode ?? ''}`.toLowerCase().includes(q.toLowerCase())
    && (f === 'all' || (f === 'check' ? s.counts.to_check > 0 : s.status === f)));
  return (
    <div className="space-y-7">
      <PageHead over="Records" title="Scan history">Open a scan to look at its shoes and check them.</PageHead>
      {selected && <ScanDetail key={selected} id={selected} state={state} refresh={refresh} onClose={() => setSelected(null)} />}
      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-[#edf1f7] p-5 sm:p-6">
          <label className="relative min-w-[210px] flex-1"><Search size={17} className="absolute left-4 top-3.5 text-[#7d8da3]" />
            <input value={q} onChange={e => setQ(e.target.value)} aria-label="Search scans" placeholder="Search scan or barcode" className={`${InputClass} pl-11`} /></label>
          <select aria-label="Filter scans" value={f} onChange={e => setF(e.target.value)} className={`${InputClass} max-w-[180px] cursor-pointer`}>
            <option value="all">All scans</option><option value="check">To check</option><option value="processing">Processing</option><option value="failed">Failed</option></select>
        </div>
        <div className="overflow-x-auto"><table className="w-full text-[13px]">
          <thead className="bg-[#fbfcff] text-left text-[#5b6b82]"><tr>{['Scan', 'Date and time', 'Photos', 'Shoes', 'Damaged', 'Status', ''].map((h, i) => <th key={i} className="whitespace-nowrap px-5 py-4 text-[12px] font-bold sm:px-6">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-[#f0f3f8]">{rows.map(s => <tr key={s.id} className="transition-colors hover:bg-[#f9fbff]">
            <td className="whitespace-nowrap px-5 py-4 font-bold text-[#3b5577] sm:px-6">{scanName(s)}</td>
            <td className="whitespace-nowrap px-5 py-4 text-[#5b6b82] sm:px-6">{when(s.captured_at)}</td>
            <td className="whitespace-nowrap px-5 py-4 text-[#5b6b82] sm:px-6">{s.cameras.length} of {s.cameras.length + s.missing_cameras.length}</td>
            <td className="px-5 py-4 text-[#5b6b82] sm:px-6">{s.counts.shoes}</td><td className="px-5 py-4 text-[#5b6b82] sm:px-6">{s.counts.damaged}</td>
            <td className="px-5 py-4 sm:px-6"><ScanStatus scan={s} /></td>
            <td className="whitespace-nowrap px-5 py-4 text-right sm:px-6"><button onClick={() => { setSelected(s.id); window.scrollTo({ top: 0, behavior: 'smooth' }); }}
              className="inline-flex items-center gap-1.5 text-[12px] font-bold text-[#2c70d4] hover:text-[#1d56a5]"><Eye size={15} />Open</button></td></tr>)}
            {rows.length === 0 && <tr><td colSpan={7} className="px-5 py-14 text-center text-[#66768c]">{state.scans.length ? 'No scans match. Clear the search or change the filter.' : 'No scans yet.'}</td></tr>}</tbody>
        </table></div>
      </Card>
    </div>
  );
}
