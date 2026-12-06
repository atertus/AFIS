/** What shoe_dashboard.py sends. One scan is one table of shoes. */
export interface Counts { found: number; shoes: number; to_check: number; checked: number; damaged: number; four_views: number; models_3d: number; }
export interface Scan {
  id: string; barcode: string | null; captured_at: string | null;
  status: 'received' | 'processing' | 'done' | 'failed'; error: string | null;
  cameras: string[]; missing_cameras: string[]; model_3d_status: string | null; counts: Counts;
}
export type View = 'top' | 'angled_a' | 'angled_b' | 'bottom';
/** added: when a person added the file; empty for one the pipeline made. */
export interface Model { glb: string; added?: string | null; }
export interface Shoe {
  shoe_id: string; brand: string | null; brand_confidence: number | null; brand_alternatives: { label: string; score: number }[];
  condition: string | null; condition_confidence: number | null; unsure: string[]; views: View[];
  images: Partial<Record<View, string>>; model_3d: Model | null; model_3d_flags: string[]; corrections: Record<string, string>;
  not_a_shoe: boolean; reason: string; final_brand: string | null; final_condition: string | null; to_check: string[]; checked: boolean;
}
export interface ScanFull extends Scan { shoes: Shoe[]; photos: Record<string, string>; }
export interface State {
  scans: Scan[]; pipeline: { running: boolean; busy_with: string | null; last_seen: string | null };
  waiting: { barcode: string | null; added_at: string }[]; brands: string[]; grades: string[];
}
export interface Answers { brand?: string | null; condition?: string | null; not_a_shoe?: boolean; }
