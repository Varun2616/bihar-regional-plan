export type StatusKey = 'VERIFIED' | 'STATE_OR_REGION_ONLY' | 'GAP';

export interface Entry {
  value: any;
  unit?: string;
  year?: string;
  denominator?: string;
  source_org?: string;
  document?: string;
  url?: string;
  page?: number | null;
  status?: StatusKey | string;
  granularity?: string;
  reason?: string;
  metric?: string;
  recommended_source?: string;
  intended_granularity?: string;
  india_value?: number | null;
  india_comparator_note?: string;
  [k: string]: any;
}

export interface Master {
  _meta: any;
  state: Record<string, Record<string, any>>;
  districts: Record<string, Record<string, any>>;
  projects_and_schemes: Record<string, any>;
  divisions: Record<string, { districts: string[]; n: number; note?: string }>;
  cross_source_checks: { check: string; status: string; values: any; verdict: string }[];
}

export interface Geo { type: 'FeatureCollection'; features: any[]; }
