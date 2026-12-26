"use client";

import {useState} from "react";
import {format,humanize,type ChartSpec,type Row} from "@/lib/types";
import styles from "./week-atlas.module.css";

function eligible(row: Row) {
  return row.comparable === true && typeof row.delivered_gmv === "number" &&
    Number.isFinite(row.delivered_gmv);
}

export function WeekAtlas({chart}: {chart: ChartSpec}) {
  const [selected, setSelected] = useState<number|null>(null);
  const weeks = chart.data;
  const valid = weeks.filter(eligible);
  if (!weeks.length || !weeks.some(row => typeof row.comparable === "boolean")) return null;
  const latest = valid[valid.length-1];
  const active = selected ?? (latest ? weeks.indexOf(latest) : weeks.length-1);
  const row = weeks[active];
  if (!row) return null;
  const peak = Math.max(1,...valid.map(item => Number(item.delivered_gmv)));
  const prior = weeks[active-1];
  const compare = eligible(row) && prior && eligible(prior) &&
    Date.parse(String(row.week))-Date.parse(String(prior.week))===604800000 &&
    Number(prior.delivered_gmv)>0;
  const nextGap = weeks.findIndex((item,i)=>i>active && !eligible(item));
  const firstGap = weeks.findIndex(item=>!eligible(item));
  return (
    <section className={styles.atlas} aria-label="Weekly coverage explorer">
      <div className={styles.map}>
        <span className="eyebrow">WEEKLY COVERAGE</span>
        <h2>Which weeks can we compare?</h2>
        <p>{valid.length} of {weeks.length} weeks qualify. Each square is a week, read left to right. Stripes mark exclusions.</p>
        <div className={styles.tiles} aria-label="Delivered value by week" role="group">
          {weeks.map((item,i)=>{
            const label = String(item.week)+" · "+(eligible(item)?format(item.delivered_gmv,"BRL"):"Excluded");
            return <button type="button" key={String(item.week)}
              aria-label={label} title={label} aria-pressed={i===active}
              tabIndex={active===i?0:-1}
              className={eligible(item)?styles.observed:styles.gap}
              style={eligible(item)?{backgroundColor:"var(--seq-"+Math.max(0,Math.round(Number(item.delivered_gmv)*8/peak))+")"}:undefined}
              onClick={()=>setSelected(i)}
              onKeyDown={event=>{
                if (!["ArrowLeft","ArrowRight","Home","End"].includes(event.key)) return;
                event.preventDefault();
                const j = event.key==="Home"?0:event.key==="End"?weeks.length-1:
                  Math.max(0,Math.min(weeks.length-1,i+(event.key==="ArrowLeft"?-1:1)));
                setSelected(j);
                event.currentTarget.parentElement?.querySelectorAll("button")[j]?.focus();
              }} />;
          })}
        </div>
        <div className={styles.legend}>
          <span>Lower</span>
          <div aria-hidden="true"/>
          <span>Higher delivered value</span>
        </div>
        <div className={styles.controls}>
          {latest && <button type="button" onClick={()=>setSelected(weeks.indexOf(latest))}>Latest comparable week</button>}
          {firstGap>=0 && <button type="button" onClick={()=>setSelected(nextGap>=0?nextGap:firstGap)}>Next excluded week</button>}
        </div>
      </div>
      <aside aria-live="polite">
        <span className="eyebrow">WEEK OF {String(row.week)}</span>
        <strong>{eligible(row)?format(row.delivered_gmv,"BRL"):"Excluded"}</strong>
        <p>{eligible(row)?"Delivered gross merchandise value":humanize(String(row.comparability_reason||"insufficient_coverage"))}</p>
        <dl>
          <dt>Orders placed</dt><dd>{format(row.placed_orders)}</dd>
          <dt>Smallest daily count</dt><dd>{format(row.minimum_daily_orders)}</dd>
          <dt>Previous week change</dt><dd>{compare?format(Number(row.delivered_gmv)/Number(prior.delivered_gmv)-1,"percent"):"Unavailable"}</dd>
        </dl>
        <p>Change requires two consecutive qualifying weeks and a positive starting value.</p>
      </aside>
    </section>
  );
}
