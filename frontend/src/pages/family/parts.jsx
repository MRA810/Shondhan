import { Link } from "react-router-dom";
import { usePrefs } from "../../prefs.jsx";
import { Band, Photo, Score, StatusPill } from "../../components/ui.jsx";

export function MatchCard({ m, showCase = true }) {
  const { t, date } = usePrefs();
  const r = m.record;
  return (
    <Link to={`/matches/${m.id}`} className="listrow">
      {m.restricted ? <div className="thumb nophoto" aria-hidden="true" /> : <Photo kind="record" id={r?.photo_ids?.[0]} alt={t("foundPhoto")} />}
      <div>
        <h3>{m.restricted ? t("mc_contact") : r.found_place}</h3>
        <p className="meta">
          {showCase && <span>{t("forCase", { name: m.case_name })}</span>}
          {!m.restricted && <span>{t(`src_${r.source}`)}</span>}
          {!m.restricted && <span>{date(r.found_at)}</span>}
        </p>
      </div>
      <div className="tags">{!m.restricted && <Band band={m.band} />}{m.status === "confirmed" && <StatusPill status="confirmed" />}</div>
      {m.restricted ? <span /> : <MatchPercents m={m} compact />}
      <span className="chev" aria-hidden="true">›</span>
    </Link>
  );
}

// Two numbers for a living match, always in this order: how alike the faces are, then how alike the details are.
export function MatchPercents({ m, compact }) {
  const { t, num } = usePrefs();
  const items = [["pc_face", m.face_score], ["pc_details", m.detail_score]];
  if (compact) {
    return (
      <div className="pcts">
        {items.map(([k, v]) => <span key={k}><b>{v == null ? "–" : `${num(v)}%`}</b> {t(`${k}Short`)}</span>)}
      </div>
    );
  }
  return (
    <div className="pctbig">
      {items.map(([k, v]) => (
        <div key={k} className="pctitem">
          {v == null ? <div className="score big none" aria-hidden="true"><span>–</span></div> : <Score value={v} big />}
          <div>
            <strong>{t(k)}</strong>
            <small>{v == null ? t(k === "pc_face" ? "pc_noFace" : "pc_noDetails") : t(`${k}Help`)}</small>
          </div>
        </div>
      ))}
    </div>
  );
}
