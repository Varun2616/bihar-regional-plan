import { useCore, useJson } from '../data/load';
import { usePlans } from '../data/plans';
import { Page } from '../components/ui';
import { Cite, ProposedTag, StatusTag } from '../components/Status';
import { fmtNum } from '../data/format';
import { href } from '../router';

const tidy = (t: string) => t.replace(/[`*]/g, '').replace(/Wave[- ]1/g, 'the first collection round').replace(/\bMaster carries\b/g, 'The data set carries').replace(/\bmaster\b/g, 'data set').replace(/\s*\(warnings in section 8\)/, '');
const VERDICT: Record<string, string> = { PASS: 'Passed', INFO: 'For context', FAIL: 'Failed' };

export function Methodology() {
  const { master } = useCore();
  const meta = master._meta;
  const { data: defects } = useJson<{ defects: { item: string; detail: string; handling: string }[] }>('audit_defects.json');
  const { data: plans } = usePlans();
  const inst = meta.metric_instance_counts as Record<string, number>;
  const uniq = meta.metric_unique_key_counts as Record<string, number>;
  const total = Object.values(inst).reduce((a, b) => a + b, 0);
  const checks = master.cross_source_checks;
  const passed = checks.filter((c) => c.status === 'PASS').length;
  const targetYears = plans ? Array.from(new Set(Object.values(plans.plans).flatMap((p) => p.milestones.map((m) => m.year)))).sort() : [];

  return (
    <Page title="Methodology" intro={<p>How the figures were collected, checked and kept apart from the commission's proposals.</p>}>
      <section aria-labelledby="steps-h">
        <h2 id="steps-h">How it was made</h2>
        <ol className="steps">
          <li><h3>Sources come only from official publishers</h3><p>The Census, NITI Aayog, the Reserve Bank of India, the National Family Health Survey, the Bihar government's statistics directorate, ministries and the Airports Authority of India. A list of accepted websites ({(meta.whitelist as string[]).length} domains) is enforced; documents from other sites are rejected. See <a href={href('sources')}>all sources</a>.</p></li>
          <li><h3>Figures are read out of the documents with scripts</h3><p>Scripts parse the tables of each document, so numbers are copied by machine and not retyped. Where a document could not be read, the figure is left out.</p></li>
          <li><h3>Every figure carries its source, year, unit and denominator</h3><p>The denominator says what the figure is a share of, for example "per 1,000 live births" or "women aged 15 to 49". A figure missing any of these does not enter the data set.</p></li>
          <li><h3>An independent check blocks uncited figures</h3><p>A separate checking step reads the whole data set. It removes any figure without a citation, any figure from a site outside the accepted list, and any figure with the wrong denominator. {meta.stripped_values?.length === 0 ? 'On the last run it removed nothing, because every figure had already passed.' : ''} It also compares figures that should agree, shown below.</p></li>
          <li><h3>No district number is made up from state data</h3><p>If a source publishes a figure only for Bihar, the districts are marked "Bihar-level only" or "Not available". Nothing is split between districts, averaged across them or estimated.</p></li>
          <li><h3>Strategies are built only on verified figures, and proposals are labelled</h3><p>Each division plan pulls its evidence by key from the checked data. Everything the commission recommends carries the label <ProposedTag />. Engineering numbers such as runway lengths or barge sizes are design choices, and are marked as such.</p></li>
        </ol>
      </section>

      <section aria-labelledby="count-h">
        <h2 id="count-h">What the data set contains</h2>
        <p>The checked data set holds {fmtNum(total, 0)} figures, each stored with one of three statuses.</p>
        <div className="tbl-wrap">
          <table className="tbl" data-testid="status-counts">
            <thead><tr><th>Status shown on this site</th><th>What it means</th><th className="num">Figures</th><th className="num">Different measures</th></tr></thead>
            <tbody>
              <tr><td><StatusTag status="official" /></td><td>Read from an official document for that district or state, with its source.</td><td className="num">{fmtNum(inst.VERIFIED, 0)}</td><td className="num">{uniq.VERIFIED}</td></tr>
              <tr><td><StatusTag status="state" /></td><td>The source publishes this only for Bihar as a whole. It is never split between districts.</td><td className="num">{fmtNum(inst.STATE_OR_REGION_ONLY, 0)}</td><td className="num">{uniq.STATE_OR_REGION_ONLY}</td></tr>
              <tr><td><StatusTag status="gap" /></td><td>No official figure was found. It is left empty, not set to zero.</td><td className="num">{fmtNum(inst.GAP, 0)}</td><td className="num">{uniq.GAP}</td></tr>
            </tbody>
          </table>
        </div>
        <p className="muted small">"Figures" counts every district and state entry. "Different measures" counts each indicator once. Data set built {meta.built}.</p>
      </section>

      <section aria-labelledby="chk-h">
        <h2 id="chk-h">Cross-checks between sources</h2>
        <p>{passed} of {checks.length} checks passed. The others are for context and never fail the data set. Where two sources measure the same thing, the checks compare them.</p>
        <div className="tbl-wrap">
          <table className="tbl tbl-small" data-testid="cross-checks">
            <thead><tr><th>Check</th><th>Result</th><th>Outcome</th></tr></thead>
            <tbody>
              {checks.map((c, i) => (
                <tr key={i}>
                  <td>{c.check}</td>
                  <td><span className={'res res-' + c.status.toLowerCase()}>{VERDICT[c.status] ?? c.status}</span></td>
                  <td>{c.verdict}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <details className="fold">
          <summary>Rules the whole data set must satisfy ({meta.mandatory_assertions.length})</summary>
          <ul className="plain">
            {meta.mandatory_assertions.map((a: any, i: number) => (<li key={i}>{a.assertion}: {a.pass ? 'passed' : 'failed'}</li>))}
          </ul>
        </details>
      </section>

      <section aria-labelledby="def-h">
        <h2 id="def-h">Defects found and figures rejected</h2>
        <p>Raw sources contain mistakes. These were found during checking and handled as follows.</p>
        {defects ? (
          <div className="tbl-wrap">
            <table className="tbl tbl-small">
              <thead><tr><th>Problem</th><th>What was wrong</th><th>What was done</th></tr></thead>
              <tbody>
                {defects.defects.map((d, i) => (<tr key={i}><td>{tidy(d.item)}</td><td>{tidy(d.detail)}</td><td>{tidy(d.handling)}</td></tr>))}
              </tbody>
            </table>
          </div>
        ) : <p className="loading">Loading</p>}
        <p className="muted small">{meta.warnings.length} figures come from PRS Legislative Research, which reproduces Bihar budget documents. They are accepted as a secondary source until the state's own budget site works again.</p>
      </section>

      <section aria-labelledby="y-h">
        <h2 id="y-h">What "{targetYears.length ? targetYears[targetYears.length - 1] : 'the target year'}" means</h2>
        <p>
          It is the target year of the plan. The plan sets checkpoints in {targetYears.join(', ') || 'several years'}. Targets are worked out from today's official figures, for example by closing a set share of the gap between a district and the best district in its division. They are goals set by the commission. They are not predictions of what will happen.
        </p>
        <p className="muted small">Proposals and targets are labelled <ProposedTag /> and drawn in dashed boxes, so they cannot be mistaken for official data.</p>
      </section>
    </Page>
  );
}
