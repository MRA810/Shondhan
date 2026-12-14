import { Link, useParams } from "react-router-dom";
import { getFamilyMatch } from "../../api.js";
import { useApi } from "../../hooks.js";
import PrintButton from "../../components/PrintSheet.jsx";
import { usePrefs } from "../../prefs.jsx";
import { useSession } from "../../session.jsx";
import { useEffect } from "react";
import { Band, Icon, Loaded, PersonFacts, PhotoGrid, StatusPill } from "../../components/ui.jsx";
import { MatchPercents } from "./parts.jsx";

// The first thing on the page: where the person is now and who to call, large and highlighted.
// For a restricted record it is all the family gets (no photos, details or condition).
function WhereBox({ m }) {
  const { t, dateTime } = usePrefs();
  const r = m.record;
  const supervisor = [r.supervisor_name, r.supervisor_designation].filter(Boolean).join(", ");
  return (
    <section className="wherebox" aria-labelledby="where-title">
      <p className="wherelabel" id="where-title"><Icon name="pin" /> {t("whereNow")}</p>
      <p className="whereplace">{r.found_place}</p>
      <p className="wherearea">{[r.found_area, r.division && t(`div_${r.division}`)].filter(Boolean).join(" · ")}</p>
      <dl className="wheredl">
        {(r.organization || r.source) && <><dt>{t(r.limited ? "dc_supervisor" : "wb_with")}</dt>
          <dd>{[supervisor, r.organization].filter(Boolean).join(", ") || t(`src_${r.source}`)}</dd></>}
        <dt>{t("contact")}</dt>
        <dd><strong>{[r.contact_name, r.contact_phone].filter(Boolean).join(" · ")}</strong></dd>
        {r.case_officer && <><dt>{t("dc_officer")}</dt><dd>{r.case_officer}</dd></>}
        <dt>{t("dc_date")}</dt>
        <dd>{dateTime(r.found_at)}</dd>
      </dl>
      <div className="row wherebtns">
        <a className="primary inline" href={`tel:${r.contact_phone}`}><Icon name="phone" /> {t("callNow")}</a>
        {!r.limited && <PrintButton kind="record" data={r} label={t("printTakeAlong")} />}
      </div>
      <p className="note">{t("dc_note")}</p>
    </section>
  );
}

export default function MatchView() {
  const { id } = useParams();
  const { t } = usePrefs();
  const { refreshUnread } = useSession();
  const q = useApi(() => getFamilyMatch(id), [id]);
  useEffect(() => { if (q.data) refreshUnread(); }, [q.data]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Loaded q={q}>{(m) => (
      <>
        <Link className="link backlink" to={`/cases/${m.case_id}`}>← {t("backToCase", { name: m.case_name })}</Link>
        <section className="panel">
          <div className="scorehead">
            <div>
              <h1>{t("matchTitle")}</h1>
              <p>{t("forCase", { name: m.case_name })}</p>
              <div className="row">{!m.restricted && <Band band={m.band} />}{m.status === "confirmed" && <StatusPill status="confirmed" />}</div>
            </div>
          </div>
          {!m.restricted && (
            <>
              <MatchPercents m={m} />
              <p className="muted pctoverall">{t("pc_overall", { pct: m.score })}</p>
            </>
          )}
          {m.restricted ? (
            <p className="warn">{t(m.record ? "dc_intro" : "restrictedLong", { name: m.case_name })}</p>
          ) : (
            <>
              <p className="warn">{t("matchNote")}</p>
              {m.reasons.length > 0 && (
                <>
                  <h2 className="gap">{t("whyMatch")}</h2>
                  <ul className="chips">{m.reasons.map((r) => <li key={r} className="pill hot">{t(`r_${r}`)}</li>)}</ul>
                </>
              )}
            </>
          )}
        </section>

        {m.record && <WhereBox m={m} />}

        {!m.restricted && (
          <section className="panel">
            <h2>{t("foundPerson")}</h2>
            <p>{t(`cond_${m.record.condition}`)}</p>
            <PhotoGrid kind="record" photos={m.record.photo_ids} alt={t("foundPhoto")} />
            <PersonFacts p={m.record} hide={["division"]} />
          </section>
        )}
      </>
    )}</Loaded>
  );
}
