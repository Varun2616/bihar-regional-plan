import type { ReactNode } from 'react';
import type { Entry } from '../data/types';
import { STATUS_WORDS, statusOf, type StatusClass } from '../data/derive';
import { shortOrg, orgFromUrl } from '../data/format';

export function StatusTag({ status, entry }: { status?: StatusClass; entry?: Entry | null }) {
  const s = status ?? statusOf(entry);
  return <span className={`tag tag-${s}`} data-status={s}>{STATUS_WORDS[s]}</span>;
}

export function ProposedTag() {
  return <span className="tag tag-proposed">Proposed by this commission</span>;
}

/** Source link for one figure: organisation and page; hover shows the document title. */
export function Cite({ e, org, doc, url, page, label }: { e?: Partial<Entry> | null; org?: string; doc?: string; url?: string; page?: number | null; label?: string }) {
  const u = url ?? e?.url;
  const o = org ?? e?.source_org;
  const dc = doc ?? e?.document;
  const pg = page !== undefined ? page : e?.page;
  const text = label ?? (o ? shortOrg(o) : orgFromUrl(u));
  if (!u) return <span className="cite cite-none">{text}</span>;
  const title = [o, dc, pg ? `page ${pg}` : null].filter(Boolean).join(', ');
  return (
    <a className="cite" href={u} target="_blank" rel="noopener noreferrer" title={title}>
      {text}{pg ? `, p.${pg}` : ''}
      <span className="sr-only"> (opens source document)</span>
    </a>
  );
}

/** Dashed box for anything the commission proposes. */
export function Proposal({ title, children }: { title?: ReactNode; children: ReactNode }) {
  return (
    <div className="proposal">
      <div className="proposal-head"><ProposedTag />{title && <strong>{title}</strong>}</div>
      {children}
    </div>
  );
}
