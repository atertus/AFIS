import { createElement, useState } from 'react';
import '@google/model-viewer';

const SIDES = [
  { label: 'Turn around', orbit: '' }, { label: 'Top', orbit: '0deg 0deg auto' }, { label: 'Side', orbit: '0deg 80deg auto' },
  { label: 'Other side', orbit: '180deg 80deg auto' }, { label: 'Sole', orbit: '0deg 180deg auto' }];
const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Loaded only when a 3D model is shown: the viewer is large. */
export default function Model3D({ src, name, height = 320 }: { src: string; name: string; height?: number }) {
  const [side, setSide] = useState(0);
  const [failed, setFailed] = useState(false);
  if (failed) return <p role="alert" className="rounded-[14px] bg-[#fff0f0] px-4 py-3 text-[13px] text-[#a8434c]">This 3D model could not be shown.</p>;
  return <div className="overflow-hidden rounded-[14px] border border-[#e8edf5] bg-[#f3f6fa]">
    {createElement('model-viewer', { src, alt: `3D model of ${name}. Drag to turn it.`, 'camera-controls': '', 'touch-action': 'pan-y',
      'shadow-intensity': '0.6', 'interaction-prompt': 'none', 'min-camera-orbit': 'auto 0deg auto', 'max-camera-orbit': 'auto 180deg auto',
      'camera-orbit': SIDES[side].orbit || '30deg 65deg auto', ...(side === 0 && !still() ? { 'auto-rotate': '', 'auto-rotate-delay': '0' } : {}),
      ref: (el: HTMLElement | null) => el?.addEventListener('error', () => setFailed(true), { once: true }),
      // the arrow keys turn the model, so they must not also change shoe
      onKeyDown: (e: KeyboardEvent) => e.stopPropagation(),
      style: { width: '100%', height: `${height}px` } })}
    <div className="flex flex-wrap items-center gap-1.5 border-t border-[#e8edf5] bg-white px-3 py-2">
      {SIDES.map((s, i) => <button key={s.label} type="button" onClick={() => setSide(i)} aria-pressed={side === i}
        className={`rounded-full px-3 py-1.5 text-[12px] font-semibold ${side === i ? 'bg-[#2c70d4] text-white' : 'bg-[#f3f6fa] text-[#4d5f7a] hover:bg-[#e8eef7]'}`}>{s.label}</button>)}
      <span className="ml-auto text-[12px] text-[#66768c]">Drag to turn, scroll to zoom</span>
    </div>
  </div>;
}
