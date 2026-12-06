import type { ReactNode } from 'react';
export const Card = ({ children, className = '' }: { children: ReactNode; className?: string }) =>
  <div className={`overflow-hidden rounded-[20px] border border-[#e8edf4] bg-white shadow-[0_5px_22px_rgba(32,57,100,.035)] ${className}`}>{children}</div>;
export const Title = ({ children, right }: { children: ReactNode; right?: ReactNode }) =>
  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#f0f3f8] px-6 py-[19px]"><h2 className="flex items-center gap-2 text-[14px] font-bold tracking-[-.01em] text-[#293952]">{children}</h2>{right}</div>;
export const PageHead = ({ over, title, children }: { over: string; title: string; children: ReactNode }) =>
  <div><div className="mb-2 text-[11px] font-bold uppercase tracking-[.16em] text-[#4f78ad]">{over}</div>
    <h1 className="text-[29px] font-bold tracking-[-.045em] text-[#26374f] sm:text-[34px]">{title}</h1>
    <p className="mt-1.5 text-[13px] text-[#66768c]">{children}</p></div>;
const tone = {
  good: 'text-[#1c7456] bg-[#eaf8f2] ring-[#d5eee4]',
  bad: 'text-[#a8434c] bg-[#fff0f0] ring-[#f7dddd]',
  warn: 'text-[#875a1c] bg-[#fff7e8] ring-[#f4e7d0]',
  info: 'text-[#2f659e] bg-[#ebf3ff] ring-[#dceaf9]',
  plain: 'text-[#5b6b82] bg-[#f3f6fa] ring-[#e5eaf2]',
};
export const Badge = ({ kind, children }: { kind: keyof typeof tone; children: ReactNode }) =>
  <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-1 text-[11px] font-semibold ring-1 ring-inset ${tone[kind]}`}>{children}</span>;
export const PrimaryButtonClass = 'inline-flex items-center justify-center gap-2 rounded-xl bg-[#2c70d4] px-4 py-2.5 text-[13px] font-semibold text-white shadow-[0_4px_12px_rgba(57,125,224,.18)] transition-all hover:bg-[#235fb8] disabled:cursor-not-allowed disabled:opacity-40';
export const SecondaryButtonClass = 'inline-flex items-center justify-center gap-2 rounded-xl border border-[#d9e2ee] bg-white px-4 py-2.5 text-[13px] font-semibold text-[#4d5f7a] transition-colors hover:bg-[#f6f9ff] disabled:cursor-not-allowed disabled:opacity-40';
export const InputClass = 'w-full rounded-xl border border-[#d9e2ee] bg-[#fafcff] px-4 py-3 text-[13px] text-[#344662] placeholder-[#7d8da3] outline-none transition-all focus:border-[#a7c4f0] focus:bg-white focus:ring-[3px] focus:ring-[#e7f0ff] disabled:opacity-50';
